"""检查 GGUF 中可直接解释的浮点 tensor 是否含 NaN/Inf。"""

from __future__ import annotations

import argparse
import hashlib
import json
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
        "status": "PASS" if nonfinite_value_count == 0 else "FAIL",
        "tensor_count": tensor_count,
        "float_tensor_count": float_tensor_count,
        "float_value_count": float_value_count,
        "nonfinite_value_count": nonfinite_value_count,
        "nonfinite_tensors": nonfinite_tensors,
        "tensor_types": dict(sorted(tensor_types.items())),
        "scope": "直接扫描 F16/F32 等浮点 storage；量化 tensor 仅统计类型，不反量化",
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

    report = {
        "schema_version": "sparkpen-gguf-finite-gate-v1",
        "model": str(model),
        "model_sha256": sha256_file(model),
        **scan_float_tensors(GGUFReader(model).tensors),
    }
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
