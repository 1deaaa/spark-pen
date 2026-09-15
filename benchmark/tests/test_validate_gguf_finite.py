from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

BENCH_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH_ROOT.parent))

from benchmark.independent_eval.validate_gguf_finite import (  # noqa: E402
    scan_float_tensors,
    validate_qwen35_structure,
)


def _tensor(name: str, type_name: str, values, dtype):
    return SimpleNamespace(
        name=name,
        tensor_type=SimpleNamespace(name=type_name),
        data=np.asarray(values, dtype=dtype),
    )


def test_float_tensor_gate_passes_finite_values_and_skips_quantized_storage():
    result = scan_float_tensors(
        [
            _tensor("float", "F16", [0.0, 1.0], np.float16),
            _tensor("quantized", "Q8_0", [0, 255], np.uint8),
        ]
    )
    assert result["finite_status"] == "PASS"
    assert result["float_tensor_count"] == 1
    assert result["nonfinite_value_count"] == 0


def test_float_tensor_gate_rejects_nan_and_inf():
    result = scan_float_tensors(
        [_tensor("broken", "F32", [np.nan, np.inf, -np.inf, 1.0], np.float32)]
    )
    assert result["finite_status"] == "FAIL"
    assert result["nonfinite_value_count"] == 3
    assert result["nonfinite_tensors"][0]["name"] == "broken"


def test_qwen35_structure_requires_final_mtp_block() -> None:
    names = ["blk.0.attn_norm.weight", "blk.1.attn_norm.weight"]
    result = validate_qwen35_structure("qwen35", 3, names)
    assert result["status"] == "FAIL"
    assert result["mtp_layer_index"] == 2
    assert len(result["missing_mtp_tensors"]) == 4


def test_qwen35_structure_accepts_complete_mtp_block() -> None:
    names = ["blk.0.attn_norm.weight", "blk.1.attn_norm.weight"]
    names.extend(
        f"blk.2.nextn.{suffix}.weight"
        for suffix in ("eh_proj", "enorm", "hnorm", "shared_head_norm")
    )
    result = validate_qwen35_structure("qwen35", 3, names)
    assert result["status"] == "PASS"


def test_non_qwen35_structure_is_not_applicable() -> None:
    result = validate_qwen35_structure("llama", 2, [])
    assert result["status"] == "NOT_APPLICABLE"
