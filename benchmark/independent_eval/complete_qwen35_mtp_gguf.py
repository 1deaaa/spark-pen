"""为缺失 MTP 层的 Qwen3.5 GGUF 补回冻结基座张量。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable


def field_value(reader: Any, key: str) -> Any:
    field = reader.get_field(key)
    return field.contents() if field else None


def select_mtp_tensors(tensors: Iterable[Any], mtp_index: int) -> list[Any]:
    """只选择 donor 末尾 MTP block，避免覆盖训练后的主干张量。"""

    prefix = f"blk.{mtp_index}."
    return [tensor for tensor in tensors if str(tensor.name).startswith(prefix)]


def copy_metadata(reader: Any, writer: Any, gguf: Any, overrides: dict[str, Any]) -> None:
    for field in reader.fields.values():
        if field.name == gguf.Keys.General.ARCHITECTURE or field.name.startswith("GGUF."):
            continue
        value = overrides.get(field.name, field.contents())
        value_type = field.types[0]
        sub_type = field.types[-1] if value_type == gguf.GGUFValueType.ARRAY else None
        writer.add_key_value(field.name, value, value_type, sub_type=sub_type)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="从同一冻结基座 GGUF 补回 Qwen3.5 未参与 LoRA 的 MTP 层"
    )
    parser.add_argument("--trained", type=Path, required=True, help="缺失 MTP 的训练后 GGUF")
    parser.add_argument("--donor", type=Path, required=True, help="同一基座、同一量化类型的完整 GGUF")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--gguf-python-path", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    for source in (args.trained, args.donor):
        if not source.is_file():
            raise SystemExit(f"GGUF 不存在：{source}")
    if args.output.exists() and not args.force:
        raise SystemExit(f"输出已存在；如需覆盖请显式传 --force：{args.output}")

    sys.path.insert(0, str(args.gguf_python_path.resolve()))
    try:
        import gguf
    except ImportError as exc:
        raise SystemExit(f"无法导入 gguf：{exc}") from exc

    trained = gguf.GGUFReader(args.trained.resolve(), "r")
    donor = gguf.GGUFReader(args.donor.resolve(), "r")
    trained_arch = field_value(trained, gguf.Keys.General.ARCHITECTURE)
    donor_arch = field_value(donor, gguf.Keys.General.ARCHITECTURE)
    if trained_arch != "qwen35" or donor_arch != "qwen35":
        raise SystemExit(f"仅支持 qwen35，实际 trained={trained_arch!r}, donor={donor_arch!r}")

    donor_block_count = int(field_value(donor, "qwen35.block_count"))
    mtp_index = donor_block_count - 1
    donor_mtp = select_mtp_tensors(donor.tensors, mtp_index)
    if not donor_mtp or not any(".nextn." in str(tensor.name) for tensor in donor_mtp):
        raise SystemExit(f"donor 不包含可识别的 blk.{mtp_index} MTP 张量")

    trained_names = {str(tensor.name) for tensor in trained.tensors}
    collisions = sorted(str(tensor.name) for tensor in donor_mtp if str(tensor.name) in trained_names)
    if collisions:
        raise SystemExit(f"trained 已含 MTP 张量，拒绝覆盖：{collisions[:4]}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    writer = gguf.GGUFWriter(args.output, arch=trained_arch, endianess=trained.endianess)
    alignment = field_value(trained, gguf.Keys.General.ALIGNMENT)
    if alignment is not None:
        writer.data_alignment = alignment
    copy_metadata(trained, writer, gguf, {"qwen35.block_count": donor_block_count})

    tensors_with_endianess = [
        *((tensor, trained.endianess) for tensor in trained.tensors),
        *((tensor, donor.endianess) for tensor in donor_mtp),
    ]
    for tensor, _ in tensors_with_endianess:
        writer.add_tensor_info(
            tensor.name,
            tensor.data.shape,
            tensor.data.dtype,
            tensor.data.nbytes,
            tensor.tensor_type,
        )
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_ti_data_to_file()
    for tensor, source_endianess in tensors_with_endianess:
        writer.write_tensor_data(tensor.data, tensor_endianess=source_endianess)
    writer.close()

    report = {
        "schema_version": "sparkpen-qwen35-mtp-completion-v1",
        "trained": str(args.trained.resolve()),
        "donor": str(args.donor.resolve()),
        "output": str(args.output.resolve()),
        "block_count": donor_block_count,
        "mtp_index": mtp_index,
        "trained_tensor_count": len(trained.tensors),
        "copied_mtp_tensor_count": len(donor_mtp),
        "output_tensor_count": len(tensors_with_endianess),
        "copied_mtp_tensors": [str(tensor.name) for tensor in donor_mtp],
    }
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
