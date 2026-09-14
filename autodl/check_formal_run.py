#!/usr/bin/env python3
"""校验正式训练产物，拒绝把量化残留或非有限权重误报为有效整模。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def load_json(path: Path) -> dict:
    if not path.is_file():
        raise RuntimeError(f"报告缺失：{path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise RuntimeError(f"报告不是 JSON 对象：{path}")
    return value


def check_formal_run(
    *,
    training_report: Path,
    baseline: Path,
    sft_generations: Path,
    adapter: Path,
    merged: Path,
    merge_report: Path,
    require_eval: bool,
) -> None:
    training = load_json(training_report)
    if training.get("status") != "PASS":
        raise RuntimeError(f"formal runner 未 PASS：{training.get('status')!r}")

    if require_eval:
        for path in (baseline, sft_generations):
            if not path.is_file() or not path.stat().st_size:
                raise RuntimeError(f"formal runner 生成文件缺失或为空：{path}")

    if not adapter.is_dir():
        raise RuntimeError(f"formal runner adapter 缺失：{adapter}")
    if not merged.is_dir():
        raise RuntimeError(f"formal runner merged checkpoint 缺失：{merged}")

    merge = load_json(merge_report)
    export_gate = merge.get("export_gate") or {}
    if merge.get("status") != "PASS" or export_gate.get("status") != "PASS":
        raise RuntimeError(
            "BF16 merged 导出门禁未通过："
            f"merge={merge.get('status')!r}, export_gate={export_gate.get('status')!r}"
        )
    if export_gate.get("quantization_config_present"):
        raise RuntimeError("BF16 merged 仍含 quantization_config")
    if export_gate.get("quantized_tensor_count") != 0:
        raise RuntimeError(
            "BF16 merged 仍含 INT8/UINT8 tensor："
            f"{export_gate.get('quantized_tensor_count')!r}"
        )
    if export_gate.get("nonfinite_values") != 0:
        raise RuntimeError(
            f"BF16 merged 含非有限值：{export_gate.get('nonfinite_values')!r}"
        )
    if not isinstance(export_gate.get("tensor_count"), int) or export_gate["tensor_count"] <= 0:
        raise RuntimeError(f"BF16 merged tensor_count 无效：{export_gate.get('tensor_count')!r}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training-report", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--sft-generations", type=Path, required=True)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--merged", type=Path, required=True)
    parser.add_argument("--merge-report", type=Path, required=True)
    parser.add_argument("--require-eval", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    check_formal_run(
        training_report=args.training_report,
        baseline=args.baseline,
        sft_generations=args.sft_generations,
        adapter=args.adapter,
        merged=args.merged,
        merge_report=args.merge_report,
        require_eval=args.require_eval,
    )
    print("formal runner 完成门禁 PASS：adapter 与 BF16 merged export_gate 均有效")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
