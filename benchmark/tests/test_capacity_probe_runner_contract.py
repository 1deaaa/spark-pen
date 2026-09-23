"""B10/B11 高内容容量快筛入口的冻结契约。"""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "autodl" / "run_b10_b11_capacity_probe_once.sh"


def test_capacity_probe_freezes_public_high_capacity_task_and_sampling() -> None:
    script = RUNNER.read_text(encoding="utf-8")
    assert 'TASK_ID="dev_real_07_l3600"' in script
    assert 'TEMPERATURE="0.6"' in script
    assert 'TOP_P="0.95"' in script
    assert 'SPARKPEN_SEED:-3407' in script
    assert "blind" in script
    assert "merge/Q8" in script


def test_capacity_probe_runs_distinct_candidates_serially_and_keeps_product_gate() -> None:
    script = RUNNER.read_text(encoding="utf-8")
    assert '[[ "${B10_ADAPTER}" != "${B11_ADAPTER}" ]]' in script
    assert 'run_candidate "B10/EOS×1"' in script
    assert 'run_candidate "B11/EOS×16"' in script
    assert script.index('run_candidate "B10/EOS×1"') < script.index('run_candidate "B11/EOS×16"')
    assert '"anti_degeneration_gate": gate.get("anti_degeneration_gate")' in script
    assert '"length_gate": gate.get("length_gate")' in script
    assert '"product_quality_gate": gate.get("candidate_quality_gate")' in script
    assert '"three_seed_authorized"' in script

