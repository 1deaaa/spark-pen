"""B7：只读审计冻结 96 条 SFT 数据的长度、EOS 与结束形态。

脚本只读取调用方显式提供的冻结 JSONL、委任、source map、data audit 和
context preflight。正文计数与重复指标复用 SparkPen/SparkArc 真相源；不加载模型、
不读取 blind、不改输入数据。输出是机器可读 JSON 与事实性 Markdown 报告。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

BENCH_ROOT = Path(__file__).resolve().parents[1]
PEN_ROOT = BENCH_ROOT.parent
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from sparkbench.contract import import_sparkarc_story_modules, sha256_file  # noqa: E402
from sparkbench.validators import (  # noqa: E402
    _visible_text,
    duplicate_paragraph_ratio,
    ngram_repeat_ratio,
    strip_think,
)

FORMAT_VERSION = "sparkpen-b7-length-eos-audit-v1"
EXPECTED_SOURCE_COUNTS = {"r2": 48, "r3": 16, "b1": 32}
NGRAM_SIZE = 8
LONG_TARGET_MIN = 3600
_WS_RE = re.compile(r"\s+")


def _read_jsonl(path: Path, *, label: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError(f"{label} 第 {line_no} 行不是 JSON 对象")
        rows.append(value)
    return rows


def _read_json(path: Path, *, label: str) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{label} 根节点不是 JSON 对象")
    return value


def _reject_blind_path(path: Path) -> None:
    if any("blind" in part.casefold() for part in path.parts):
        raise ValueError(f"B7 拒绝疑似 blind 输入：{path}")


def _id_map(rows: Iterable[dict[str, Any]], *, label: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        row_id = str(row.get("id") or row.get("task_id") or "").strip()
        if not row_id:
            raise ValueError(f"{label} 存在缺少 id 的行")
        if row_id in result:
            raise ValueError(f"{label} 存在重复 id：{row_id}")
        result[row_id] = row
    return result


def _round(value: float | int | None, digits: int = 6) -> float | int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if not math.isfinite(float(value)):
        return None
    return round(float(value), digits)


def _quantile(values: list[float], probability: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def numeric_stats(values: Iterable[float | int]) -> dict[str, Any]:
    numbers = [float(value) for value in values]
    if not numbers:
        return {"count": 0}
    return {
        "count": len(numbers),
        "sum": _round(sum(numbers)),
        "mean": _round(statistics.mean(numbers)),
        "min": _round(min(numbers)),
        "p10": _round(_quantile(numbers, 0.10)),
        "p25": _round(_quantile(numbers, 0.25)),
        "median": _round(statistics.median(numbers)),
        "p75": _round(_quantile(numbers, 0.75)),
        "p90": _round(_quantile(numbers, 0.90)),
        "max": _round(max(numbers)),
    }


def _compact(text: str) -> str:
    return _WS_RE.sub("", str(text or ""))


def _shingles(text: str, n: int = NGRAM_SIZE) -> set[str]:
    compact = _compact(text)
    if len(compact) < n:
        return set()
    return {compact[index : index + n] for index in range(len(compact) - n + 1)}


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def eos_label_status(template: dict[str, Any], label_recipe: str) -> dict[str, Any]:
    """区分 preflight 直接事实与 final_only_v1 契约推断。

    冻结 context_preflight 没有保存 label 数组或 eos_token_index，因此不能声称做了
    token index 直接观测。final_only_v1 的监督实现把 EOS 作为成品之后的最后监督 token；
    这里仅在相关 preflight 条件全部通过时记录该契约推断。
    """

    supervised = template.get("eos_in_assistant_target") is True
    direct_index_available = "eos_token_index" in template or "last_effective_label_index" in template
    basis = [
        "label_recipe=final_only_v1",
        "eos_in_assistant_target=true",
        "assistant_target_nonempty=true",
        "truncation=none_by_parser",
    ]
    contract_inferred = (
        label_recipe == "final_only_v1"
        and supervised
        and template.get("assistant_target_nonempty") is True
        and template.get("truncation") == "none_by_parser"
    )
    return {
        "eos_supervised": supervised,
        "eos_last_effective_label": "INFERRED_TRUE" if contract_inferred else "UNKNOWN",
        "eos_last_effective_label_direct_index_available": direct_index_available,
        "eos_last_effective_label_basis": basis if contract_inferred else [],
    }


def length_distribution(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    items = list(rows)
    ratios = [float(row["actual_target_ratio"]) for row in items]
    signed_errors = [ratio - 1.0 for ratio in ratios]
    return {
        "target_chars": dict(sorted(Counter(int(row["target_chars"]) for row in items).items())),
        "actual_chars": numeric_stats(int(row["actual_chars"]) for row in items),
        "target_actual_ratio": numeric_stats(ratios),
        "signed_relative_error": numeric_stats(signed_errors),
        "under_count": sum(ratio < 1.0 for ratio in ratios),
        "exact_count": sum(ratio == 1.0 for ratio in ratios),
        "over_count": sum(ratio > 1.0 for ratio in ratios),
        "within_10_count": sum(abs(ratio - 1.0) <= 0.10 for ratio in ratios),
        "within_15_count": sum(abs(ratio - 1.0) <= 0.15 for ratio in ratios),
        "within_30_count": sum(abs(ratio - 1.0) <= 0.30 for ratio in ratios),
        "severe_short_below_70_count": sum(ratio < 0.70 for ratio in ratios),
        "severe_over_above_130_count": sum(ratio > 1.30 for ratio in ratios),
    }


def _aggregate(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    items = list(rows)
    distribution = length_distribution(items)
    return {
        "count": len(items),
        "modes": dict(sorted(Counter(str(row["mode"]) for row in items).items())),
        "sources": dict(sorted(Counter(str(row["source_batch"]) for row in items).items())),
        "target_distribution": distribution,
        "full_tokens": numeric_stats(int(row["full_tokens"]) for row in items),
        "prompt_tokens": numeric_stats(int(row["prompt_tokens"]) for row in items),
        "assistant_target_tokens": numeric_stats(int(row["assistant_target_tokens"]) for row in items),
        "ngram_repeat": numeric_stats(float(row["ngram_repeat"]) for row in items),
        "dup_para_ratio": numeric_stats(float(row["dup_para_ratio"]) for row in items),
        "body_dup_para_ratio": numeric_stats(float(row["body_dup_para_ratio"]) for row in items),
        "ending_last_300_ngram_repeat": numeric_stats(float(row["ending_last_300_ngram_repeat"]) for row in items),
        "ending_last_300_dup_para_ratio": numeric_stats(float(row["ending_last_300_dup_para_ratio"]) for row in items),
        "ending_last_paragraph_chars": numeric_stats(int(row["ending_last_paragraph_chars"]) for row in items),
        "ending_cross_sample_max_jaccard": numeric_stats(
            float(row["ending_cross_sample_max_jaccard"]) for row in items
        ),
        "ending_exact_duplicate_count": sum(bool(row["ending_exact_duplicate"]) for row in items),
        "eos_supervised_count": sum(bool(row["eos_supervised"]) for row in items),
        "eos_last_effective_label_inferred_count": sum(
            row["eos_last_effective_label"] == "INFERRED_TRUE" for row in items
        ),
        "eos_last_effective_label_direct_count": sum(
            bool(row["eos_last_effective_label_direct_index_available"]) for row in items
        ),
        "truncation_none_count": sum(row["truncation"] == "none_by_parser" for row in items),
        "body_count_consistent_count": sum(bool(row["body_count_consistent"]) for row in items),
        "target_consistent_count": sum(bool(row["target_consistent"]) for row in items),
    }


def _group_summary(rows: list[dict[str, Any]], key: Callable[[dict[str, Any]], str]) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[key(row)].append(row)
    return {name: _aggregate(grouped[name]) for name in sorted(grouped)}


def _project_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[str(row["project_seed_id"])].append(row)
    result: dict[str, Any] = {}
    for project, items in sorted(grouped.items()):
        ordered = sorted(items, key=lambda item: (int(item["target_chars"]), str(item["id"])))
        strict_pairs = 0
        inversions = 0
        inversion_examples: list[dict[str, Any]] = []
        for index, left in enumerate(ordered):
            for right in ordered[index + 1 :]:
                if int(left["target_chars"]) >= int(right["target_chars"]):
                    continue
                strict_pairs += 1
                if float(left["actual_chars"]) > float(right["actual_chars"]):
                    inversions += 1
                    if len(inversion_examples) < 5:
                        inversion_examples.append(
                            {
                                "lower_target": left["target_chars"],
                                "lower_target_actual": left["actual_chars"],
                                "higher_target": right["target_chars"],
                                "higher_target_actual": right["actual_chars"],
                                "lower_id": left["id"],
                                "higher_id": right["id"],
                            }
                        )
        result[project] = {
            "count": len(items),
            "source_batches": sorted({str(item["source_batch"]) for item in items}),
            "modes": sorted({str(item["mode"]) for item in items}),
            "target_actual_sequence": [
                {
                    "id": item["id"],
                    "target_chars": item["target_chars"],
                    "actual_chars": item["actual_chars"],
                    "actual_target_ratio": item["actual_target_ratio"],
                }
                for item in ordered
            ],
            "strict_target_increasing_pairs": strict_pairs,
            "monotonicity_inversions": inversions,
            "monotonic_non_decreasing": inversions == 0,
            "inversion_examples": inversion_examples,
            "aggregate": _aggregate(items),
        }
    return result


def _load_rows(
    data_path: Path,
    commissions_path: Path,
    source_map_path: Path,
    data_audit_path: Path,
    context_preflight_path: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    for path in (data_path, commissions_path, source_map_path, data_audit_path, context_preflight_path):
        _reject_blind_path(path)
    rows = _read_jsonl(data_path, label="冻结训练数据")
    commissions = _id_map(_read_jsonl(commissions_path, label="委任清单"), label="委任清单")
    source_map = _id_map(_read_jsonl(source_map_path, label="source map"), label="source map")
    data_audit = _id_map(_read_jsonl(data_audit_path, label="data audit"), label="data audit")
    preflight = _read_json(context_preflight_path, label="context preflight")
    samples = preflight.get("samples")
    if not isinstance(samples, list):
        raise ValueError("context preflight 缺少 samples 数组")
    preflight_map = _id_map(samples, label="context preflight.samples")

    row_map = _id_map(rows, label="冻结训练数据")
    expected_ids = set(row_map)
    for label, mapping in (
        ("委任清单", commissions),
        ("source map", source_map),
        ("data audit", data_audit),
        ("context preflight", preflight_map),
    ):
        if set(mapping) != expected_ids:
            missing = sorted(expected_ids - set(mapping))
            extra = sorted(set(mapping) - expected_ids)
            raise ValueError(f"{label} ID 集合不一致：missing={missing[:3]}, extra={extra[:3]}")

    arc_parser, novel_parser, text_metrics = import_sparkarc_story_modules()
    enriched: list[dict[str, Any]] = []
    for row in rows:
        row_id = str(row["id"])
        commission = commissions[row_id]
        source_meta = source_map[row_id]
        audit = data_audit[row_id]
        preflight_sample = preflight_map[row_id]
        template = preflight_sample.get("template") or {}
        mode = str(row.get("workspace_mode") or "").strip().lower()
        if mode not in {"novel", "script"}:
            raise ValueError(f"{row_id}: workspace_mode 非 novel/script：{mode!r}")
        source_batch = str(source_meta.get("source_batch") or "").strip().lower()
        if source_batch not in EXPECTED_SOURCE_COUNTS:
            raise ValueError(f"{row_id}: 未知 source_batch：{source_batch!r}")
        messages = row.get("messages")
        if not isinstance(messages, list) or not messages or messages[-1].get("role") != "assistant":
            raise ValueError(f"{row_id}: 缺少最终 assistant 消息")
        assistant_content = str(messages[-1].get("content") or "")
        _think, submission, _had_think = strip_think(assistant_content)
        try:
            scenes = arc_parser.parse_arc(submission) if mode == "script" else []
        except Exception:
            scenes = []
        visible = _visible_text(submission, mode, scenes, novel_parser)
        actual_chars = int(text_metrics.count_story_body_chars(submission, mode))
        target_chars = int(commission.get("target_chars"))
        row_target = int((row.get("length_spec") or {}).get("explicit_target_chars"))
        audit_target = int(audit.get("target"))
        source_target = int(source_meta.get("target_chars"))
        stored_actual = int((row.get("length_spec") or {}).get("actual"))
        audit_actual = int(audit.get("measured_chars"))
        assembly_actual = int(
            ((row.get("assembly") or {}).get("raw_candidate_audit") or {}).get("measured_chars")
        )
        count_consistent = len({actual_chars, stored_actual, audit_actual, assembly_actual}) == 1
        target_consistent = len({target_chars, row_target, audit_target, source_target}) == 1
        ratio = actual_chars / target_chars if target_chars else None
        if ratio is None:
            raise ValueError(f"{row_id}: target_chars 不能为 0")
        ending_300 = visible[-300:]
        last_paragraph = re.split(r"\n+", visible.strip())[-1] if visible.strip() else ""
        eos = eos_label_status(template, str(row.get("label_recipe") or ""))
        enriched.append(
            {
                "id": row_id,
                "project_seed_id": str(row.get("project_seed_id") or ""),
                "mode": mode,
                "source_batch": source_batch,
                "target_chars": target_chars,
                "actual_chars": actual_chars,
                "actual_target_ratio": _round(ratio),
                "signed_relative_error": _round(ratio - 1.0),
                "stored_actual_chars": stored_actual,
                "data_audit_actual_chars": audit_actual,
                "assembly_actual_chars": assembly_actual,
                "body_count_consistent": count_consistent,
                "target_consistent": target_consistent,
                "full_tokens": int(template.get("full_tokens")),
                "prompt_tokens": int(template.get("prompt_tokens")),
                "assistant_target_tokens": int(template.get("assistant_target_tokens")),
                "prompt_all_ignored": template.get("prompt_all_ignored") is True,
                "assistant_target_nonempty": template.get("assistant_target_nonempty") is True,
                "truncation": str(template.get("truncation") or ""),
                **eos,
                "ngram_repeat": _round(ngram_repeat_ratio(visible, NGRAM_SIZE)),
                "dup_para_ratio": _round(duplicate_paragraph_ratio(submission)),
                "body_dup_para_ratio": _round(duplicate_paragraph_ratio(visible)),
                "ending_last_300_chars": len(ending_300),
                "ending_last_300_ngram_repeat": _round(ngram_repeat_ratio(ending_300, NGRAM_SIZE)),
                "ending_last_300_dup_para_ratio": _round(duplicate_paragraph_ratio(ending_300)),
                "ending_last_paragraph_chars": len(last_paragraph),
                "ending_fingerprint": hashlib.sha256(_compact(ending_300).encode("utf-8")).hexdigest(),
                "_ending_shingles": _shingles(ending_300, NGRAM_SIZE),
            }
        )

    ending_fingerprint_counts = Counter(row["ending_fingerprint"] for row in enriched)
    for index, row in enumerate(enriched):
        best_jaccard = 0.0
        best_peer = None
        best_shared = 0
        for peer_index, peer in enumerate(enriched):
            if peer_index == index:
                continue
            shared = len(row["_ending_shingles"] & peer["_ending_shingles"])
            score = _jaccard(row["_ending_shingles"], peer["_ending_shingles"])
            if score > best_jaccard or (score == best_jaccard and shared > best_shared):
                best_jaccard = score
                best_peer = peer["id"]
                best_shared = shared
        row["ending_cross_sample_max_jaccard"] = _round(best_jaccard)
        row["ending_cross_sample_max_peer_id"] = best_peer
        row["ending_cross_sample_max_shared_ngrams"] = best_shared
        row["ending_exact_duplicate"] = ending_fingerprint_counts[row["ending_fingerprint"]] > 1
    for row in enriched:
        row.pop("_ending_shingles", None)
    return enriched, commissions, preflight


def audit(
    *,
    data_path: Path,
    commissions_path: Path,
    source_map_path: Path,
    data_audit_path: Path,
    context_preflight_path: Path,
) -> dict[str, Any]:
    rows, _commissions, preflight = _load_rows(
        data_path,
        commissions_path,
        source_map_path,
        data_audit_path,
        context_preflight_path,
    )
    source_counts = dict(sorted(Counter(row["source_batch"] for row in rows).items()))
    target_counts = dict(sorted(Counter(str(row["target_chars"]) for row in rows).items(), key=lambda item: int(item[0])))
    target_presence: dict[str, Any] = {}
    for target in sorted({int(row["target_chars"]) for row in rows}):
        selected = [row for row in rows if int(row["target_chars"]) == target]
        target_presence[str(target)] = {
            "count": len(selected),
            "sources": dict(sorted(Counter(row["source_batch"] for row in selected).items())),
            "modes": dict(sorted(Counter(row["mode"] for row in selected).items())),
            "sample_ids": sorted(row["id"] for row in selected),
            "short_below_70_count": sum(float(row["actual_target_ratio"]) < 0.70 for row in selected),
            "distribution": length_distribution(selected),
        }
    source_target_counts = dict(
        sorted(
            (
                f"{source}:{target}", len([row for row in rows if row["source_batch"] == source and row["target_chars"] == target])
            )
            for source in sorted(EXPECTED_SOURCE_COUNTS)
            for target in sorted({int(row["target_chars"]) for row in rows})
            if any(row["source_batch"] == source and row["target_chars"] == target for row in rows)
        )
    )
    long_rows = [row for row in rows if int(row["target_chars"]) >= LONG_TARGET_MIN]
    short_long_rows = sorted(
        (
            {
                "id": row["id"],
                "source_batch": row["source_batch"],
                "mode": row["mode"],
                "target_chars": row["target_chars"],
                "actual_chars": row["actual_chars"],
                "actual_target_ratio": row["actual_target_ratio"],
                "ngram_repeat": row["ngram_repeat"],
                "dup_para_ratio": row["dup_para_ratio"],
                "eos_supervised": row["eos_supervised"],
                "eos_last_effective_label": row["eos_last_effective_label"],
            }
            for row in long_rows
            if float(row["actual_target_ratio"]) < 0.70
        ),
        key=lambda row: (float(row["actual_target_ratio"]), row["id"]),
    )
    checks = {
        "row_count": len(rows) == 96,
        "source_counts": source_counts == EXPECTED_SOURCE_COUNTS,
        "target_conditions_3600_and_4800_present": all(str(target) in target_presence for target in (3600, 4800)),
        "all_body_counts_consistent": all(row["body_count_consistent"] for row in rows),
        "all_target_fields_consistent": all(row["target_consistent"] for row in rows),
        "all_full_sequences_within_16384": all(int(row["full_tokens"]) <= 16384 for row in rows),
        "all_prompt_labels_ignored": all(row["prompt_all_ignored"] for row in rows),
        "all_assistant_targets_nonempty": all(row["assistant_target_nonempty"] for row in rows),
        "all_eos_supervised": all(row["eos_supervised"] for row in rows),
        "all_eos_contract_last_label_inferred": all(
            row["eos_last_effective_label"] == "INFERRED_TRUE" for row in rows
        ),
        "all_preflight_parser_untruncated": all(row["truncation"] == "none_by_parser" for row in rows),
        "preflight_status_pass": preflight.get("status") == "PASS",
        "preflight_summary_total_matches": int((preflight.get("summary") or {}).get("total") or -1) == len(rows),
    }
    return {
        "format_version": FORMAT_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scope": {
            "data": str(data_path.resolve()),
            "commissions": str(commissions_path.resolve()),
            "source_map": str(source_map_path.resolve()),
            "data_audit": str(data_audit_path.resolve()),
            "context_preflight": str(context_preflight_path.resolve()),
            "blind_read": False,
            "model_loaded": False,
            "training_performed": False,
            "cloud_or_aggregated_deployment_performed": False,
            "literary_judgment": False,
        },
        "input_sha256": {
            "data": sha256_file(data_path),
            "commissions": sha256_file(commissions_path),
            "source_map": sha256_file(source_map_path),
            "data_audit": sha256_file(data_audit_path),
            "context_preflight": sha256_file(context_preflight_path),
        },
        "counts": {
            "rows": len(rows),
            "projects": len({row["project_seed_id"] for row in rows}),
            "source": source_counts,
            "mode": dict(sorted(Counter(row["mode"] for row in rows).items())),
            "target": target_counts,
            "source_target": source_target_counts,
        },
        "checks": checks,
        "preflight_summary": preflight.get("summary"),
        "overall": _aggregate(rows),
        "by_target": _group_summary(rows, lambda row: str(row["target_chars"])),
        "by_source": _group_summary(rows, lambda row: row["source_batch"]),
        "by_mode": _group_summary(rows, lambda row: row["mode"]),
        "by_source_target": _group_summary(rows, lambda row: f"{row['source_batch']}:{row['target_chars']}"),
        "by_project": _project_summary(rows),
        "target_presence": target_presence,
        "long_condition": {
            "minimum_target_chars": LONG_TARGET_MIN,
            "aggregate": _aggregate(long_rows),
            "by_source": _group_summary(long_rows, lambda row: row["source_batch"]),
            "short_below_70_rows": short_long_rows,
        },
        "rows": [
            {key: value for key, value in row.items() if key != "ending_fingerprint"}
            for row in sorted(rows, key=lambda item: item["id"])
        ],
    }


def _format_number(value: Any) -> str:
    if value is None:
        return "NA"
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value)


def _summary_table(title: str, summaries: dict[str, Any]) -> list[str]:
    lines = [f"### {title}", "", "| 分组 | n | actual 均值 | actual/target 中位数 | ±30% | <70% | full tokens 中位数 | target tokens 中位数 | EOS 监督 |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, summary in summaries.items():
        distribution = summary["target_distribution"]
        lines.append(
            "| `{}` | {} | {} | {} | {}/{} | {} | {} | {} | {}/{} |".format(
                name,
                summary["count"],
                _format_number(distribution["actual_chars"].get("mean")),
                _format_number(distribution["target_actual_ratio"].get("median")),
                distribution["within_30_count"],
                summary["count"],
                distribution["severe_short_below_70_count"],
                _format_number(summary["full_tokens"].get("median")),
                _format_number(summary["assistant_target_tokens"].get("median")),
                summary["eos_supervised_count"],
                summary["count"],
            )
        )
    return lines + [""]


def render_markdown(report: dict[str, Any]) -> str:
    counts = report["counts"]
    checks = report["checks"]
    lines = [
        "# B7 长条件与 EOS 监督审计",
        "",
        f"- 报告版本：`{report['format_version']}`；生成时间：`{report['generated_at']}`。",
        f"- 输入行数：`{counts['rows']}`；项目数：`{counts['projects']}`；来源：`{counts['source']}`；模式：`{counts['mode']}`。",
        "- 本报告只做确定性计数、tokenizer/context preflight 字段核对和重复诊断，不做文学质量裁决。",
        "- blind 未读取；未加载模型、未训练、未调用 AGY、未启动 AutoDL、未执行 merge/Q8，未修改训练 JSONL。",
        "",
        "## 冻结分布",
        "",
        f"- target 分布：`{counts['target']}`。source × target：`{counts['source_target']}`。",
        f"- 3,600 条件：`{report['target_presence'].get('3600', {}).get('count', 0)}` 条；4,800 条件：`{report['target_presence'].get('4800', {}).get('count', 0)}` 条。",
        "- 目标/实际比值的 `actual` 使用 SparkArc `server/story/text_metrics.py` 真相源重算，并与 data audit、assembly 回执和冻结 length_spec 交叉核对。",
        "",
    ]
    lines.extend(_summary_table("按 target", report["by_target"]))
    lines.extend(_summary_table("按来源", report["by_source"]))
    lines.extend(_summary_table("按模式", report["by_mode"]))
    lines.extend(_summary_table("长条件按来源（target >= 3600）", report["long_condition"]["by_source"]))
    long_source_target = {
        key: summary
        for key, summary in report["by_source_target"].items()
        if int(key.rsplit(":", 1)[1]) >= LONG_TARGET_MIN
    }
    lines.extend(_summary_table("长条件按来源 × target", long_source_target))
    lines.extend(
        [
            "## 长条件与偏短样本",
            "",
            f"- 长条件总计：`{report['long_condition']['aggregate']['count']}` 条；`<70% target`：`{len(report['long_condition']['short_below_70_rows'])}` 条。",
            "",
            "| ID | 来源 | 模式 | target | actual | actual/target | n-gram repeat | dup para |",
            "|---|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for row in report["long_condition"]["short_below_70_rows"]:
        lines.append(
            f"| `{row['id']}` | `{row['source_batch']}` | `{row['mode']}` | {row['target_chars']} | {row['actual_chars']} | {row['actual_target_ratio']:.4f} | {row['ngram_repeat']:.4f} | {row['dup_para_ratio']:.4f} |"
        )
    if not report["long_condition"]["short_below_70_rows"]:
        lines.append("| （无） | | | | | | | |")
    lines.extend(
        [
            "",
            "## token、mask 与 EOS",
            "",
            f"- context preflight：`{json.dumps(report['preflight_summary'], ensure_ascii=False, sort_keys=True)}`。",
            f"- 完整序列均不超过 16,384：`{checks['all_full_sequences_within_16384']}`；prompt 全 mask：`{checks['all_prompt_labels_ignored']}`；assistant target 非空：`{checks['all_assistant_targets_nonempty']}`。",
            f"- EOS 在 assistant target 内受监督：`{checks['all_eos_supervised']}`。",
            f"- EOS 为最后有效 label：`{checks['all_eos_contract_last_label_inferred']}`，但这是 `final_only_v1` 契约推断；冻结 context preflight 没有保存 label 数组或 EOS index，因此直接 index 观测数为 `0/{counts['rows']}`。",
            f"- parser 截断字段均为 `none_by_parser`：`{checks['all_preflight_parser_untruncated']}`。",
            "",
            "## 结束段与重复诊断",
            "",
            "- 完整正文的 `ngram_repeat`、`dup_para_ratio` 复用 `benchmark/sparkbench/validators.py`；结束段取 parser 可见正文最后 300 个字符，并另算其 n-gram/段落重复。",
            "- 结束段跨样本同质性使用归一化 8-gram 集合 Jaccard；这是确定性相似度诊断，不是文学判分。",
            f"- 全体结束段 exact fingerprint 重复行数：`{report['overall']['ending_exact_duplicate_count']}`；跨样本最大 Jaccard 中位数：`{_format_number(report['overall']['ending_cross_sample_max_jaccard']['median'])}`。",
            f"- body count 与冻结字段全部一致：`{checks['all_body_counts_consistent']}`；commission、row、data audit、source map 的 target 全部一致：`{checks['all_target_fields_consistent']}`。",
            "",
            "## 同项目长度单调性",
            "",
            "定义：只比较同一项目中 target 严格递增的行；若较低 target 的实际正文长于较高 target，则记一个 inversion。相同 target 不制造伪单调性证据。",
            "",
            "| 项目 | n | target 严格递增对数 | inversion | 非递减 |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for project, summary in report["by_project"].items():
        lines.append(
            f"| `{project}` | {summary['count']} | {summary['strict_target_increasing_pairs']} | {summary['monotonicity_inversions']} | {summary['monotonic_non_decreasing']} |"
        )
    lines.extend(
        [
            "",
            "## 机器检查结果",
            "",
        ]
    )
    for name, value in checks.items():
        lines.append(f"- `{name}`：`{value}`")
    lines.extend(
        [
            "",
            "## 待 Astra 判断的问题",
            "",
            "- 3,600/4,800 条件的实际正文分布与结束段相似度，是否足以支持数据条件/EOS 归因，仍需结合 step-96 与 final 的严格同后端对照判断。",
            "- EOS 最后有效 label 目前由 `final_only_v1` 契约和 preflight 状态推断；如需要原始 label index 级证据，应单独决定是否扩充 preflight schema，不在本轮修改训练数据。",
            "- 本报告不对任何正文做文学质量判断，也不选择后续修正变量。",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    default_root = PEN_ROOT / ".tmp" / "r2-380-production" / "final" / "combined-108-20260915"
    parser = argparse.ArgumentParser(description="只读审计 96 条冻结数据的长度、EOS 与结束形态")
    parser.add_argument("--data", type=Path, default=default_root / "r2_r3_b1_20260915_96.jsonl")
    parser.add_argument("--commissions", type=Path, default=default_root / "r2_r3_b1_20260915_96_commissions.jsonl")
    parser.add_argument("--source-map", type=Path, default=default_root / "source_map.jsonl")
    parser.add_argument("--data-audit", type=Path, default=default_root / "r2_r3_b1_20260915_96_data_audit.jsonl")
    parser.add_argument("--context-preflight", type=Path, default=default_root / "r2_r3_b1_20260915_96_context_preflight.json")
    parser.add_argument("--output-dir", type=Path, default=default_root / "b7-length-eos-audit")
    args = parser.parse_args(argv)

    report = audit(
        data_path=args.data.resolve(),
        commissions_path=args.commissions.resolve(),
        source_map_path=args.source_map.resolve(),
        data_audit_path=args.data_audit.resolve(),
        context_preflight_path=args.context_preflight.resolve(),
    )
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "b7-length-eos-audit.json"
    markdown_path = output_dir / "b7-length-eos-audit.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({"status": "PASS", "json": str(json_path), "markdown": str(markdown_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
