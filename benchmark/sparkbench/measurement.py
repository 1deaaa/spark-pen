"""评测身份、逐题随机种子与解码记录的公共契约。"""

from __future__ import annotations

import hashlib
import json


SEED_POLICY = "case-sha256-v1"


def digest_json(value: object) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def case_identity(task: dict) -> str:
    value = task.get("eval_case_id") or task.get("source_task_id") or task.get("task_id") or task.get("id")
    if not value:
        raise ValueError("评测任务缺少稳定身份")
    return str(value)


def derive_seed(task: dict, repeat_seed: int) -> int:
    if repeat_seed < 0:
        raise ValueError("repeat_seed 不得为负")
    return int(digest_json([SEED_POLICY, case_identity(task), repeat_seed])[:8], 16) % (2**31)


def request_metadata(task: dict, repeat_seed: int, messages: list, decoding: dict) -> dict:
    return {
        "eval_case_id": case_identity(task),
        "repeat_seed": repeat_seed,
        "actual_seed": derive_seed(task, repeat_seed),
        "seed_policy": SEED_POLICY,
        "messages_sha256": digest_json(messages),
        "decoding": decoding,
    }


def q8_decoding(temperature: float, top_p: float, top_k: int = 40, min_p: float = 0.05) -> dict:
    return {
        "temperature": temperature, "top_p": top_p, "top_k": top_k, "min_p": min_p,
        "presence_penalty": 0.0, "frequency_penalty": 0.0,
        "repeat_penalty": 1.0, "dry_multiplier": 0.0,
    }
