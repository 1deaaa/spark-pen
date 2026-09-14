from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "autodl_check_formal_run", ROOT / "autodl" / "check_formal_run.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")


def make_artifacts(tmp_path: Path, export_gate: dict) -> dict:
    adapter = tmp_path / "adapter"
    merged = tmp_path / "merged"
    adapter.mkdir()
    merged.mkdir()
    training_report = tmp_path / "training_report.json"
    merge_report = tmp_path / "merge_report.json"
    write_json(training_report, {"status": "PASS"})
    write_json(merge_report, {"status": "PASS", "export_gate": export_gate})
    return {
        "training_report": training_report,
        "baseline": tmp_path / "baseline.jsonl",
        "sft_generations": tmp_path / "sft.jsonl",
        "adapter": adapter,
        "merged": merged,
        "merge_report": merge_report,
        "require_eval": False,
    }


def valid_export_gate() -> dict:
    return {
        "status": "PASS",
        "tensor_count": 496,
        "quantization_config_present": False,
        "quantized_tensor_count": 0,
        "nonfinite_values": 0,
    }


def test_accepts_finite_unquantized_bf16_merge(tmp_path: Path) -> None:
    MODULE.check_formal_run(**make_artifacts(tmp_path, valid_export_gate()))


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("quantization_config_present", True, "quantization_config"),
        ("quantized_tensor_count", 712, "INT8/UINT8"),
        ("nonfinite_values", 36, "非有限值"),
    ],
)
def test_rejects_legacy_or_corrupt_merge(
    tmp_path: Path, field: str, value: object, message: str
) -> None:
    gate = valid_export_gate()
    gate[field] = value
    with pytest.raises(RuntimeError, match=message):
        MODULE.check_formal_run(**make_artifacts(tmp_path, gate))


def test_requires_eval_outputs_only_when_requested(tmp_path: Path) -> None:
    artifacts = make_artifacts(tmp_path, valid_export_gate())
    artifacts["require_eval"] = True
    with pytest.raises(RuntimeError, match="生成文件缺失或为空"):
        MODULE.check_formal_run(**artifacts)
