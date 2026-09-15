import json
import sys
from pathlib import Path

import torch
from safetensors.torch import load_file, save_file


ROOT = Path(__file__).resolve().parents[2]
SFT_DATA_GEN = ROOT / "sft-data-gen"
if str(SFT_DATA_GEN) not in sys.path:
    sys.path.insert(0, str(SFT_DATA_GEN))

from p3_training_smoke import preserve_frozen_mtp_tensors  # noqa: E402


def _write_index(path: Path, weight_map: dict[str, str], total_size: int) -> None:
    path.write_text(
        json.dumps({"metadata": {"total_size": total_size}, "weight_map": weight_map}),
        encoding="utf-8",
    )


def test_preserve_frozen_mtp_tensors(tmp_path: Path) -> None:
    source = tmp_path / "source"
    merged = tmp_path / "merged"
    source.mkdir()
    merged.mkdir()
    mtp = {
        "mtp.fc.weight": torch.arange(4, dtype=torch.float32),
        "mtp.norm.weight": torch.ones(2, dtype=torch.bfloat16),
    }
    save_file(mtp, source / "model-00001-of-00001.safetensors")
    _write_index(
        source / "model.safetensors.index.json",
        {name: "model-00001-of-00001.safetensors" for name in mtp},
        sum(t.numel() * t.element_size() for t in mtp.values()),
    )
    save_file({"model.weight": torch.zeros(2)}, merged / "model-00001-of-00001.safetensors")
    _write_index(
        merged / "model.safetensors.index.json",
        {"model.weight": "model-00001-of-00001.safetensors"},
        8,
    )

    report = preserve_frozen_mtp_tensors(source, merged)

    assert report["status"] == "PASS"
    assert report["tensor_count"] == 2
    restored = load_file(merged / "model-mtp.safetensors")
    assert torch.equal(restored["mtp.fc.weight"], mtp["mtp.fc.weight"])
    index = json.loads((merged / "model.safetensors.index.json").read_text(encoding="utf-8"))
    assert index["weight_map"]["mtp.fc.weight"] == "model-mtp.safetensors"
    assert index["metadata"]["total_size"] == 28
