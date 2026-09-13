"""生成 W200 预启动冻结 v2。

该脚本复用 v1 的来源、运行账本和确定性审计辅助函数，只新增一条
Astra 已确认的局部空间自洽性排除，不改写正文、不写 accepted、不训练。
所有 v2 文件都使用 ``_v2`` 后缀，因此不会覆盖同目录的 v1 冻结。
"""

from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from freeze_w200_prelaunch import (
    ASSEMBLED,
    COMMISSIONS,
    PEN_ROOT,
    ROW_FLAGS,
    load_audit,
    load_mapping,
    load_run_manifest,
    read_jsonl,
    sha256_bytes,
    sha256_file,
    source_snapshot,
)


BATCH_ID = "w200_train_20260912"
V1_MANIFEST = PEN_ROOT / ".tmp/w200-v3-prelaunch-20260913/w200_train_20260912_candidate_manifest.json"

EXCLUSIONS_V2: dict[str, dict[str, Any]] = {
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
    "w200_train_script_profession_005_u01": {
        "reason_code": "spatial_self_inconsistency",
        "reason": "Astra 已确认板厚30mm、缺陷深度28.2mm却称截面“正中央”，局部空间表述不自洽；测深参考面待核。",
        "evidence": "research/w200-batch-literary-review-20260912.md:20",
    },
}


def path_key(path: Path) -> str:
    if path.is_relative_to(PEN_ROOT.parent):
        return str(path.relative_to(PEN_ROOT.parent))
    return str(path)


def v2_source_snapshot() -> dict[str, Any]:
    snapshot = source_snapshot()
    for path in (Path(__file__).resolve(), V1_MANIFEST):
        snapshot[path_key(path)] = {
            "exists": path.is_file(),
            "sha256": sha256_file(path) if path.is_file() else None,
        }
    return snapshot


def output_paths(out_dir: Path) -> dict[str, Path]:
    return {
        "candidate": out_dir / f"{BATCH_ID}_candidate_v2.jsonl",
        "commissions": out_dir / f"{BATCH_ID}_candidate_commissions_v2.jsonl",
        "data_audit": out_dir / f"{BATCH_ID}_candidate_data_audit_v2.jsonl",
        "decisions": out_dir / f"{BATCH_ID}_decisions_v2.jsonl",
        "pending": out_dir / f"{BATCH_ID}_candidate_manifest_v2.pending.json",
        "preflight": out_dir / f"{BATCH_ID}_candidate_preflight_v2.json",
        "preflight_md": out_dir / f"{BATCH_ID}_candidate_preflight_v2.md",
        "manifest": out_dir / f"{BATCH_ID}_candidate_manifest_v2.json",
        "audit_report": out_dir / f"{BATCH_ID}_candidate_audit_v2.zh-CN.md",
    }


def build_evidence(
    sample_id: str,
    row: dict[str, Any],
    raw_line: bytes,
    mapping: dict[str, dict[str, Any]],
    audit: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    source_mapping = mapping[sample_id]
    raw_audit = audit[sample_id]
    run = load_run_manifest(str(source_mapping.get("run_id") or ""))
    staged_path = Path(str(source_mapping.get("staged_file") or ""))
    actual_staged_sha = sha256_file(staged_path) if staged_path.is_file() else None
    provenance_sha = str(row.get("provenance", {}).get("source_content_sha256") or "")
    return {
        "assembled_line_sha256": sha256_bytes(raw_line),
        "staged_file": str(staged_path),
        "staged_file_sha256": actual_staged_sha,
        "provenance_source_content_sha256": provenance_sha,
        "staged_hash_matches_provenance": bool(actual_staged_sha and actual_staged_sha == provenance_sha),
        "source_mapping_run_id": source_mapping.get("run_id"),
        "source_mapping_runner_decision": source_mapping.get("runner_decision"),
        "run_manifest_decision": run.get("decision") if run else None,
        "run_turn_count": len(run.get("turns") or []) if run else None,
        "run_repair_count": len(run.get("repairs") or []) if run else None,
        "raw_audit_verdict": raw_audit.get("verdict"),
        "raw_audit_reasons": raw_audit.get("reasons") or [],
    }


def prepare(out_dir: Path) -> None:
    paths = output_paths(out_dir)
    if any(path.exists() for path in paths.values()):
        existing = [str(path) for path in paths.values() if path.exists()]
        raise RuntimeError(f"v2 产物已存在，为避免覆盖请先确认：{existing}")

    rows, raw_lines = read_jsonl(ASSEMBLED)
    mapping = load_mapping()
    audit = load_audit()
    by_id = {str(row["id"]): (row, raw_lines[index]) for index, row in enumerate(rows)}
    commission_rows, commission_raw_lines = read_jsonl(COMMISSIONS)
    commissions_by_id = {
        str(row["id"]): commission_raw_lines[index]
        for index, row in enumerate(commission_rows)
    }
    selected = [sample_id for sample_id in by_id if sample_id not in EXCLUSIONS_V2]
    if len(selected) != 27 or len(set(selected)) != len(selected):
        raise RuntimeError(f"v2 选择数量异常：{len(selected)}")
    if set(selected) - set(commissions_by_id):
        raise RuntimeError("v2 委任清单缺少候选 ID")

    out_dir.mkdir(parents=True, exist_ok=True)
    paths["candidate"].write_bytes(b"\n".join(by_id[sample_id][1] for sample_id in selected) + b"\n")
    paths["commissions"].write_bytes(
        b"\n".join(commissions_by_id[sample_id] for sample_id in selected) + b"\n"
    )

    decisions: list[dict[str, Any]] = []
    for sample_id in by_id:
        row, raw_line = by_id[sample_id]
        reason = EXCLUSIONS_V2.get(sample_id)
        decisions.append(
            {
                "id": sample_id,
                "decision": "exclude" if reason else "include",
                "project_seed_id": row.get("project_seed_id"),
                "workspace_mode": row.get("workspace_mode"),
                "split": row.get("split"),
                "label_recipe": row.get("label_recipe"),
                "source_kind": row.get("provenance", {}).get("source_kind"),
                "source_content_sha256": row.get("provenance", {}).get("source_content_sha256"),
                "flags": ROW_FLAGS.get(sample_id, []),
                "exclusion": reason,
                "evidence": build_evidence(sample_id, row, raw_line, mapping, audit),
            }
        )
    paths["decisions"].write_text(
        "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in decisions),
        encoding="utf-8",
    )
    pending = {
        "schema_version": "sparkpen-w200-prelaunch-freeze-v2",
        "status": "prepared_pending_new_preflight",
        "batch_id": BATCH_ID,
        "supersedes": str(V1_MANIFEST.relative_to(PEN_ROOT)),
        "source_data": str(ASSEMBLED.relative_to(PEN_ROOT)),
        "candidate_data": str(paths["candidate"].relative_to(PEN_ROOT)),
        "candidate_commissions": str(paths["commissions"].relative_to(PEN_ROOT)),
        "decision_data": str(paths["decisions"].relative_to(PEN_ROOT)),
        "label_recipe": "final_only_v1",
        "excluded_count": len(EXCLUSIONS_V2),
        "included_count": len(selected),
        "source_row_count": len(rows),
        "source_sha256": sha256_file(ASSEMBLED),
        "candidate_sha256": sha256_file(paths["candidate"]),
        "candidate_commissions_sha256": sha256_file(paths["commissions"]),
        "decision_sha256": sha256_file(paths["decisions"]),
        "source_snapshot": v2_source_snapshot(),
    }
    paths["pending"].write_text(json.dumps(pending, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(paths["candidate"])
    print(paths["decisions"])


def finalize(out_dir: Path, preflight_path: Path) -> None:
    paths = output_paths(out_dir)
    candidate = paths["candidate"]
    commissions = paths["commissions"]
    data_audit_path = paths["data_audit"]
    decision_path = paths["decisions"]
    rows, raw_lines = read_jsonl(candidate)
    commission_rows, _ = read_jsonl(commissions)
    decisions, _ = read_jsonl(decision_path)
    data_audit_rows, _ = read_jsonl(data_audit_path)
    preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
    selected_ids = [str(row["id"]) for row in rows]
    decision_by_id = {str(row["id"]): row for row in decisions}
    sample_by_id = {str(row["id"]): row for row in preflight.get("samples", [])}
    if len(rows) != 27 or len(commission_rows) != 27 or len(decisions) != 32:
        raise RuntimeError(
            f"v2 行数异常：candidate={len(rows)}, commissions={len(commission_rows)}, decisions={len(decisions)}"
        )
    if [str(row["id"]) for row in commission_rows] != selected_ids:
        raise RuntimeError("v2 候选 JSONL 与委任清单顺序/ID 不一致")
    if [str(row["id"]) for row in data_audit_rows] != selected_ids:
        raise RuntimeError("v2 候选 JSONL 与 data_audit 顺序/ID 不一致")
    if any(str(row.get("verdict")) != "PASS" for row in data_audit_rows):
        raise RuntimeError("v2 candidate data_audit 存在非 PASS 记录")
    if set(sample_by_id) != set(selected_ids) or len(sample_by_id) != 27:
        raise RuntimeError("v2 预检样本 ID 与候选不一致")
    if preflight.get("status") != "PASS":
        raise RuntimeError(f"v2 预检状态不是 PASS：{preflight.get('status')}")

    failures: list[str] = []
    for row in rows:
        sample_id = str(row["id"])
        decision = decision_by_id[sample_id]
        pre = sample_by_id[sample_id]
        if decision["decision"] != "include":
            failures.append(f"included_row_decision:{sample_id}")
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
        if pre.get("deterministic_audit", {}).get("verdict") != "PASS":
            failures.append(f"deterministic:{sample_id}")
        for section in ("roles", "provenance", "template"):
            if pre.get(section, {}).get("status") != "PASS":
                failures.append(f"{section}:{sample_id}")
        if not pre.get("template", {}).get("prompt_all_ignored"):
            failures.append(f"prompt_mask:{sample_id}")
        if not pre.get("template", {}).get("assistant_target_nonempty"):
            failures.append(f"empty_target:{sample_id}")
        if not pre.get("template", {}).get("eos_in_assistant_target"):
            failures.append(f"eos:{sample_id}")
        if pre.get("template", {}).get("truncation") != "none_by_parser":
            failures.append(f"truncation:{sample_id}")

    projects: dict[str, set[str]] = {}
    for row in rows:
        projects.setdefault(str(row.get("project_seed_id")), set()).add(str(row.get("split")))
    if any(len(splits) != 1 for splits in projects.values()):
        failures.append("project_split_leak")
    if any(sample_id in EXCLUSIONS_V2 for sample_id in selected_ids):
        failures.append("excluded_sample_present")
    expected_excluded = set(EXCLUSIONS_V2)
    actual_excluded = {
        str(item["id"])
        for item in decisions
        if item.get("decision") == "exclude"
    }
    if actual_excluded != expected_excluded:
        failures.append(f"excluded_set:{sorted(actual_excluded)}")
    if failures:
        raise RuntimeError("v2 冻结校验失败：" + "; ".join(failures))

    tokens = [int(sample_by_id[sample_id]["template"]["full_tokens"]) for sample_id in selected_ids]
    prompt_tokens = [int(sample_by_id[sample_id]["template"]["prompt_tokens"]) for sample_id in selected_ids]
    target_tokens = [int(sample_by_id[sample_id]["template"]["assistant_target_tokens"]) for sample_id in selected_ids]
    body_chars = [int(sample_by_id[sample_id]["deterministic_audit"]["measured_chars"]) for sample_id in selected_ids]
    flagged = [item for item in decisions if item.get("decision") == "include" and item.get("flags")]
    excluded = [item for item in decisions if item.get("decision") == "exclude"]
    manifest = {
        "schema_version": "sparkpen-w200-prelaunch-freeze-v2",
        "status": "candidate_frozen_not_accepted",
        "immutable": True,
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "batch_id": BATCH_ID,
        "version": "v2",
        "supersedes": str(V1_MANIFEST.relative_to(PEN_ROOT)),
        "purpose": "AutoDL 开机前小 SFT 候选冻结；不代表文学 accepted 或正式训练授权",
        "source_data": str(ASSEMBLED.relative_to(PEN_ROOT)),
        "candidate_data": str(candidate.relative_to(PEN_ROOT)),
        "candidate_commissions": str(commissions.relative_to(PEN_ROOT)),
        "decision_data": str(decision_path.relative_to(PEN_ROOT)),
        "preflight_data": str(preflight_path.relative_to(PEN_ROOT)),
        "candidate_data_audit": str(data_audit_path.relative_to(PEN_ROOT)),
        "preflight_markdown": str(paths["preflight_md"].relative_to(PEN_ROOT)),
        "audit_report": str(paths["audit_report"].relative_to(PEN_ROOT)),
        "label_recipe": "final_only_v1",
        "split_policy": "project_level",
        "split": "train",
        "source_kind_policy": "synthetic_harness_native",
        "counts": {
            "source_rows": len(rows) + len(excluded),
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
        "source_snapshot": v2_source_snapshot(),
        "candidate_sha256": sha256_file(candidate),
        "candidate_commissions_sha256": sha256_file(commissions),
        "candidate_data_audit_sha256": sha256_file(data_audit_path),
        "decision_sha256": sha256_file(decision_path),
        "preflight_sha256": sha256_file(preflight_path),
        "preflight_markdown_sha256": sha256_file(paths["preflight_md"]),
    }
    paths["manifest"].write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report_lines = [
        "# W200 预启动候选冻结审计（v2）",
        "",
        f"- 批次：`{BATCH_ID}`；冻结状态：**candidate_frozen_not_accepted**。",
        f"- 生成时间：`{manifest['frozen_at']}`；标签配方：`final_only_v1`。",
        f"- v1 保留未覆盖：`{V1_MANIFEST.relative_to(PEN_ROOT)}`。",
        f"- 原 assembled：32 条；v2 冻结候选：**{len(rows)} 条**；排除：**{len(excluded)} 条**；含旗标但纳入：**{len(flagged)} 条**。",
        "- v2 相比 v1 新增排除 `w200_train_script_profession_005_u01`，原因代码为 `spatial_self_inconsistency`；其余旗标和排除决策保持原样。",
        "- 本次只复制已有 assembled JSONL 行；不改正文、不写 `workspace/accepted`、不训练、不加载模型权重、不启动 AutoDL。",
        "",
        "## 决策边界",
        "",
        "- `include`：机器来源/格式/修订账本与本次新 tokenizer 预检均通过，进入冻结候选 JSONL；这不是文学 accepted。",
        "- `include + flags`：存在确定性运行或诊断旗标，但没有本轮授权的排除理由；旗标原样保留，不能称 clean PASS。",
        "- `exclude`：Astra 已明确挂起、已有跨 run 修订 protocol deviation、或已确认的局部空间自洽性问题；不进入候选 JSONL。",
        "- duplicate paragraph ratio 仍只是确定性诊断旗标，不是文学判分，也未触发额外排除。",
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
            f"- 新 candidate tokenizer/context 预检：`{preflight.get('status')}`；确定性审计 `{sum(sample_by_id[sample_id]['deterministic_audit'].get('verdict') == 'PASS' for sample_id in selected_ids)}/{len(rows)}`；prompt 全 mask `{sum(sample_by_id[sample_id]['template'].get('prompt_all_ignored') is True for sample_id in selected_ids)}/{len(rows)}`；assistant target 非空 `{sum(sample_by_id[sample_id]['template'].get('assistant_target_nonempty') is True for sample_id in selected_ids)}/{len(rows)}`；EOS 受监督 `{sum(sample_by_id[sample_id]['template'].get('eos_in_assistant_target') is True for sample_id in selected_ids)}/{len(rows)}。",
            "- tokenizer 日志有已知 Mistral regex warning；本次保持原 tokenizer 行为，未启用 `fix_mistral_regex`，也未修改 tokenizer 文件。",
            "",
            "## 来源与复现",
            "",
            f"- candidate JSONL：`{candidate.relative_to(PEN_ROOT)}`",
            f"- candidate commission JSONL：`{commissions.relative_to(PEN_ROOT)}`",
            f"- candidate data audit：`{data_audit_path.relative_to(PEN_ROOT)}`（`{len(data_audit_rows)}/{len(rows)} PASS`）",
            f"- 决策逐条审计：`{decision_path.relative_to(PEN_ROOT)}`",
            f"- 不可变 manifest：`{paths['manifest'].relative_to(PEN_ROOT)}`",
            f"- 新预检 JSON：`{preflight_path.relative_to(PEN_ROOT)}`",
            f"- candidate JSONL SHA256：`{manifest['candidate_sha256']}`",
            f"- candidate commissions SHA256：`{manifest['candidate_commissions_sha256']}`",
            f"- candidate data audit SHA256：`{manifest['candidate_data_audit_sha256']}`",
            f"- decisions SHA256：`{manifest['decision_sha256']}`",
            f"- preflight JSON SHA256：`{manifest['preflight_sha256']}`",
            "- 真相源、审计器、委任、输入、source mapping、原始预检、交接、v1 manifest 与 v2 决策文件的 SHA256 已写入 manifest `source_snapshot`。",
            "",
            "## 状态结论",
            "",
            "工程上，该 27 条 JSONL 可作为探索性首轮 SFT 的候选输入；它仍不是正式 accepted 数据，文学/Oracle/独立 dev-blind 评测和正式训练授权仍未由本产物替代。带旗标行必须在训练日志中保留其 flag，不得回写为 clean。",
        ]
    )
    paths["audit_report"].write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    manifest["audit_report_sha256"] = sha256_file(paths["audit_report"])
    paths["manifest"].write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(paths["manifest"])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--finalize", type=Path)
    args = parser.parse_args()
    if args.prepare == bool(args.finalize):
        parser.error("必须且只能选择 --prepare 或 --finalize <preflight.json>")
    out_dir = args.out_dir.resolve()
    if args.prepare:
        prepare(out_dir)
    else:
        finalize(out_dir, args.finalize.resolve())


if __name__ == "__main__":
    main()
