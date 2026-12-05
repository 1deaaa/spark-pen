"""SparkPen 正式多样本 INT8 LoRA SFT runner。

这个入口和 ``p3_training_smoke.py`` 的职责不同：p3 只做资格探针，本文档脚本
才执行冻结 JSONL 的正式多步训练。模型加载、LoRA 注入、final_only_v1 标签器、
数据审计和重载/合并子进程均复用 p3，避免两套生命周期逐渐漂移。

默认是 dry-run。只有显式传入 ``launch --execute`` 才会导入 CUDA/Unsloth、加载
权重或进行训练。runner 不做文学 judge，只保存评测原始生成与确定性计数。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
import random
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import p3_training_smoke as p3
import b11_loss as b11

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmark"))
from sparkbench.measurement import derive_seed, request_metadata, digest_json


PROJECT_ROOT = p3.PROJECT_ROOT
SCRIPT_DIR = Path(__file__).resolve().parent
LABEL_RECIPE = "final_only_v1"
RUNNER_VERSION = "formal-sft-int8-lora-v1"
EVAL_RUNNER_VERSION = "checkpoint-eval-int8-lora-v2"
DEFAULT_EPOCHS = 2
DEFAULT_STEPS = 56
DEFAULT_CHECKPOINT_EVERY = 28
# 与冻结的 GGUF benchmark 保持一致。该值只是防止无限生成的安全上限，
# 不是目标正文长度，也不能用更小的本地性能围栏替代。
DEFAULT_EVAL_MAX_NEW_TOKENS = 12_288
EVAL_ATTENTION_BACKENDS = ("auto", "efficient-expanded-gqa")
EVAL_TEMPERATURE_MIN = 0.0
EVAL_TEMPERATURE_MAX = 2.0
EVAL_TOP_P_MIN = 0.0
EVAL_TOP_P_MAX = 1.0
LOSS_SCHEMES = b11.LOSS_SCHEMES


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(8 * 1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def sha256_tree(path: Path) -> str:
    """按相对路径和文件内容计算可复现目录摘要。"""

    digest = hashlib.sha256()
    if path.is_file():
        return sha256_file(path)
    for child in sorted(item for item in path.rglob("*") if item.is_file()):
        digest.update(str(child.relative_to(path)).replace("\\", "/").encode("utf-8"))
        digest.update(b"\0")
        digest.update(bytes.fromhex(sha256_file(child)))
    return digest.hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, default=p3.json_default) + "\n",
        encoding="utf-8",
    )


def append_jsonl(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False, default=p3.json_default) + "\n")


def _path(value: Path | str) -> Path:
    return Path(value).expanduser().resolve()


def _project_key(row: dict[str, Any]) -> str | None:
    for key in ("project_seed_id", "project_id", "seed_digest"):
        value = row.get(key)
        if value:
            return str(value)
    return None


def _message_roles(row: dict[str, Any]) -> list[str]:
    messages = row.get("messages")
    if not isinstance(messages, list):
        raise ValueError(f"{row.get('id', '?')}: messages 必须是数组")
    return [str(item.get("role")) if isinstance(item, dict) else "" for item in messages]


def load_rows(path: Path) -> list[dict[str, Any]]:
    rows = p3.load_jsonl(path)
    if not rows:
        raise ValueError(f"JSONL 为空：{path}")
    return rows


def validate_train_rows(
    rows: list[dict[str, Any]],
    commissions: list[dict[str, Any]],
    *,
    label_recipe: str = LABEL_RECIPE,
) -> dict[str, Any]:
    """只做不依赖 tokenizer 的训练前门禁；token/EOS 门禁在 execute 中完成。"""

    if label_recipe != LABEL_RECIPE:
        raise ValueError(f"正式 runner 只允许 {LABEL_RECIPE}，实际为 {label_recipe!r}")
    ids: list[str] = []
    for row in rows:
        sample_id = str(row.get("id") or "").strip()
        if not sample_id:
            raise ValueError("训练样本缺少 id")
        if sample_id in ids:
            raise ValueError(f"训练样本 id 重复：{sample_id}")
        ids.append(sample_id)
        if row.get("split") not in (None, "train"):
            raise ValueError(f"正式训练数据 split 必须为 train：{sample_id}")
        if row.get("tools"):
            raise ValueError(f"{sample_id}: final_only_v1 不允许 tools")
        if _message_roles(row) != ["system", "user", "assistant"]:
            raise ValueError(f"{sample_id}: final_only_v1 必须严格为 system/user/assistant")
        assistant = row["messages"][-1]
        content = assistant.get("content")
        if not isinstance(content, str) or not content.startswith("<conception>"):
            raise ValueError(f"{sample_id}: assistant 必须以 conception 开头")
        if "<think>" in content or "</think>" in content:
            raise ValueError(f"{sample_id}: final_only_v1 assistant 不得含 think")
        if row.get("label_recipe") not in (None, LABEL_RECIPE):
            raise ValueError(f"{sample_id}: 样本声明了其他 label_recipe")

    commission_by_id: dict[str, dict[str, Any]] = {}
    for commission in commissions:
        commission_id = str(commission.get("id") or "").strip()
        if not commission_id:
            raise ValueError("commission 缺少 id")
        if commission_id in commission_by_id:
            raise ValueError(f"commission id 重复：{commission_id}")
        commission_by_id[commission_id] = commission
    missing = [sample_id for sample_id in ids if sample_id not in commission_by_id]
    extra = [commission_id for commission_id in commission_by_id if commission_id not in ids]
    if missing or extra:
        raise ValueError(f"data/commission ID 集合不一致：missing={missing[:5]}, extra={extra[:5]}")

    target_mismatches: list[str] = []
    for row in rows:
        sample_id = str(row["id"])
        declared = (row.get("length_spec") or {}).get("explicit_target_chars")
        commissioned = commission_by_id[sample_id].get("target_chars")
        if declared is not None and commissioned is not None and int(declared) != int(commissioned):
            target_mismatches.append(sample_id)
    if target_mismatches:
        raise ValueError(f"length target 与 commission 不一致：{target_mismatches[:5]}")

    return {
        "row_count": len(rows),
        "sample_ids": ids,
        "commission_count": len(commission_by_id),
        "project_ids": sorted({key for key in (_project_key(row) for row in rows) if key}),
        "label_recipe": label_recipe,
    }


def validate_eval_rows(rows: list[dict[str, Any]], train_rows: list[dict[str, Any]]) -> dict[str, Any]:
    ids: list[str] = []
    for row in rows:
        task_id = str(row.get("task_id") or row.get("id") or "").strip()
        if not task_id:
            raise ValueError("评测任务缺少 task_id/id")
        if task_id in ids:
            raise ValueError(f"评测任务 id 重复：{task_id}")
        ids.append(task_id)
        roles = _message_roles(row)
        if roles not in (["system", "user"], ["system", "user", "assistant"]):
            raise ValueError(f"评测任务 {task_id}: messages 必须为 system/user 或 system/user/assistant")
    train_projects = {_project_key(row) for row in train_rows if _project_key(row)}
    eval_projects = {_project_key(row) for row in rows if _project_key(row)}
    overlap = sorted(train_projects & eval_projects)
    if overlap:
        raise ValueError(f"train/eval 存在项目级重叠：{overlap[:5]}")
    return {"row_count": len(rows), "task_ids": ids, "project_ids": sorted(eval_projects)}


def configure_offline_environment(run_dir: Path) -> dict[str, str]:
    """为 Linux/AutoDL 设置数据盘缓存；不采用 p3 的 Windows 默认路径。"""

    cache_root = _path(os.environ.get("SPARKPEN_CACHE_ROOT", str(run_dir.parent / "cache")))
    values = {
        "UNSLOTH_COMPILE_LOCATION": str(cache_root / "compiled"),
        "HF_HOME": str(cache_root / "huggingface"),
        "HF_HUB_CACHE": str(cache_root / "huggingface" / "hub"),
        "TORCH_HOME": str(cache_root / "torch"),
        "TRITON_CACHE_DIR": str(cache_root / "triton"),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "UNSLOTH_COMPILE_DISABLE": "1",
    }
    path_keys = {
        "UNSLOTH_COMPILE_LOCATION",
        "HF_HOME",
        "HF_HUB_CACHE",
        "TORCH_HOME",
        "TRITON_CACHE_DIR",
    }
    for key, value in values.items():
        os.environ.setdefault(key, value)
        if key in path_keys:
            Path(os.environ[key]).mkdir(parents=True, exist_ok=True)
    return {key: os.environ[key] for key in values}


def set_seed(seed: int, torch: Any | None = None) -> None:
    random.seed(seed)
    try:
        import numpy as np

        np.random.seed(seed)
    except ImportError:
        pass
    if torch is not None:
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)


def eval_runtime_snapshot(model: Any) -> dict[str, Any]:
    """记录实际生成包装与线性注意力函数，不用包安装状态冒充快路径。"""
    def name(value: Any) -> str | None:
        if value is None:
            return None
        return f"{getattr(value, '__module__', type(value).__module__)}.{getattr(value, '__name__', type(value).__name__)}"

    kernels = []
    for path, module in model.named_modules():
        if hasattr(module, "recurrent_gated_delta_rule"):
            kernels.append({"module": path, **{key: name(getattr(module, key, None)) for key in
                ("causal_conv1d_fn", "causal_conv1d_update", "chunk_gated_delta_rule", "recurrent_gated_delta_rule")}})
    return {"generate": name(model.generate), "linear_attention_kernels": kernels,
            "loaded_in_8bit": bool(getattr(model, "is_loaded_in_8bit", False))}


class EvalTimingStreamer:
    """仅吞吐探针使用：记录首 token 到达时间，不解码或修改生成内容。"""
    def __init__(self) -> None:
        self.started = time.perf_counter()
        self.first_token_seconds = None
        self.prompt_seen = False

    def put(self, value: Any) -> None:
        if not self.prompt_seen:
            self.prompt_seen = True
        elif self.first_token_seconds is None:
            self.first_token_seconds = time.perf_counter() - self.started
            print(json.dumps({"event": "first_token", "seconds": self.first_token_seconds}), flush=True)

    def end(self) -> None:
        pass


def install_eval_attention_backend(name: str, torch: Any) -> dict[str, Any]:
    """按显式请求安装只影响当前评测进程的长上下文 SDPA 路由。"""

    state: dict[str, Any] = {
        "requested": name,
        "installed": False,
        "engaged_prefill_calls": 0,
        "deferred_calls": 0,
        "note": "auto 使用 Transformers/Unsloth 默认注意力路由。",
    }
    if name == "auto":
        return state
    if name != "efficient-expanded-gqa":
        raise ValueError(f"未知评测注意力后端：{name}")
    if not torch.cuda.is_available():
        raise RuntimeError("efficient-expanded-gqa 只允许在 CUDA 评测进程中使用")

    from torch.nn.attention import SDPBackend, sdpa_kernel
    from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS

    original = ALL_ATTENTION_FUNCTIONS["sdpa"]

    def efficient_expanded_gqa(
        module: Any,
        query: Any,
        key: Any,
        value: Any,
        attention_mask: Any,
        dropout: float = 0.0,
        scaling: float | None = None,
        is_causal: bool | None = None,
        **kwargs: Any,
    ) -> tuple[Any, None]:
        q_heads = int(query.shape[1]) if query.ndim == 4 else 0
        kv_heads = int(key.shape[1]) if key.ndim == 4 else 0
        is_prefill = query.ndim == 4 and int(query.shape[2]) > 1 and query.shape[2] == key.shape[2]
        can_expand = (
            is_prefill
            and query.is_cuda
            and attention_mask is None
            and q_heads > kv_heads > 0
            and q_heads % kv_heads == 0
            and query.dtype in (torch.float16, torch.bfloat16)
        )
        if not can_expand:
            state["deferred_calls"] += 1
            return original(
                module,
                query,
                key,
                value,
                attention_mask,
                dropout=dropout,
                scaling=scaling,
                is_causal=is_causal,
                **kwargs,
            )

        repeats = q_heads // kv_heads
        key = key.repeat_interleave(repeats, dim=1)
        value = value.repeat_interleave(repeats, dim=1)
        causal = is_causal if is_causal is not None else getattr(module, "is_causal", True)
        causal = bool(query.shape[2] > 1 and causal)
        active_dropout = float(dropout) if getattr(module, "training", False) else 0.0
        with sdpa_kernel(SDPBackend.EFFICIENT_ATTENTION):
            output = torch.nn.functional.scaled_dot_product_attention(
                query,
                key,
                value,
                attn_mask=None,
                dropout_p=active_dropout,
                scale=scaling,
                is_causal=causal,
                enable_gqa=False,
            )
        state["engaged_prefill_calls"] += 1
        state["last_engaged"] = {
            "module": type(module).__name__,
            "query_heads": q_heads,
            "kv_heads": kv_heads,
            "query_tokens": int(query.shape[2]),
            "key_tokens": int(key.shape[2]),
            "head_dim": int(query.shape[3]),
            "dtype": str(query.dtype),
        }
        return output.transpose(1, 2).contiguous(), None

    efficient_expanded_gqa._sparkpen_eval_only = True
    ALL_ATTENTION_FUNCTIONS["sdpa"] = efficient_expanded_gqa
    state.update(
        {
            "installed": True,
            "original": f"{original.__module__}.{getattr(original, '__name__', type(original).__name__)}",
            "note": (
                "仅对无显式 mask 的 CUDA GQA prefill 展开 KV heads 并强制 memory-efficient SDPA；"
                "逐 token decode 与其他注意力调用沿用原路由。"
            ),
        }
    )
    return state


def _copy_input(source: Path, run_dir: Path, name: str) -> Path:
    target = run_dir / "data" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.resolve() != target.resolve():
        shutil.copy2(source, target)
    return target


def prepare_run_dir(run_dir: Path, *, allow_existing: bool) -> None:
    if run_dir.exists() and any(run_dir.iterdir()) and not allow_existing:
        raise FileExistsError(f"运行目录非空，拒绝覆盖：{run_dir}；请换 run-dir 或显式 --allow-existing")
    for name in ("data", "logs", "checkpoints", "eval"):
        (run_dir / name).mkdir(parents=True, exist_ok=True)


def build_eval_sampling_config(temperature: float, top_p: float) -> dict[str, Any]:
    """校验并规范化评测解码参数，保证默认路径仍是 greedy。"""

    temperature = float(temperature)
    top_p = float(top_p)
    if not math.isfinite(temperature) or not EVAL_TEMPERATURE_MIN <= temperature <= EVAL_TEMPERATURE_MAX:
        raise ValueError(
            f"temperature 必须在 [{EVAL_TEMPERATURE_MIN}, {EVAL_TEMPERATURE_MAX}] 内且为有限数"
        )
    if not math.isfinite(top_p) or not EVAL_TOP_P_MIN < top_p <= EVAL_TOP_P_MAX:
        raise ValueError(f"top_p 必须在 ({EVAL_TOP_P_MIN}, {EVAL_TOP_P_MAX}] 内且为有限数")
    do_sample = temperature > EVAL_TEMPERATURE_MIN
    return {
        "temperature": temperature,
        "top_p": top_p,
        "do_sample": do_sample,
        "mode": "sampling" if do_sample else "greedy",
    }


def build_config(args: argparse.Namespace) -> dict[str, Any]:
    loss_config = b11.validate_loss_config(
        args.loss_scheme,
        eos_weight=args.eos_weight,
        tail_tokens=args.tail_tokens,
        tail_weight=args.tail_weight,
    )
    return {
        "runner_version": RUNNER_VERSION,
        "label_recipe": args.label_recipe,
        "data": str(_path(args.data)),
        "commissions": str(_path(args.commissions)),
        "context_soft_ids": str(_path(args.context_soft_ids)) if args.context_soft_ids else None,
        "model": str(_path(args.model)),
        "eval_data": str(_path(args.eval_data)) if args.eval_data else None,
        "run_dir": str(_path(args.run_dir)),
        "max_seq_length": int(args.max_seq_length),
        "eval_max_seq_length": int(args.eval_max_seq_length),
        "batch_size": int(args.batch_size),
        "steps_requested": int(args.steps),
        "epochs_requested": int(args.epochs),
        "seed": int(args.seed),
        "learning_rate": float(args.learning_rate),
        "checkpoint_every": int(args.checkpoint_every),
        "eval_max_new_tokens": int(args.eval_max_new_tokens),
        "eval_batch_size": int(args.eval_batch_size),
        "loss": loss_config,
        "resume_adapter": str(_path(args.resume_adapter)) if args.resume_adapter else None,
        "resume_state": str(_path(args.resume_state)) if args.resume_state else None,
        "cpu_offload": False,
        "load_in_8bit": True,
        "load_in_4bit": False,
        "compute_dtype": "bfloat16",
        "optimizer": "bitsandbytes.optim.AdamW8bit",
        "gradient_checkpointing": "standard",
        "truncation": "forbidden",
        "merge_after_training": not bool(args.skip_merge),
        "execute": bool(args.execute),
    }


def write_run_header(run_dir: Path, config: dict[str, Any], *, status: str) -> None:
    write_json(run_dir / "run_config.json", config)
    p3.write_text(
        run_dir / "RUN.md",
        "\n".join(
            [
                "# SparkPen 正式 INT8 LoRA SFT",
                "",
                f"- 状态：**{status}**",
                f"- runner：`{RUNNER_VERSION}`",
                f"- 启动时间：`{utc_now()}`",
                "- 一次训练样本对应一个 `story_unit`。",
                "- `final_only_v1` 使用完整模板一次 tokenization，禁止静默截断。",
                f"- 训练计划：{config['epochs_requested']} epoch / {config['steps_requested']} steps；"
                f"checkpoint_every={config['checkpoint_every']}。",
                "- 不启用 CPU offload 或 smart gradient checkpointing。",
                f"- loss：`{config['loss']['scheme']}`；加权方案仅在显式选择时生效。",
                "- 评测只保存原始生成和确定性计数，不生成文学 judge。",
                "",
                "详细配置见 `run_config.json`。",
            ]
        )
        + "\n",
    )


def run_prelaunch(args: argparse.Namespace) -> int:
    data = _path(args.data)
    commissions = _path(args.commissions)
    model = _path(args.model)
    eval_data = _path(args.eval_data) if args.eval_data else None
    if not data.is_file():
        raise FileNotFoundError(f"data 不存在：{data}")
    if not commissions.is_file():
        raise FileNotFoundError(f"commissions 不存在：{commissions}")
    train_rows = load_rows(data)
    commission_rows = load_rows(commissions)
    train_summary = validate_train_rows(train_rows, commission_rows, label_recipe=args.label_recipe)
    eval_summary: dict[str, Any] = {"status": "NOT_RUN"}
    eval_rows: list[dict[str, Any]] = []
    if eval_data:
        if not eval_data.is_file():
            raise FileNotFoundError(f"eval-data 不存在：{eval_data}")
        eval_rows = load_rows(eval_data)
        eval_summary = {"status": "PASS", **validate_eval_rows(eval_rows, train_rows)}

    run_dir = _path(args.run_dir)
    prepare_run_dir(run_dir, allow_existing=args.allow_existing)
    copied_data = _copy_input(data, run_dir, data.name)
    copied_commissions = _copy_input(commissions, run_dir, commissions.name)
    copied_soft_ids = _copy_input(_path(args.context_soft_ids), run_dir, "length-policy.json") if args.context_soft_ids else None
    copied_eval = _copy_input(eval_data, run_dir, eval_data.name) if eval_data else None
    config = build_config(args)
    config["copied_inputs"] = {
        "data": str(copied_data),
        "commissions": str(copied_commissions),
        "context_soft_ids": str(copied_soft_ids) if copied_soft_ids else None,
        "eval_data": str(copied_eval) if copied_eval else None,
    }
    model_manifest = None
    if model.is_dir():
        try:
            model_manifest = p3.checkpoint_manifest(model)
            model_manifest["status"] = (
                "PASS"
                if not model_manifest.get("required_missing")
                and model_manifest.get("model_type") == "qwen3_5"
                else "FAIL"
            )
        except Exception as exc:  # dry-run 只记录，不加载模型
            model_manifest = {"status": "ERROR", "error": f"{type(exc).__name__}: {exc}"}
    else:
        model_manifest = {"status": "MISSING", "path": str(model), "local_only": True}

    audit = {"status": "NOT_RUN"}
    if args.run_data_audit:
        audit = p3.run_data_audit(copied_data, copied_commissions, run_dir, label_recipe=args.label_recipe,
                                  context_soft_ids=copied_soft_ids)
    ready = bool(
        audit.get("status") in {"PASS", "NOT_RUN"}
        and model_manifest.get("status") == "PASS"
    )
    plan = {
        "status": "READY" if ready else "NOT_READY",
        "dry_run": True,
        "model_load_performed": False,
        "model_manifest": model_manifest,
        "data": train_summary,
        "eval": eval_summary,
        "data_audit": audit,
        "requested_steps": args.steps,
        "requested_epochs": args.epochs,
        "effective_steps": args.steps if args.steps > 0 else len(train_rows) * args.epochs,
        "checkpoint_every": args.checkpoint_every,
        "eval_max_new_tokens": args.eval_max_new_tokens,
        "loss": config["loss"],
        "max_seq_length": args.max_seq_length,
        "eval_max_seq_length": args.eval_max_seq_length,
        "seed": args.seed,
        "config": config,
        "input_hashes": {
            "data": sha256_file(copied_data),
            "commissions": sha256_file(copied_commissions),
            "eval_data": sha256_file(copied_eval) if copied_eval else None,
        },
        "next_command_requires": "--execute",
    }
    plan["input_hashes"]["context_soft_ids"] = sha256_file(copied_soft_ids) if copied_soft_ids else None
    write_run_header(run_dir, config, status=plan["status"])
    write_json(run_dir / "dry_run.json", plan)
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0 if audit.get("status") != "FAIL" else 1


def tokenize_examples(tokenizer: Any, rows: list[dict[str, Any]], max_seq_length: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """每行只调用一次共享 final_only_v1 标签器，并缓存 input/label。"""

    examples: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []
    failures: list[str] = []
    eos_id = getattr(tokenizer, "eos_token_id", None)
    for row in rows:
        sample_id = str(row["id"])
        try:
            full_ids, labels, prompt_len = p3.assistant_labels(
                tokenizer,
                row["messages"],
                label_recipe=LABEL_RECIPE,
            )
            target_indices = [index for index, value in enumerate(labels) if value != -100]
            target_tokens = len(target_indices)
            eos_in_target = eos_id is not None and int(eos_id) in labels
            prompt_all_ignored = all(value == -100 for value in labels[:prompt_len])
            if len(full_ids) > max_seq_length:
                raise ValueError(f"完整序列 {len(full_ids)}>{max_seq_length}，拒绝截断")
            if len(full_ids) != len(labels) or not prompt_all_ignored or not target_tokens or not eos_in_target:
                raise ValueError(
                    f"mask/EOS 不合格：len={len(full_ids)}/{len(labels)}, prompt_ignored={prompt_all_ignored}, "
                    f"target={target_tokens}, eos={eos_in_target}"
                )
            example = {
                "id": sample_id,
                "row": row,
                "input_ids": full_ids,
                "labels": labels,
                "full_tokens": len(full_ids),
                "prompt_tokens": prompt_len,
                "assistant_target_tokens": target_tokens,
                "eos_in_assistant_target": eos_in_target,
            }
            examples.append(example)
            manifest_rows.append({key: value for key, value in example.items() if key not in {"row", "input_ids", "labels"}})
        except Exception as exc:  # fail closed after collecting all offending IDs
            failures.append(f"{sample_id}:{type(exc).__name__}:{exc}")
    manifest = {
        "status": "PASS" if not failures else "FAIL",
        "label_recipe": LABEL_RECIPE,
        "max_seq_length": max_seq_length,
        "tokenization_calls": len(rows),
        "truncation": "forbidden",
        "rows": manifest_rows,
        "failures": failures,
        "full_tokens_min": min((row["full_tokens"] for row in manifest_rows), default=None),
        "full_tokens_max": max((row["full_tokens"] for row in manifest_rows), default=None),
    }
    if failures:
        raise ValueError("token/mask/EOS 预检失败：" + "；".join(failures[:8]))
    return examples, manifest


def _assert_cuda_devices(model: Any, load_details: dict[str, Any]) -> None:
    if load_details.get("bad_devices"):
        raise RuntimeError(f"模型出现 CPU/非 cuda:0 设备映射：{load_details['bad_devices']}")
    first_device = str(load_details.get("first_parameter_device", ""))
    if not first_device.startswith("cuda"):
        raise RuntimeError(f"模型首参数不在 CUDA：{first_device}")
    for name, parameter in model.named_parameters():
        if parameter.device.type != "cuda":
            raise RuntimeError(f"模型参数在 CPU，拒绝 offload：{name} -> {parameter.device}")
    checkpointing = load_details.get("gradient_checkpointing") or {}
    if checkpointing.get("smart_gradient_offload_active"):
        raise RuntimeError("检测到 Unsloth smart gradient offload")


def _resume_lora(model: Any, adapter: Path) -> tuple[Any, dict[str, Any]]:
    from peft import PeftModel

    resumed = PeftModel.from_pretrained(model, str(adapter), is_trainable=True, local_files_only=True)
    cpu_parameters = [name for name, parameter in resumed.named_parameters() if parameter.device.type != "cuda"]
    trainable = [(name, parameter.numel()) for name, parameter in resumed.named_parameters() if parameter.requires_grad]
    visual = [name for name, parameter in resumed.named_parameters() if parameter.requires_grad and (".visual." in name or name.startswith("visual."))]
    return resumed, {
        "status": "PASS" if trainable and not visual and not cpu_parameters else "FAIL",
        "resumed_from": str(adapter),
        "trainable_parameter_count": sum(count for _, count in trainable),
        "trainable_tensor_count": len(trainable),
        "visual_trainable_names": visual,
        "cpu_parameter_names": cpu_parameters,
        "gradient_checkpointing": p3.gradient_checkpointing_runtime(__import__("torch")),
    }


def _load_eval_adapter(model: Any, adapter: Path) -> tuple[Any, dict[str, Any]]:
    """以只读方式加载评测 adapter，不创建优化器或可训练参数。"""

    from peft import PeftModel

    if not adapter.is_dir():
        raise FileNotFoundError(f"评测 adapter 不存在：{adapter}")
    loaded = PeftModel.from_pretrained(model, str(adapter), is_trainable=False, local_files_only=True)
    cpu_parameters = [name for name, parameter in loaded.named_parameters() if parameter.device.type != "cuda"]
    trainable = [name for name, parameter in loaded.named_parameters() if parameter.requires_grad]
    if cpu_parameters:
        raise RuntimeError(f"评测 adapter 加载后存在 CPU 参数：{cpu_parameters[:5]}")
    if trainable:
        raise RuntimeError(f"评测 adapter 意外包含可训练参数：{trainable[:5]}")
    return loaded, {
        "status": "PASS",
        "path": str(adapter),
        "tree_sha256": sha256_tree(adapter),
        "is_trainable": False,
        "cpu_parameter_count": 0,
        "trainable_parameter_count": 0,
    }


def _make_optimizer(model: Any, learning_rate: float) -> Any:
    import bitsandbytes as bnb

    trainable = [parameter for parameter in model.parameters() if parameter.requires_grad]
    if not trainable:
        raise RuntimeError("没有可训练的 LoRA 参数")
    if any(parameter.device.type != "cuda" for parameter in trainable):
        raise RuntimeError("检测到可训练参数在 CPU，禁止 CPU offload")
    return bnb.optim.AdamW8bit(trainable, lr=learning_rate)


def _save_checkpoint(model: Any, processor: Any, optimizer: Any, run_dir: Path, step: int, torch: Any) -> dict[str, Any]:
    checkpoint_dir = run_dir / "checkpoints" / ("adapter" if step < 0 else f"step-{step:06d}")
    saved = p3.save_adapter(model, processor, checkpoint_dir)
    state_path = run_dir / "checkpoints" / ("training_state.pt" if step < 0 else f"training_state-{step:06d}.pt")
    torch.save({"step": max(step, 0), "optimizer": optimizer.state_dict()}, state_path)
    result = {
        "step": max(step, 0),
        "adapter": saved,
        "state_path": str(state_path),
        "state_sha256": sha256_file(state_path),
        "tree_sha256": sha256_tree(checkpoint_dir),
    }
    return result


def train_examples(
    model: Any,
    tokenizer: Any,
    examples: list[dict[str, Any]],
    optimizer: Any,
    *,
    steps: int,
    seed: int,
    run_dir: Path,
    checkpoint_every: int,
    model_processor: Any,
    torch: Any,
    batch_size: int = 1,
    loss_scheme: str = "uniform",
    eos_weight: float = 1.0,
    tail_tokens: int = 0,
    tail_weight: float = 1.0,
    eos_token_id: int | None = None,
) -> dict[str, Any]:
    loss_config = b11.validate_loss_config(
        loss_scheme,
        eos_weight=eos_weight,
        tail_tokens=tail_tokens,
        tail_weight=tail_weight,
    )
    order = list(range(len(examples)))
    rng = random.Random(seed)
    metrics_path = run_dir / "logs" / "training_metrics.jsonl"
    if metrics_path.exists():
        metrics_path.unlink()
    started = time.perf_counter()
    total_tokens = 0
    total_target_tokens = 0
    checkpoint_reports: list[dict[str, Any]] = []
    peak_memory: dict[str, int | None] = {
        "allocated": None,
        "reserved": None,
        "peak_allocated": 0,
        "peak_reserved": 0,
    }
    peak_allocated_batch: dict[str, Any] | None = None
    peak_reserved_batch: dict[str, Any] | None = None
    model.train()
    if hasattr(model, "config"):
        model.config.use_cache = False
    for step in range(1, steps + 1):
        if not order:
            raise ValueError("训练数据为空")
        if (step - 1) % len(order) == 0:
            rng.shuffle(order)
        batch = [examples[order[((step - 1) * batch_size + offset) % len(order)]] for offset in range(batch_size)]
        device = next(model.parameters()).device
        input_ids = torch.nn.utils.rnn.pad_sequence(
            [torch.tensor(item["input_ids"], dtype=torch.long) for item in batch],
            batch_first=True, padding_value=0,
        ).to(device)
        labels = torch.nn.utils.rnn.pad_sequence(
            [torch.tensor(item["labels"], dtype=torch.long) for item in batch],
            batch_first=True, padding_value=-100,
        ).to(device)
        attention_mask = torch.zeros_like(input_ids)
        for row_index, item in enumerate(batch):
            attention_mask[row_index, :len(item["input_ids"])] = 1
        if input_ids.shape != labels.shape:
            raise RuntimeError("缓存 token 形状异常：input_ids/labels 不一致")
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        optimizer.zero_grad(set_to_none=True)
        with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
            if loss_scheme == "uniform":
                # 保持历史 runner 的默认路径和模型内置 CE 完全一致。
                outputs = model(
                    input_ids=input_ids,
                    attention_mask=attention_mask,
                    labels=labels,
                    use_cache=False,
                )
                loss = outputs.loss
                loss_stats = {
                    "scheme": "uniform",
                    "normalization": "model_builtin_mean_ce",
                    "valid_target_tokens": int(labels.ne(-100).sum().detach().cpu()),
                }
            else:
                outputs = model(
                    input_ids=input_ids,
                    attention_mask=attention_mask,
                    labels=None,
                    use_cache=False,
                )
                logits = getattr(outputs, "logits", None)
                if logits is None:
                    raise RuntimeError("加权 loss 路径需要模型输出 logits")
                loss, loss_stats = b11.weighted_causal_lm_loss(
                    logits,
                    labels,
                    eos_token_id=eos_token_id,
                    scheme=loss_scheme,
                    eos_weight=loss_config["eos_weight"],
                    tail_tokens=loss_config["tail_tokens"],
                    tail_weight=loss_config["tail_weight"],
                )
        if not bool(torch.isfinite(loss.detach()).item()):
            raise FloatingPointError(f"step {step} loss 非有限：{float(loss.detach().float().cpu())}")
        loss.backward()
        grads = [parameter.grad for parameter in model.parameters() if parameter.requires_grad and parameter.grad is not None]
        if not grads or not all(bool(torch.isfinite(grad).all().item()) for grad in grads):
            raise FloatingPointError(f"step {step} 梯度无效：count={len(grads)}")
        grad_norm = float(torch.nn.utils.clip_grad_norm_(
            [parameter for parameter in model.parameters() if parameter.requires_grad], 1.0
        ).detach().float().cpu())
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
        elapsed = time.perf_counter() - started
        total_tokens += sum(item["full_tokens"] for item in batch)
        total_target_tokens += sum(item["assistant_target_tokens"] for item in batch)
        memory = p3.cuda_memory(torch)
        peak_memory["allocated"] = memory.get("allocated")
        peak_memory["reserved"] = memory.get("reserved")
        peak_memory["peak_allocated"] = max(
            int(peak_memory["peak_allocated"] or 0), int(memory.get("peak_allocated") or 0)
        )
        peak_memory["peak_reserved"] = max(
            int(peak_memory["peak_reserved"] or 0), int(memory.get("peak_reserved") or 0)
        )
        batch_observation = {
            "step": step,
            "sample_ids": [item["id"] for item in batch],
            "full_tokens": sum(item["full_tokens"] for item in batch),
            "assistant_target_tokens": sum(item["assistant_target_tokens"] for item in batch),
            "batch_size": batch_size,
            "memory": memory,
        }
        if peak_allocated_batch is None or int(memory.get("peak_allocated") or 0) > int(
            peak_allocated_batch["memory"].get("peak_allocated") or 0
        ):
            peak_allocated_batch = batch_observation
        if peak_reserved_batch is None or int(memory.get("peak_reserved") or 0) > int(
            peak_reserved_batch["memory"].get("peak_reserved") or 0
        ):
            peak_reserved_batch = batch_observation
        metric = {
            "step": step,
            "sample_ids": [item["id"] for item in batch],
            "full_tokens": sum(item["full_tokens"] for item in batch),
            "assistant_target_tokens": sum(item["assistant_target_tokens"] for item in batch),
            "batch_size": batch_size,
            "loss": float(loss.detach().float().cpu()),
            "loss_weighting": {
                key: value
                for key, value in loss_stats.items()
                if key != "rows"
            },
            "gradient_tensor_count": len(grads),
            "gradient_norm_clipped": grad_norm,
            "elapsed_seconds": elapsed,
            "tokens_per_second": total_tokens / elapsed if elapsed else None,
            "memory": memory,
        }
        append_jsonl(metrics_path, metric)
        if checkpoint_every > 0 and step % checkpoint_every == 0 and step < steps:
            checkpoint_reports.append(_save_checkpoint(model, model_processor, optimizer, run_dir, step, torch))
    elapsed = time.perf_counter() - started
    return {
        "status": "PASS",
        "steps": steps,
        "samples": len(examples),
        "batch_size": batch_size,
        "loss": loss_config,
        "total_tokens": total_tokens,
        "total_assistant_target_tokens": total_target_tokens,
        "elapsed_seconds": elapsed,
        "tokens_per_second": total_tokens / elapsed if elapsed else None,
        "assistant_target_tokens_per_second": total_target_tokens / elapsed if elapsed else None,
        "metrics_path": str(metrics_path),
        "peak_memory": peak_memory,
        "peak_allocated_batch": peak_allocated_batch,
        "peak_reserved_batch": peak_reserved_batch,
        "checkpoint_reports": checkpoint_reports,
    }


def assistant_generation_prefix(tokenizer: Any, messages: list[dict[str, Any]]) -> str:
    """返回 generation prompt 已写入的 assistant 内容前缀。

    当前 runner 只支持已由 checkpoint 门确认的 Qwen3.5/Qwopus 模板。该模板会把
    ``<think>\n`` 放入 prompt；模型生成的 token 从思考正文开始。离线评分需要完整
    assistant 消息，因此必须把这段前缀补回，但不能把角色控制 token 混入正文。
    """

    rendered = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
    )
    if not isinstance(rendered, str):
        raise RuntimeError("chat template 的文本渲染结果不是字符串")
    marker = "<|im_start|>assistant\n"
    marker_index = rendered.rfind(marker)
    if marker_index < 0:
        raise RuntimeError("Qwen3.5 generation prompt 缺少 assistant 起始标记")
    prefix = rendered[marker_index + len(marker) :]
    if "<|im_start|>" in prefix or "<|im_end|>" in prefix:
        raise RuntimeError("generation prompt 的 assistant 内容前缀含消息控制标记")
    return prefix


def eval_prompt_tokens(
    tokenizer: Any, messages: list[dict[str, Any]], *, prefix_mode: str = "template",
) -> tuple[list[int], str]:
    """默认保留模板路径；独立实验可预填训练所用的空思考块。"""
    prefix = assistant_generation_prefix(tokenizer, messages)
    if prefix_mode == "template":
        return p3.tokenizer_ids(tokenizer, messages, add_generation_prompt=True), prefix
    if prefix_mode != "train-empty-think":
        raise ValueError(f"未知评测前缀模式：{prefix_mode}")
    if prefix != "<think>\n":
        raise RuntimeError("空思考实验只支持已确认的 Qwopus 开思考模板")
    rendered = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    suffix = "\n</think>\n\n"
    # 对整个前缀重新分词，不拼 token 列表，避免跨文本边界的 BPE 合并差异。
    ids = tokenizer.encode(rendered + suffix, add_special_tokens=False)
    return [int(value) for value in ids], prefix + suffix


def generate_eval(
    model: Any,
    tokenizer: Any,
    rows: list[dict[str, Any]],
    args: argparse.Namespace,
    run_dir: Path,
    torch: Any,
    *,
    output_name: str,
    sentinel_mode: bool = False,
    sentinel_min_short_chars: int = 840,
) -> dict[str, Any]:
    sampling = build_eval_sampling_config(
        getattr(args, "temperature", EVAL_TEMPERATURE_MIN),
        getattr(args, "top_p", EVAL_TOP_P_MAX),
    )
    output_path = run_dir / "eval" / output_name
    sentinel_scores_path = run_dir / "eval" / "sentinel_scores.jsonl"
    if output_path.exists():
        output_path.unlink()
    if sentinel_scores_path.exists():
        sentinel_scores_path.unlink()
    started = time.perf_counter()
    results: list[dict[str, Any]] = []
    batch_observations: list[dict[str, Any]] = []
    peak_allocated_request: dict[str, Any] | None = None
    peak_reserved_request: dict[str, Any] | None = None
    model.eval()
    tokenizer_eos = getattr(tokenizer, "eos_token_id", None)
    model_eos = getattr(getattr(model, "generation_config", None), "eos_token_id", None)
    eos_ids: set[int] = set()
    for value in (tokenizer_eos, model_eos):
        if isinstance(value, (list, tuple, set)):
            eos_ids.update(int(item) for item in value if item is not None)
        elif value is not None:
            eos_ids.add(int(value))
    if not eos_ids:
        raise RuntimeError("评测 tokenizer/model 没有 eos_token_id，拒绝生成")
    if isinstance(tokenizer_eos, (list, tuple, set)):
        tokenizer_eos_ids = [int(item) for item in tokenizer_eos if item is not None]
        pad_token_id = min(tokenizer_eos_ids) if tokenizer_eos_ids else min(eos_ids)
    elif tokenizer_eos is not None:
        pad_token_id = int(tokenizer_eos)
    else:
        pad_token_id = min(eos_ids)

    requests: list[dict[str, Any]] = []
    for row in rows:
        task_id = str(row.get("task_id") or row.get("id"))
        messages = row["messages"]
        prompt_messages = messages[:-1] if messages and messages[-1].get("role") == "assistant" else messages
        prefix_mode = getattr(args, "eval_prefix_mode", "template")
        prompt_ids, assistant_prefix = eval_prompt_tokens(
            tokenizer, prompt_messages, prefix_mode=prefix_mode,
        )
        if len(prompt_ids) > args.eval_max_seq_length:
            raise ValueError(f"评测 {task_id} prompt 超过 eval_max_seq_length，拒绝截断")
        context_remaining = args.eval_max_seq_length - len(prompt_ids)
        if min(args.eval_max_new_tokens, context_remaining) <= 0:
            raise RuntimeError(f"评测 {task_id} 没有可用 generation context")
        requests.append({
            "task_id": task_id,
            "task": row,
            "prompt_ids": prompt_ids,
            "assistant_prefix": assistant_prefix,
            "context_remaining": context_remaining,
            "measurement": request_metadata(row, getattr(args, "seed", 3407), prompt_messages, {
                **sampling, "top_k": getattr(args, "top_k", 40), "min_p": getattr(args, "min_p", 0.05),
                "repetition_penalty": 1.0,
                "presence_penalty": "unsupported_by_hf", "frequency_penalty": "unsupported_by_hf",
                "dry_multiplier": "unsupported_by_hf",
            }),
            "eval_prefix_mode": prefix_mode,
        })

    requested_batch_size = int(getattr(args, "eval_batch_size", 1))
    if requested_batch_size <= 0:
        raise ValueError("eval_batch_size 必须为正")
    if sentinel_mode and requested_batch_size != 1:
        raise ValueError("B11 哨兵必须使用串行 batch 1")
    device = next(model.parameters()).device
    sentinel_stop: dict[str, Any] | None = None
    for batch_start in range(0, len(requests), requested_batch_size):
        batch_index = len(batch_observations)
        batch = requests[batch_start : batch_start + requested_batch_size]
        padded_prompt_tokens = max(len(item["prompt_ids"]) for item in batch)
        effective_max_new_tokens = min(
            int(args.eval_max_new_tokens),
            int(args.eval_max_seq_length) - padded_prompt_tokens,
        )
        if effective_max_new_tokens <= 0:
            raise RuntimeError(f"评测 batch {batch_index} 没有可用 generation context")

        padded_ids: list[list[int]] = []
        attention_masks: list[list[int]] = []
        for item in batch:
            left_padding = padded_prompt_tokens - len(item["prompt_ids"])
            padded_ids.append(([pad_token_id] * left_padding) + item["prompt_ids"])
            attention_masks.append(([0] * left_padding) + ([1] * len(item["prompt_ids"])))
        input_ids = torch.tensor(padded_ids, dtype=torch.long, device=device)
        attention_mask = torch.tensor(attention_masks, dtype=torch.long, device=device)
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        batch_started = time.perf_counter()
        print(json.dumps({"event": "generation_started", "task_ids": [item["task_id"] for item in batch],
                          "prompt_tokens": padded_prompt_tokens, "max_new_tokens": effective_max_new_tokens}), flush=True)
        generation_kwargs = {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
            "max_new_tokens": effective_max_new_tokens,
            "do_sample": sampling["do_sample"],
            "use_cache": True,
            "pad_token_id": pad_token_id,
            "repetition_penalty": 1.0,
        }
        if sampling["do_sample"]:
            generation_kwargs.update(
                {
                    "temperature": sampling["temperature"],
                    "top_p": sampling["top_p"],
                    "top_k": getattr(args, "top_k", 40),
                    "min_p": getattr(args, "min_p", 0.05),
                }
            )
        # 串行质量评测逐题重置；批量仅作吞吐诊断，不承诺逐行抽样等价。
        actual_seed = (batch[0]["measurement"]["actual_seed"] if len(batch) == 1 else
                       int(digest_json([item["measurement"]["actual_seed"] for item in batch])[:8], 16) % (2**31))
        set_seed(actual_seed, torch)
        timing_streamer = EvalTimingStreamer() if getattr(args, "performance_probe", False) else None
        if timing_streamer is not None:
            generation_kwargs["streamer"] = timing_streamer
        try:
            with torch.inference_mode():
                output_ids = model.generate(**generation_kwargs)
        except Exception as exc:
            for item in batch:
                append_jsonl(output_path, {
                    "task_id": item["task_id"], **item["measurement"], "actual_seed": actual_seed,
                    "stop_source": "request_error", "finish_reason": "error", "content": "",
                    "model_path": str(getattr(args, "model", "unknown")),
                    "adapter_path": str(getattr(args, "adapter", None)),
                    "eval_prefix_mode": item["eval_prefix_mode"],
                    "error": {"type": type(exc).__name__, "message": str(exc)},
                })
            raise
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        batch_elapsed = time.perf_counter() - batch_started
        memory = p3.cuda_memory(torch)
        if (
            output_ids.ndim != 2
            or output_ids.shape[0] != len(batch)
            or output_ids.shape[1] < input_ids.shape[1]
        ):
            raise RuntimeError(
                f"评测 batch {batch_index} generate 返回形状异常：{tuple(output_ids.shape)}"
            )

        batch_completion_tokens = 0
        for row_index, item in enumerate(batch):
            task_id = item["task_id"]
            prompt_ids = item["prompt_ids"]
            raw_generated_ids = output_ids[row_index, input_ids.shape[1]:].detach().cpu().tolist()
            if len(raw_generated_ids) > effective_max_new_tokens:
                raise RuntimeError(
                    f"评测 {task_id} 生成超过有效上限："
                    f"{len(raw_generated_ids)}>{effective_max_new_tokens}"
                )
            first_eos_index = next(
                (index for index, token_id in enumerate(raw_generated_ids) if int(token_id) in eos_ids),
                None,
            )
            if first_eos_index is not None:
                generated_ids = raw_generated_ids[: first_eos_index + 1]
                finish_reason = "stop"
                generation_limit_hit = False
                finish_reason_source = "first_eos"
            else:
                generated_ids = raw_generated_ids
                generation_limit_hit = len(raw_generated_ids) >= effective_max_new_tokens
                finish_reason = "length" if generation_limit_hit else "unknown"
                finish_reason_source = (
                    "generation_limit" if generation_limit_hit else "model_returned_without_eos"
                )
            prompt_plus_completion_tokens = len(prompt_ids) + len(generated_ids)
            if prompt_plus_completion_tokens > args.eval_max_seq_length:
                raise RuntimeError(f"评测 {task_id} prompt+generation 超过 eval_max_seq_length")
            raw_continuation = tokenizer.decode(generated_ids, skip_special_tokens=True)
            # generate() 只返回 generation prompt 之后的 token。Qwopus 模板把
            # ``<think>\n`` 放在 generation prompt 内；若不补回，保存结果会只有
            # ``</think>``，与 llama.cpp/OpenAI 风格的完整 assistant content 不同。
            content = item["assistant_prefix"] + raw_continuation
            result = {
                **item["measurement"],
                "actual_seed": actual_seed,
                "model_path": str(getattr(args, "model", "unknown")),
                "adapter_path": str(getattr(args, "adapter", None)),
                "prompt_token_ids_sha256": digest_json(prompt_ids),
                "template_sha256": digest_json(getattr(tokenizer, "chat_template", None)),
                "stop_source": "natural_eos" if first_eos_index is not None else ("length_cap" if generation_limit_hit else "unknown"),
                "task_id": task_id,
                "batch_index": batch_index,
                "batch_size": len(batch),
                "prompt_tokens": len(prompt_ids),
                "padded_prompt_tokens": padded_prompt_tokens,
                "completion_tokens": len(generated_ids),
                "raw_completion_tokens": len(raw_generated_ids),
                "prompt_plus_completion_tokens": prompt_plus_completion_tokens,
                "context_remaining_tokens": item["context_remaining"],
                "requested_max_new_tokens": args.eval_max_new_tokens,
                "effective_max_new_tokens": effective_max_new_tokens,
                "generation_limit_hit": generation_limit_hit,
                "eos_token_found": first_eos_index is not None,
                "eos_index": first_eos_index,
                "finish_reason_source": finish_reason_source,
                "finish_reason": finish_reason,
                "generated_chars": len(content),
                "raw_continuation_chars": len(raw_continuation),
                "assistant_prefix": item["assistant_prefix"],
                "eval_prefix_mode": item["eval_prefix_mode"],
                "memory": memory,
                "generation_elapsed_seconds": batch_elapsed,
                "first_token_seconds": timing_streamer.first_token_seconds if timing_streamer else None,
                "performance_probe": timing_streamer is not None,
                "content": content,
                "raw_continuation": raw_continuation,
            }
            sentinel_score = None
            if sentinel_mode:
                benchmark_root = str(PROJECT_ROOT / "benchmark")
                if benchmark_root not in sys.path:
                    sys.path.insert(0, benchmark_root)
                from independent_eval.b11_sentinel import score_sentinel

                sentinel_score = score_sentinel(
                    item["task"],
                    result,
                    max_seq_length=args.eval_max_seq_length,
                    short_min_chars=sentinel_min_short_chars,
                )
                result["sentinel"] = sentinel_score
            append_jsonl(output_path, result)
            if sentinel_score is not None:
                append_jsonl(sentinel_scores_path, sentinel_score)
            results.append({
                key: value
                for key, value in result.items()
                if key not in {"content", "raw_continuation"}
            })
            batch_completion_tokens += len(generated_ids)
            if sentinel_score is not None and sentinel_score["status"] != "PASS":
                sentinel_stop = sentinel_score
                break

        request_observation = {
            "batch_index": batch_index,
            "task_ids": [item["task_id"] for item in batch],
            "batch_size": len(batch),
            "padded_prompt_tokens": padded_prompt_tokens,
            "effective_max_new_tokens": effective_max_new_tokens,
            "elapsed_seconds": batch_elapsed,
            "completion_tokens": batch_completion_tokens,
            "completion_tokens_per_second": (
                batch_completion_tokens / batch_elapsed if batch_elapsed else None
            ),
            "memory": memory,
        }
        batch_observations.append(request_observation)
        append_jsonl(run_dir / "eval" / "request_observations.jsonl", request_observation)
        print(json.dumps({"event": "generation_finished", **request_observation}), flush=True)
        if peak_allocated_request is None or int(memory.get("peak_allocated") or 0) > int(
            peak_allocated_request["memory"].get("peak_allocated") or 0
        ):
            peak_allocated_request = request_observation
        if peak_reserved_request is None or int(memory.get("peak_reserved") or 0) > int(
            peak_reserved_request["memory"].get("peak_reserved") or 0
        ):
            peak_reserved_request = request_observation
        if sentinel_stop is not None:
            break
    elapsed = time.perf_counter() - started
    completion_tokens = sum(item["completion_tokens"] for item in results)
    round_peak_allocated = max(
        (int((item.get("memory") or {}).get("peak_allocated") or 0) for item in results),
        default=0,
    )
    round_peak_reserved = max(
        (int((item.get("memory") or {}).get("peak_reserved") or 0) for item in results),
        default=0,
    )
    return {
        "status": "EARLY_STOP" if sentinel_stop is not None else "PASS",
        "task_count": len(results),
        "elapsed_seconds": elapsed,
        "completion_tokens": completion_tokens,
        "completion_tokens_per_second": completion_tokens / elapsed if elapsed else None,
        "generation_limit_hits": sum(bool(item["generation_limit_hit"]) for item in results),
        "effective_max_new_tokens_min": min((item["effective_max_new_tokens"] for item in results), default=None),
        "effective_max_new_tokens_max": max((item["effective_max_new_tokens"] for item in results), default=None),
        "requested_inference_batch_size": requested_batch_size,
        "effective_inference_batch_size": min(requested_batch_size, len(requests)),
        "inference_concurrency": min(requested_batch_size, len(requests)),
        "quality_comparison_authorized": requested_batch_size == 1 and not getattr(args, "performance_probe", False),
        "quality_equivalence_status": (
            "performance_probe_not_quality" if getattr(args, "performance_probe", False) else "serial_authoritative"
            if requested_batch_size == 1
            else "unverified_for_batched_generation"
        ),
        "padding_side": "left",
        "pad_token_id": pad_token_id,
        "round_peak_memory": {
            "peak_allocated": round_peak_allocated,
            "peak_reserved": round_peak_reserved,
        },
        "peak_allocated_request": peak_allocated_request,
        "peak_reserved_request": peak_reserved_request,
        "batches": batch_observations,
        "generations_path": str(output_path),
        "results": results,
        "stopped_early": bool(sentinel_stop),
        "stop_reason": sentinel_stop,
        "sentinel_mode": sentinel_mode,
        "sentinel_scores_path": str(sentinel_scores_path) if sentinel_mode else None,
        "sampling": sampling,
        "note": (
            "仅保存原始生成和确定性 token/字符计数；文学 judge 需另行按盲评协议执行。"
            "batch>1 当前只用于性能探针，未通过与串行逐题等价性验证，不得用于模型晋级。"
        ),
    }


def run_evaluate(args: argparse.Namespace) -> int:
    """独立评测基座或一个 LoRA checkpoint，不触发训练。"""

    started = time.perf_counter()
    run_dir = _path(args.run_dir)
    prepare_run_dir(run_dir, allow_existing=args.allow_existing)
    model_dir = _path(args.model)
    eval_data = _path(args.eval_data)
    adapter = _path(args.adapter) if args.adapter else None
    weight_dtype = getattr(args, "eval_weight_dtype", "int8")
    if not model_dir.is_dir():
        raise FileNotFoundError(f"HF checkpoint 不存在：{model_dir}")
    if not eval_data.is_file():
        raise FileNotFoundError(f"eval-data 不存在：{eval_data}")
    if args.run_role == "baseline" and adapter is not None:
        raise ValueError("baseline 评测不得加载 adapter")
    if args.run_role == "sft" and adapter is None:
        raise ValueError("sft 评测必须提供 --adapter")

    eval_rows = load_rows(eval_data)
    eval_summary = validate_eval_rows(eval_rows, [])
    copied_eval = _copy_input(eval_data, run_dir, eval_data.name)
    config = {
        "runner_version": EVAL_RUNNER_VERSION,
        "run_role": args.run_role,
        "model": str(model_dir),
        "adapter": str(adapter) if adapter else None,
        "eval_data": str(eval_data),
        "copied_eval_data": str(copied_eval),
        "run_dir": str(run_dir),
        "eval_max_seq_length": int(args.eval_max_seq_length),
        "eval_max_new_tokens": int(args.eval_max_new_tokens),
        "eval_batch_size": int(args.eval_batch_size),
        "eval_attention_backend": args.eval_attention_backend,
        "sampling": build_eval_sampling_config(args.temperature, args.top_p),
        "sentinel_mode": bool(args.sentinel_mode),
        "sentinel_min_short_chars": int(args.sentinel_min_short_chars),
        "seed": int(args.seed),
        "load_in_8bit": weight_dtype == "int8",
        "load_in_4bit": False,
        "eval_weight_dtype": weight_dtype,
        "performance_probe": bool(getattr(args, "performance_probe", False)),
        "eval_prefix_mode": getattr(args, "eval_prefix_mode", "template"),
        "compute_dtype": "bfloat16",
        "inference_concurrency": int(args.eval_batch_size),
        "training_performed": False,
    }
    write_json(run_dir / "run_config.json", config)
    report: dict[str, Any] = {
        "status": "FAIL",
        "started_at": utc_now(),
        "config": config,
        "eval": eval_summary,
        "input_hashes": {
            "eval_data": sha256_file(copied_eval),
            "adapter_tree": sha256_tree(adapter) if adapter else None,
        },
        "model_loaded": False,
        "training_performed": False,
    }
    model = None
    try:
        # BitsAndBytes 会在每层、每个生成 token 重复报告同一条输入类型转换警告，
        # 长文本评测会因此产生数 GB 无效日志；数值路径和其他告警不受影响。
        logging.getLogger("bitsandbytes.autograd._functions").setLevel(logging.ERROR)
        report["cache_environment"] = configure_offline_environment(run_dir)
        checkpoint = p3.checkpoint_manifest(model_dir)
        report["checkpoint_manifest"] = checkpoint
        if checkpoint["required_missing"] or checkpoint["model_type"] != "qwen3_5":
            raise RuntimeError(f"HF checkpoint 不符合要求：{checkpoint}")
        runtime = p3.import_runtime()
        report["environment"] = runtime
        if not runtime["cuda"]["available"] or runtime["cuda"]["device_count"] != 1:
            raise RuntimeError(f"CUDA 设备门失败：{runtime['cuda']}")
        write_json(run_dir / "environment.json", runtime)

        import torch

        set_seed(args.seed, torch)
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        model, processor, load_details = p3.load_model(
            model_dir, args.eval_max_seq_length, load_in_16bit=weight_dtype == "bf16")
        report["model_loaded"] = True
        report["model_load"] = load_details
        _assert_cuda_devices(model, load_details)
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        report["memory_after_base_load"] = p3.cuda_memory(torch)
        if adapter is not None:
            model, adapter_details = _load_eval_adapter(model, adapter)
            report["adapter"] = adapter_details
            if torch.cuda.is_available():
                torch.cuda.synchronize()
            report["memory_after_adapter_load"] = p3.cuda_memory(torch)

        report["attention_backend"] = install_eval_attention_backend(args.eval_attention_backend, torch)
        if callable(getattr(model, "for_inference", None)):
            model.for_inference()
        report["inference_runtime"] = eval_runtime_snapshot(model)
        write_json(run_dir / "inference_runtime.json", report["inference_runtime"])

        report["generation"] = generate_eval(
            model,
            processor.tokenizer,
            eval_rows,
            args,
            run_dir,
            torch,
            output_name=f"{args.run_role}_generations.jsonl",
            sentinel_mode=args.sentinel_mode,
            sentinel_min_short_chars=args.sentinel_min_short_chars,
        )
        if (
            args.eval_attention_backend == "efficient-expanded-gqa"
            and report["attention_backend"]["engaged_prefill_calls"] <= 0
        ):
            raise RuntimeError("请求了 efficient-expanded-gqa，但评测中没有命中任何 GQA prefill")
        generation_status = (report.get("generation") or {}).get("status")
        if generation_status not in {"PASS", "EARLY_STOP"}:
            raise RuntimeError(f"评测生成状态异常：{generation_status!r}")
        report["status"] = generation_status
    except Exception as exc:
        report["error"] = p3.exception_record(exc)
        if type(exc).__name__ in {"OutOfMemoryError", "CUDAOutOfMemoryError"} or "out of memory" in str(exc).lower():
            report["status"] = "OOM"
    finally:
        if model is not None:
            del model
        try:
            import torch

            if torch.cuda.is_available():
                report["final_memory"] = p3.cuda_memory(torch)
                torch.cuda.empty_cache()
        except Exception:
            pass
        report["finished_at"] = utc_now()
        report["elapsed_seconds"] = time.perf_counter() - started
        write_json(run_dir / "eval_report.json", report)
    print(json.dumps({"status": report["status"], "run_dir": str(run_dir), "error": report.get("error")}, ensure_ascii=False, indent=2))
    return 0 if report["status"] in {"PASS", "EARLY_STOP"} else 1


def run_execute(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    run_dir = _path(args.run_dir)
    prepare_run_dir(run_dir, allow_existing=args.allow_existing)
    data = _path(args.data)
    commissions = _path(args.commissions)
    model_dir = _path(args.model)
    eval_data = _path(args.eval_data) if args.eval_data else None
    if not data.is_file() or not commissions.is_file():
        raise FileNotFoundError("data 与 commissions 必须存在")
    if not model_dir.is_dir():
        raise FileNotFoundError(f"HF checkpoint 不存在：{model_dir}")
    train_rows = load_rows(data)
    commission_rows = load_rows(commissions)
    train_summary = validate_train_rows(train_rows, commission_rows, label_recipe=args.label_recipe)
    eval_rows: list[dict[str, Any]] = []
    eval_summary: dict[str, Any] = {"status": "NOT_RUN"}
    if eval_data:
        eval_rows = load_rows(eval_data)
        eval_summary = {"status": "PASS", **validate_eval_rows(eval_rows, train_rows)}
    copied_data = _copy_input(data, run_dir, data.name)
    copied_commissions = _copy_input(commissions, run_dir, commissions.name)
    copied_soft_ids = _copy_input(_path(args.context_soft_ids), run_dir, "length-policy.json") if args.context_soft_ids else None
    copied_eval = _copy_input(eval_data, run_dir, eval_data.name) if eval_data else None
    config = build_config(args)
    config["copied_inputs"] = {
        "data": str(copied_data),
        "commissions": str(copied_commissions),
        "context_soft_ids": str(copied_soft_ids) if copied_soft_ids else None,
        "eval_data": str(copied_eval) if copied_eval else None,
    }
    write_run_header(run_dir, config, status="EXECUTING")
    report: dict[str, Any] = {
        "status": "FAIL",
        "started_at": utc_now(),
        "config": config,
        "data": train_summary,
        "eval": eval_summary,
        "input_hashes": {
            "data": sha256_file(copied_data),
            "commissions": sha256_file(copied_commissions),
            "context_soft_ids": sha256_file(copied_soft_ids) if copied_soft_ids else None,
            "eval_data": sha256_file(copied_eval) if copied_eval else None,
        },
        "accepted_written": False,
        "model_loaded": False,
    }
    model = None
    try:
        report["cache_environment"] = configure_offline_environment(run_dir)
        audit = p3.run_data_audit(copied_data, copied_commissions, run_dir, label_recipe=LABEL_RECIPE,
                                  context_soft_ids=copied_soft_ids)
        report["data_audit"] = audit
        if audit["status"] != "PASS":
            raise RuntimeError(f"数据审计失败：{audit}")
        checkpoint = p3.checkpoint_manifest(model_dir)
        report["checkpoint_manifest"] = checkpoint
        if checkpoint["required_missing"] or checkpoint["model_type"] != "qwen3_5":
            raise RuntimeError(f"HF checkpoint 不符合要求：{checkpoint}")

        runtime = p3.import_runtime()
        report["environment"] = runtime
        if not runtime["cuda"]["available"] or runtime["cuda"]["device_count"] != 1:
            raise RuntimeError(f"CUDA 设备门失败：{runtime['cuda']}")
        write_json(run_dir / "environment.json", runtime)

        import torch
        from transformers import AutoProcessor

        set_seed(args.seed, torch)
        processor = AutoProcessor.from_pretrained(str(model_dir), local_files_only=True)
        examples, tokenization = tokenize_examples(processor.tokenizer, train_rows, args.max_seq_length)
        report["tokenization"] = tokenization
        write_json(run_dir / "tokenization_manifest.json", tokenization)
        effective_steps = args.steps if args.steps > 0 else len(examples) * args.epochs
        report["effective_steps"] = effective_steps
        report["effective_epochs"] = effective_steps / len(examples) if examples else None

        model, loaded_processor, load_details = p3.load_model(model_dir, args.max_seq_length)
        report["model_loaded"] = True
        report["model_load"] = load_details
        _assert_cuda_devices(model, load_details)
        if eval_rows:
            report["baseline_eval"] = generate_eval(
                model,
                loaded_processor.tokenizer,
                eval_rows,
                args,
                run_dir,
                torch,
                output_name="baseline_generations.jsonl",
            )
        if args.resume_adapter:
            model, lora_details = _resume_lora(model, _path(args.resume_adapter))
        else:
            model, lora_details = p3.inject_lora(model, args.max_seq_length, seed=args.seed)
        report["lora"] = lora_details
        if lora_details.get("status") != "PASS":
            raise RuntimeError(f"LoRA 门失败：{lora_details}")
        if (lora_details.get("gradient_checkpointing") or {}).get("smart_gradient_offload_active"):
            raise RuntimeError("LoRA 阶段检测到 smart gradient offload")
        optimizer = _make_optimizer(model, args.learning_rate)
        if args.resume_state:
            state_path = _path(args.resume_state)
            state = torch.load(state_path, map_location="cpu", weights_only=False)
            optimizer.load_state_dict(state["optimizer"])
            report["resume_state"] = {"path": str(state_path), "step": state.get("step"), "sha256": sha256_file(state_path)}

        report["training"] = train_examples(
            model,
            loaded_processor.tokenizer,
            examples,
            optimizer,
            steps=effective_steps,
            seed=args.seed,
            run_dir=run_dir,
            checkpoint_every=args.checkpoint_every,
            model_processor=loaded_processor,
            torch=torch,
            batch_size=args.batch_size,
            loss_scheme=args.loss_scheme,
            eos_weight=args.eos_weight,
            tail_tokens=args.tail_tokens,
            tail_weight=args.tail_weight,
            eos_token_id=getattr(loaded_processor.tokenizer, "eos_token_id", None),
        )
        report["adapter_save"] = _save_checkpoint(model, loaded_processor, optimizer, run_dir, -1, torch)
        if eval_rows:
            report["sft_eval"] = generate_eval(
                model,
                loaded_processor.tokenizer,
                eval_rows,
                args,
                run_dir,
                torch,
                output_name="sft_generations.jsonl",
            )
            report["eval"] = {
                "status": "PASS",
                "baseline": report["baseline_eval"],
                "sft": report["sft_eval"],
            }
        else:
            report["eval"] = {"status": "NOT_RUN", "note": "未提供 --eval-data；未发明文学 judge。"}
        del model
        model = None
        torch.cuda.empty_cache()
        reload_result = p3.run_child(
            "--reload-only",
            model_dir,
            run_dir / "checkpoints" / "adapter",
            run_dir,
            args.max_seq_length,
            label_recipe=LABEL_RECIPE,
        )
        if args.skip_merge:
            merge_result = {
                "status": "SKIPPED",
                "reason": "本轮先用 adapter 独立评测；达到晋级门后再支付 BF16 merge/Q8 成本。",
            }
        else:
            merge_result = p3.run_child(
                "--merge-only",
                model_dir,
                run_dir / "checkpoints" / "adapter",
                run_dir,
                args.max_seq_length,
                label_recipe=LABEL_RECIPE,
            )
        report["reload"] = reload_result
        report["merge"] = merge_result
        report["artifacts"] = {
            "adapter_tree_sha256": sha256_tree(run_dir / "checkpoints" / "adapter"),
            "merged_tree_sha256": sha256_tree(run_dir / "checkpoints" / "merged") if (run_dir / "checkpoints" / "merged").is_dir() else None,
        }
        if reload_result["status"] != "PASS":
            raise RuntimeError("adapter 独立重载/生成失败")
        if not args.skip_merge and merge_result["status"] != "PASS":
            raise RuntimeError("BF16 merge 失败")
        report["status"] = "PASS"
    except Exception as exc:  # 保留完整证据后再返回失败
        report["error"] = p3.exception_record(exc)
        if type(exc).__name__ in {"OutOfMemoryError", "CUDAOutOfMemoryError"} or "out of memory" in str(exc).lower():
            report["status"] = "OOM"
    finally:
        if model is not None:
            del model
        try:
            import torch

            if torch.cuda.is_available():
                report["final_memory"] = p3.cuda_memory(torch)
                torch.cuda.empty_cache()
        except Exception:
            pass
        report["finished_at"] = utc_now()
        report["elapsed_seconds"] = time.perf_counter() - started
        write_json(run_dir / "artifacts.json", report)
        write_json(run_dir / "training_report.json", report)
        write_json(run_dir / "config.json", config)
    print(json.dumps({"status": report["status"], "run_dir": str(run_dir), "error": report.get("error")}, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SparkPen 正式多样本 BitsAndBytes INT8 LoRA SFT runner")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("prelaunch", "launch"):
        current = sub.add_parser(command)
        current.add_argument("--data", type=Path, required=True)
        current.add_argument("--commissions", type=Path, required=True)
        current.add_argument("--context-soft-ids", type=Path, default=None,
                             help="执行者冻结的新批次软篇幅ID清单；历史回放策略不变。")
        current.add_argument("--model", type=Path, required=True)
        current.add_argument("--eval-data", type=Path, default=None)
        current.add_argument("--run-dir", type=Path, required=True)
        current.add_argument("--max-seq-length", type=int, required=True)
        current.add_argument("--eval-max-seq-length", type=int, default=65536)
        current.add_argument("--batch-size", type=int, default=1)
        current.add_argument("--steps", type=int, default=DEFAULT_STEPS, help="训练步数；默认 2 epoch 的 56 steps")
        current.add_argument("--epochs", type=int, default=DEFAULT_EPOCHS, help="训练 epoch 计划，写入运行 manifest")
        current.add_argument("--seed", type=int, default=3407)
        current.add_argument("--learning-rate", type=float, default=1e-4)
        current.add_argument("--checkpoint-every", type=int, default=DEFAULT_CHECKPOINT_EVERY)
        current.add_argument("--eval-max-new-tokens", type=int, default=DEFAULT_EVAL_MAX_NEW_TOKENS)
        current.add_argument("--eval-batch-size", type=int, default=1)
        current.add_argument("--label-recipe", choices=(LABEL_RECIPE,), default=LABEL_RECIPE)
        current.add_argument(
            "--loss-scheme",
            choices=LOSS_SCHEMES,
            default="uniform",
            help="默认 uniform；eos/tail 仅用于显式的 B11 加权 loss 实验",
        )
        current.add_argument("--eos-weight", type=float, default=1.0)
        current.add_argument("--tail-tokens", type=int, default=0)
        current.add_argument("--tail-weight", type=float, default=1.0)
        current.add_argument("--resume-adapter", type=Path, default=None)
        current.add_argument("--resume-state", type=Path, default=None)
        current.add_argument(
            "--skip-merge",
            action="store_true",
            help="训练后仍独立重载 adapter，但暂不导出 BF16 merged 整模",
        )
        current.add_argument("--allow-existing", action="store_true")
        current.add_argument("--run-data-audit", action="store_true", default=True)
        current.add_argument("--execute", action="store_true", help="仅 launch 支持；没有此旗标永远只做 dry-run")
    evaluate = sub.add_parser("evaluate", help="独立评测基座或一个 LoRA checkpoint；不训练")
    evaluate.add_argument("--model", type=Path, required=True)
    evaluate.add_argument("--adapter", type=Path, default=None)
    evaluate.add_argument("--eval-data", type=Path, required=True)
    evaluate.add_argument("--run-dir", type=Path, required=True)
    evaluate.add_argument("--run-role", choices=("baseline", "sft"), required=True)
    evaluate.add_argument("--eval-max-seq-length", type=int, default=65536)
    evaluate.add_argument("--eval-max-new-tokens", type=int, default=DEFAULT_EVAL_MAX_NEW_TOKENS)
    evaluate.add_argument("--eval-batch-size", type=int, default=1)
    evaluate.add_argument("--eval-attention-backend", choices=EVAL_ATTENTION_BACKENDS, default="auto")
    evaluate.add_argument("--eval-weight-dtype", choices=("int8", "bf16"), default="int8",
                          help="独立推理权重精度；默认保持 INT8，BF16 不改变训练配方")
    evaluate.add_argument("--performance-probe", action="store_true",
                          help="启用首 token 计时 streamer；仅吞吐诊断，不用于文学质量结论")
    evaluate.add_argument("--eval-prefix-mode", choices=("template", "train-empty-think"),
                          default="template", help="独立推理边界实验；默认保持原模板思考模式")
    evaluate.add_argument(
        "--temperature",
        type=float,
        default=EVAL_TEMPERATURE_MIN,
        help="评测 temperature；0 保持 greedy，正值启用采样（范围 [0, 2]）",
    )
    evaluate.add_argument(
        "--top-p",
        type=float,
        default=EVAL_TOP_P_MAX,
        help="采样评测的 nucleus top-p（范围 (0, 1]；greedy 时只记录不透传）",
    )
    evaluate.add_argument(
        "--sentinel-mode",
        action="store_true",
        help="逐题调用正式离线验证器；首个 B11 哨兵失败后停止生成",
    )
    evaluate.add_argument("--sentinel-min-short-chars", type=int, default=840)
    evaluate.add_argument("--seed", type=int, default=3407)
    evaluate.add_argument("--top-k", type=int, default=40)
    evaluate.add_argument("--min-p", type=float, default=0.05)
    evaluate.add_argument("--allow-existing", action="store_true")
    evaluate.add_argument("--execute", action="store_true", help="必须显式提供，防止误加载模型")
    args = parser.parse_args(argv)
    if args.command == "evaluate":
        if (
            args.eval_max_seq_length <= 0
            or args.eval_max_new_tokens <= 0
            or args.eval_batch_size <= 0
            or args.sentinel_min_short_chars <= 0
            or args.seed < 0
        ):
            parser.error("eval-max-seq-length/eval-max-new-tokens/eval-batch-size/sentinel-min-short-chars 必须为正，seed 不得为负")
        try:
            build_eval_sampling_config(args.temperature, args.top_p)
        except ValueError as exc:
            parser.error(str(exc))
        if not args.execute:
            parser.error("evaluate 会加载模型；必须显式使用 --execute")
    else:
        if args.max_seq_length <= 0 or args.eval_max_seq_length <= 0 or args.batch_size <= 0 or args.eval_batch_size <= 0 or args.steps < 0 or args.epochs <= 0 or args.seed < 0 or args.eval_max_new_tokens <= 0:
            parser.error("max-seq-length/eval-max-seq-length/eval-max-new-tokens/eval-batch-size/epochs 必须为正，steps/seed 不得为负")
        if args.checkpoint_every < 0:
            parser.error("checkpoint-every 不得为负")
        try:
            b11.validate_loss_config(
                args.loss_scheme,
                eos_weight=args.eos_weight,
                tail_tokens=args.tail_tokens,
                tail_weight=args.tail_weight,
            )
        except ValueError as exc:
            parser.error(str(exc))
        if args.command == "prelaunch" and args.execute:
            parser.error("prelaunch 永远是 dry-run；请在 launch 上显式使用 --execute")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.command == "evaluate":
        return run_evaluate(args)
    if args.command == "prelaunch" or not args.execute:
        return run_prelaunch(args)
    return run_execute(args)


if __name__ == "__main__":
    raise SystemExit(main())
