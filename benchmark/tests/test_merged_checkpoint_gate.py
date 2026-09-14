from __future__ import annotations

import ast
import importlib.util
import inspect
import textwrap
from pathlib import Path

import pytest
import torch
from safetensors.torch import save_file


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("p3_training_smoke_for_merge_gate", ROOT / "sft-data-gen" / "p3_training_smoke.py")
assert SPEC and SPEC.loader
P3 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P3)


def test_merged_checkpoint_gate_accepts_finite_float_weights(tmp_path: Path):
    (tmp_path / "config.json").write_text('{"dtype":"bfloat16"}\n', encoding="utf-8")
    save_file({"weight": torch.ones(2, dtype=torch.bfloat16)}, tmp_path / "model.safetensors")
    result = P3.verify_exportable_merged_checkpoint(tmp_path)
    assert result["status"] == "PASS"
    assert result["quantized_tensor_count"] == 0


def test_merged_checkpoint_gate_rejects_bitsandbytes_residue(tmp_path: Path):
    (tmp_path / "config.json").write_text(
        '{"quantization_config":{"quant_method":"bitsandbytes"}}\n', encoding="utf-8"
    )
    save_file({"weight": torch.ones(2, dtype=torch.int8)}, tmp_path / "model.safetensors")
    with pytest.raises(RuntimeError, match="不是可导出的普通有限浮点整模"):
        P3.verify_exportable_merged_checkpoint(tmp_path)


def load_in_16bit_argument(function) -> bool:
    tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "load_model"
    ]
    assert len(calls) == 1
    keywords = {item.arg: item.value for item in calls[0].keywords if item.arg}
    value = keywords.get("load_in_16bit")
    assert isinstance(value, ast.Constant) and isinstance(value.value, bool)
    return value.value


def test_reload_keeps_int8_base_but_merge_uses_bf16_base():
    assert load_in_16bit_argument(P3.reload_only) is False
    assert load_in_16bit_argument(P3.merge_only) is True
