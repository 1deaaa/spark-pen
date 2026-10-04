"""当前 Story Unit 投影应保留当前契约，不泄漏后续事实。"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "benchmark"))

from independent_eval.project_current_unit import (
    EXPECTED_DEV_SHA256,
    FORBIDDEN_IN_PROJECTED_CONTEXT,
    project_task,
)


def source_task() -> dict:
    path = ROOT / "benchmark/tasks/independent_eval_v1/dev.jsonl"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == EXPECTED_DEV_SHA256
    return next(json.loads(line) for line in path.open(encoding="utf-8") if '"task_id":"dev_real_07_l3600"' in line)


def test_projection_preserves_current_unit_contract_and_renderer() -> None:
    source = source_task()
    task, manifest = project_task(source)
    assert task["messages"][0] == source["messages"][0]
    assert task["messages"][1] != source["messages"][1]
    assert task["story_scope"] == source["story_scope"]
    assert task["length_spec"] == source["length_spec"]
    assert task["story_tags"] == source["story_tags"]
    assert task["evaluation_contract"] == source["evaluation_contract"]
    assert manifest["source_message_sha256"] == source["frozen_message_sha256"]
    context = "\n".join(str(task["seed"][field]) for field in (
        "worldview", "roles", "full_outline", "narrative_memory", "context"
    )) + task["guidance"]
    assert all(item not in context for item in FORBIDDEN_IN_PROJECTED_CONTEXT)
    assert "Beat 1 [失真坠入]" in context
    assert "Beat 2 [材质切出]" not in context
    assert "- 离场状态：" in task["guidance"]
    assert "- 禁止提前发生：" in task["guidance"]
    assert "3600 个可见正文字符" in task["guidance"]
    assert task["seed"]["chr_map"] == {"-2": "?", "-1": "旁白", "0": "你"}


def test_projection_rejects_source_message_drift() -> None:
    source = source_task()
    source["messages"][1]["content"] += "漂移"
    try:
        project_task(source)
    except ValueError as exc:
        assert "原题消息哈希漂移" in str(exc)
    else:
        raise AssertionError("应拒绝未冻结的原题")
