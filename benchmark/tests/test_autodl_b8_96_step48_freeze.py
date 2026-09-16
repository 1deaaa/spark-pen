"""B8 低训练强度冻结配方的回归测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "autodl" / "check_b8_96_step48_freeze.py"
SPEC = importlib.util.spec_from_file_location("autodl_check_b8_96_step48_freeze", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
FREEZE_ROOT = ROOT / ".tmp" / "r2-380-production" / "final" / "combined-108-20260915"

pytestmark = pytest.mark.skipif(not FREEZE_ROOT.is_dir(), reason="本地未同步 96 条冻结包")


def test_b8_reuses_the_frozen_96_rows_with_step48_recipe() -> None:
    result = MODULE.validate(FREEZE_ROOT)
    recipe = result["training_recipe"]
    assert result["status"] == "PASS"
    assert result["experiment"]["single_changed_variable"] == "optimizer_steps"
    assert recipe["optimizer_steps"] == 48
    assert recipe["effective_epochs"] == 0.5
    assert recipe["checkpoint_steps"] == [24, 48]
    assert recipe["max_seq_length"] == 16_384
    assert recipe["learning_rate"] == 1e-4
    assert recipe["label_recipe"] == "final_only_v1"
    assert result["policy"]["cloud_dev_eval"] is False
    assert result["policy"]["cloud_blind_read"] is False
