"""准备 M1 输入并校验转换身份；不加载 GPU，不读取 blind。"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "benchmark"))
from sparkbench.measurement import q8_decoding, derive_seed

CASES = ("dev_real_02_l3600", "dev_real_07_l3600", "dev_real_01_l2600", "dev_real_06_l2600")
ADAPTERS = {
    "b1": ("artifacts/b1-20260915-unattended/output/sft/checkpoints/adapter",
           "29c1ff48298eb09616487a921decfdf8a220ded7212835875bcf11ea0e6cedf5"),
    "b10": ("artifacts/b10-stop-anchor-112-20260916-official/sft/checkpoints/adapter",
            "0a101fe6b33c20d8907a68be238b39b57f710b1413205c3cdc9b2129d0fd8bd2"),
}


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fingerprints(directory: Path) -> dict:
    return {p.name: sha(p) for p in sorted(directory.iterdir()) if p.is_file()}


def write(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def verify(manifest: dict, model: Path, adapter: Path) -> None:
    if manifest.get("schema_version") != "sparkpen-m1-conversion-v1" or manifest.get("purpose") != "matched_deployment_only":
        raise ValueError("转换清单版本或用途错误")
    for name, expected in manifest["base_files"].items():
        if sha(model / name) != expected:
            raise ValueError(f"基座指纹不匹配：{name}")
    if fingerprints(adapter) != manifest["adapter_files"]:
        raise ValueError("adapter 目录指纹不匹配")


def prepare(model: Path, output: Path) -> None:
    import torch
    from safetensors import safe_open

    if output.exists():
        raise FileExistsError("输出目录已存在，拒绝覆盖冻结包")
    rows = [json.loads(line) for line in (ROOT / "benchmark/tasks/independent_eval_v1/dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = [next(row for row in rows if row["task_id"] == case) for case in CASES]
    if any(row["split"] != "independent_eval_v1_dev" for row in selected):
        raise ValueError("不是公开 dev")
    # 完整基座权重身份只计算一次；云端两个转换共享这份清单。
    names = [p.name for p in model.glob("*.safetensors")] + ["config.json", "model.safetensors.index.json", "tokenizer_config.json", "tokenizer.json"]
    base_files = {name: sha(model / name) for name in sorted(names)}
    output.mkdir(parents=True)
    (output / "tasks.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in selected), encoding="utf-8")
    for label, (relative, expected) in ADAPTERS.items():
        adapter = ROOT / relative
        if sha(adapter / "adapter_model.safetensors") != expected:
            raise ValueError(f"{label} 不是已核验训练产物")
        with safe_open(adapter / "adapter_model.safetensors", framework="pt", device="cpu") as handle:
            for name in handle.keys():
                if not torch.isfinite(handle.get_tensor(name)).all():
                    raise ValueError(f"{label} 含非有限张量：{name}")
        shutil.copytree(adapter, output / label / "adapter")
        manifest = {"schema_version": "sparkpen-m1-conversion-v1", "purpose": "matched_deployment_only",
                    "candidate": label, "base_files": base_files, "adapter_files": fingerprints(adapter)}
        write(output / label / "conversion.json", manifest)
        verify(manifest, model, output / label / "adapter")
    write(output / "matrix.json", {
        "status": "PREPARED_NOT_RUN", "models": ["baseline", "b1", "b10"],
        "cases": CASES, "repeat_seeds": list(range(3407, 3411)), "requests": 48,
        "context_size": 65536, "max_tokens": 12288, "parallel": 1,
        "decoding": q8_decoding(0.6, 0.95), "tasks_sha256": sha(output / "tasks.jsonl"),
        "actual_seeds": {case: [derive_seed({"task_id": case}, seed) for seed in range(3407, 3411)] for case in CASES},
    })
    print(f"PREPARED: {output}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--adapter", type=Path)
    args = parser.parse_args()
    if args.manifest:
        if args.adapter is None:
            parser.error("校验清单必须传 --adapter")
        verify(json.loads(args.manifest.read_text(encoding="utf-8")), args.model, args.adapter)
        print("CONVERSION INPUT PASS")
    else:
        if args.output is None:
            parser.error("准备必须传 --output")
        prepare(args.model, args.output)


if __name__ == "__main__":
    main()
