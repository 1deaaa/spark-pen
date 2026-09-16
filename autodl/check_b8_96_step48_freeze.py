"""校验 B8 低训练强度对照的 96 条冻结输入与唯一训练配方。"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
from typing import Any


BASE_CHECKER = Path(__file__).with_name("check_r2_r3_b1_96_freeze.py")
SPEC = importlib.util.spec_from_file_location("sparkpen_96_freeze_checker", BASE_CHECKER)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"无法加载 96 条冻结检查器：{BASE_CHECKER}")
BASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BASE)

SCHEMA_VERSION = "sparkpen-autodl-b8-96-step48-freeze-gate-v1"
TRAINING_RECIPE = {
    "requested_epochs": 2,
    "optimizer_steps": 48,
    "effective_epochs": 0.5,
    "batch_size": 1,
    "gradient_accumulation_steps": 1,
    "learning_rate": 1e-4,
    "max_seq_length": 16_384,
    "load_in_8bit": True,
    "compute_dtype": "bfloat16",
    "gradient_checkpointing": "standard",
    "cpu_offload": False,
    "checkpoint_steps": [24, 48],
    "label_recipe": "final_only_v1",
}


def validate(freeze_root: Path) -> dict[str, Any]:
    """复用既有数据门，只替换为已批准的 B8 训练强度配方。"""

    result = BASE.validate(freeze_root, max_seq_length=16_384)
    if result.get("status") != "PASS":
        raise ValueError("96 条基础冻结门未通过")
    result["schema_version"] = SCHEMA_VERSION
    result["experiment"] = {
        "id": "B8",
        "purpose": "同一 96 条数据的低训练强度对照",
        "single_changed_variable": "optimizer_steps",
        "reference_steps": 192,
        "candidate_steps": 48,
    }
    result["training_recipe"] = dict(TRAINING_RECIPE)
    result["policy"] = {
        "cloud_baseline": False,
        "cloud_dev_eval": False,
        "cloud_blind_read": False,
        "merge_q8_in_this_runner": False,
        "shutdown": False,
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-root", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = validate(args.freeze_root)
    except Exception as exc:
        print(f"B8 冻结门 FAIL：{type(exc).__name__}: {exc}")
        return 1
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
