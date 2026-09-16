"""B10 终止锚点冻结包构建器回归测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "sft-data-gen" / "b10_stop_anchor_prepare.py"
SPEC = importlib.util.spec_from_file_location("b10_stop_anchor_prepare", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

SOURCE_ROOT = ROOT / ".tmp" / "r2-380-production" / "final" / "combined-108-20260915"
R2_ROOT = ROOT / ".tmp" / "r2-380-production" / "final"

pytestmark = pytest.mark.skipif(not SOURCE_ROOT.is_dir(), reason="本地未保留 96 条与短控制冻结输入")


def test_build_bundle_adds_16_unique_stop_anchors_without_new_projects() -> None:
    bundle = MODULE.build_bundle(SOURCE_ROOT, R2_ROOT)
    summary = bundle["summary"]
    assert summary["sample_count"] == 112
    assert summary["base_count"] == 96
    assert summary["stop_anchor_count"] == 16
    assert summary["project_count"] == 29
    assert summary["project_set_unchanged"] is True
    assert summary["mode_counts"] == {"novel": 60, "script": 52}
    assert summary["target_counts"] == {"900": 8, "1200": 12, "1800": 28, "2600": 30, "3600": 30, "4800": 4}
    assert summary["source_counts"] == {"r2": 48, "r3": 16, "b1": 32, "r2_stop_anchor": 16}
    assert bundle["dedup"]["status"] == "PASS"


def test_stop_anchors_are_unique_positive_examples_not_oversampled_rows() -> None:
    bundle = MODULE.build_bundle(SOURCE_ROOT, R2_ROOT)
    rows = bundle["data"]
    ids = [row["id"] for row in rows]
    anchors = rows[96:]
    assert len(ids) == len(set(ids)) == 112
    assert {row["workspace_mode"] for row in anchors} == {"novel", "script"}
    assert {row["length_spec"]["explicit_target_chars"] for row in anchors} == {900, 1200}
    assert all(row["story_scope"]["must_stop_after_current_unit"] is True for row in anchors)
    assert all(row["validators"]["format_pass"] is True for row in anchors)
    assert all(row["validators"]["single_story_unit_pass"] is True for row in anchors)
    assert all(row["validators"]["length_pass"] is True for row in anchors)
