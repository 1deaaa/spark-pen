"""把 W200 v2 tokenizer 预检结果按项目、模式和长度桶聚合。"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def stats(rows: list[dict]) -> dict:
    def values(key: str) -> list[int]:
        return [int(row[key]) for row in rows]

    full = values("full_tokens")
    prompt = values("prompt_tokens")
    target = values("assistant_target_tokens")
    chars = values("body_chars")
    return {
        "samples": len(rows),
        "full_tokens": {"min": min(full), "max": max(full), "sum": sum(full), "mean": round(sum(full) / len(full), 2)},
        "prompt_tokens": {"min": min(prompt), "max": max(prompt), "sum": sum(prompt), "mean": round(sum(prompt) / len(prompt), 2)},
        "assistant_target_tokens": {"min": min(target), "max": max(target), "sum": sum(target), "mean": round(sum(target) / len(target), 2)},
        "body_chars": {"min": min(chars), "max": max(chars), "sum": sum(chars), "mean": round(sum(chars) / len(chars), 2)},
        "prompt_all_ignored": all(row["prompt_all_ignored"] for row in rows),
        "assistant_target_nonempty": all(row["assistant_target_nonempty"] for row in rows),
        "eos_in_assistant_target": all(row["eos_in_assistant_target"] for row in rows),
        "truncation_values": sorted({row["truncation"] for row in rows}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="聚合 W200 v2 tokenizer 统计")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--token-audit", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-md", type=Path, required=True)
    parser.add_argument("--label", default="W200 v2", help="报告显示标签，默认保持 v2 兼容。")
    args = parser.parse_args()

    data_rows = {row["id"]: row for row in read_jsonl(args.data)}
    token_payload = json.loads(args.token_audit.read_text(encoding="utf-8"))
    flat: list[dict] = []
    for sample in token_payload["samples"]:
        row = data_rows[sample["id"]]
        template = sample["template"]
        flat.append(
            {
                "id": sample["id"],
                "project": sample["id"].rsplit("_u", 1)[0],
                "mode": row["workspace_mode"],
                "tier": (row.get("length_spec") or {}).get("tier"),
                "target_chars": (row.get("length_spec") or {}).get("explicit_target_chars"),
                "body_chars": sample["deterministic_audit"]["measured_chars"],
                "full_tokens": template["full_tokens"],
                "prompt_tokens": template["prompt_tokens"],
                "assistant_target_tokens": template["assistant_target_tokens"],
                "prompt_all_ignored": template["prompt_all_ignored"],
                "assistant_target_nonempty": template["assistant_target_nonempty"],
                "eos_in_assistant_target": template["eos_in_assistant_target"],
                "truncation": template["truncation"],
            }
        )

    groups: dict[str, list[dict]] = defaultdict(list)
    for row in flat:
        groups["all"].append(row)
        groups[f"project:{row['project']}"].append(row)
        groups[f"mode:{row['mode']}"].append(row)
        groups[f"tier:{row['tier']}"].append(row)

    aggregate = {key: stats(rows) for key, rows in sorted(groups.items())}
    threshold_counts = {
        threshold: sum(row["full_tokens"] > threshold for row in flat)
        for threshold in (2048, 4096, 8192, 16384)
    }
    report_slug = args.label.strip().lower().replace(" ", "-")
    payload = {
        "report_version": f"sparkpen-{report_slug}-token-summary-v1",
        "label": args.label,
        "generated_at": datetime.now().isoformat(),
        "data": str(args.data),
        "token_audit": str(args.token_audit),
        "tokenizer_report": {
            "model": token_payload.get("model"),
            "model_type": token_payload.get("model_type"),
            "tokenizer_class": token_payload.get("tokenizer_class"),
            "vocab_size": token_payload.get("vocab_size"),
        },
        "status": "PASS" if token_payload.get("status") == "PASS" else "FAIL",
        "groups": aggregate,
        "samples": flat,
        "accepted_written": False,
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        f"# {args.label} tokenizer 统计汇总",
        "",
        f"- tokenizer：`{payload['tokenizer_report']['model']}`（`{payload['tokenizer_report']['model_type']}`）",
        f"- 状态：**{payload['status']}**；样本：`{len(flat)}`；accepted 写入：`False`",
        "- 口径：当前本地 tokenizer 的真实 chat template；prompt 全部 `-100`，assistant target 含 EOS；无静默截断。",
        "",
        "## 聚合",
        "",
        "| 分组 | 条数 | 完整 token 均值/范围 | prompt 均值 | assistant target 总计/均值 | 正文字符总计 | EOS/截断 |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for key, value in aggregate.items():
        full = value["full_tokens"]
        prompt = value["prompt_tokens"]
        target = value["assistant_target_tokens"]
        chars = value["body_chars"]
        eos = "通过" if value["eos_in_assistant_target"] else "失败"
        trunc = ",".join(value["truncation_values"])
        lines.append(
            f"| `{key}` | {value['samples']} | {full['mean']} / {full['min']}-{full['max']} | "
            f"{prompt['mean']} | {target['sum']} / {target['mean']} | {chars['sum']} | {eos} / {trunc} |"
        )
    lines.extend(
        [
            "",
            "## 单样本",
            "",
            "| ID | 模式 | 长度桶 | 正文字符 | 完整 | prompt | assistant target | EOS | 截断 |",
            "|---|---|---|---:|---:|---:|---:|---|---|",
        ]
    )
    for row in flat:
        lines.append(
            f"| `{row['id']}` | {row['mode']} | {row['tier']} | {row['body_chars']} | "
            f"{row['full_tokens']} | {row['prompt_tokens']} | {row['assistant_target_tokens']} | "
            f"{'通过' if row['eos_in_assistant_target'] else '失败'} | {row['truncation']} |"
        )
    lines.extend(
        [
            "",
            "## 边界",
            "",
            "- 该报告只说明数据可被 tokenizer/chat template 无歧义地装配，不代表文学质量、Oracle 语义或训练收益。",
            "- 当前加载时 Transformers 报告了 Mistral regex 通用警告；本轮未启用 `fix_mistral_regex`，因此统计保持原 tokenizer 行为，修复分支必须另开对照 run。",
            (
                f"- 超过 2K / 4K / 8K / 16K："
                f"{threshold_counts[2048]} / {threshold_counts[4096]} / "
                f"{threshold_counts[8192]} / {threshold_counts[16384]}；正式训练上下文长度仍须按目标设备做独立资格测试。"
            ),
        ]
    )
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "groups": aggregate}, ensure_ascii=False, indent=2))
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
