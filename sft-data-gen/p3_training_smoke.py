"""SparkPen P3 本地训练生命周期烟雾测试。

本脚本只验证训练工程链路，不判断文学质量，也不向 accepted 写入任何记录。
默认使用本地 Qwen3.5 HF 检查点的 BitsAndBytes INT8 LoRA；GGUF 不参与训练。
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any


# 以 SparkPen 子项目自身为根，避免云端只复制 `!spark-pen` 后仍依赖主仓库父目录。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PROJECT_ROOT.parent
SFT_DATA_ROOT = PROJECT_ROOT / "sft-data-gen"
DEFAULT_DATA = PROJECT_ROOT / "sft-data-gen" / "workspace" / "candidates" / "p2_medium_long_v1_20260910.jsonl"
DEFAULT_COMMISSIONS = PROJECT_ROOT / "sft-data-gen" / "workspace" / "manifests" / "commissions_p2_medium_long_v1_20260910.jsonl"
DEFAULT_MODEL = Path(r"D:\unsloth-workspace\models\qwopus-v3")
DEFAULT_RUN_ROOT = Path(r"D:\unsloth-workspace\runs")

LABEL_RECIPES = ("legacy", "final_only_v1")
_FINAL_ONLY_LABELS: Any | None = None


def validate_label_recipe(label_recipe: str) -> str:
    """验证显式训练配方，禁止从样本字段隐式切换。"""

    normalized = str(label_recipe or "").strip()
    if normalized not in LABEL_RECIPES:
        raise ValueError(f"未知 label_recipe：{label_recipe!r}；可选值：{LABEL_RECIPES}")
    return normalized


def _load_final_only_labels() -> Any:
    """加载既有 final-only 标注器，避免在训练烟雾脚本复制 mask 逻辑。"""

    global _FINAL_ONLY_LABELS
    if _FINAL_ONLY_LABELS is not None:
        return _FINAL_ONLY_LABELS
    path = SFT_DATA_ROOT / "final_only_labels.py"
    spec = importlib.util.spec_from_file_location("sparkpen_final_only_labels_for_p3", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 final_only 标注器：{path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _FINAL_ONLY_LABELS = module
    return module

SMOKE_IDS = [
    "p2_novel_001",
    "p2_novel_004",
    "p2_novel_008",
    "p2_novel_014",
    "p2_script_001",
    "p2_script_004",
    "p2_script_008",
    "p2_script_014",
]

QUALIFICATION_IDS = {
    "p2_script_001": "expanded_script_short",
    "p2_script_014": "standard_script",
    "p2_script_008": "expanded_script",
    "p2_novel_008": "expanded_novel",
}

TARGET_MODULE_SUFFIXES = [
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
    "out_proj",
    "in_proj_qkv",
    "in_proj_z",
    "in_proj_b",
    "in_proj_a",
]

# 资格测试需要明确排除 Unsloth 的 smart gradient checkpointing，避免把
# CPU pinned buffer 带来的可运行性误记为纯显存资格。
QUALIFICATION_GRADIENT_CHECKPOINTING = True


def set_offline_environment() -> None:
    """把模型、编译和 Triton 缓存移出仓库，并禁止隐式联网。"""

    values = {
        "UNSLOTH_COMPILE_LOCATION": r"D:\unsloth-workspace\cache\compiled",
        "HF_HOME": r"D:\unsloth-workspace\cache\huggingface",
        "HF_HUB_CACHE": r"D:\unsloth-workspace\cache\huggingface\hub",
        "TORCH_HOME": r"D:\unsloth-workspace\cache\torch",
        "TRITON_CACHE_DIR": r"D:\unsloth-workspace\cache\triton",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "UNSLOTH_COMPILE_DISABLE": "1",
    }
    for key, value in values.items():
        os.environ.setdefault(key, value)


def now_stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def sha256_file(path: Path, *, enabled: bool = True) -> str | None:
    if not enabled:
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(8 * 1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=json_default) + "\n", encoding="utf-8")


def json_default(value: Any) -> Any:
    """把第三方配置中的集合、路径和标量转换为可追溯 JSON。"""

    if isinstance(value, (set, frozenset)):
        return sorted(value, key=str)
    if isinstance(value, Path):
        return str(value)
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    if hasattr(value, "tolist"):
        try:
            return value.tolist()
        except Exception:
            pass
    return str(value)


def write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


def exception_record(exc: BaseException) -> dict[str, str]:
    return {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}


def import_runtime() -> dict[str, Any]:
    """以 Unsloth 优先顺序导入运行时，避免补丁顺序漂移。"""

    import unsloth  # noqa: F401
    import bitsandbytes
    import peft
    import torch
    import transformers
    import trl

    cuda = {
        "available": bool(torch.cuda.is_available()),
        "device_count": int(torch.cuda.device_count()),
        "device_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "total_bytes": int(torch.cuda.get_device_properties(0).total_memory) if torch.cuda.is_available() else None,
        "free_bytes": int(torch.cuda.mem_get_info(0)[0]) if torch.cuda.is_available() else None,
    }
    return {
        "torch": torch.__version__,
        "torch_cuda": torch.version.cuda,
        "transformers": transformers.__version__,
        "trl": trl.__version__,
        "peft": peft.__version__,
        "bitsandbytes": getattr(bitsandbytes, "__version__", "unknown"),
        "unsloth": getattr(unsloth, "__version__", "unknown"),
        "cuda": cuda,
        "python": sys.executable,
        "platform": sys.platform,
    }


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSONL 第 {line_number} 行无法解析: {exc}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"JSONL 第 {line_number} 行不是对象")
        rows.append(value)
    return rows


def _safe_sample_id(sample_id: str) -> str:
    normalized = str(sample_id or "").strip()
    if not normalized:
        raise ValueError("sample_id 不能为空")
    if any(char in normalized for char in ("\\", "/")) or any(ord(char) < 32 for char in normalized):
        raise ValueError(f"sample_id 含非法路径字符：{sample_id!r}")
    return normalized


def _unique_row_by_id(rows: list[dict[str, Any]], sample_id: str, source_name: str) -> dict[str, Any]:
    matches = [row for row in rows if str(row.get("id") or "").strip() == sample_id]
    if len(matches) != 1:
        raise ValueError(
            f"显式 sample_id 在 {source_name} 中必须唯一匹配，实际匹配 {len(matches)} 条：{sample_id}"
        )
    return matches[0]


def _select_explicit_sample(
    data_path: Path,
    commissions_path: Path,
    sample_id: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    normalized = _safe_sample_id(sample_id)
    data_row = _unique_row_by_id(load_jsonl(data_path), normalized, "data")
    commission_row = _unique_row_by_id(load_jsonl(commissions_path), normalized, "commission")
    return data_row, commission_row


def isolate_samples(
    data_path: Path,
    run_dir: Path,
    *,
    commissions_path: Path | None = None,
    sample_id: str | None = None,
) -> tuple[Path, list[dict[str, Any]], dict[str, Any]]:
    source_rows = load_jsonl(data_path)
    if sample_id is not None:
        if commissions_path is None:
            raise ValueError("显式 sample_id 必须同时提供 commissions 文件")
        selected_row, commission_row = _select_explicit_sample(data_path, commissions_path, sample_id)
        selected = [selected_row]
        selected_ids = [_safe_sample_id(sample_id)]
        selection_policy = "explicit_single_sample_id_unique_in_data_and_commission"
        target_stem = f"p3_sample_{selected_ids[0]}"
        commission_source = str(commissions_path)
        commission_source_sha256 = sha256_file(commissions_path)
        commission_manifest = {
            "id": commission_row.get("id"),
            "target_chars": commission_row.get("target_chars"),
            "mode": commission_row.get("mode"),
            "length_tier": commission_row.get("length_tier"),
        }
    else:
        by_id: dict[str, dict[str, Any]] = {}
        for row in source_rows:
            row_id = str(row.get("id") or "").strip()
            if row_id in SMOKE_IDS:
                if row_id in by_id:
                    raise ValueError(f"P3 固定样本 ID 重复：{row_id}")
                by_id[row_id] = row
        missing = [item for item in SMOKE_IDS if item not in by_id]
        if missing:
            raise ValueError(f"P3 固定样本缺失: {missing}")
        selected = [by_id[item] for item in SMOKE_IDS]
        selected_ids = list(SMOKE_IDS)
        selection_policy = "fixed_balanced_8; four novel and four script; expanded and standard tiers"
        target_stem = "p3_smoke_samples"
        commission_source = None
        commission_source_sha256 = None
        commission_manifest = None

    target_path = run_dir / "data" / f"{target_stem}.jsonl"
    target_path.parent.mkdir(parents=True, exist_ok=True)
    source_hash = sha256_file(data_path)
    lines = [json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in selected]
    target_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    rows_manifest = []
    for row, line in zip(selected, lines):
        messages = row.get("messages") or []
        assistant = next((item for item in reversed(messages) if item.get("role") == "assistant"), {})
        rows_manifest.append(
            {
                "id": row.get("id"),
                "workspace_mode": row.get("workspace_mode"),
                "length_tier": (row.get("length_spec") or {}).get("tier"),
                "declared_actual_chars": (row.get("length_spec") or {}).get("actual"),
                "source_line_sha256": sha256_bytes(line.encode("utf-8")),
                "isolated_line_sha256": sha256_bytes(line.encode("utf-8")),
                "assistant_content_sha256": sha256_bytes(str(assistant.get("content") or "").encode("utf-8")),
                "tool_count": sum(len(item.get("tool_calls") or []) for item in messages if item.get("role") == "assistant"),
                "source_kind": (row.get("provenance") or {}).get("source_kind"),
            }
        )
    manifest = {
        "source_jsonl": str(data_path),
        "source_jsonl_sha256": source_hash,
        "isolated_jsonl": str(target_path),
        "isolated_jsonl_sha256": sha256_file(target_path),
        "selection_policy": selection_policy,
        "selected_ids": selected_ids,
        "rows": rows_manifest,
        "sample_id": selected_ids[0] if sample_id is not None else None,
        "commission_source": commission_source,
        "commission_source_sha256": commission_source_sha256,
        "commission": commission_manifest,
        "accepted_written": False,
    }
    return target_path, selected, manifest


def isolate_qualification_sample(
    data_path: Path,
    commissions_path: Path,
    run_dir: Path,
    sample_id: str,
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """按显式 ID 隔离单条候选，并要求 data/commission 各唯一命中。"""

    normalized = _safe_sample_id(sample_id)
    row, commission = _select_explicit_sample(data_path, commissions_path, normalized)
    line = json.dumps(row, ensure_ascii=False, separators=(",", ":"))
    target_path = run_dir / "data" / f"qualification_{normalized}.jsonl"
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(line + "\n", encoding="utf-8")
    messages = row.get("messages") or []
    assistant = next((item for item in reversed(messages) if item.get("role") == "assistant"), {})
    body = str(assistant.get("content") or "")
    manifest = {
        "source_jsonl": str(data_path),
        "source_jsonl_sha256": sha256_file(data_path),
        "isolated_jsonl": str(target_path),
        "isolated_jsonl_sha256": sha256_file(target_path),
        "selection_policy": "explicit_single_sample_id_unique_in_data_and_commission_full_sequence_no_truncation",
        "sample_id": normalized,
        "qualification_id": normalized,
        "qualification_tier": commission.get("length_tier") or QUALIFICATION_IDS.get(normalized) or "explicit_sample_id",
        "commission_source": str(commissions_path),
        "commission_source_sha256": sha256_file(commissions_path),
        "commission": {
            "id": commission.get("id"),
            "target_chars": commission.get("target_chars"),
            "mode": commission.get("mode"),
            "length_tier": commission.get("length_tier"),
        },
        "assistant_content_chars": len(body),
        "source_line_sha256": sha256_bytes(line.encode("utf-8")),
        "isolated_line_sha256": sha256_bytes(line.encode("utf-8")),
        "accepted_written": False,
    }
    return target_path, row, manifest


def tokenizer_ids(tokenizer: Any, messages: list[dict[str, Any]], *, add_generation_prompt: bool) -> list[int]:
    result = tokenizer.apply_chat_template(
        messages,
        tokenize=True,
        add_generation_prompt=add_generation_prompt,
        return_dict=True,
    )
    ids = result["input_ids"] if isinstance(result, dict) else result.input_ids
    if hasattr(ids, "tolist"):
        ids = ids.tolist()
    if ids and isinstance(ids[0], list):
        ids = ids[0]
    return [int(value) for value in ids]


def assistant_labels(
    tokenizer: Any,
    messages: list[dict[str, Any]],
    *,
    label_recipe: str = "legacy",
) -> tuple[list[int], list[int], int]:
    label_recipe = validate_label_recipe(label_recipe)
    if label_recipe == "final_only_v1":
        labels_module = _load_final_only_labels()
        full_ids, labels, _stats = labels_module.final_only_v1_labels(tokenizer, messages)
        supervised_indices = [index for index, value in enumerate(labels) if value != -100]
        if not supervised_indices:
            raise ValueError("final_only_v1 没有任何监督 token")
        # 下游报告仍以 prompt_tokens 表示“首个监督 token 之前的忽略区”；真实
        # conception 从 assistant 内部开始，不能再用单独 prompt 渲染猜边界。
        return full_ids, labels, supervised_indices[0]

    if not messages or messages[-1].get("role") != "assistant":
        raise ValueError("训练样本最后一条消息必须是 assistant")
    prompt_ids = tokenizer_ids(tokenizer, messages[:-1], add_generation_prompt=True)
    full_ids = tokenizer_ids(tokenizer, messages, add_generation_prompt=False)
    if full_ids[: len(prompt_ids)] != prompt_ids:
        raise ValueError("chat template 的 prompt 不是完整消息的前缀，无法构造无歧义 assistant mask")
    labels = [-100] * len(prompt_ids) + full_ids[len(prompt_ids) :]
    return full_ids, labels, len(prompt_ids)


def minimal_probe_messages(*, label_recipe: str = "legacy") -> list[dict[str, str]]:
    """最小探针只验证工程，不代表文学数据或质量正例。"""

    label_recipe = validate_label_recipe(label_recipe)
    assistant_content = (
        "<conception>保持一句话。</conception>\n\n雨停了。"
        if label_recipe == "final_only_v1"
        else "<think>规划一句简短句子。</think>\n\n<conception>保持一句话。</conception>\n\n雨停了。"
    )
    return [
        {"role": "system", "content": "你是 SparkPen 训练生命周期探针，只验证格式和梯度。"},
        {"role": "user", "content": "请输出一句简短的中文句子。"},
        {
            "role": "assistant",
            "content": assistant_content,
        },
    ]


def template_audit(
    tokenizer: Any,
    rows: list[dict[str, Any]],
    max_seq_length: int,
    *,
    label_recipe: str = "legacy",
) -> dict[str, Any]:
    label_recipe = validate_label_recipe(label_recipe)
    sample_results = []
    failures: list[str] = []
    for row in rows:
        try:
            full_ids, labels, prompt_len = assistant_labels(
                tokenizer,
                row["messages"],
                label_recipe=label_recipe,
            )
            target = labels[prompt_len:]
            eos_id = getattr(tokenizer, "eos_token_id", None)
            sample_results.append(
                {
                    "id": row.get("id"),
                    "label_recipe": label_recipe,
                    "full_tokens": len(full_ids),
                    "prompt_tokens": prompt_len,
                    "assistant_target_tokens": sum(value != -100 for value in labels),
                    "prompt_all_ignored": all(value == -100 for value in labels[:prompt_len]),
                    "assistant_target_nonempty": bool(target),
                    "eos_in_assistant_target": eos_id is not None and int(eos_id) in target,
                    "fits_max_seq_length": len(full_ids) <= max_seq_length,
                    "truncation": "none",
                }
            )
            if any(value != -100 for value in labels[:prompt_len]):
                failures.append(f"{row.get('id')}:prompt_label_leak")
            if not target:
                failures.append(f"{row.get('id')}:empty_assistant_target")
            if eos_id is None or int(eos_id) not in target:
                failures.append(f"{row.get('id')}:eos_not_supervised")
        except Exception as exc:
            failures.append(f"{row.get('id')}:template:{type(exc).__name__}:{exc}")
    probe = minimal_probe_messages(label_recipe=label_recipe)
    probe_full, probe_labels, probe_prompt_len = assistant_labels(
        tokenizer,
        probe,
        label_recipe=label_recipe,
    )
    probe_result = {
        "source": "explicit_minimal_non_quality_probe",
        "label_recipe": label_recipe,
        "full_tokens": len(probe_full),
        "prompt_tokens": probe_prompt_len,
        "assistant_target_tokens": sum(value != -100 for value in probe_labels),
        "prompt_all_ignored": all(value == -100 for value in probe_labels[:probe_prompt_len]),
        "assistant_target_nonempty": any(value != -100 for value in probe_labels),
        "eos_in_assistant_target": getattr(tokenizer, "eos_token_id", None) in probe_labels,
        "fits_max_seq_length": len(probe_full) <= max_seq_length,
        "messages": probe,
    }
    if not probe_result["fits_max_seq_length"]:
        failures.append("minimal_probe_exceeds_max_seq_length")
    return {
        "status": "PASS" if not failures else "FAIL",
        "label_recipe": label_recipe,
        "max_seq_length": max_seq_length,
        "samples": sample_results,
        "minimal_probe": probe_result,
        "failures": failures,
        "full_sample_over_budget_count": sum(not item["fits_max_seq_length"] for item in sample_results),
        "full_sample_lengths_are_not_silently_truncated": True,
    }


def checkpoint_manifest(model_dir: Path) -> dict[str, Any]:
    required = ["config.json", "model.safetensors.index.json", "tokenizer.json", "tokenizer_config.json"]
    missing = [name for name in required if not (model_dir / name).is_file()]
    files = []
    for path in sorted(model_dir.glob("*")):
        if path.is_file() and (path.suffix in {".json", ".jinja", ".safetensors"} or path.name == "processor_config.json"):
            files.append(
                {
                    "name": path.name,
                    "bytes": path.stat().st_size,
                    "sha256": sha256_file(path),
                }
            )
    config = json.loads((model_dir / "config.json").read_text(encoding="utf-8")) if not missing else {}
    return {
        "path": str(model_dir),
        "required_missing": missing,
        "architecture": config.get("architectures"),
        "model_type": config.get("model_type"),
        "torch_dtype": config.get("torch_dtype"),
        "model_name": config.get("model_name"),
        "files": files,
        "local_only": True,
        "gguf_used_for_training": False,
    }


def model_device_map(model: Any) -> dict[str, Any] | None:
    raw = getattr(model, "hf_device_map", None)
    if raw is None:
        return None
    return {str(key): str(value) for key, value in raw.items()}


def sanitize_config_value(value: Any) -> Any:
    """把配置树中的函数等不可序列化值替换为可追溯文本。"""

    if callable(value):
        return f"<callable:{getattr(value, '__qualname__', type(value).__name__)}>"
    if isinstance(value, dict):
        return {key: sanitize_config_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [sanitize_config_value(item) for item in value]
    if isinstance(value, tuple):
        return [sanitize_config_value(item) for item in value]
    return value


def sanitize_config_object(config: Any) -> None:
    """递归清理 Qwen3.5/Unsloth 配置实例中的函数字段。"""

    visited: set[int] = set()

    def visit(value: Any) -> Any:
        if id(value) in visited:
            return value
        if callable(value):
            return f"<callable:{getattr(value, '__qualname__', type(value).__name__)}>"
        if isinstance(value, dict):
            visited.add(id(value))
            for key, item in list(value.items()):
                value[key] = visit(item)
            return value
        if isinstance(value, list):
            visited.add(id(value))
            for index, item in enumerate(value):
                value[index] = visit(item)
            return value
        if hasattr(value, "__dict__") and not isinstance(value, (str, bytes, Path)):
            visited.add(id(value))
            for key, item in list(vars(value).items()):
                if callable(item):
                    setattr(value, key, f"<callable:{getattr(item, '__qualname__', type(item).__name__)}>")
                else:
                    setattr(value, key, visit(item))
        return value

    visit(config)


def cuda_memory(torch: Any) -> dict[str, int | None]:
    if not torch.cuda.is_available():
        return {"allocated": None, "reserved": None, "peak_allocated": None, "peak_reserved": None}
    return {
        "allocated": int(torch.cuda.memory_allocated()),
        "reserved": int(torch.cuda.memory_reserved()),
        "peak_allocated": int(torch.cuda.max_memory_allocated()),
        "peak_reserved": int(torch.cuda.max_memory_reserved()),
    }


def gradient_checkpointing_runtime(torch: Any) -> dict[str, Any]:
    """记录当前 checkpoint 实现，区分标准 GC 与 Unsloth smart offload。"""

    import transformers.modeling_utils as modeling_utils

    torch_checkpoint = getattr(torch.utils, "checkpoint", None)
    checkpoint_function = getattr(torch_checkpoint, "CheckpointFunction", None)
    checkpoint = getattr(torch_checkpoint, "checkpoint", None)
    transformers_checkpoint = getattr(modeling_utils, "checkpoint", None)
    checkpoint_function_name = getattr(checkpoint_function, "__name__", type(checkpoint_function).__name__)
    checkpoint_name = getattr(checkpoint, "__name__", type(checkpoint).__name__)
    transformers_checkpoint_name = getattr(
        transformers_checkpoint,
        "__name__",
        type(transformers_checkpoint).__name__,
    )
    smart_active = (
        checkpoint_function_name == "UnslothCheckpointFunction"
        or checkpoint_name == "unsloth_checkpoint"
        or transformers_checkpoint_name == "unsloth_checkpoint"
    )
    return {
        "requested_mode": "standard",
        "effective_mode": "standard" if not smart_active else "unsloth_smart",
        "torch_checkpoint_function": checkpoint_function_name,
        "torch_checkpoint": checkpoint_name,
        "transformers_checkpoint": transformers_checkpoint_name,
        "smart_gradient_offload_expected": False,
        "smart_gradient_offload_active": smart_active,
    }


def load_model(
    model_dir: Path,
    max_seq_length: int,
    *,
    load_in_16bit: bool = False,
) -> tuple[Any, Any, dict[str, Any]]:
    import torch
    from unsloth import FastVisionModel

    load_in_8bit = not load_in_16bit
    model, processor = FastVisionModel.from_pretrained(
        model_name=str(model_dir),
        max_seq_length=max_seq_length,
        dtype=torch.bfloat16,
        load_in_8bit=load_in_8bit,
        load_in_4bit=False,
        load_in_16bit=load_in_16bit,
        full_finetuning=False,
        device_map={"": 0},
        trust_remote_code=False,
        local_files_only=True,
        use_exact_model_name=True,
        text_only=False,
        fast_inference=False,
        disable_log_stats=True,
        use_gradient_checkpointing=QUALIFICATION_GRADIENT_CHECKPOINTING,
    )
    device_map = model_device_map(model)
    bad_devices = []
    if device_map:
        for key, value in device_map.items():
            value_text = str(value).lower()
            if value_text not in {"0", "cuda:0"} and "cuda:0" not in value_text:
                bad_devices.append({"module": key, "device": value})
    details = {
        "class": type(model).__name__,
        "processor_class": type(processor).__name__,
        "tokenizer_class": type(processor.tokenizer).__name__,
        "device_map": device_map,
        "bad_devices": bad_devices,
        "load_in_8bit": load_in_8bit,
        "load_in_4bit": False,
        "load_in_16bit": load_in_16bit,
        "text_only": False,
        "compute_dtype": "bfloat16",
        "first_parameter_device": str(next(model.parameters()).device),
        "first_parameter_dtype": str(next(model.parameters()).dtype),
        "is_loaded_in_8bit": bool(getattr(model, "is_loaded_in_8bit", False)),
        "memory_after_load": cuda_memory(torch),
        "gradient_checkpointing": gradient_checkpointing_runtime(torch),
    }
    return model, processor, details


def verify_exportable_merged_checkpoint(merged_dir: Path) -> dict[str, Any]:
    """拒绝仍带 BitsAndBytes 量化状态、无法作为普通 HF 整模导出的假 merged。"""

    from safetensors import safe_open

    config_path = merged_dir / "config.json"
    if not config_path.is_file():
        raise RuntimeError(f"merged checkpoint 缺少 config.json：{merged_dir}")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    quantization = config.get("quantization_config")
    dtype_counts: dict[str, int] = {}
    nonfinite_values = 0
    tensor_count = 0
    for shard in sorted(merged_dir.glob("*.safetensors")):
        with safe_open(shard, framework="pt", device="cpu") as handle:
            for name in handle.keys():
                tensor = handle.get_tensor(name)
                dtype = str(tensor.dtype)
                dtype_counts[dtype] = dtype_counts.get(dtype, 0) + 1
                tensor_count += 1
                if tensor.is_floating_point():
                    nonfinite_values += int((~tensor.isfinite()).sum().item())
    if tensor_count == 0:
        raise RuntimeError(f"merged checkpoint 没有 safetensors 权重：{merged_dir}")
    quantized_tensor_count = sum(
        count for dtype, count in dtype_counts.items() if dtype in {"torch.int8", "torch.uint8"}
    )
    report = {
        "status": "PASS",
        "tensor_count": tensor_count,
        "dtype_counts": dict(sorted(dtype_counts.items())),
        "quantization_config_present": quantization is not None,
        "quantized_tensor_count": quantized_tensor_count,
        "nonfinite_values": nonfinite_values,
    }
    if quantization is not None or quantized_tensor_count or nonfinite_values:
        report["status"] = "FAIL"
        raise RuntimeError(f"merged checkpoint 不是可导出的普通有限浮点整模：{report}")
    return report


def preserve_frozen_mtp_tensors(source_model_dir: Path, merged_dir: Path) -> dict[str, Any]:
    """补回 Transformers 未实例化但 llama.cpp Qwen3.5 运行时必需的冻结 MTP 张量。"""

    from safetensors import safe_open
    from safetensors.torch import save_file

    source_index_path = source_model_dir / "model.safetensors.index.json"
    merged_index_path = merged_dir / "model.safetensors.index.json"
    if not source_index_path.is_file() or not merged_index_path.is_file():
        raise RuntimeError("Qwen3.5 MTP 保留要求 source/merged 都提供 model.safetensors.index.json")
    source_index = json.loads(source_index_path.read_text(encoding="utf-8"))
    merged_index = json.loads(merged_index_path.read_text(encoding="utf-8"))
    source_map = source_index.get("weight_map") or {}
    merged_map = merged_index.get("weight_map") or {}
    mtp_names = sorted(name for name in source_map if name.startswith("mtp."))
    if not mtp_names:
        raise RuntimeError(f"源模型不含 mtp.* 张量：{source_model_dir}")
    collisions = sorted(set(mtp_names) & set(merged_map))
    if collisions:
        raise RuntimeError(f"merged 已含 MTP，拒绝静默覆盖：{collisions[:4]}")

    tensors: dict[str, Any] = {}
    by_shard: dict[str, list[str]] = {}
    for name in mtp_names:
        by_shard.setdefault(str(source_map[name]), []).append(name)
    for shard_name, names in sorted(by_shard.items()):
        shard = source_model_dir / shard_name
        if not shard.is_file():
            raise RuntimeError(f"MTP 源分片不存在：{shard}")
        with safe_open(shard, framework="pt", device="cpu") as handle:
            for name in names:
                tensors[name] = handle.get_tensor(name)

    mtp_shard_name = "model-mtp.safetensors"
    mtp_shard = merged_dir / mtp_shard_name
    save_file(tensors, mtp_shard)
    for name in mtp_names:
        merged_map[name] = mtp_shard_name
    merged_index["weight_map"] = dict(sorted(merged_map.items()))
    metadata = merged_index.setdefault("metadata", {})
    added_bytes = sum(tensor.numel() * tensor.element_size() for tensor in tensors.values())
    metadata["total_size"] = int(metadata.get("total_size") or 0) + added_bytes
    merged_index_path.write_text(
        json.dumps(merged_index, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "status": "PASS",
        "tensor_count": len(mtp_names),
        "added_bytes": added_bytes,
        "shard": mtp_shard_name,
        "tensor_names": mtp_names,
        "source_index_sha256": sha256_file(source_index_path),
        "shard_sha256": sha256_file(mtp_shard),
    }


def inject_lora(model: Any, max_seq_length: int, *, seed: int = 3407) -> tuple[Any, dict[str, Any]]:
    import torch
    from unsloth import FastVisionModel

    visual_parameter_names = []
    for name, parameter in model.named_parameters():
        if ".visual." in name or name.startswith("visual."):
            parameter.requires_grad = False
            visual_parameter_names.append(name)

    linear_names = []
    for name, module in model.named_modules():
        if isinstance(module, torch.nn.Linear) or type(module).__name__ in {"Linear8bitLt", "Linear4bit"}:
            if ".visual." not in name and not name.startswith("visual."):
                linear_names.append(name)
    expected_targets = [name for name in linear_names if any(name.endswith(suffix) for suffix in TARGET_MODULE_SUFFIXES)]
    model = FastVisionModel.get_peft_model(
        model,
        r=16,
        target_modules=TARGET_MODULE_SUFFIXES,
        lora_alpha=16,
        lora_dropout=0.0,
        bias="none",
        use_gradient_checkpointing=QUALIFICATION_GRADIENT_CHECKPOINTING,
        random_state=seed,
        max_seq_length=max_seq_length,
    )
    adapter_modules = []
    for name, module in model.named_modules():
        if name.endswith(".lora_A"):
            adapter_modules.append(name[: -len(".lora_A")])
    unexpected_visual = [name for name in adapter_modules if ".visual." in name or name.startswith("visual.")]
    # PEFT 会在原模块名前追加 base_model.model 前缀，比较时使用路径后缀。
    unmatched = [name for name in expected_targets if not any(adapter.endswith(name) for adapter in adapter_modules)]
    trainable = [(name, parameter.numel()) for name, parameter in model.named_parameters() if parameter.requires_grad]
    vision_trainable = [name for name, parameter in model.named_parameters() if parameter.requires_grad and (".visual." in name or name.startswith("visual."))]
    config = getattr(model, "peft_config", {}).get("default")
    config_dict = config.to_dict() if config is not None and hasattr(config, "to_dict") else str(config)
    result = {
        "rank": 16,
        "seed": seed,
        "alpha": 16,
        "dropout": 0.0,
        "target_module_suffixes": TARGET_MODULE_SUFFIXES,
        "expected_text_linear_targets": len(expected_targets),
        "adapter_module_count": len(adapter_modules),
        "adapter_modules": adapter_modules,
        "unmatched_expected_targets": unmatched,
        "unexpected_visual_adapters": unexpected_visual,
        "trainable_parameter_count": sum(count for _, count in trainable),
        "trainable_tensor_count": len(trainable),
        "trainable_parameter_examples": trainable[:20],
        "visual_parameter_count": sum(parameter.numel() for name, parameter in model.named_parameters() if ".visual." in name or name.startswith("visual.")),
        "visual_parameter_name_count": len(visual_parameter_names),
        "visual_trainable_names": vision_trainable,
        "peft_config": config_dict,
        "gradient_checkpointing": gradient_checkpointing_runtime(torch),
        "status": "PASS" if trainable and not unexpected_visual and not vision_trainable and not unmatched else "FAIL",
    }
    return model, result


def run_probe_step(
    model: Any,
    tokenizer: Any,
    max_seq_length: int,
    *,
    label_recipe: str = "legacy",
) -> dict[str, Any]:
    import bitsandbytes as bnb
    import torch

    label_recipe = validate_label_recipe(label_recipe)
    messages = minimal_probe_messages(label_recipe=label_recipe)
    full_ids, labels, prompt_len = assistant_labels(
        tokenizer,
        messages,
        label_recipe=label_recipe,
    )
    if len(full_ids) > max_seq_length:
        raise ValueError(f"最小探针也超过 max_seq_length: {len(full_ids)}>{max_seq_length}")
    device = next(model.parameters()).device
    input_ids = torch.tensor([full_ids], dtype=torch.long, device=device)
    attention_mask = torch.ones_like(input_ids)
    label_tensor = torch.tensor([labels], dtype=torch.long, device=device)
    model.train()
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    trainable = [parameter for parameter in model.parameters() if parameter.requires_grad]
    optimizer = bnb.optim.AdamW8bit(trainable, lr=1e-4)
    before = [parameter.detach().float().clone() for parameter in trainable]
    with torch.autocast(device_type="cuda", dtype=torch.bfloat16, enabled=torch.cuda.is_available()):
        outputs = model(input_ids=input_ids, attention_mask=attention_mask, labels=label_tensor, use_cache=False)
        loss = outputs.loss
    loss_value = float(loss.detach().float().cpu())
    if not torch.isfinite(loss.detach()).item():
        raise FloatingPointError(f"loss 非有限: {loss_value}")
    loss.backward()
    grads = [parameter.grad for parameter in trainable if parameter.grad is not None]
    finite_grads = all(bool(torch.isfinite(grad).all().item()) for grad in grads)
    grad_norm = float(torch.sqrt(sum(torch.sum(grad.detach().float() ** 2) for grad in grads)).cpu()) if grads else None
    if not finite_grads or not grads:
        raise FloatingPointError(f"梯度无效: count={len(grads)}, finite={finite_grads}")
    optimizer.step()
    optimizer.zero_grad(set_to_none=True)
    deltas = [float((parameter.detach().float() - old).abs().max().cpu()) for parameter, old in zip(trainable, before)]
    changed = [value for value in deltas if value > 0.0 and value == value]
    result = {
        "status": "PASS" if changed else "FAIL",
        "label_recipe": label_recipe,
        "probe_tokens": len(full_ids),
        "prompt_tokens": prompt_len,
        "assistant_target_tokens": sum(value != -100 for value in labels),
        "loss": loss_value,
        "gradient_tensor_count": len(grads),
        "gradient_finite": finite_grads,
        "gradient_norm": grad_norm,
        "optimizer": "bitsandbytes.optim.AdamW8bit",
        "optimizer_step": True,
        "changed_adapter_tensor_count": len(changed),
        "max_adapter_delta": max(changed) if changed else 0.0,
        "memory": cuda_memory(torch),
    }
    return result


def run_full_sequence_step(
    model: Any,
    tokenizer: Any,
    row: dict[str, Any],
    max_seq_length: int,
    *,
    label_recipe: str = "legacy",
) -> dict[str, Any]:
    """对一条真实候选执行完整序列的前向、反向和单次优化更新。"""

    import bitsandbytes as bnb
    import torch

    label_recipe = validate_label_recipe(label_recipe)
    messages = row.get("messages") or []
    full_ids, labels, prompt_len = assistant_labels(
        tokenizer,
        messages,
        label_recipe=label_recipe,
    )
    if len(full_ids) > max_seq_length:
        raise ValueError(f"真实样本超过 max_seq_length，拒绝截断: {len(full_ids)}>{max_seq_length}")
    target_tokens = sum(value != -100 for value in labels)
    eos_id = getattr(tokenizer, "eos_token_id", None)
    eos_in_target = eos_id is not None and int(eos_id) in labels[prompt_len:]
    if not target_tokens or not eos_in_target:
        raise ValueError("真实样本 assistant target 为空或 EOS 未处于监督区域")

    device = next(model.parameters()).device
    input_ids = torch.tensor([full_ids], dtype=torch.long, device=device)
    attention_mask = torch.ones_like(input_ids)
    label_tensor = torch.tensor([labels], dtype=torch.long, device=device)
    model.train()
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    trainable = [parameter for parameter in model.parameters() if parameter.requires_grad]
    if not trainable:
        raise RuntimeError("没有可训练的 LoRA 参数")
    # 快照放在 CPU，避免为了比较更新量再次占用显存。
    before = [parameter.detach().float().cpu().clone() for parameter in trainable]
    optimizer = bnb.optim.AdamW8bit(trainable, lr=1e-4)
    with torch.autocast(device_type="cuda", dtype=torch.bfloat16, enabled=torch.cuda.is_available()):
        outputs = model(input_ids=input_ids, attention_mask=attention_mask, labels=label_tensor, use_cache=False)
        loss = outputs.loss
    loss_value = float(loss.detach().float().cpu())
    if not torch.isfinite(loss.detach()).item():
        raise FloatingPointError(f"loss 非有限: {loss_value}")
    loss.backward()
    grads = [parameter.grad for parameter in trainable if parameter.grad is not None]
    finite_grads = all(bool(torch.isfinite(grad).all().item()) for grad in grads)
    grad_norm = float(torch.sqrt(sum(torch.sum(grad.detach().float() ** 2) for grad in grads)).cpu()) if grads else None
    if not finite_grads or not grads:
        raise FloatingPointError(f"梯度无效: count={len(grads)}, finite={finite_grads}")
    optimizer.step()
    changed = 0
    max_delta = 0.0
    for parameter, old in zip(trainable, before):
        delta = float((parameter.detach().float().cpu() - old).abs().max())
        if delta > 0.0 and delta == delta:
            changed += 1
            max_delta = max(max_delta, delta)
    optimizer.zero_grad(set_to_none=True)
    return {
        "status": "PASS" if changed else "FAIL",
        "label_recipe": label_recipe,
        "sample_id": row.get("id"),
        "workspace_mode": row.get("workspace_mode"),
        "full_tokens": len(full_ids),
        "prompt_tokens": prompt_len,
        "assistant_target_tokens": target_tokens,
        "assistant_content_chars": len(str((messages[-1] or {}).get("content") or "")),
        "eos_in_assistant_target": eos_in_target,
        "truncation": "none",
        "loss": loss_value,
        "gradient_tensor_count": len(grads),
        "gradient_finite": finite_grads,
        "gradient_norm": grad_norm,
        "optimizer": "bitsandbytes.optim.AdamW8bit",
        "optimizer_step": True,
        "changed_adapter_tensor_count": changed,
        "max_adapter_delta": max_delta,
        "memory": cuda_memory(torch),
        "gradient_checkpointing": gradient_checkpointing_runtime(torch),
    }


def write_qualification_decision(run_dir: Path, report: dict[str, Any]) -> None:
    """写出长度资格结论，明确它不是正式 SFT 结果。"""

    status = report.get("status", "FAIL")
    sample_id = report.get("qualification_id", "unknown")
    checkpointing = report.get("gradient_checkpointing") or {}
    lines = [
        "# P3 生产长度资格测试",
        "",
        f"- 样本：`{sample_id}`",
        f"- 状态：**{status}**",
        f"- 完整序列 token：**{report.get('full_tokens', '未完成')}**",
        f"- `max_seq_length`：**{report.get('max_seq_length', '未完成')}**",
        f"- checkpoint：**{checkpointing.get('effective_mode', '未记录')}**；smart gradient offload：**{checkpointing.get('smart_gradient_offload_active', '未记录')}**",
        "",
        "本测试只验证单条真实候选在当前 INT8/BF16/LoRA 配置下能否完成完整序列的前向、反向和一次优化器更新。",
        "它不代表正式 SFT，不代表文学质量收益，也不授权写入 `workspace/accepted/`、扩大数据或启动 RL。",
        "测试拒绝静默截断；超过长度、显存不足、梯度无效或保存链路异常必须保留为失败证据。",
    ]
    if report.get("config", {}).get("full_lifecycle"):
        lines.extend(
            [
                "本次资格入口还要求 adapter 保存、独立进程重载/生成和合并导出全部通过。",
                f"- 保存：**{(report.get('adapter_save') or {}).get('status', '未完成')}**；重载：**{(report.get('reload') or {}).get('status', '未完成')}**；合并：**{(report.get('merge') or {}).get('status', '未完成')}**",
            ]
        )
    error = report.get("error") or {}
    error_text = str(error.get("message") or "").lower()
    if status == "OOM" or error.get("type") in {"OutOfMemoryError", "CUDAOutOfMemoryError"} or "out of memory" in error_text:
        lines.extend(["", "## 资源边界", "本档触发 CUDA 显存不足（OOM），更长档不得继续。"])
    write_text(run_dir / "qualification_report.md", "\n".join(lines) + "\n")


def qualification_only(args: argparse.Namespace) -> int:
    """独立执行一条完整真实样本的生产长度资格测试。"""

    set_offline_environment()
    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    for name in ("logs", "checkpoints", "eval", "data"):
        (run_dir / name).mkdir(parents=True, exist_ok=True)
    started = time.time()
    report: dict[str, Any] = {
        "mode": "production_length_qualification",
        "run_id": run_dir.name,
        "started_at": datetime.now().isoformat(),
        "qualification_id": args.sample_id,
        "sample_id": args.sample_id,
        "label_recipe": args.label_recipe,
        "model": str(args.model),
        "data": str(args.data),
        "commissions": str(args.commissions),
        "max_seq_length": args.max_seq_length,
        "config": {
            "load_in_8bit": True,
            "load_in_4bit": False,
            "compute_dtype": "bfloat16",
            "max_seq_length": args.max_seq_length,
            "batch_size": 1,
            "rank": 16,
            "gradient_checkpointing": "standard",
            "smart_gradient_offload_expected": False,
            "optimizer": "bitsandbytes.optim.AdamW8bit",
            "cpu_offload": False,
            "seed": 3407,
            "full_sequence": True,
            "full_lifecycle": True,
            "truncation": "forbidden",
            "label_recipe": args.label_recipe,
        },
        "status": "FAIL",
        "accepted_written": False,
        "service_8080": {"action": "not_stopped_by_script"},
    }
    write_text(
        run_dir / "RUN.md",
        f"# P3 生产长度资格测试\n\n运行目录：`{run_dir}`\n\n样本：`{args.sample_id}`\n\n标注配方：`{args.label_recipe}`\n\n本轮不写 accepted、不下载、不连接 AutoDL。\n",
    )
    model = None
    try:
        environment = import_runtime()
        report["environment"] = environment
        if not environment["cuda"]["available"]:
            raise RuntimeError("CUDA 不可用")
        checkpoint = checkpoint_manifest(Path(args.model))
        report["checkpoint"] = checkpoint
        if checkpoint["required_missing"] or checkpoint["model_type"] != "qwen3_5":
            raise RuntimeError(f"HF checkpoint 不符合要求: {checkpoint['required_missing']}")
        isolated_path, row, data_manifest = isolate_qualification_sample(
            Path(args.data),
            Path(args.commissions),
            run_dir,
            args.sample_id,
        )
        report["data_manifest"] = data_manifest
        data_manifest["label_recipe"] = args.label_recipe
        write_json(run_dir / "data_manifest.json", data_manifest)
        report["isolated_data"] = str(isolated_path)
        audit = run_data_audit(
            isolated_path,
            Path(args.commissions),
            run_dir,
            label_recipe=args.label_recipe,
        )
        report["data_audit"] = audit
        if audit["status"] != "PASS":
            raise RuntimeError(f"数据闸机失败: {audit}")
        from transformers import AutoProcessor

        processor = AutoProcessor.from_pretrained(str(args.model), local_files_only=True)
        full_ids, labels, prompt_len = assistant_labels(
            processor.tokenizer,
            row["messages"],
            label_recipe=args.label_recipe,
        )
        eos_id = getattr(processor.tokenizer, "eos_token_id", None)
        template = {
            "status": "PASS",
            "sample_id": args.sample_id,
            "label_recipe": args.label_recipe,
            "full_tokens": len(full_ids),
            "prompt_tokens": prompt_len,
            "assistant_target_tokens": sum(value != -100 for value in labels),
            "prompt_all_ignored": all(value == -100 for value in labels[:prompt_len]),
            "assistant_target_nonempty": any(value != -100 for value in labels[prompt_len:]),
            "eos_in_assistant_target": eos_id is not None and int(eos_id) in labels[prompt_len:],
            "fits_max_seq_length": len(full_ids) <= args.max_seq_length,
            "truncation": "none",
        }
        report["template_audit"] = template
        report["full_tokens"] = len(full_ids)
        report["prompt_tokens"] = prompt_len
        report["assistant_target_tokens"] = template["assistant_target_tokens"]
        if not template["fits_max_seq_length"]:
            raise ValueError(f"真实样本超过 max_seq_length，拒绝截断: {len(full_ids)}>{args.max_seq_length}")
        if not template["prompt_all_ignored"] or not template["assistant_target_nonempty"] or not template["eos_in_assistant_target"]:
            raise ValueError("chat template 的 assistant-only mask 或 EOS 监督不符合要求")
        model, loaded_processor, load_details = load_model(Path(args.model), args.max_seq_length)
        report["model_load"] = load_details
        if load_details["bad_devices"]:
            raise RuntimeError(f"模型出现非预期设备映射: {load_details['bad_devices']}")
        if load_details["gradient_checkpointing"]["smart_gradient_offload_active"]:
            raise RuntimeError("模型加载阶段仍检测到 Unsloth smart gradient offload")
        model, lora_details = inject_lora(model, args.max_seq_length, seed=results["config"]["seed"])
        report["lora"] = lora_details
        if lora_details["status"] != "PASS":
            raise RuntimeError("LoRA 覆盖或视觉冻结验收失败")
        if lora_details["gradient_checkpointing"]["smart_gradient_offload_active"]:
            raise RuntimeError("LoRA 注入阶段仍检测到 Unsloth smart gradient offload")
        step = run_full_sequence_step(
            model,
            loaded_processor.tokenizer,
            row,
            args.max_seq_length,
            label_recipe=args.label_recipe,
        )
        report["full_sequence_step"] = step
        report["gradient_checkpointing"] = step.get("gradient_checkpointing")
        if report["gradient_checkpointing"].get("smart_gradient_offload_active"):
            raise RuntimeError("检测到 Unsloth smart gradient offload，标准 checkpoint 资格测试不成立")
        if step["status"] != "PASS":
            raise RuntimeError("完整序列未产生有效 adapter 更新")
        adapter_dir = run_dir / "checkpoints" / "adapter"
        report["adapter_save"] = save_adapter(model, loaded_processor, adapter_dir)
        if report["adapter_save"]["status"] != "PASS":
            raise RuntimeError("完整序列 adapter 保存失败")
        del model
        model = None
        try:
            import torch

            torch.cuda.empty_cache()
        except Exception:
            pass
        reload_result = run_child(
            "--reload-only",
            Path(args.model),
            adapter_dir,
            run_dir,
            args.max_seq_length,
            label_recipe=args.label_recipe,
        )
        merge_result = run_child(
            "--merge-only",
            Path(args.model),
            adapter_dir,
            run_dir,
            args.max_seq_length,
            label_recipe=args.label_recipe,
        )
        report["reload"] = reload_result
        report["merge"] = merge_result
        report["lifecycle_gates"] = {
            "forward_backward_optimizer": step["status"],
            "adapter_save": report["adapter_save"]["status"],
            "reload_and_generation": reload_result["status"],
            "merge_export": merge_result["status"],
        }
        if reload_result["status"] != "PASS" or merge_result["status"] != "PASS":
            raise RuntimeError("完整序列 adapter 重载或合并失败")
        report["status"] = "PASS"
    except Exception as exc:
        report["error"] = exception_record(exc)
        error_text = str(exc).lower()
        if type(exc).__name__ in {"OutOfMemoryError", "CUDAOutOfMemoryError"} or "out of memory" in error_text:
            report["status"] = "OOM"
    finally:
        if model is not None:
            del model
        try:
            import torch

            torch.cuda.empty_cache()
        except Exception:
            pass
        report["finished_at"] = datetime.now().isoformat()
        report["elapsed_seconds"] = time.time() - started
        report["accepted_written"] = False
        write_json(run_dir / "environment.json", report.get("environment", {}))
        write_json(run_dir / "checkpoint_manifest.json", report.get("checkpoint", {}))
        write_json(run_dir / "data_manifest.json", report.get("data_manifest", {}))
        write_json(run_dir / "length_feasibility.json", report.get("template_audit", {}))
        write_json(run_dir / "qualification_report.json", report)
        write_json(run_dir / "artifacts.json", report)
        write_qualification_decision(run_dir, report)
    return 0 if report["status"] == "PASS" else 1


def run_data_audit(
    data_path: Path,
    commissions: Path,
    run_dir: Path,
    *,
    label_recipe: str = "legacy",
    context_soft_ids: Path | None = None,
) -> dict[str, Any]:
    label_recipe = validate_label_recipe(label_recipe)
    audit_script = PROJECT_ROOT / "sft-data-gen" / "data_audit.py"
    output_path = run_dir / "logs" / "data_audit.jsonl"
    command = [
        sys.executable,
        str(audit_script),
        str(data_path),
        "--commissions",
        str(commissions),
        "--label-recipe",
        label_recipe,
        "-o",
        str(output_path),
    ]
    if context_soft_ids is not None:
        command.extend(["--context-soft-ids", str(context_soft_ids)])
    result = subprocess.run(command, cwd=str(PROJECT_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    write_text(run_dir / "logs" / "data_audit.stdout.log", result.stdout)
    write_text(run_dir / "logs" / "data_audit.stderr.log", result.stderr)
    return {
        "status": "PASS" if result.returncode == 0 else "FAIL",
        "returncode": result.returncode,
        "label_recipe": label_recipe,
        "command": command,
        "output": str(output_path),
    }


def save_adapter(model: Any, processor: Any, adapter_dir: Path) -> dict[str, Any]:
    adapter_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(adapter_dir), safe_serialization=True)
    processor.save_pretrained(str(adapter_dir))
    files = [{"name": str(path.relative_to(adapter_dir)), "bytes": path.stat().st_size, "sha256": sha256_file(path)} for path in sorted(adapter_dir.rglob("*")) if path.is_file()]
    return {"status": "PASS", "path": str(adapter_dir), "files": files}


def run_child(
    mode: str,
    model_dir: Path,
    adapter_dir: Path,
    run_dir: Path,
    max_seq_length: int,
    *,
    label_recipe: str = "legacy",
) -> dict[str, Any]:
    label_recipe = validate_label_recipe(label_recipe)
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        mode,
        "--model",
        str(model_dir),
        "--adapter",
        str(adapter_dir),
        "--run-dir",
        str(run_dir),
        "--max-seq-length",
        str(max_seq_length),
        "--label-recipe",
        label_recipe,
    ]
    started = time.time()
    try:
        completed = subprocess.run(command, cwd=str(PROJECT_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        log_prefix = "reload" if mode == "--reload-only" else "merge"
        write_text(run_dir / "logs" / f"{log_prefix}.stdout.log", completed.stdout)
        write_text(run_dir / "logs" / f"{log_prefix}.stderr.log", completed.stderr)
        return {
            "status": "PASS" if completed.returncode == 0 else "FAIL",
            "returncode": completed.returncode,
            "label_recipe": label_recipe,
            "elapsed_seconds": time.time() - started,
            "command": command,
        }
    except subprocess.TimeoutExpired as exc:
        write_text(run_dir / "logs" / f"{mode[2:]}.stdout.log", str(exc.stdout or ""))
        write_text(run_dir / "logs" / f"{mode[2:]}.stderr.log", str(exc.stderr or ""))
        return {
            "status": "FAIL",
            "returncode": None,
            "label_recipe": label_recipe,
            "elapsed_seconds": time.time() - started,
            "command": command,
            "error": "timeout",
        }


def reload_only(args: argparse.Namespace) -> int:
    set_offline_environment()
    run_dir = Path(args.run_dir)
    report: dict[str, Any] = {
        "mode": "reload_only",
        "started_at": datetime.now().isoformat(),
        "label_recipe": args.label_recipe,
        "status": "FAIL",
    }
    try:
        import torch
        from peft import PeftModel

        model, processor, load_details = load_model(
            Path(args.model),
            args.max_seq_length,
            load_in_16bit=False,
        )
        model = PeftModel.from_pretrained(model, str(args.adapter), is_trainable=False, local_files_only=True)
        tokenizer = processor.tokenizer
        prompt_messages = minimal_probe_messages(label_recipe=args.label_recipe)[:-1]
        prompt_ids = tokenizer_ids(tokenizer, prompt_messages, add_generation_prompt=True)
        device = next(model.parameters()).device
        input_ids = torch.tensor([prompt_ids], dtype=torch.long, device=device)
        attention_mask = torch.ones_like(input_ids)
        model.eval()
        with torch.inference_mode():
            output_ids = model.generate(input_ids=input_ids, attention_mask=attention_mask, max_new_tokens=32, do_sample=False, use_cache=True)
        generated = output_ids[0, input_ids.shape[1] :].detach().cpu().tolist()
        text = tokenizer.decode(generated, skip_special_tokens=False)
        report.update({"status": "PASS", "load": load_details, "generated_token_count": len(generated), "generated_text": text, "memory": cuda_memory(torch)})
        write_json(run_dir / "reload_report.json", report)
        return 0
    except Exception as exc:
        report["error"] = exception_record(exc)
        write_json(run_dir / "reload_report.json", report)
        return 1


def merge_only(args: argparse.Namespace) -> int:
    set_offline_environment()
    run_dir = Path(args.run_dir)
    report: dict[str, Any] = {
        "mode": "merge_only",
        "started_at": datetime.now().isoformat(),
        "label_recipe": args.label_recipe,
        "status": "FAIL",
    }
    try:
        from peft import PeftModel

        # INT8 层内 merge 会保存 SCB/量化元数据，不能作为普通 HF 整模。
        # 32 GiB 云端导出必须重新加载 BF16 基座，再合并同一个 adapter。
        model, processor, load_details = load_model(
            Path(args.model),
            args.max_seq_length,
            load_in_16bit=True,
        )
        model = PeftModel.from_pretrained(model, str(args.adapter), is_trainable=False, local_files_only=True)
        merged = model.merge_and_unload()
        sanitize_config_object(merged.config)
        merged_dir = run_dir / "checkpoints" / "merged"
        merged_dir.mkdir(parents=True, exist_ok=True)
        merged.save_pretrained(str(merged_dir), safe_serialization=True, max_shard_size="2GB")
        mtp_preservation = preserve_frozen_mtp_tensors(Path(args.model), merged_dir)
        processor.save_pretrained(str(merged_dir))
        export_gate = verify_exportable_merged_checkpoint(merged_dir)
        report.update(
            {
                "status": "PASS",
                "load": load_details,
                "merged_path": str(merged_dir),
                "mtp_preservation": mtp_preservation,
                "export_gate": export_gate,
            }
        )
        write_json(run_dir / "merge_report.json", report)
        return 0
    except Exception as exc:
        report["error"] = exception_record(exc)
        write_json(run_dir / "merge_report.json", report)
        return 1


def finalize_existing(args: argparse.Namespace) -> int:
    """把独立重试得到的合并结果回填到同一 run 的总报告。"""

    run_dir = Path(args.run_dir)
    artifacts_path = run_dir / "artifacts.json"
    if not artifacts_path.is_file():
        raise FileNotFoundError(f"缺少 artifacts.json: {artifacts_path}")
    artifacts = json.loads(artifacts_path.read_text(encoding="utf-8-sig"))
    merge_path = run_dir / "merge_report.json"
    merge = json.loads(merge_path.read_text(encoding="utf-8-sig")) if merge_path.is_file() else {"status": "NOT_RUN"}
    artifacts["merge"] = merge
    artifacts.setdefault("gates", {})["10 合并导出"] = merge.get("status", "NOT_RUN")
    artifacts["merge_retry_completed"] = merge.get("status") == "PASS"
    write_json(artifacts_path, artifacts)
    write_json(run_dir / "config.json", artifacts.get("config", {}))
    write_json(run_dir / "length_feasibility.json", artifacts.get("template_audit", {}))
    write_text(
        run_dir / "lifecycle_report.md",
        "# P3 生命周期报告\n\n" + "\n".join(f"- {key}: **{value}**" for key, value in artifacts.get("gates", {}).items()) + "\n",
    )
    write_decision(run_dir, artifacts)
    return 0 if merge.get("status") == "PASS" else 1


def write_decision(run_dir: Path, results: dict[str, Any]) -> None:
    lines = [
        "# P3 本地训练烟雾测试决策",
        "",
        "本产物只证明或否定工程生命周期步骤，不证明文学质量收益，不产生 accepted 数据。",
        "",
        "## 分项状态",
    ]
    for key, value in results.get("gates", {}).items():
        lines.append(f"- {key}: **{value}**")
    lines.extend(
        [
            "",
            "## 关键边界",
            "- 训练输入是本地 HF Transformers 检查点；GGUF 只属于推理基线，本轮未用于训练。",
            "- 真实 P2 样本完整渲染，不静默截断；超过 2K 的样本只记录为长度资格未通过。",
            "- 最小探针是显式标注的工程样本，不能被解读为文学训练样本或文学收益。",
            "- `workspace/accepted/` 未写入。",
            "- 8080 的 llama.cpp 服务未被停止，未作为训练模型使用。",
            "",
            "## 下一步边界",
            "正式 SFT、DPO、RL、扩大数据、云端运行和 accepted 放行均不由本烟雾测试自动授权。",
        ]
    )
    write_text(run_dir / "decision.md", "\n".join(lines) + "\n")


def _finalize_main_report(
    run_dir: Path,
    results: dict[str, Any],
    started: float,
    *,
    return_code: int | None = None,
) -> int:
    """统一写出主流程报告，包含数据/模板闸机的早退路径。"""

    results["finished_at"] = datetime.now().isoformat()
    results["elapsed_seconds"] = time.time() - started
    results["accepted_written"] = False
    results["service_8080"] = {
        "action": "not_stopped",
        "reason": "训练前确认是独立 llama.cpp GGUF 基线服务",
    }
    write_json(run_dir / "config.json", results["config"])
    write_json(run_dir / "artifacts.json", results)
    write_json(run_dir / "length_feasibility.json", results.get("template_audit", {}))
    write_text(
        run_dir / "lifecycle_report.md",
        "# P3 生命周期报告\n\n"
        + "\n".join(f"- {key}: **{value}**" for key, value in results["gates"].items())
        + "\n",
    )
    write_decision(run_dir, results)
    if return_code is not None:
        return return_code
    return (
        0
        if all(value in {"PASS", "NOT_RUN"} for value in results["gates"].values())
        and results["gates"].get("7 forward、loss、backward 与 optimizer step") == "PASS"
        else 1
    )


def main(args: argparse.Namespace) -> int:
    set_offline_environment()
    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    for name in ("logs", "checkpoints", "eval"):
        (run_dir / name).mkdir(parents=True, exist_ok=True)
    started = time.time()
    results: dict[str, Any] = {
        "run_id": run_dir.name,
        "started_at": datetime.now().isoformat(),
        "label_recipe": args.label_recipe,
        "model": str(args.model),
        "data": str(args.data),
        "commissions": str(args.commissions),
        "sample_id": args.sample_id,
        "config": {
            "load_in_8bit": True,
            "load_in_4bit": False,
            "compute_dtype": "bfloat16",
            "max_seq_length": args.max_seq_length,
            "batch_size": 1,
            "rank": 16,
            "gradient_checkpointing": "standard",
            "smart_gradient_offload_expected": False,
            "optimizer": "bitsandbytes.optim.AdamW8bit",
            "cpu_offload": False,
            "seed": 3407,
            "label_recipe": args.label_recipe,
            "sample_id": args.sample_id,
        },
        "gates": {},
    }
    write_text(
        run_dir / "RUN.md",
        f"# P3 INT8 LoRA 烟雾测试\n\n运行目录：`{run_dir}`\n\n启动时间：{results['started_at']}\n\n标注配方：`{args.label_recipe}`\n\n本轮不写 accepted、不下载、不连接 AutoDL。\n",
    )
    try:
        environment = import_runtime()
        results["environment"] = environment
        results["gates"]["1 环境与 CUDA 导入"] = "PASS" if environment["cuda"]["available"] else "FAIL"
        write_json(run_dir / "environment.json", environment)
    except Exception as exc:
        results["environment_error"] = exception_record(exc)
        results["gates"]["1 环境与 CUDA 导入"] = "FAIL"
        return _finalize_main_report(run_dir, results, started, return_code=1)

    checkpoint = checkpoint_manifest(Path(args.model))
    results["checkpoint"] = checkpoint
    results["gates"]["2 HF checkpoint"] = "PASS" if not checkpoint["required_missing"] and checkpoint["model_type"] == "qwen3_5" else "FAIL"
    write_json(run_dir / "checkpoint_manifest.json", checkpoint)
    if results["gates"]["2 HF checkpoint"] != "PASS":
        return _finalize_main_report(run_dir, results, started, return_code=1)

    try:
        isolated_path, rows, data_manifest = isolate_samples(
            Path(args.data),
            run_dir,
            commissions_path=Path(args.commissions),
            sample_id=args.sample_id,
        )
    except Exception as exc:
        results["data_selection_error"] = exception_record(exc)
        results["gates"]["3 数据 schema 与确定性审计"] = "FAIL"
        results["gates"]["4 chat template、mask 与 token budget"] = "NOT_RUN"
        return _finalize_main_report(run_dir, results, started, return_code=1)
    data_manifest["label_recipe"] = args.label_recipe
    results["data_manifest"] = data_manifest
    write_json(run_dir / "data_manifest.json", data_manifest)
    try:
        audit = run_data_audit(
            isolated_path,
            Path(args.commissions),
            run_dir,
            label_recipe=args.label_recipe,
        )
    except Exception as exc:
        results["data_audit_error"] = exception_record(exc)
        results["gates"]["3 数据 schema 与确定性审计"] = "FAIL"
        results["gates"]["4 chat template、mask 与 token budget"] = "NOT_RUN"
        return _finalize_main_report(run_dir, results, started, return_code=1)
    results["data_audit"] = audit
    results["gates"]["3 数据 schema 与确定性审计"] = audit["status"]
    if audit["status"] != "PASS":
        results["gates"]["4 chat template、mask 与 token budget"] = "NOT_RUN"
        return _finalize_main_report(run_dir, results, started, return_code=1)

    try:
        from transformers import AutoProcessor

        processor = AutoProcessor.from_pretrained(str(args.model), local_files_only=True)
        template = template_audit(
            processor.tokenizer,
            rows,
            args.max_seq_length,
            label_recipe=args.label_recipe,
        )
        results["template_audit"] = template
        results["gates"]["4 chat template、mask 与 token budget"] = template["status"]
    except Exception as exc:
        results["template_error"] = exception_record(exc)
        results["gates"]["4 chat template、mask 与 token budget"] = "FAIL"
        return _finalize_main_report(run_dir, results, started, return_code=1)
    if template["status"] != "PASS":
        results["gates"].setdefault("5 模型加载与设备映射", "NOT_RUN")
        results["gates"].setdefault("6 LoRA 注入与视觉冻结", "NOT_RUN")
        results["gates"].setdefault("7 forward、loss、backward 与 optimizer step", "NOT_RUN")
        results["gates"].setdefault("8 adapter 保存", "NOT_RUN")
        results["gates"].setdefault("9 独立进程重载与生成", "NOT_RUN")
        results["gates"].setdefault("10 合并导出", "NOT_RUN")
        return _finalize_main_report(run_dir, results, started, return_code=1)

    model = None
    try:
        model, loaded_processor, load_details = load_model(Path(args.model), args.max_seq_length)
        results["model_load"] = load_details
        results["gates"]["5 模型加载与设备映射"] = "PASS" if not load_details["bad_devices"] else "FAIL"
        model, lora_details = inject_lora(model, args.max_seq_length)
        results["lora"] = lora_details
        results["gates"]["6 LoRA 注入与视觉冻结"] = lora_details["status"]
        if lora_details["status"] != "PASS":
            raise RuntimeError("LoRA 覆盖或视觉冻结验收失败")
        probe = run_probe_step(
            model,
            loaded_processor.tokenizer,
            args.max_seq_length,
            label_recipe=args.label_recipe,
        )
        results["probe_step"] = probe
        results["gates"]["7 forward、loss、backward 与 optimizer step"] = probe["status"]
        if probe["status"] != "PASS":
            raise RuntimeError("单步训练烟雾未产生有效 adapter 更新")
        adapter_dir = run_dir / "checkpoints" / "adapter"
        results["adapter_save"] = save_adapter(model, loaded_processor, adapter_dir)
        results["gates"]["8 adapter 保存"] = results["adapter_save"]["status"]
        del model
        model = None
        import torch

        torch.cuda.empty_cache()
        reload_result = run_child(
            "--reload-only",
            Path(args.model),
            adapter_dir,
            run_dir,
            args.max_seq_length,
            label_recipe=args.label_recipe,
        )
        results["reload"] = reload_result
        merge_result = run_child(
            "--merge-only",
            Path(args.model),
            adapter_dir,
            run_dir,
            args.max_seq_length,
            label_recipe=args.label_recipe,
        )
        results["merge"] = merge_result
        results["gates"]["9 独立进程重载与生成"] = reload_result["status"]
        results["gates"]["10 合并导出"] = merge_result["status"]
    except Exception as exc:
        results["model_error"] = exception_record(exc)
        if "7 forward、loss、backward 与 optimizer step" not in results["gates"]:
            results["gates"]["7 forward、loss、backward 与 optimizer step"] = "FAIL"
        results["gates"].setdefault("8 adapter 保存", "NOT_RUN")
        results["gates"].setdefault("9 独立进程重载与生成", "NOT_RUN")
        results["gates"].setdefault("10 合并导出", "NOT_RUN")
    finally:
        if model is not None:
            del model
        try:
            import torch

            torch.cuda.empty_cache()
        except Exception:
            pass

    return _finalize_main_report(run_dir, results, started)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SparkPen P3 本地 INT8 LoRA 训练生命周期烟雾测试")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--commissions", type=Path, default=DEFAULT_COMMISSIONS)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--run-dir", type=Path, default=None)
    parser.add_argument("--adapter", type=Path, default=None)
    parser.add_argument("--max-seq-length", type=int, default=2048)
    parser.add_argument(
        "--label-recipe",
        choices=LABEL_RECIPES,
        default="legacy",
        help="训练监督与数据审计配方；默认 legacy 保持历史行为。",
    )
    parser.add_argument("--reload-only", action="store_true")
    parser.add_argument("--merge-only", action="store_true")
    parser.add_argument("--finalize-existing", action="store_true")
    parser.add_argument("--qualification-only", action="store_true")
    parser.add_argument("--sample-id", default=None, help="显式选择一条同时存在于 data 与 commission 的样本 ID。")
    parser.add_argument("--qualification-id", default=None, help="兼容旧参数名，等同于 --sample-id。")
    args = parser.parse_args()
    if args.sample_id is not None and args.qualification_id is not None:
        if str(args.sample_id).strip() != str(args.qualification_id).strip():
            parser.error("--sample-id 与 --qualification-id 必须一致")
    args.sample_id = args.sample_id if args.sample_id is not None else args.qualification_id
    if args.sample_id is not None:
        args.sample_id = str(args.sample_id).strip()
        if not args.sample_id:
            parser.error("--sample-id 不能为空")
    # 保留旧属性，便于外部调用方在迁移期间读取同一个显式 ID。
    args.qualification_id = args.sample_id
    if args.reload_only or args.merge_only:
        if args.run_dir is None or args.adapter is None:
            parser.error("--reload-only/--merge-only 需要 --run-dir 和 --adapter")
    elif args.qualification_only:
        if args.run_dir is None:
            parser.error("--qualification-only 需要 --run-dir")
        if args.sample_id is None:
            parser.error("--qualification-only 需要显式 --sample-id（或兼容的 --qualification-id）")
    elif args.finalize_existing:
        if args.run_dir is None:
            parser.error("--finalize-existing 需要 --run-dir")
    elif args.run_dir is None:
        args.run_dir = DEFAULT_RUN_ROOT / f"{datetime.now().strftime('%Y%m%d')}-p3-qwopus-int8-smoke-{now_stamp()}"
    return args


if __name__ == "__main__":
    parsed = parse_args()
    if parsed.reload_only:
        raise SystemExit(reload_only(parsed))
    if parsed.merge_only:
        raise SystemExit(merge_only(parsed))
    if parsed.qualification_only:
        raise SystemExit(qualification_only(parsed))
    if parsed.finalize_existing:
        raise SystemExit(finalize_existing(parsed))
    raise SystemExit(main(parsed))
