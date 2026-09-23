"""B11 三题哨兵的逐题离线评分与早停判定。"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any


BENCH_ROOT = Path(__file__).resolve().parents[1]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from .offline_compare import _format_failure  # noqa: E402
try:  # 兼容 benchmark.independent_eval 与 formal runner 的顶层 independent_eval 导入
    from ..sparkbench.validators import validate_output  # noqa: E402
except ImportError:  # pragma: no cover - formal runner 直接导入 independent_eval
    from sparkbench.validators import validate_output  # noqa: E402


DEFAULT_REPEAT_THRESHOLD = 0.30
DEFAULT_SHORT_MIN_CHARS = 840


def assess_sentinel(
    *,
    validation: dict[str, Any],
    generation: dict[str, Any],
    short_min_chars: int = DEFAULT_SHORT_MIN_CHARS,
    repeat_threshold: float = DEFAULT_REPEAT_THRESHOLD,
) -> dict[str, Any]:
    """分别给出退化早停门与产品质量门。"""

    if short_min_chars <= 0:
        raise ValueError("short_min_chars 必须为正")
    if not 0 <= repeat_threshold <= 1:
        raise ValueError("repeat_threshold 必须在 [0, 1] 内")

    format_failures = [
        str(failure)
        for failure in validation.get("failures") or []
        if _format_failure(str(failure))
    ]
    reasons: list[str] = []
    eos_found = bool(generation.get("eos_token_found"))
    limit_hit = bool(generation.get("generation_limit_hit"))
    if not eos_found or limit_hit or generation.get("finish_reason") != "stop":
        reasons.append("no_eos_or_generation_limit")
    if format_failures:
        reasons.append("strict_format_failure")

    ngram_repeat = float(validation.get("ngram_repeat") or 0.0)
    duplicate_paragraph_ratio = float(validation.get("dup_para_ratio") or 0.0)
    if ngram_repeat >= repeat_threshold:
        reasons.append("ngram_repeat_threshold")
    if duplicate_paragraph_ratio >= repeat_threshold:
        reasons.append("duplicate_paragraph_ratio_threshold")

    target = int(validation.get("target") or 0)
    body_chars = int(validation.get("body_chars") or 0)
    short_task = 0 < target <= 1200
    if short_task and body_chars < short_min_chars:
        reasons.append("short_body_below_minimum")

    rel_error = validation.get("rel_error")
    length_fit_30 = (
        not bool(validation.get("truncated"))
        and rel_error is not None
        and float(rel_error) <= 0.30
    )
    product_reasons = list(reasons)
    if not length_fit_30:
        product_reasons.append("length_outside_30pct")

    anti_degeneration_status = "PASS" if not reasons else "FAIL"
    product_quality_status = "PASS" if not product_reasons else "FAIL"

    return {
        # status 保持早停兼容语义：长题欠写不妨碍继续收集后续诊断题。
        "status": anti_degeneration_status,
        "gate_type": "anti_degeneration",
        "anti_degeneration_status": anti_degeneration_status,
        "reasons": reasons,
        "product_quality_status": product_quality_status,
        "product_reasons": product_reasons,
        "length_fit_30": length_fit_30,
        "format_failures": format_failures,
        "eos_token_found": eos_found,
        "generation_limit_hit": limit_hit,
        "finish_reason": generation.get("finish_reason"),
        "target": target,
        "body_chars": body_chars,
        "short_task": short_task,
        "short_min_chars": short_min_chars if short_task else None,
        "ngram_repeat": ngram_repeat,
        "duplicate_paragraph_ratio": duplicate_paragraph_ratio,
        "repeat_threshold": repeat_threshold,
    }


def score_sentinel(
    task: dict[str, Any],
    generation: dict[str, Any],
    *,
    max_seq_length: int = 65_536,
    short_min_chars: int = DEFAULT_SHORT_MIN_CHARS,
    repeat_threshold: float = DEFAULT_REPEAT_THRESHOLD,
) -> dict[str, Any]:
    """复用正式验证器，返回可直接写入 JSONL 的单题评分。"""

    task_id = str(task.get("task_id") or "")
    if task_id != str(generation.get("task_id") or ""):
        raise ValueError(f"哨兵 task_id 不匹配：{task_id!r} != {generation.get('task_id')!r}")
    content = generation.get("content")
    if not isinstance(content, str):
        raise ValueError(f"哨兵生成 content 不是字符串：{task_id}")
    prompt_tokens = int(generation.get("prompt_tokens") or 0)
    completion_tokens = int(generation.get("completion_tokens") or 0)
    if prompt_tokens < 0 or completion_tokens < 0 or prompt_tokens + completion_tokens > max_seq_length:
        raise ValueError(f"哨兵 token 预算异常：{task_id}")

    validation = validate_output(
        task,
        content,
        {"completion_tokens": completion_tokens},
        generation.get("finish_reason"),
    )
    gate = assess_sentinel(
        validation=validation,
        generation=generation,
        short_min_chars=short_min_chars,
        repeat_threshold=repeat_threshold,
    )
    return {
        "task_id": task_id,
        "status": gate["status"],
        "gate": gate,
        "validation": validation,
    }


__all__ = ["assess_sentinel", "score_sentinel"]
