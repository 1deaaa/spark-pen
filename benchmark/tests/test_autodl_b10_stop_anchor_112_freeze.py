"""B10 终止锚点 112 条冻结配方回归测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "autodl" / "check_b10_stop_anchor_112_freeze.py"
RUNNER = ROOT / "autodl" / "run_b10_stop_anchor_112_once.sh"
SENTINELS = ROOT / "autodl" / "run_b10_hf_sentinels_once.sh"
SPEC = importlib.util.spec_from_file_location("check_b10_stop_anchor_112_freeze", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
FREEZE_ROOT = ROOT / ".tmp" / "b10-stop-anchor-112-20260916"

pytestmark = pytest.mark.skipif(not FREEZE_ROOT.is_dir(), reason="本地未构建 B10 112 条冻结包")


def test_b10_freeze_gate_accepts_current_112_bundle() -> None:
    result = MODULE.validate(FREEZE_ROOT)
    assert result["status"] == "PASS"
    assert result["sample_count"] == 112
    assert result["base_count"] == 96
    assert result["stop_anchor_count"] == 16
    assert result["project_count"] == 29
    assert result["training_authorization"] is True
    assert result["blind_file_read"] is False
    assert result["context_preflight"]["max_full_tokens"] == 12954


def test_b10_recipe_changes_distribution_without_oversampling_or_custom_loss() -> None:
    result = MODULE.validate(FREEZE_ROOT)
    recipe = result["training_recipe"]
    experiment = result["experiment"]
    assert experiment["primary_changed_variable"] == "supervision_distribution_with_unique_stop_anchors"
    assert experiment["interpretation_limit"]
    assert recipe["optimizer_steps"] == 112
    assert recipe["requested_epochs"] == 1
    assert recipe["effective_epochs"] == 1.0
    assert recipe["checkpoint_steps"] == [56, 112]
    assert recipe["learning_rate"] == 5e-5
    assert recipe["oversampling"] is False
    assert recipe["custom_loss"] is False


def test_b10_runner_and_sentinels_keep_authoritative_serial_quality_path() -> None:
    runner = RUNNER.read_text(encoding="utf-8")
    sentinels = SENTINELS.read_text(encoding="utf-8")
    assert "--steps 112 --epochs 1" in runner
    assert "--learning-rate 5e-5" in runner
    assert "--checkpoint-every 56" in runner
    assert "--eval-max-seq-length 65536 --eval-max-new-tokens 12288" in sentinels
    assert "--eval-batch-size 1" in sentinels
    assert "SPARKPEN_EVAL_BATCH_SIZE" not in sentinels
    assert "blind" not in " ".join(line for line in sentinels.splitlines() if line.strip().startswith("TASK_IDS="))
