"""M1 转换身份拒收及终态测试。"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from independent_eval.prepare_measurement import fingerprints, verify
from independent_eval.run_eval import summarize_results


def test_conversion_rejects_changed_adapter_and_base(tmp_path):
    base = tmp_path / "base"
    adapter = tmp_path / "adapter"
    base.mkdir()
    adapter.mkdir()
    (base / "config.json").write_text("{}")
    (adapter / "weights").write_text("b1")
    manifest = {"schema_version": "sparkpen-m1-conversion-v1", "purpose": "matched_deployment_only",
                "base_files": fingerprints(base), "adapter_files": fingerprints(adapter)}
    verify(manifest, base, adapter)
    (adapter / "weights").write_text("b10")
    with pytest.raises(ValueError, match="adapter"):
        verify(manifest, base, adapter)
    manifest["adapter_files"] = fingerprints(adapter)
    (base / "config.json").write_text('{"changed":true}')
    with pytest.raises(ValueError, match="基座"):
        verify(manifest, base, adapter)


def test_cancel_and_unknown_cannot_count_as_complete():
    rows = [{"stop_source": source, "hard_pass": True, "rel_error": 0.1, "failures": []}
            for source in ("cancelled", "loop_detected_abort", "unknown", "backend_stop")]
    assert summarize_results(rows, "sft", "dev")["complete"] == 1
