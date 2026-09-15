"""96 条中期 SFT 冻结检查器的本地回归测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "autodl" / "check_r2_r3_b1_96_freeze.py"
SPEC = importlib.util.spec_from_file_location("autodl_check_r2_r3_b1_96_freeze", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

FREEZE_ROOT = ROOT / ".tmp" / "r2-380-production" / "final" / "combined-108-20260915"


pytestmark = pytest.mark.skipif(
    not FREEZE_ROOT.is_dir(), reason="本地未同步 96 条冻结包"
)


def test_current_96_bundle_passes_freeze_gate() -> None:
    result = MODULE.validate(FREEZE_ROOT)
    assert result["status"] == "PASS"
    assert result["counts"]["sft_record_count"] == 96
    assert result["source_counts"] == {"r2": 48, "r3": 16, "b1": 32}
    assert result["real_capture"]["sft_rows"] == 0
    assert result["excluded_short_control"]["included_in_sft"] is False


def test_freeze_gate_rejects_a_different_context_window() -> None:
    with pytest.raises(ValueError, match="只允许 16384 token 窗口"):
        MODULE.validate(FREEZE_ROOT, max_seq_length=8192)


def test_recipe_is_two_epochs_without_gradient_accumulation() -> None:
    recipe = MODULE.validate(FREEZE_ROOT)["training_recipe"]
    assert recipe["epochs"] == 2
    assert recipe["optimizer_steps"] == 192
    assert recipe["batch_size"] == 1
    assert recipe["gradient_accumulation_steps"] == 1
    assert recipe["checkpoint_steps"] == [96, 192]
