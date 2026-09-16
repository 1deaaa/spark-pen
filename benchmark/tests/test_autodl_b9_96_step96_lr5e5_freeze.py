"""B9 完整一轮低学习率冻结配方的回归测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "autodl" / "check_b9_96_step96_lr5e5_freeze.py"
RUNNER = ROOT / "autodl" / "run_b9_96_step96_lr5e5_once.sh"
SENTINELS = ROOT / "autodl" / "run_b9_hf_sentinels_once.sh"
SPEC = importlib.util.spec_from_file_location("autodl_check_b9_96_step96_lr5e5_freeze", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
FREEZE_ROOT = ROOT / ".tmp" / "r2-380-production" / "final" / "combined-108-20260915"

pytestmark = pytest.mark.skipif(not FREEZE_ROOT.is_dir(), reason="本地未同步 96 条冻结包")


def test_b9_reuses_frozen_rows_with_one_epoch_low_lr_recipe() -> None:
    result = MODULE.validate(FREEZE_ROOT)
    recipe = result["training_recipe"]
    experiment = result["experiment"]
    assert result["status"] == "PASS"
    assert experiment["primary_changed_variable"] == "learning_rate"
    assert experiment["comparison_limit"]
    assert recipe["optimizer_steps"] == 96
    assert recipe["requested_epochs"] == 1
    assert recipe["effective_epochs"] == 1.0
    assert recipe["checkpoint_steps"] == [48, 96]
    assert recipe["max_seq_length"] == 16_384
    assert recipe["learning_rate"] == 5e-5
    assert recipe["label_recipe"] == "final_only_v1"
    assert result["policy"]["cloud_baseline"] is False
    assert result["policy"]["cloud_dev_eval"] is False
    assert result["policy"]["cloud_blind_read"] is False


def test_b9_runner_and_cloud_eval_do_not_reintroduce_local_generation_fence() -> None:
    runner = RUNNER.read_text(encoding="utf-8")
    sentinels = SENTINELS.read_text(encoding="utf-8")
    assert "--steps 96 --epochs 1" in runner
    assert "--learning-rate 5e-5" in runner
    assert "--eval-max-new-tokens 12288" in runner
    assert "--eval-max-seq-length 65536 --eval-max-new-tokens 12288" in sentinels
    assert '--eval-batch-size "$EVAL_BATCH_SIZE"' in sentinels
    assert 'SPARKPEN_EVAL_BATCH_SIZE:-1' in sentinels
    assert "--eval-attention-backend auto" in sentinels
    assert "--eval-max-new-tokens 3072" not in sentinels
    assert 'generation.get("results")' in sentinels
    assert 'generation.get("tasks")' not in sentinels
