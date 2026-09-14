from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

BENCH_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH_ROOT.parent))

from benchmark.independent_eval.validate_gguf_finite import scan_float_tensors  # noqa: E402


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
    assert result["status"] == "PASS"
    assert result["float_tensor_count"] == 1
    assert result["nonfinite_value_count"] == 0


def test_float_tensor_gate_rejects_nan_and_inf():
    result = scan_float_tensors(
        [_tensor("broken", "F32", [np.nan, np.inf, -np.inf, 1.0], np.float32)]
    )
    assert result["status"] == "FAIL"
    assert result["nonfinite_value_count"] == 3
    assert result["nonfinite_tensors"][0]["name"] == "broken"
