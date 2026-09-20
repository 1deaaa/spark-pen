"""B11 普通 mean CE 的 EOS/收束区监督密度审计。

脚本只读取已经完成的 tokenizer/context preflight 与冻结 JSONL，不加载模型、不
修改数据，也不选择训练方案。它同时报告按样本平均和按 token 汇总两种口径，避免
把 batch=1 下“每条样本等权”和全局 token 池混为一谈。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any, Iterable


SCHEMA_VERSION = "sparkpen-b11-loss-audit-v1"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(8 * 1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            value = json.loads(raw)
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_no} 不是 JSON 对象")
            rows.append(value)
    if not rows:
        raise ValueError(f"JSONL 为空：{path}")
    return rows


def _mean_or_none(values: Iterable[float]) -> float | None:
    values = list(values)
    return mean(values) if values else None


def _quantile(values: list[int], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * fraction))))
    return float(ordered[index])


def _profile(
    lengths: list[int],
    *,
    scheme: str,
    eos_weight: float,
    tail_tokens: int,
    tail_weight: float,
) -> dict[str, Any]:
    """返回一个方案的监督权重占比，不依赖 torch。"""

    if not lengths or any(length <= 0 for length in lengths):
        raise ValueError("target token 长度必须全部为正")
    if scheme not in {"uniform", "eos", "tail"}:
        raise ValueError(f"未知方案：{scheme}")
    if not math.isfinite(eos_weight) or eos_weight <= 0:
        raise ValueError("eos_weight 必须是有限正数")
    if not math.isfinite(tail_weight) or tail_weight <= 0:
        raise ValueError("tail_weight 必须是有限正数")
    if scheme == "tail" and tail_tokens <= 0:
        raise ValueError("tail_tokens 必须为正数")

    denominators: list[float] = []
    eos_shares: list[float] = []
    tail_shares: list[float] = []
    tail_counts: list[int] = []
    for length in lengths:
        tail_count = min(tail_tokens, length) if tail_tokens > 0 else 0
        # 收束窗口定义为最后 tail_tokens 个 target token，包含 EOS。
        eos_factor = (
            eos_weight
            if scheme == "eos"
            else tail_weight
            if scheme == "tail" and tail_count
            else 1.0
        )
        tail_factor = tail_weight if scheme == "tail" else 1.0
        denominator = float(length)
        if scheme == "eos":
            denominator += eos_factor - 1.0
        elif scheme == "tail":
            denominator += (tail_factor - 1.0) * tail_count
        eos_shares.append(eos_factor / denominator)
        tail_shares.append((tail_factor * tail_count) / denominator if tail_count else 0.0)
        denominators.append(denominator)
        tail_counts.append(tail_count)

    return {
        "scheme": scheme,
        "eos_weight": eos_weight,
        "tail_tokens": tail_tokens,
        "tail_weight": tail_weight,
        "sample_count": len(lengths),
        "target_tokens_total": sum(lengths),
        "target_tokens_mean": mean(lengths),
        "target_tokens_min": min(lengths),
        "target_tokens_max": max(lengths),
        "tail_count_mean": mean(tail_counts),
        "sample_mean_weighted_eos_share": mean(eos_shares),
        "token_pool_weighted_eos_share": sum(
            eos_share * denominator for eos_share, denominator in zip(eos_shares, denominators)
        ) / sum(denominators),
        "sample_mean_weighted_tail_share": mean(tail_shares),
        "token_pool_weighted_tail_share": sum(
            tail_share * denominator for tail_share, denominator in zip(tail_shares, denominators)
        ) / sum(denominators),
        "weighted_denominator_mean": mean(denominators),
    }


def _group_rows(rows: list[dict[str, Any]], key: str) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[str(row.get(key) or "unknown")].append(row)
    return dict(sorted(groups.items()))


def _group_report(
    rows: list[dict[str, Any]],
    *,
    tail_windows: list[int],
    eos_weight: float,
    tail_weight: float,
) -> dict[str, Any]:
    lengths = [int(row["target_tokens"]) for row in rows]
    result: dict[str, Any] = {
        "sample_count": len(rows),
        "target_tokens_total": sum(lengths),
        "target_tokens_mean": mean(lengths),
        "target_tokens_min": min(lengths),
        "target_tokens_max": max(lengths),
        "target_tokens_p50": _quantile(lengths, 0.50),
        "target_tokens_p90": _quantile(lengths, 0.90),
        "uniform": _profile(
            lengths,
            scheme="uniform",
            eos_weight=eos_weight,
            tail_tokens=max(tail_windows, default=0),
            tail_weight=tail_weight,
        ),
        "eos": _profile(
            lengths,
            scheme="eos",
            eos_weight=eos_weight,
            tail_tokens=max(tail_windows, default=0),
            tail_weight=tail_weight,
        ),
        "tail": {
            str(window): _profile(
                lengths,
                scheme="tail",
                eos_weight=eos_weight,
                tail_tokens=window,
                tail_weight=tail_weight,
            )
            for window in tail_windows
        },
    }
    return result


def build_report(
    *,
    preflight: dict[str, Any],
    data_rows: list[dict[str, Any]],
    source_rows: list[dict[str, Any]],
    preflight_path: Path,
    data_path: Path,
    source_map_path: Path,
    tail_windows: list[int],
    eos_weight: float,
    tail_weight: float,
) -> dict[str, Any]:
    if preflight.get("status") != "PASS":
        raise ValueError(f"context preflight 不是 PASS：{preflight.get('status')!r}")
    samples = preflight.get("samples")
    if not isinstance(samples, list) or not samples:
        raise ValueError("context preflight 缺少 samples")
    if len({str(item.get("id")) for item in samples}) != len(samples):
        raise ValueError("context preflight 存在重复 sample id")
    if any(int(window) <= 0 for window in tail_windows):
        raise ValueError("tail_windows 必须全部为正整数")
    if sorted(set(tail_windows)) != list(tail_windows):
        raise ValueError("tail_windows 必须按升序且不重复")

    data_by_id = {str(row.get("id")): row for row in data_rows}
    source_by_id = {str(row.get("id")): row for row in source_rows}
    if len(data_by_id) != len(data_rows) or len(source_by_id) != len(source_rows):
        raise ValueError("data/source_map 存在重复 id")

    joined: list[dict[str, Any]] = []
    failures: list[str] = []
    for sample in samples:
        sample_id = str(sample.get("id") or "")
        data_row = data_by_id.get(sample_id)
        source_row = source_by_id.get(sample_id)
        template = sample.get("template") or {}
        if data_row is None or source_row is None:
            failures.append(f"{sample_id}: data/source_map 缺失")
            continue
        target_tokens = int(template.get("assistant_target_tokens") or 0)
        if target_tokens <= 0 or template.get("prompt_all_ignored") is not True:
            failures.append(f"{sample_id}: target/mask 统计不合格")
        if template.get("eos_in_assistant_target") is not True:
            failures.append(f"{sample_id}: EOS 未在监督 target")
        length_spec = data_row.get("length_spec") or {}
        story_scope = data_row.get("story_scope") or {}
        joined.append(
            {
                "id": sample_id,
                "mode": str(data_row.get("workspace_mode") or "unknown"),
                "source_batch": str(source_row.get("source_batch") or "unknown"),
                "unit_role": str(story_scope.get("story_unit_id") or sample_id.rsplit("_", 1)[-1]),
                "target_chars": int(length_spec.get("explicit_target_chars") or 0),
                "target_tokens": target_tokens,
                "full_tokens": int(template.get("full_tokens") or 0),
                "prompt_tokens": int(template.get("prompt_tokens") or 0),
                "eos_in_assistant_target": bool(template.get("eos_in_assistant_target")),
            }
        )
    if failures:
        raise ValueError("B11 数据关联门失败：" + "；".join(failures[:8]))
    if len(joined) != len(samples):
        raise ValueError("B11 数据关联后的样本数不一致")

    all_lengths = [int(row["target_tokens"]) for row in joined]
    group_reports: dict[str, Any] = {"all": _group_report(
        joined,
        tail_windows=tail_windows,
        eos_weight=eos_weight,
        tail_weight=tail_weight,
    )}
    for field in ("mode", "source_batch", "unit_role", "target_chars"):
        group_reports[field] = {
            key: _group_report(
                group,
                tail_windows=tail_windows,
                eos_weight=eos_weight,
                tail_weight=tail_weight,
            )
            for key, group in _group_rows(joined, field).items()
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "status": "PASS",
        "purpose": "只读统计；不冻结 EOS 或 tail loss 方案，不授权训练",
        "definition": {
            "supervised_target": "final_only_v1 assistant labels != -100",
            "uniform_eos_share": "每行一个 EOS / 该行 assistant target token 数",
            "tail_window": "最后 tail_tokens 个 assistant target token，包含 EOS",
            "normalization": "weighted mean over valid causal targets; 每行不改变总体 loss 尺度",
            "sample_vs_token_pool": "分别报告 batch=1 每样本等权和全局 token 汇总口径",
        },
        "inputs": {
            "preflight": str(preflight_path),
            "preflight_sha256": sha256_file(preflight_path),
            "data": str(data_path),
            "data_sha256": sha256_file(data_path),
            "source_map": str(source_map_path),
            "source_map_sha256": sha256_file(source_map_path),
        },
        "config": {
            "sample_count": len(joined),
            "tail_windows": tail_windows,
            "eos_weight_probe": eos_weight,
            "tail_weight_probe": tail_weight,
            "values_are_not_frozen": True,
        },
        "token_statistics": {
            "sample_count": len(joined),
            "target_tokens_total": sum(all_lengths),
            "target_tokens_mean": mean(all_lengths),
            "target_tokens_min": min(all_lengths),
            "target_tokens_max": max(all_lengths),
            "target_tokens_p50": _quantile(all_lengths, 0.50),
            "target_tokens_p90": _quantile(all_lengths, 0.90),
            "eos_token_count": len(joined),
            "uniform_eos_share_sample_mean": mean(1.0 / length for length in all_lengths),
            "uniform_eos_share_token_pool": len(joined) / sum(all_lengths),
            "full_tokens_min": min(int(row["full_tokens"]) for row in joined),
            "full_tokens_max": max(int(row["full_tokens"]) for row in joined),
            "prompt_tokens_min": min(int(row["prompt_tokens"]) for row in joined),
            "prompt_tokens_max": max(int(row["prompt_tokens"]) for row in joined),
        },
        "groups": group_reports,
        "rows": joined,
    }


def render_markdown(report: dict[str, Any]) -> str:
    stats = report["token_statistics"]
    config = report["config"]
    lines = [
        "# B11 token/EOS loss 审计",
        "",
        f"- 状态：**{report['status']}**（只读统计，未冻结 loss、未授权训练）",
        f"- 样本：`{stats['sample_count']}`；assistant target tokens：`{stats['target_tokens_total']}`",
        f"- target token 范围：`{stats['target_tokens_min']}`–`{stats['target_tokens_max']}`；",
        f"  p50=`{stats['target_tokens_p50']}`，p90=`{stats['target_tokens_p90']}`",
        f"- 普通 mean CE 的 EOS 权重占比：按样本平均 `{stats['uniform_eos_share_sample_mean']:.8%}`；",
        f"  token 池 `{stats['uniform_eos_share_token_pool']:.8%}`",
        f"- tail probe 窗口：`{config['tail_windows']}`；EOS/tail probe 权重：",
        f"  `{config['eos_weight_probe']}` / `{config['tail_weight_probe']}`（数值未冻结）",
        "",
        "## 分桶 token 范围",
        "",
        "| 分桶 | 样本 | target 总 token | 均值 | 最小 | 最大 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for field, groups in report["groups"].items():
        if field == "all":
            key = "all"
            item = groups
            lines.append(
                f"| `{field}` | {item['sample_count']} | {item['target_tokens_total']} | "
                f"{item['target_tokens_mean']:.1f} | {item['target_tokens_min']} | {item['target_tokens_max']} |"
            )
            continue
        for key, item in groups.items():
            lines.append(
                f"| `{field}={key}` | {item['sample_count']} | {item['target_tokens_total']} | "
                f"{item['target_tokens_mean']:.1f} | {item['target_tokens_min']} | {item['target_tokens_max']} |"
            )
    lines.extend(
        [
            "",
            "## 方案口径",
            "",
            "tail 窗口按最后 N 个 assistant target token 定义并包含 EOS；加权均值分母为有效 token 权重总和。",
            "具体方案、窗口和权重仍待 Astra 研究决策，本文不把 probe 数值写成训练授权。",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="B11 EOS/收束区 token loss 只读审计")
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--source-map", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--output-md", type=Path, default=None)
    parser.add_argument("--tail-windows", type=int, nargs="+", default=[64, 128, 256])
    parser.add_argument("--eos-weight", type=float, default=4.0)
    parser.add_argument("--tail-weight", type=float, default=4.0)
    args = parser.parse_args(argv)
    if sorted(set(args.tail_windows)) != args.tail_windows or any(value <= 0 for value in args.tail_windows):
        parser.error("tail-windows 必须为升序且全部为正整数")
    invalid_weight = (
        not math.isfinite(args.eos_weight)
        or args.eos_weight <= 0
        or not math.isfinite(args.tail_weight)
        or args.tail_weight <= 0
    )
    if invalid_weight:
        parser.error("eos-weight/tail-weight 必须为有限正数")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    preflight = json.loads(args.preflight.read_text(encoding="utf-8"))
    report = build_report(
        preflight=preflight,
        data_rows=load_jsonl(args.data),
        source_rows=load_jsonl(args.source_map),
        preflight_path=args.preflight,
        data_path=args.data,
        source_map_path=args.source_map,
        tail_windows=args.tail_windows,
        eos_weight=args.eos_weight,
        tail_weight=args.tail_weight,
    )
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.output_md:
        args.output_md.parent.mkdir(parents=True, exist_ok=True)
        args.output_md.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({"status": report["status"], "output_json": str(args.output_json)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
