"""AutoDL M0：一次短环境/模型/首 batch 检查。

M0 不生成正文、不保存训练 adapter、不连接远程服务；它只调用现有 P3
生命周期代码的模型加载、LoRA 注入和最小 probe step，确认云端实际环境可用。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import sys
import time
import traceback
from pathlib import Path


SCRIPT_ROOT = Path(__file__).resolve().parents[1]
P3_PATH = SCRIPT_ROOT / "sft-data-gen" / "p3_training_smoke.py"


def _load_p3():
    spec = importlib.util.spec_from_file_location("sparkpen_p3_for_autodl_m0", P3_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载现有 P3 生命周期代码：{P3_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _set_linux_cache_defaults(data_root: Path) -> None:
    cache = data_root / "cache"
    values = {
        "HF_HOME": str(cache / "huggingface"),
        "HF_HUB_CACHE": str(cache / "huggingface" / "hub"),
        "TORCH_HOME": str(cache / "torch"),
        "TRITON_CACHE_DIR": str(cache / "triton"),
        "UNSLOTH_WORKSPACE": str(data_root / "unsloth"),
        "UNSLOTH_COMPILE_LOCATION": str(cache / "compiled"),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "UNSLOTH_COMPILE_DISABLE": "1",
    }
    for key, value in values.items():
        os.environ.setdefault(key, value)
        if key in {"HF_HOME", "HF_HUB_CACHE", "TORCH_HOME", "TRITON_CACHE_DIR", "UNSLOTH_COMPILE_LOCATION"}:
            Path(os.environ[key]).mkdir(parents=True, exist_ok=True)


def _write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def run(args: argparse.Namespace) -> int:
    started = time.time()
    output = Path(args.output).resolve()
    data_root = Path(args.data_root).resolve()
    _set_linux_cache_defaults(data_root)
    result: dict = {
        "schema_version": "sparkpen-autodl-m0-v1",
        "status": "FAIL",
        "stage": "M0",
        "started_at_epoch": started,
        "python": sys.executable,
        "platform": platform.platform(),
        "model": str(Path(args.model).resolve()),
        "max_seq_length": args.max_seq_length,
        "label_recipe": args.label_recipe,
        "data_root": str(data_root),
        "no_training_data_used": True,
        "no_adapter_saved": True,
        "checks": {},
    }
    try:
        if not Path(args.model).is_dir():
            raise FileNotFoundError(f"HF 模型目录不存在：{args.model}")
        p3 = _load_p3()
        environment = p3.import_runtime()
        result["environment"] = environment
        cuda = environment.get("cuda") or {}
        result["checks"]["cuda_available"] = bool(cuda.get("available"))
        result["checks"]["single_gpu"] = int(cuda.get("device_count") or 0) == 1
        if not result["checks"]["cuda_available"] or not result["checks"]["single_gpu"]:
            raise RuntimeError(f"M0 CUDA 设备门禁失败：{cuda}")

        checkpoint = p3.checkpoint_manifest(Path(args.model))
        result["checkpoint"] = checkpoint
        result["checks"]["qwen3_5_checkpoint"] = (
            not checkpoint.get("required_missing") and checkpoint.get("model_type") == "qwen3_5"
        )
        if not result["checks"]["qwen3_5_checkpoint"]:
            raise RuntimeError(f"M0 checkpoint 门禁失败：{checkpoint}")

        import torch

        matrix = torch.randn((1024, 1024), device="cuda", dtype=torch.float16)
        product = matrix @ matrix
        result["checks"]["cuda_fp16_matmul_finite"] = bool(torch.isfinite(product).all().item())
        del matrix, product
        if not result["checks"]["cuda_fp16_matmul_finite"]:
            raise RuntimeError("M0 FP16 CUDA 矩阵乘出现非有限值")

        model, processor, load_details = p3.load_model(Path(args.model), args.max_seq_length)
        result["model_load"] = load_details
        result["checks"]["device_map_clean"] = not load_details.get("bad_devices")
        if not result["checks"]["device_map_clean"]:
            raise RuntimeError(f"M0 发现非预期设备映射：{load_details['bad_devices']}")
        model, lora_details = p3.inject_lora(model, args.max_seq_length)
        result["lora"] = lora_details
        result["checks"]["lora_and_vision_freeze"] = lora_details.get("status") == "PASS"
        if not result["checks"]["lora_and_vision_freeze"]:
            raise RuntimeError(f"M0 LoRA/视觉冻结门禁失败：{lora_details}")
        probe = p3.run_probe_step(
            model,
            processor.tokenizer,
            args.max_seq_length,
            label_recipe=args.label_recipe,
        )
        result["probe_step"] = probe
        result["checks"]["first_batch_finite_and_updated"] = probe.get("status") == "PASS"
        if not result["checks"]["first_batch_finite_and_updated"]:
            raise RuntimeError(f"M0 首 batch 未产生有效更新：{probe}")
        del model
        torch.cuda.empty_cache()
        result["status"] = "PASS"
    except Exception as exc:  # 由外层 shell 立即停止后续阶段
        result["error"] = {
            "type": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
        }
    finally:
        result["elapsed_seconds"] = round(time.time() - started, 3)
        _write(output, result)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0 if result["status"] == "PASS" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="AutoDL M0 环境/模型/首 batch 检查")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, default=Path("/root/autodl-tmp"))
    parser.add_argument("--max-seq-length", type=int, default=2048)
    parser.add_argument("--label-recipe", choices=("legacy", "final_only_v1"), default="final_only_v1")
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())

