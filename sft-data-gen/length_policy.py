"""显式区分历史篇幅窗口与新条件创作批的严重欠写底线。"""

from __future__ import annotations

import json
from pathlib import Path


FROZEN_WINDOW = "frozen_window_v1"
CONTEXT_SOFT = "context_soft_v1"
LENGTH_POLICIES = (FROZEN_WINDOW, CONTEXT_SOFT)
CONTEXT_MIN_CHARS = 800


def validate_length_policy(policy: str) -> str:
    if policy not in LENGTH_POLICIES:
        raise ValueError(f"未知篇幅审计策略：{policy!r}")
    return policy


def load_context_soft_ids(path: Path | None, known_ids: set[str]) -> set[str]:
    """仅由执行者提供的独立清单选择新策略，不能由模型记录自报放宽。"""
    if path is None:
        return set()
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("篇幅策略清单必须是JSON对象")
    ids = payload.get("context_soft_ids")
    if payload.get("schema_version") != "sparkpen-length-policy-v1" or not isinstance(ids, list):
        raise ValueError("篇幅策略清单格式不符")
    if not ids or any(not isinstance(value, str) or not value.strip() for value in ids):
        raise ValueError("篇幅策略清单必须包含非空样本ID")
    if len(set(ids)) != len(ids) or set(ids) - known_ids:
        raise ValueError("篇幅策略清单包含重复或未知样本ID")
    return set(ids)


def audit_length(
    measured: int,
    target: int | None,
    *,
    window: float,
    min_chars: int | None,
    allow_over_target: bool,
    label_recipe: str,
    policy: str,
) -> tuple[list[str], int | None, bool]:
    policy = validate_length_policy(policy)
    if policy == CONTEXT_SOFT and label_recipe != "final_only_v1":
        raise ValueError("context_soft_v1 只允许用于显式 final_only_v1 新创作批")
    minimum = max(CONTEXT_MIN_CHARS, min_chars or 0) if policy == CONTEXT_SOFT else min_chars
    over_allowed = policy == CONTEXT_SOFT or (label_recipe != "final_only_v1" and allow_over_target)
    reasons: list[str] = []
    if minimum is not None and measured < minimum:
        reasons.append(f"length_below_min:{measured}<{minimum}")
    if policy == FROZEN_WINDOW and target and measured:
        rel_err = abs(measured - target) / target
        if rel_err > window and not (over_allowed and measured > target):
            reasons.append(f"length_out_of_window:{rel_err:.0%}")
    return reasons, minimum, bool(over_allowed and target and measured > target)
