"""检查 GGUF 的浮点有限性与已知架构结构完整性。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable

import numpy as np


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_float_tensors(tensors: Iterable[Any]) -> dict[str, Any]:
    """扫描 GGUFReader tensor；量化字节存储不冒充可解码浮点值。"""

    tensor_count = 0
    float_tensor_count = 0
    float_value_count = 0
    nonfinite_value_count = 0
    nonfinite_tensors: list[dict[str, Any]] = []
    tensor_types: dict[str, int] = {}

    for tensor in tensors:
        tensor_count += 1
        type_name = str(getattr(getattr(tensor, "tensor_type", None), "name", "UNKNOWN"))
        tensor_types[type_name] = tensor_types.get(type_name, 0) + 1
        data = np.asarray(tensor.data)
        if not np.issubdtype(data.dtype, np.floating):
            continue
        float_tensor_count += 1
        float_value_count += int(data.size)
        finite = np.isfinite(data)
        bad_count = int(data.size - np.count_nonzero(finite))
        if bad_count:
            nonfinite_value_count += bad_count
            nonfinite_tensors.append(
                {
                    "name": str(tensor.name),
                    "tensor_type": type_name,
                    "dtype": str(data.dtype),
                    "nonfinite_values": bad_count,
                }
            )

    return {
        "finite_status": "PASS" if nonfinite_value_count == 0 else "FAIL",
        "tensor_count": tensor_count,
        "float_tensor_count": float_tensor_count,
        "float_value_count": float_value_count,
        "nonfinite_value_count": nonfinite_value_count,
        "nonfinite_tensors": nonfinite_tensors,
        "tensor_types": dict(sorted(tensor_types.items())),
        "scope": "直接扫描 F16/F32 等浮点 storage；量化 tensor 仅统计类型，不反量化",
    }


def validate_qwen35_structure(
    architecture: str | None,
    block_count: int | None,
    tensor_names: Iterable[str],
) -> dict[str, Any]:
    """校验 llama.cpp 对 Qwen3.5 主干层和末尾 MTP 层的最低结构要求。"""

    if architecture != "qwen35":
        return {"status": "NOT_APPLICABLE", "architecture": architecture}

    names = set(tensor_names)
    layer_indices = sorted(
        {
            int(match.group(1))
            for name in names
            if (match := re.match(r"^blk\.(\d+)\.", name))
        }
    )
    required_mtp_suffixes = (
        "nextn.eh_proj.weight",
        "nextn.enorm.weight",
        "nextn.hnorm.weight",
        "nextn.shared_head_norm.weight",
    )
    expected_indices = list(range(block_count or 0))
    mtp_index = (block_count - 1) if block_count else None
    missing_mtp = (
        [f"blk.{mtp_index}.{suffix}" for suffix in required_mtp_suffixes]
        if mtp_index is not None
        else list(required_mtp_suffixes)
    )
    missing_mtp = [name for name in missing_mtp if name not in names]
    errors: list[str] = []
    if not block_count or block_count < 2:
        errors.append("qwen35.block_count 缺失或无效")
    elif layer_indices != expected_indices:
        errors.append(
            f"block 索引与 block_count 不一致：期望 {expected_indices[0]}..{expected_indices[-1]}，"
            f"实际 {layer_indices[0] if layer_indices else 'none'}..{layer_indices[-1] if layer_indices else 'none'}"
        )
    if missing_mtp:
        errors.append(f"末尾 MTP 层缺少 {len(missing_mtp)} 个必需张量")

    return {
        "status": "FAIL" if errors else "PASS",
        "architecture": architecture,
        "block_count": block_count,
        "layer_indices": layer_indices,
        "mtp_layer_index": mtp_index,
        "missing_mtp_tensors": missing_mtp,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="拒绝含 NaN/Inf 浮点 tensor 的 GGUF")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument(
        "--gguf-python-path",
        type=Path,
        required=True,
        help="llama.cpp 源码中的 gguf-py 目录",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    model = args.model.resolve()
    gguf_python_path = args.gguf_python_path.resolve()
    if not model.is_file():
        raise SystemExit(f"GGUF 不存在：{model}")
    if not gguf_python_path.is_dir():
        raise SystemExit(f"gguf-py 目录不存在：{gguf_python_path}")

    sys.path.insert(0, str(gguf_python_path))
    try:
        from gguf import GGUFReader
    except ImportError as exc:
        raise SystemExit(f"无法从 {gguf_python_path} 导入 GGUFReader：{exc}") from exc

    reader = GGUFReader(model)
    architecture_field = reader.get_field("general.architecture")
    architecture = architecture_field.contents() if architecture_field else None
    block_field = reader.get_field("qwen35.block_count")
    block_count = int(block_field.contents()) if block_field else None
    finite = scan_float_tensors(reader.tensors)
    structure = validate_qwen35_structure(
        architecture,
        block_count,
        (str(tensor.name) for tensor in reader.tensors),
    )
    status = (
        "PASS"
        if finite["finite_status"] == "PASS" and structure["status"] != "FAIL"
        else "FAIL"
    )
    report = {
        "schema_version": "sparkpen-gguf-integrity-gate-v2",
        "model": str(model),
        "model_sha256": sha256_file(model),
        "status": status,
        **finite,
        "structure": structure,
    }
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
