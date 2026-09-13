"""冻结 W200 预启动候选子集。

本脚本只复制既有 assembled JSONL 的完整行，并生成确定性来源/运行账本。
它不改写正文、不写 workspace/accepted，也不做文学质量判断。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PEN_ROOT = Path(__file__).resolve().parent.parent
ASSEMBLED = PEN_ROOT / ".tmp/w200-v3-assembled/w200_train_20260912.jsonl"
SOURCE_MAPPING = PEN_ROOT / ".tmp/w200-v3-assembled/w200_train_20260912_source_mapping.jsonl"
DATA_AUDIT = PEN_ROOT / ".tmp/w200-v3-assembled/w200_train_20260912_data_audit.jsonl"
ORIGINAL_PREFLIGHT = PEN_ROOT / ".tmp/w200-v3-assembled/w200_train_20260912_context_preflight.json"
COMMISSIONS = PEN_ROOT / ".tmp/w200-v3-assembled/w200_train_20260912_commissions.jsonl"
SCRIPTWRITER_INPUTS = PEN_ROOT / ".tmp/w200-v3-assembled/w200_train_20260912_scriptwriter_inputs.jsonl"
BATCH_REPORT = PEN_ROOT / ".tmp/w200-v3-assembled/w200_train_20260912_batch_report.zh-CN.md"
REVIEW_DECISION = PEN_ROOT / "review_decision.md"
HANDOFF = PEN_ROOT / "HANDOFF.md"
TOKENIZER = Path(r"D:\unsloth-workspace\models\qwopus-v3")

TRUTH_SOURCES = [
    PEN_ROOT.parent / "server/agents/prompts/scriptwriter.yaml",
    PEN_ROOT.parent / "server/agents/agent_scriptwriter.py",
    PEN_ROOT.parent / "server/agents/scriptwriter_prewrite.py",
    PEN_ROOT.parent / "server/agents/tools/scriptwriter.py",
    PEN_ROOT.parent / "server/agents/tools/registry.py",
    PEN_ROOT.parent / "server/agents/project_context.py",
    PEN_ROOT.parent / "server/agents/context_budget.py",
    PEN_ROOT.parent / "server/agents/prompt_layout.py",
    PEN_ROOT.parent / "server/agents/routes/production.py",
    PEN_ROOT.parent / "server/agents/routes/auto_write.py",
    PEN_ROOT.parent / "server/story/text_metrics.py",
    PEN_ROOT.parent / "server/ARC_AI_Format.arc",
]
AUDIT_SOURCES = [
    PEN_ROOT / "sft-data-gen/preflight_context_audit.py",
    PEN_ROOT / "sft-data-gen/data_audit.py",
    PEN_ROOT / "sft-data-gen/final_only_labels.py",
    PEN_ROOT / "sft-data-gen/p3_training_smoke.py",
    PEN_ROOT / "benchmark/sparkbench/prompts.py",
]

EXCLUSIONS: dict[str, dict[str, Any]] = {
    "w200_train_novel_mystery_001_u02": {
        "reason_code": "knowledge_boundary_violation",
        "reason": "Astra 已确认第三人称限知视角越界；另有跨 run retry + repair 证据。",
        "evidence": "research/w200-batch-literary-review-20260912.md；.tmp/w200-v3-assembled/w200_train_20260912_batch_report.zh-CN.md §中断与修订核验",
    },
    "w200_train_novel_mystery_006_u03": {
        "reason_code": "causal_consistency_pending",
        "reason": "Astra 已确认核心因果解释冲突，挂起，不以机器 PASS 覆盖。",
        "evidence": "research/w200-batch-literary-review-20260912.md；.tmp/w200-v3-assembled/w200_train_20260912_batch_report.zh-CN.md §事实来源追加核验",
    },
    "w200_train_script_scifi_008_u04": {
        "reason_code": "arithmetic_error",
        "reason": "Astra 已确认 1.4GB / 32 bit/s 不可能约 120 小时；精确数值为教师新增。",
        "evidence": "research/w200-batch-literary-review-20260912.md；.tmp/w200-v3-assembled/w200_train_20260912_batch_report.zh-CN.md §事实来源追加核验",
    },
    "w200_train_novel_historical_007_u01": {
        "reason_code": "protocol_deviation_cross_run",
        "reason": "实际发生 2 次 generation + 2 次 repair，超过一次修订协议。",
        "evidence": ".tmp/w200-v3-assembled/w200_train_20260912_batch_report.zh-CN.md §中断与修订核验；.tmp/antigravity/20260912-031917508/run-manifest.json",
    },
}

ROW_FLAGS: dict[str, list[dict[str, str]]] = {
    "w200_train_novel_mystery_001_u03": [
        {
            "code": "blocked_nonclean",
            "detail": "AGY run manifest 为 blocked（额外写入），但候选独立 raw audit PASS；保留为 flag，不宣称 clean runner PASS。",
            "evidence": ".tmp/antigravity/20260912-025259749/run-manifest.json；.tmp/w200-v3-assembled/w200_train_novel_mystery_001_raw_audit.jsonl",
        }
    ],
    "w200_train_novel_mystery_001_u04": [
        {
            "code": "cross_run_retry",
            "detail": "原次生成失败后切换 retry run，retry run 再 repair 1 次；本轮不把它记为 historical_007_u01 同级的 2 generation + 2 repair protocol deviation。",
            "evidence": ".tmp/w200-v3-assembled/w200_train_20260912_batch_report.zh-CN.md §中断与修订核验；.tmp/antigravity/20260912-025309904-manual-audit.jsonl；.tmp/antigravity/20260912-030041276/run-manifest.json",
        }
    ],
    "w200_train_script_scifi_008_u03": [
        {
            "code": "interrupted_then_resumed",
            "detail": "原 AGY 会话中断，之后恢复同一对话写入；resume 证据存在，未计 repair。",
            "evidence": ".tmp/antigravity/20260912-035847616-resume-1.ndjson；.tmp/antigravity/20260912-035847616-resume-audit-0.jsonl",
        },
        {
            "code": "stale_source_mapping_decision",
            "detail": "source_mapping 的 run manifest 仍为 not_started，但 assembled/staged 文件和 resume audit 已存在；不把映射字段伪装成 clean PASS。",
            "evidence": ".tmp/w200-v3-assembled/w200_train_20260912_source_mapping.jsonl；.tmp/antigravity/20260912-035847616/run-manifest.json",
        },
        {
            "code": "duplicate_paragraph_ratio_reported",
            "detail": "批次报告记录 duplicate_paragraph_ratio=0.3801；仅作确定性诊断旗标，不作文学判分。",
            "evidence": ".tmp/w200-v3-assembled/w200_train_20260912_batch_report.md §Post-audit review flags",
        },
    ],
    "w200_train_script_profession_005_u02": [
        {
            "code": "duplicate_paragraph_ratio_reported",
            "detail": "批次报告记录 duplicate_paragraph_ratio=0.3261；仅作确定性诊断旗标，不作文学判分。",
            "evidence": ".tmp/w200-v3-assembled/w200_train_20260912_batch_report.md §Post-audit review flags",
        }
    ],
    "w200_train_script_profession_005_u03": [
        {
            "code": "duplicate_paragraph_ratio_reported",
            "detail": "批次报告记录 duplicate_paragraph_ratio=0.3832；仅作确定性诊断旗标，不作文学判分。",
            "evidence": ".tmp/w200-v3-assembled/w200_train_20260912_batch_report.md §Post-audit review flags",
        }
    ],
}


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def read_jsonl(path: Path) -> tuple[list[dict[str, Any]], list[bytes]]:
    raw_lines = [line for line in path.read_bytes().splitlines() if line.strip()]
    rows = [json.loads(line.decode("utf-8")) for line in raw_lines]
    return rows, raw_lines


def load_mapping() -> dict[str, dict[str, Any]]:
    rows, _ = read_jsonl(SOURCE_MAPPING)
    return {str(row["id"]): row for row in rows}


def load_audit() -> dict[str, dict[str, Any]]:
    rows, _ = read_jsonl(DATA_AUDIT)
    return {str(row["id"]): row for row in rows}


def load_run_manifest(run_id: str) -> dict[str, Any] | None:
    path = PEN_ROOT / ".tmp/antigravity" / run_id / "run-manifest.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_repo_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return (PEN_ROOT / path).resolve()


def source_snapshot() -> dict[str, Any]:
    snapshot: dict[str, Any] = {}
    for path in [
        ASSEMBLED,
        SOURCE_MAPPING,
        DATA_AUDIT,
        ORIGINAL_PREFLIGHT,
        COMMISSIONS,
        SCRIPTWRITER_INPUTS,
        BATCH_REPORT,
        REVIEW_DECISION,
        HANDOFF,
        *TRUTH_SOURCES,
        *AUDIT_SOURCES,
    ]:
        key = str(path.relative_to(PEN_ROOT.parent) if path.is_relative_to(PEN_ROOT.parent) else path)
        snapshot[key] = {"exists": path.is_file(), "sha256": sha256_file(path) if path.is_file() else None}
    return snapshot


def prepare(out_dir: Path) -> None:
    rows, raw_lines = read_jsonl(ASSEMBLED)
    mapping = load_mapping()
    audit = load_audit()
    by_id = {str(row["id"]): (row, raw_lines[index]) for index, row in enumerate(rows)}
    commission_rows, commission_raw_lines = read_jsonl(COMMISSIONS)
    commissions_by_id = {
        str(row["id"]): commission_raw_lines[index]
        for index, row in enumerate(commission_rows)
    }
    selected = [sample_id for sample_id in by_id if sample_id not in EXCLUSIONS]
    if len(selected) != 28 or len(set(selected)) != len(selected):
        raise RuntimeError(f"选择数量异常：{len(selected)}")
    if set(selected) - set(commissions_by_id):
        raise RuntimeError("委任清单缺少候选 ID")

    out_dir.mkdir(parents=True, exist_ok=True)
    candidate = out_dir / "w200_train_20260912_candidate.jsonl"
    candidate.write_bytes(b"\n".join(by_id[sample_id][1] for sample_id in selected) + b"\n")
    candidate_commissions = out_dir / "w200_train_20260912_candidate_commissions.jsonl"
    candidate_commissions.write_bytes(
        b"\n".join(commissions_by_id[sample_id] for sample_id in selected) + b"\n"
    )

    decisions: list[dict[str, Any]] = []
    for sample_id in by_id:
        row, raw_line = by_id[sample_id]
        m = mapping[sample_id]
        a = audit[sample_id]
        run = load_run_manifest(str(m.get("run_id") or ""))
        staged_path = Path(str(m.get("staged_file") or ""))
        actual_staged_sha = sha256_file(staged_path) if staged_path.is_file() else None
        provenance_sha = str(row.get("provenance", {}).get("source_content_sha256") or "")
        evidence = {
            "assembled_line_sha256": sha256_bytes(raw_line),
            "staged_file": str(staged_path),
            "staged_file_sha256": actual_staged_sha,
            "provenance_source_content_sha256": provenance_sha,
            "staged_hash_matches_provenance": bool(actual_staged_sha and actual_staged_sha == provenance_sha),
            "source_mapping_run_id": m.get("run_id"),
            "source_mapping_runner_decision": m.get("runner_decision"),
            "run_manifest_decision": run.get("decision") if run else None,
            "run_turn_count": len(run.get("turns") or []) if run else None,
            "run_repair_count": len(run.get("repairs") or []) if run else None,
            "raw_audit_verdict": a.get("verdict"),
            "raw_audit_reasons": a.get("reasons") or [],
        }
        flags = ROW_FLAGS.get(sample_id, [])
        if sample_id in EXCLUSIONS:
            decision = "exclude"
            reason = EXCLUSIONS[sample_id]
        else:
            decision = "include"
            reason = None
        decisions.append(
            {
                "id": sample_id,
                "decision": decision,
                "project_seed_id": row.get("project_seed_id"),
                "workspace_mode": row.get("workspace_mode"),
                "split": row.get("split"),
                "label_recipe": row.get("label_recipe"),
                "source_kind": row.get("provenance", {}).get("source_kind"),
                "source_content_sha256": provenance_sha,
                "flags": flags,
                "exclusion": reason,
                "evidence": evidence,
            }
        )

    decision_path = out_dir / "w200_train_20260912_decisions.jsonl"
    decision_path.write_text(
        "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in decisions),
        encoding="utf-8",
    )
    pending = {
        "schema_version": "sparkpen-w200-prelaunch-freeze-v1",
        "status": "prepared_pending_new_preflight",
        "batch_id": "w200_train_20260912",
        "source_data": str(ASSEMBLED.relative_to(PEN_ROOT)),
        "candidate_data": str(candidate.relative_to(PEN_ROOT)),
        "candidate_commissions": str(candidate_commissions.relative_to(PEN_ROOT)),
        "decision_data": str(decision_path.relative_to(PEN_ROOT)),
        "label_recipe": "final_only_v1",
        "excluded_count": len(EXCLUSIONS),
        "included_count": len(selected),
        "source_row_count": len(rows),
        "source_sha256": sha256_file(ASSEMBLED),
        "candidate_sha256": sha256_file(candidate),
        "candidate_commissions_sha256": sha256_file(candidate_commissions),
        "decision_sha256": sha256_file(decision_path),
        "source_snapshot": source_snapshot(),
    }
    (out_dir / "w200_train_20260912_candidate_manifest.pending.json").write_text(
        json.dumps(pending, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(candidate)
    print(decision_path)


def finalize(out_dir: Path, preflight_path: Path) -> None:
    candidate = out_dir / "w200_train_20260912_candidate.jsonl"
    candidate_commissions = out_dir / "w200_train_20260912_candidate_commissions.jsonl"
    candidate_data_audit = out_dir / "w200_train_20260912_candidate_data_audit.jsonl"
    decision_path = out_dir / "w200_train_20260912_decisions.jsonl"
    rows, raw_lines = read_jsonl(candidate)
    commission_rows, _ = read_jsonl(candidate_commissions)
    decisions, _ = read_jsonl(decision_path)
    data_audit_rows, _ = read_jsonl(candidate_data_audit)
    preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
    selected_ids = [str(row["id"]) for row in rows]
    decision_by_id = {str(row["id"]): row for row in decisions}
    sample_by_id = {str(row["id"]): row for row in preflight.get("samples", [])}
    missing = [sample_id for sample_id in selected_ids if sample_id not in sample_by_id]
    if missing:
        raise RuntimeError(f"新预检缺少样本：{missing}")
    if len(rows) != 28 or len(commission_rows) != 28 or len(decisions) != 32:
        raise RuntimeError(
            f"行数异常：candidate={len(rows)}, commissions={len(commission_rows)}, decisions={len(decisions)}"
        )
    if [str(row["id"]) for row in commission_rows] != selected_ids:
        raise RuntimeError("候选 JSONL 与候选 commission 顺序/ID 不一致")
    if [str(row["id"]) for row in data_audit_rows] != selected_ids:
        raise RuntimeError("候选 JSONL 与候选 data_audit 顺序/ID 不一致")
    if any(str(row.get("verdict")) != "PASS" for row in data_audit_rows):
        raise RuntimeError("候选 data_audit 存在非 PASS 记录")

    failures: list[str] = []
    for row in rows:
        sample_id = str(row["id"])
        decision = decision_by_id[sample_id]
        pre = sample_by_id[sample_id]
        if decision["decision"] != "include":
            failures.append(f"included row decision mismatch: {sample_id}")
        if row.get("split") != "train":
            failures.append(f"split_not_train:{sample_id}")
        if row.get("label_recipe") != "final_only_v1":
            failures.append(f"label_recipe:{sample_id}")
        if row.get("provenance", {}).get("source_kind") != "synthetic_harness_native":
            failures.append(f"source_kind:{sample_id}")
        if row.get("assembly", {}).get("accepted_written") is not False:
            failures.append(f"accepted_written:{sample_id}")
        if row.get("assembly", {}).get("status") != "candidate_not_accepted":
            failures.append(f"assembly_status:{sample_id}")
        for section in ("deterministic_audit", "roles", "provenance", "template"):
            if section == "deterministic_audit":
                status = pre[section].get("verdict")
                if status != "PASS":
                    failures.append(f"deterministic:{sample_id}:{status}")
            elif pre.get(section, {}).get("status") != "PASS":
                failures.append(f"{section}:{sample_id}")
        if not pre.get("template", {}).get("prompt_all_ignored"):
            failures.append(f"prompt_mask:{sample_id}")
        if not pre.get("template", {}).get("assistant_target_nonempty"):
            failures.append(f"empty_target:{sample_id}")
        if not pre.get("template", {}).get("eos_in_assistant_target"):
            failures.append(f"eos:{sample_id}")

    projects: dict[str, set[str]] = {}
    for row in rows:
        projects.setdefault(str(row.get("project_seed_id")), set()).add(str(row.get("split")))
    if any(len(splits) != 1 for splits in projects.values()):
        failures.append("project_split_leak")
    if any(sample_id in EXCLUSIONS for sample_id in selected_ids):
        failures.append("excluded_sample_present")
    if failures:
        raise RuntimeError("冻结校验失败：" + "; ".join(failures))

    tokens = [int(sample_by_id[sample_id]["template"]["full_tokens"]) for sample_id in selected_ids]
    prompt_tokens = [int(sample_by_id[sample_id]["template"]["prompt_tokens"]) for sample_id in selected_ids]
    target_tokens = [int(sample_by_id[sample_id]["template"]["assistant_target_tokens"]) for sample_id in selected_ids]
    body_chars = [int(sample_by_id[sample_id]["deterministic_audit"]["measured_chars"]) for sample_id in selected_ids]
    flagged = [item for item in decisions if item.get("decision") == "include" and item.get("flags")]
    excluded = [item for item in decisions if item.get("decision") == "exclude"]

    manifest = {
        "schema_version": "sparkpen-w200-prelaunch-freeze-v1",
        "status": "candidate_frozen_not_accepted",
        "immutable": True,
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "batch_id": "w200_train_20260912",
        "purpose": "AutoDL 开机前小 SFT 候选冻结；不代表文学 accepted 或正式训练授权",
        "source_data": str(ASSEMBLED.relative_to(PEN_ROOT)),
        "candidate_data": str(candidate.relative_to(PEN_ROOT)),
        "candidate_commissions": str(candidate_commissions.relative_to(PEN_ROOT)),
        "decision_data": str(decision_path.relative_to(PEN_ROOT)),
        "preflight_data": str(preflight_path.relative_to(PEN_ROOT)),
        "candidate_data_audit": str(candidate_data_audit.relative_to(PEN_ROOT)),
        "label_recipe": "final_only_v1",
        "split_policy": "project_level",
        "split": "train",
        "source_kind_policy": "synthetic_harness_native",
        "counts": {
            "source_rows": 32,
            "candidate_rows": len(rows),
            "excluded_rows": len(excluded),
            "included_rows_with_flags": len(flagged),
            "included_rows_without_flags": len(rows) - len(flagged),
            "projects": len(projects),
            "novel_rows": sum(row.get("workspace_mode") == "novel" for row in rows),
            "script_rows": sum(row.get("workspace_mode") == "script" for row in rows),
        },
        "token_stats": {
            "tokenizer": str(preflight.get("model")),
            "model_type": preflight.get("model_type"),
            "tokenizer_class": preflight.get("tokenizer_class"),
            "vocab_size": preflight.get("vocab_size"),
            "known_warning": "加载时出现已知 Mistral regex warning；本次未启用 fix_mistral_regex，未修改 tokenizer 文件。",
            "full_tokens": {"sum": sum(tokens), "mean": round(statistics.mean(tokens), 2), "min": min(tokens), "max": max(tokens)},
            "prompt_tokens": {"sum": sum(prompt_tokens), "mean": round(statistics.mean(prompt_tokens), 2), "min": min(prompt_tokens), "max": max(prompt_tokens)},
            "assistant_target_tokens": {"sum": sum(target_tokens), "mean": round(statistics.mean(target_tokens), 2), "min": min(target_tokens), "max": max(target_tokens)},
            "body_chars": {"sum": sum(body_chars), "mean": round(statistics.mean(body_chars), 2), "min": min(body_chars), "max": max(body_chars)},
            "over_8192": sum(int(sample_by_id[sample_id]["template"]["full_tokens"]) > 8192 for sample_id in selected_ids),
            "over_16384": sum(int(sample_by_id[sample_id]["template"]["full_tokens"]) > 16384 for sample_id in selected_ids),
        },
        "preflight_assertions": {
            "status": preflight.get("status"),
            "candidate_data_audit": "PASS",
            "all_deterministic_pass": all(sample_by_id[sample_id]["deterministic_audit"].get("verdict") == "PASS" for sample_id in selected_ids),
            "all_prompt_labels_ignored": all(sample_by_id[sample_id]["template"].get("prompt_all_ignored") is True for sample_id in selected_ids),
            "all_assistant_targets_nonempty": all(sample_by_id[sample_id]["template"].get("assistant_target_nonempty") is True for sample_id in selected_ids),
            "all_eos_supervised": all(sample_by_id[sample_id]["template"].get("eos_in_assistant_target") is True for sample_id in selected_ids),
            "no_parser_truncation": all(sample_by_id[sample_id]["template"].get("truncation") == "none_by_parser" for sample_id in selected_ids),
        },
        "excluded": excluded,
        "flagged_included": flagged,
        "project_splits": {project: sorted(splits) for project, splits in sorted(projects.items())},
        "row_hashes": [
            {"id": str(row["id"]), "jsonl_line_sha256": sha256_bytes(raw_lines[index])}
            for index, row in enumerate(rows)
        ],
        "source_snapshot": source_snapshot(),
        "candidate_sha256": sha256_file(candidate),
        "candidate_commissions_sha256": sha256_file(candidate_commissions),
        "candidate_data_audit_sha256": sha256_file(candidate_data_audit),
        "decision_sha256": sha256_file(decision_path),
        "preflight_sha256": sha256_file(preflight_path),
    }
    manifest_path = out_dir / "w200_train_20260912_candidate_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report_lines = [
        "# W200 预启动候选冻结审计（中文）",
        "",
        f"- 批次：`w200_train_20260912`；冻结状态：**candidate_frozen_not_accepted**。",
        f"- 生成时间：`{manifest['frozen_at']}`；标签配方：`final_only_v1`。",
        f"- 原 assembled：32 条；冻结候选：**{len(rows)} 条**；排除：**{len(excluded)} 条**；含旗标但纳入：**{len(flagged)} 条**。",
        "- 本次只复制已有 assembled JSONL 行；不改正文、不写 `workspace/accepted`、不训练、不加载模型权重、不启动 AutoDL。",
        "",
        "## 决策边界",
        "",
        "- `include`：机器来源/格式/修订账本与本次新 tokenizer 预检均通过，进入冻结候选 JSONL；这不是文学 accepted。",
        "- `include + flags`：存在确定性运行或诊断旗标，但没有本轮授权的排除理由；旗标原样保留，不能称 clean PASS。",
        "- `exclude`：Astra 已明确挂起，或已记录的跨 run 修订 protocol deviation；不进入候选 JSONL。",
        "- 本报告没有新增文学判分；未核验的专业、视角、因果或审美问题不由本脚本擅自扩展。",
        "",
        "## 排除",
        "",
        "| ID | 原因 | 证据 |",
        "|---|---|---|",
    ]
    for item in excluded:
        reason = item["exclusion"]
        report_lines.append(f"| `{item['id']}` | `{reason['reason_code']}`：{reason['reason']} | `{reason['evidence']}` |")
    report_lines.extend(["", "## 纳入但带旗标", "", "| ID | 旗标 | 确定性证据 |", "|---|---|---|"])
    for item in flagged:
        for flag in item["flags"]:
            report_lines.append(f"| `{item['id']}` | `{flag['code']}`：{flag['detail']} | `{flag['evidence']}` |")
    report_lines.extend(
        [
            "",
            "## 工程预检统计",
            "",
            f"- 项目级 split：`{len(projects)}` 个项目，全部仅在 `train`；未发现项目跨 split。",
            f"- 模式：novel `{manifest['counts']['novel_rows']}` 条，script `{manifest['counts']['script_rows']}` 条。",
            f"- 完整序列 tokens：总计 `{sum(tokens)}`，均值 `{statistics.mean(tokens):.2f}`，范围 `{min(tokens)}–{max(tokens)}`。",
            f"- assistant target tokens：总计 `{sum(target_tokens)}`，均值 `{statistics.mean(target_tokens):.2f}`，范围 `{min(target_tokens)}–{max(target_tokens)}`。",
            f"- 可见正文字符：总计 `{sum(body_chars)}`，均值 `{statistics.mean(body_chars):.2f}`，范围 `{min(body_chars)}–{max(body_chars)}`。",
            f"- 超过 8192 / 16384：`{manifest['token_stats']['over_8192']}` / `{manifest['token_stats']['over_16384']}`。",
            f"- 新 candidate tokenizer/context 预检：`{preflight.get('status')}`；确定性审计 `{sum(sample_by_id[sample_id]['deterministic_audit'].get('verdict') == 'PASS' for sample_id in selected_ids)}/{len(rows)}`；prompt 全 mask `{sum(sample_by_id[sample_id]['template'].get('prompt_all_ignored') is True for sample_id in selected_ids)}/{len(rows)}`；assistant target 非空 `{sum(sample_by_id[sample_id]['template'].get('assistant_target_nonempty') is True for sample_id in selected_ids)}/{len(rows)}`；EOS 受监督 `{sum(sample_by_id[sample_id]['template'].get('eos_in_assistant_target') is True for sample_id in selected_ids)}/{len(rows)}`。",
            "- tokenizer 日志有已知 Mistral regex warning；本次保持原 tokenizer 行为，未启用 `fix_mistral_regex`，也未修改 tokenizer 文件。",
            "",
            "## 来源与复现",
            "",
            f"- candidate JSONL：`{candidate.relative_to(PEN_ROOT)}`",
            f"- candidate commission JSONL：`{candidate_commissions.relative_to(PEN_ROOT)}`",
            f"- candidate data audit：`{candidate_data_audit.relative_to(PEN_ROOT)}`（`{len(data_audit_rows)}/{len(rows)} PASS`）",
            f"- 决策逐条审计：`{decision_path.relative_to(PEN_ROOT)}`",
            f"- 不可变 manifest：`{manifest_path.relative_to(PEN_ROOT)}`",
            f"- 新预检 JSON：`{preflight_path.relative_to(PEN_ROOT)}`",
            f"- candidate JSONL SHA256：`{manifest['candidate_sha256']}`",
            f"- source assembled SHA256：`{manifest['source_snapshot'][str(ASSEMBLED.relative_to(PEN_ROOT.parent))]['sha256']}`",
            f"- candidate data audit SHA256：`{manifest['candidate_data_audit_sha256']}`",
            "- 真相源、审计器、委任、输入、source mapping、原始预检、交接与决策文件的 SHA256 已写入 manifest `source_snapshot`。",
            "",
            "## 状态结论",
            "",
            "工程上，该 28 条 JSONL 可作为探索性首轮 SFT 的候选输入；它仍不是正式 accepted 数据，文学/Oracle/独立 dev-blind 评测和正式训练授权仍未由本产物替代。带旗标行必须在训练日志中保留其 flag，不得回写为 clean。",
        ]
    )
    (out_dir / "w200_train_20260912_candidate_audit.zh-CN.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(manifest_path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--finalize", type=Path)
    args = parser.parse_args()
    if args.prepare == bool(args.finalize):
        parser.error("必须且只能选择 --prepare 或 --finalize <preflight.json>")
    args.out_dir = args.out_dir.resolve()
    if args.prepare:
        prepare(args.out_dir)
    else:
        finalize(args.out_dir, args.finalize.resolve())


if __name__ == "__main__":
    main()
