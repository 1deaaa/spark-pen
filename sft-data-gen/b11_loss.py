"""B11 的可参数化 token-level loss。

默认训练仍使用模型内置的普通 mean CE。这个模块只负责在显式选择
``eos`` 或 ``tail`` 时构造 token 权重并计算稳定的 causal-LM loss，避免把
研究中的两个竞争方案散落到训练入口或 mask 代码中。正式 CUDA 训练优先复用
Unsloth 的 fused CE，避免在长上下文和大词表上物化 FP32 logits。
"""

from __future__ import annotations

import math
from typing import Any, Literal


LOSS_SCHEMES = ("uniform", "eos", "tail")
LossScheme = Literal["uniform", "eos", "tail"]


def validate_loss_config(
    scheme: str,
    *,
    eos_weight: float = 1.0,
    tail_tokens: int = 0,
    tail_weight: float = 1.0,
) -> dict[str, Any]:
    """校验并规范化 B11 loss 配置。

    ``uniform`` 不改变历史行为；其它方案只在显式传入对应 scheme 时生效。
    数值本身是实验参数，不在这里替研究负责人冻结具体方案。
    """

    if scheme not in LOSS_SCHEMES:
        raise ValueError(f"未知 B11 loss scheme：{scheme!r}，可选 {LOSS_SCHEMES!r}")
    try:
        eos_weight = float(eos_weight)
        tail_weight = float(tail_weight)
    except (TypeError, ValueError) as exc:
        raise ValueError("eos_weight/tail_weight 必须是有限正数") from exc
    if not math.isfinite(eos_weight) or eos_weight <= 0:
        raise ValueError(f"eos_weight 必须是有限正数，实际为 {eos_weight!r}")
    if not math.isfinite(tail_weight) or tail_weight <= 0:
        raise ValueError(f"tail_weight 必须是有限正数，实际为 {tail_weight!r}")
    if isinstance(tail_tokens, bool):
        raise ValueError("tail_tokens 必须是正整数")
    try:
        tail_tokens = int(tail_tokens)
    except (TypeError, ValueError) as exc:
        raise ValueError("tail_tokens 必须是正整数") from exc
    if scheme == "tail" and tail_tokens <= 0:
        raise ValueError("tail scheme 的 tail_tokens 必须为正整数")
    return {
        "scheme": scheme,
        "eos_weight": eos_weight,
        "tail_tokens": tail_tokens,
        "tail_weight": tail_weight,
        "normalization": "weighted_mean_over_valid_causal_targets",
        "tail_definition": "最后 tail_tokens 个 assistant target token，包含 EOS（若在窗口内）",
    }


def _torch() -> Any:
    try:
        import torch
    except ImportError as exc:  # pragma: no cover - 由实际训练环境提供
        raise RuntimeError("B11 加权 loss 需要 PyTorch") from exc
    return torch


def build_token_weights(
    labels: Any,
    *,
    eos_token_id: int | None,
    scheme: str = "uniform",
    eos_weight: float = 1.0,
    tail_tokens: int = 0,
    tail_weight: float = 1.0,
) -> tuple[Any, dict[str, Any]]:
    """按 ``labels`` 的监督位置构造 token 权重矩阵。

    ``labels`` 必须是 ``[batch, sequence]``，其中 ``-100`` 是被忽略的 prompt
    或 padding。权重只写入有效 assistant target；causal shift 在 loss 计算时
    再统一处理，因此不会改变已有 assistant-only mask 的边界。
    """

    torch = _torch()
    config = validate_loss_config(
        scheme,
        eos_weight=eos_weight,
        tail_tokens=tail_tokens,
        tail_weight=tail_weight,
    )
    if not hasattr(labels, "ndim") or labels.ndim != 2:
        raise ValueError(f"labels 必须是二维张量，实际 ndim={getattr(labels, 'ndim', None)!r}")
    if labels.numel() == 0:
        raise ValueError("labels 不能为空")

    valid = labels.ne(-100)
    weights = torch.zeros(labels.shape, dtype=torch.float32, device=labels.device)
    weights[valid] = 1.0
    row_stats: list[dict[str, Any]] = []
    for row_index in range(int(labels.shape[0])):
        positions = torch.nonzero(valid[row_index], as_tuple=False).flatten()
        valid_count = int(positions.numel())
        if valid_count <= 0:
            raise ValueError(f"labels 第 {row_index} 行没有 assistant target")
        eos_positions = torch.nonzero(
            valid[row_index] & labels[row_index].eq(int(eos_token_id))
            if eos_token_id is not None
            else torch.zeros_like(valid[row_index]),
            as_tuple=False,
        ).flatten()
        if scheme == "eos":
            if eos_token_id is None:
                raise ValueError("eos scheme 必须提供 eos_token_id")
            if int(eos_positions.numel()) != 1:
                raise ValueError(
                    f"eos scheme 要求每行恰有一个受监督 EOS，行 {row_index} 实际为 {int(eos_positions.numel())}"
                )
            weights[row_index, eos_positions[0]] = float(config["eos_weight"])
        elif scheme == "tail":
            tail_count = min(int(config["tail_tokens"]), valid_count)
            tail_positions = positions[-tail_count:]
            weights[row_index, tail_positions] = float(config["tail_weight"])
        elif scheme != "uniform":  # validate_loss_config 已覆盖，保留防御性分支
            raise ValueError(f"未知 loss scheme：{scheme!r}")

        row_weight_sum = float(weights[row_index, positions].sum().detach().cpu())
        row_stats.append(
            {
                "row_index": row_index,
                "valid_target_tokens": valid_count,
                "eos_tokens": int(eos_positions.numel()),
                "eos_weight": float(weights[row_index, eos_positions].sum().detach().cpu())
                if eos_positions.numel()
                else 0.0,
                "tail_tokens": (
                    min(int(config["tail_tokens"]), valid_count)
                    if scheme == "tail"
                    else 0
                ),
                "weight_sum": row_weight_sum,
            }
        )

    return weights, {
        **config,
        "valid_target_tokens": int(valid.sum().detach().cpu()),
        "weight_sum": float(weights[valid].sum().detach().cpu()),
        "eos_tokens": sum(item["eos_tokens"] for item in row_stats),
        "eos_weight": sum(item["eos_weight"] for item in row_stats),
        "rows": row_stats,
    }


def _token_cross_entropy(logits: Any, labels: Any) -> Any:
    """返回逐 token CE；CUDA 上优先使用 Unsloth 的显存友好 fused kernel。"""

    torch = _torch()
    vocab_size = int(logits.shape[-1])
    flat_logits = logits.reshape(-1, vocab_size)
    flat_labels = labels.reshape(-1)
    if bool(getattr(logits, "is_cuda", False)):
        try:
            from unsloth.kernels.cross_entropy_loss import Fast_CrossEntropyLoss
        except (ImportError, ModuleNotFoundError):
            pass
        else:
            return Fast_CrossEntropyLoss.apply(
                flat_logits,
                flat_labels,
                0.0,
                0.0,
            ).reshape_as(labels)
    return torch.nn.functional.cross_entropy(
        flat_logits.float(),
        flat_labels,
        reduction="none",
        ignore_index=-100,
    ).reshape_as(labels)


def weighted_causal_lm_loss(
    logits: Any,
    labels: Any,
    *,
    eos_token_id: int | None,
    scheme: str = "uniform",
    eos_weight: float = 1.0,
    tail_tokens: int = 0,
    tail_weight: float = 1.0,
) -> tuple[Any, dict[str, Any]]:
    """计算与 Transformers causal LM 对齐的 assistant-only weighted mean CE。"""

    torch = _torch()
    if not hasattr(logits, "ndim") or logits.ndim != 3:
        raise ValueError(f"logits 必须是三维张量，实际 shape={getattr(logits, 'shape', None)!r}")
    if not hasattr(labels, "ndim") or labels.ndim != 2:
        raise ValueError(f"labels 必须是二维张量，实际 shape={getattr(labels, 'shape', None)!r}")
    if tuple(logits.shape[:2]) != tuple(labels.shape):
        raise ValueError(f"logits/labels 序列形状不一致：{tuple(logits.shape)} vs {tuple(labels.shape)}")
    weights, weight_stats = build_token_weights(
        labels,
        eos_token_id=eos_token_id,
        scheme=scheme,
        eos_weight=eos_weight,
        tail_tokens=tail_tokens,
        tail_weight=tail_weight,
    )

    # 保持 logits 的原生计算精度。Unsloth fused CE 在自定义 kernel 中完成
    # FP32 归约，只保留紧凑的逐 token loss；回退路径服务于 CPU/单元测试环境。
    shift_labels = torch.full_like(labels, -100)
    shift_labels[:, :-1] = labels[:, 1:]
    shift_weights = torch.zeros_like(weights)
    shift_weights[:, :-1] = weights[:, 1:]
    valid = shift_labels.ne(-100)
    if not bool(valid.any().item()):
        raise ValueError("causal shift 后没有有效 assistant target")
    token_losses = _token_cross_entropy(logits, shift_labels)
    denominator = shift_weights[valid].sum()
    if not bool(torch.isfinite(denominator).item()) or float(denominator.detach().cpu()) <= 0:
        raise FloatingPointError("加权 loss denominator 非有限或不为正")
    loss = (token_losses[valid] * shift_weights[valid]).sum() / denominator
    if not bool(torch.isfinite(loss.detach()).item()):
        raise FloatingPointError("加权 loss 非有限")
    causal_eos = (
        valid & shift_labels.eq(int(eos_token_id))
        if eos_token_id is not None
        else torch.zeros_like(valid)
    )
    return loss, {
        **weight_stats,
        "causal_valid_target_tokens": int(valid.sum().detach().cpu()),
        "causal_weight_sum": float(denominator.detach().cpu()),
        "causal_eos_tokens": int(causal_eos.sum().detach().cpu()),
        "causal_eos_weight": float(shift_weights[causal_eos].sum().detach().cpu()),
        "loss_finite": True,
    }


__all__ = [
    "LOSS_SCHEMES",
    "LossScheme",
    "build_token_weights",
    "validate_loss_config",
    "weighted_causal_lm_loss",
]
