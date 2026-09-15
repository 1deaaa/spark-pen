"""HF assistant 信封规范化工具的无 GPU 回归测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "benchmark" / "independent_eval" / "normalize_formal_generations.py"
SPEC = importlib.util.spec_from_file_location("sparkpen_normalize_formal_generations", SCRIPT)
assert SPEC and SPEC.loader
NORMALIZER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(NORMALIZER)


class FakeTokenizer:
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt):
        assert tokenize is False
        assert add_generation_prompt is True
        assert messages[-1]["role"] == "user"
        return "<|im_start|>user\n测试<|im_end|>\n<|im_start|>assistant\n<think>\n"


def _tasks() -> list[dict]:
    return [
        {
            "task_id": "task-a",
            "messages": [
                {"role": "user", "content": "测试"},
                {"role": "assistant", "content": "oracle 不应进入 prompt"},
            ],
        }
    ]


def test_normalize_rows_restores_prefix_without_losing_continuation() -> None:
    generations = [{"task_id": "task-a", "content": "推理\n</think>\n正文"}]

    rows, transformations = NORMALIZER.normalize_rows(generations, _tasks(), FakeTokenizer())

    assert rows[0]["assistant_prefix"] == "<think>\n"
    assert rows[0]["raw_continuation"] == "推理\n</think>\n正文"
    assert rows[0]["content"] == "<think>\n推理\n</think>\n正文"
    assert transformations[0]["action"] == "prefix_restored"


def test_normalize_rows_is_idempotent() -> None:
    generations = [
        {
            "task_id": "task-a",
            "assistant_prefix": "<think>\n",
            "raw_continuation": "推理\n</think>\n正文",
            "content": "<think>\n推理\n</think>\n正文",
        }
    ]

    rows, transformations = NORMALIZER.normalize_rows(generations, _tasks(), FakeTokenizer())

    assert rows[0]["content"] == generations[0]["content"]
    assert transformations[0]["action"] == "already_normalized"


def test_normalize_rows_recognizes_full_content_without_prefix_metadata() -> None:
    generations = [{"task_id": "task-a", "content": "<think>\n推理\n</think>\n正文"}]

    rows, transformations = NORMALIZER.normalize_rows(generations, _tasks(), FakeTokenizer())

    assert rows[0]["raw_continuation"] == "推理\n</think>\n正文"
    assert rows[0]["content"] == generations[0]["content"]
    assert transformations[0]["action"] == "already_normalized"


def test_normalize_rows_rejects_conflicting_recorded_prefix() -> None:
    generations = [
        {
            "task_id": "task-a",
            "assistant_prefix": "<analysis>\n",
            "content": "推理\n</think>\n正文",
        }
    ]

    with pytest.raises(ValueError, match="assistant_prefix 与当前模板冲突"):
        NORMALIZER.normalize_rows(generations, _tasks(), FakeTokenizer())


def test_normalize_rows_rejects_unknown_task() -> None:
    with pytest.raises(ValueError, match="找不到对应评测任务"):
        NORMALIZER.normalize_rows(
            [{"task_id": "missing", "content": "正文"}],
            _tasks(),
            FakeTokenizer(),
        )
