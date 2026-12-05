"""训练前上下文预检。

本脚本只读取 JSONL、委任清单和本地 HF tokenizer，不加载模型权重，
不执行 forward/backward，不修改候选、revision 或 accepted。它复用 P3 的真实
chat template 与 assistant-only mask 逻辑，记录每条样本的完整上下文长度、监督
区域、角色结构、工具配对和 provenance 表面字段，供迁移前资格判断使用。
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from data_audit import (  # noqa: E402
    LABEL_RECIPES,
    _iter_tool_call_records,
    _tool_results_by_id,
    audit_record,
    validate_label_recipe,
)
from p3_training_smoke import assistant_labels  # noqa: E402


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not raw.strip():
            continue
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_no} 不是 JSON 对象")
        value["_line_no"] = line_no
        rows.append(value)
    return rows


def role_audit(row: dict[str, Any]) -> dict[str, Any]:
    messages = row.get("messages")
    failures: list[str] = []
    if not isinstance(messages, list) or not messages:
        return {"status": "FAIL", "failures": ["messages_missing_or_empty"], "roles": []}
    roles = [str(item.get("role") or "") if isinstance(item, dict) else "" for item in messages]
    if roles[-1] != "assistant":
        failures.append("final_message_not_assistant")
    for index, item in enumerate(messages):
        if not isinstance(item, dict):
            failures.append(f"message_{index}_not_object")
            continue
        if item.get("role") not in {"system", "user", "assistant", "tool"}:
            failures.append(f"message_{index}_unknown_role:{item.get('role')}")
        if item.get("role") != "assistant" and not isinstance(item.get("content", ""), str):
            failures.append(f"message_{index}_content_not_string")
    calls = list(_iter_tool_call_records(row))
    results = _tool_results_by_id(row)
    call_ids = [item["call_id"] for item in calls if item["call_id"]]
    for call in calls:
        if not call["call_id"]:
            failures.append(f"tool_call_{call['ordinal']}_missing_id")
        if call["call_id"] and call["call_id"] not in results:
            failures.append(f"tool_call_result_missing:{call['call_id']}")
    for result_id in results:
        if result_id not in call_ids:
            failures.append(f"orphan_tool_result:{result_id}")
    return {
        "status": "PASS" if not failures else "FAIL",
        "failures": failures,
        "roles": roles,
        "system_count": roles.count("system"),
        "user_count": roles.count("user"),
        "assistant_count": roles.count("assistant"),
        "tool_count": roles.count("tool"),
        "tool_call_count": len(calls),
        "tool_result_call_ids": sorted(results),
        "tool_pairing_status": "PASS" if not failures else "FAIL",
    }


def provenance_audit(row: dict[str, Any]) -> dict[str, Any]:
    value = row.get("provenance")
    failures: list[str] = []
    if not isinstance(value, dict):
        return {"status": "FAIL", "failures": ["provenance_missing"]}
    source_kind = value.get("source_kind")
    if not isinstance(source_kind, str) or not source_kind.strip():
        failures.append("source_kind_missing")
    for key in ("source_id", "source_content_sha256", "transformation", "created_at"):
        if not str(value.get(key) or "").strip():
            failures.append(f"provenance_{key}_missing")
    return {
        "status": "PASS" if not failures else "FAIL",
        "failures": failures,
        "source_kind": source_kind,
        "generator": value.get("generator"),
        "transformation": value.get("transformation"),
    }


def audit_rows(
    rows: list[dict[str, Any]],
    tokenizer: Any,
    *,
    label_recipe: str = "legacy",
    context_soft_ids: set[str] | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    from length_policy import CONTEXT_SOFT, FROZEN_WINDOW

    label_recipe = validate_label_recipe(label_recipe)
    context_soft_ids = context_soft_ids or set()
    if context_soft_ids - {row.get("id") for row in rows}:
        raise ValueError("篇幅策略清单包含未知样本ID")
    sample_results: list[dict[str, Any]] = []
    failures: list[str] = []
    eos_id = getattr(tokenizer, "eos_token_id", None)
    for row in rows:
        sample_id = str(row.get("id") or f"line_{row.get('_line_no')}")
        messages = row.get("messages") or []
        role_result = role_audit(row)
        provenance_result = provenance_audit(row)
        try:
            full_ids, labels, prompt_len = assistant_labels(
                tokenizer,
                messages,
                label_recipe=label_recipe,
            )
            target = labels[prompt_len:]
            template_result = {
                "status": "PASS",
                "full_tokens": len(full_ids),
                "prompt_tokens": prompt_len,
                "assistant_target_tokens": sum(value != -100 for value in target),
                "prompt_all_ignored": all(value == -100 for value in labels[:prompt_len]),
                "assistant_target_nonempty": bool(target),
                "eos_in_assistant_target": eos_id is not None and int(eos_id) in target,
                "thresholds": {
                    "over_2048": len(full_ids) > 2048,
                    "over_4096": len(full_ids) > 4096,
                    "over_8192": len(full_ids) > 8192,
                    "over_16384": len(full_ids) > 16384,
                },
                "truncation": "none_by_parser",
            }
            if not template_result["prompt_all_ignored"]:
                template_result["status"] = "FAIL"
                template_result["failure"] = "prompt_label_leak"
            elif not template_result["assistant_target_nonempty"]:
                template_result["status"] = "FAIL"
                template_result["failure"] = "empty_assistant_target"
            elif not template_result["eos_in_assistant_target"]:
                template_result["status"] = "FAIL"
                template_result["failure"] = "eos_not_supervised"
        except Exception as exc:  # noqa: BLE001 - 把单条结构问题记录为可审计失败
            template_result = {
                "status": "FAIL",
                "failure": f"{type(exc).__name__}: {exc}",
            }
        try:
            deterministic = audit_record(
                row,
                window=0.30,
                label_recipe=label_recipe,
                length_policy=CONTEXT_SOFT if row.get("id") in context_soft_ids else FROZEN_WINDOW,
            )
        except Exception as exc:  # noqa: BLE001 - 不隐藏真相源审计异常
            deterministic = {"verdict": "ERROR", "reasons": [f"{type(exc).__name__}: {exc}"]}
        final_assistant = next(
            (item for item in reversed(messages) if isinstance(item, dict) and item.get("role") == "assistant"),
            {},
        )
        result = {
            "id": sample_id,
            "line_no": row.get("_line_no"),
            "mode": row.get("workspace_mode"),
            "task_family_primary": row.get("task_family_primary"),
            "raw_assistant_content_chars": len(str(final_assistant.get("content") or "")),
            "deterministic_audit": deterministic,
            "roles": role_result,
            "provenance": provenance_result,
            "template": template_result,
        }
        sample_results.append(result)
        for label, value in (
            ("roles", role_result),
            ("provenance", provenance_result),
            ("template", template_result),
        ):
            if value.get("status") != "PASS":
                failures.append(f"{sample_id}:{label}:{value.get('failure') or value.get('failures')}")
        if deterministic.get("verdict") != "PASS":
            failures.append(f"{sample_id}:deterministic:{deterministic.get('reasons')}")
    return sample_results, failures


def write_outputs(payload: dict[str, Any], out_json: Path, out_md: Path) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    samples = payload["samples"]
    lines = [
        "# P2 训练前上下文预检",
        "",
        f"- 生成时间：`{payload['generated_at']}`",
        f"- 模型 tokenizer：`{payload['model']}`",
        f"- 标注配方：`{payload.get('label_recipe', 'legacy')}`",
        "- 运行方式：仅加载本地 tokenizer；未加载多模态 processor、模型权重，也未执行 GPU 训练。",
        f"- 总样本：`{payload['summary']['total']}`；模板与结构总状态：**{payload['status']}**",
        "",
        "## 长度分布",
        "",
        "| ID | 完整 tokens | prompt | assistant target | 正文实测字符 | 2K | 4K | 8K | 16K | 模板 |",
        "|---|---:|---:|---:|---:|---|---|---|---|---|",
    ]
    for item in samples:
        template = item["template"]
        deterministic = item["deterministic_audit"]
        thresholds = template.get("thresholds", {})
        lines.append(
            f"| `{item['id']}` | {template.get('full_tokens', '?')} | {template.get('prompt_tokens', '?')} | "
            f"{template.get('assistant_target_tokens', '?')} | {deterministic.get('measured_chars', '?')} | "
            f"{'是' if thresholds.get('over_2048') else '否'} | {'是' if thresholds.get('over_4096') else '否'} | "
            f"{'是' if thresholds.get('over_8192') else '否'} | {'是' if thresholds.get('over_16384') else '否'} | "
            f"{template.get('status')} |"
        )
    lines.extend(
        [
            "",
            "## 解释边界",
            "",
            "- `full_tokens` 是当前本地 Qwen3.5 tokenizer 通过真实 chat template 渲染后的完整长度；本脚本没有截断。",
            "- 超过某个阈值只表示该长度档需要对应的训练资格测试，不表示训练一定 OOM，也不表示文学质量通过。",
            "- `assistant_target_tokens` 只统计 assistant 监督区；system/user/tool 不应进入监督区。",
            "- 现有候选仍是 `candidate`，本报告不把任何记录升级为 `accepted`。",
            "",
            "## 状态汇总",
            "",
            f"- 完整长度范围：`{payload['summary']['min_full_tokens']}`–`{payload['summary']['max_full_tokens']}` tokens。",
            f"- 超过 2K / 4K / 8K / 16K：`{payload['summary']['over_2048']}` / `{payload['summary']['over_4096']}` / `{payload['summary']['over_8192']}` / `{payload['summary']['over_16384']}`。",
            f"- 确定性正文审计 PASS：`{payload['summary']['deterministic_pass']}/{payload['summary']['total']}`。",
            f"- 角色、工具、provenance 结构 PASS：`{payload['summary']['structure_pass']}/{payload['summary']['total']}`。",
            "",
            "## 训练前决策",
            "",
            "本报告只回答“数据能否被当前模板无歧义地装配并计算长度”，不替代 Astra/人工文学验收、Oracle 语义核验、连续性核验、Linux 显存资格或正式 SFT 门禁。",
        ]
    )
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SparkPen tokenizer-only 上下文预检")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-md", type=Path, required=True)
    parser.add_argument("--label-recipe", choices=LABEL_RECIPES, default="legacy")
    parser.add_argument("--context-soft-ids", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    from transformers import AutoConfig, AutoTokenizer

    rows = read_jsonl(args.data)
    from length_policy import load_context_soft_ids
    soft_ids = load_context_soft_ids(args.context_soft_ids, {row.get("id") for row in rows})
    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    config = AutoConfig.from_pretrained(str(args.model), local_files_only=True)
    samples, failures = audit_rows(
        rows,
        tokenizer,
        label_recipe=args.label_recipe,
        context_soft_ids=soft_ids,
    )
    full_lengths = [item["template"]["full_tokens"] for item in samples if "full_tokens" in item["template"]]
    deterministic_pass = sum(item["deterministic_audit"].get("verdict") == "PASS" for item in samples)
    structure_pass = sum(
        item["roles"].get("status") == "PASS"
        and item["provenance"].get("status") == "PASS"
        and item["template"].get("status") == "PASS"
        for item in samples
    )
    duplicate_ids = [sample_id for sample_id, count in Counter(row.get("id") for row in rows).items() if count != 1]
    if duplicate_ids:
        failures.append(f"duplicate_ids:{duplicate_ids}")
    summary = {
        "total": len(samples),
        "min_full_tokens": min(full_lengths) if full_lengths else None,
        "max_full_tokens": max(full_lengths) if full_lengths else None,
        "over_2048": sum(item["template"].get("thresholds", {}).get("over_2048", False) for item in samples),
        "over_4096": sum(item["template"].get("thresholds", {}).get("over_4096", False) for item in samples),
        "over_8192": sum(item["template"].get("thresholds", {}).get("over_8192", False) for item in samples),
        "over_16384": sum(item["template"].get("thresholds", {}).get("over_16384", False) for item in samples),
        "deterministic_pass": deterministic_pass,
        "structure_pass": structure_pass,
    }
    payload = {
        "report_version": "sparkpen-context-preflight-v1",
        "generated_at": datetime.now().isoformat(),
        "data": str(args.data),
        "model": str(args.model),
        "label_recipe": args.label_recipe,
        "context_soft_ids": sorted(soft_ids),
        "model_type": getattr(config, "model_type", None),
        "tokenizer_class": type(tokenizer).__name__,
        "vocab_size": getattr(tokenizer, "vocab_size", None),
        "status": "PASS" if not failures else "FAIL",
        "failures": failures,
        "summary": summary,
        "samples": samples,
    }
    write_outputs(payload, args.out_json, args.out_md)
    print(json.dumps({"status": payload["status"], "summary": summary, "failures": failures}, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
