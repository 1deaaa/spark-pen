"""``final_only_v1`` 标注配方的离线回归，不加载模型权重或执行 CUDA。"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest


ROOT = Path(__file__).resolve().parents[2]
LABELS_PATH = ROOT / "sft-data-gen" / "final_only_labels.py"
LABELS_SPEC = importlib.util.spec_from_file_location("sparkpen_final_only_labels", LABELS_PATH)
assert LABELS_SPEC and LABELS_SPEC.loader
LABELS = importlib.util.module_from_spec(LABELS_SPEC)
LABELS_SPEC.loader.exec_module(LABELS)

P3_PATH = ROOT / "sft-data-gen" / "p3_training_smoke.py"
P3_SPEC = importlib.util.spec_from_file_location("sparkpen_p3_for_final_only_test", P3_PATH)
assert P3_SPEC and P3_SPEC.loader
P3 = importlib.util.module_from_spec(P3_SPEC)
P3_SPEC.loader.exec_module(P3)

TOKENIZER_ROOT = Path(
    os.environ.get("SPARKPEN_TOKENIZER", r"D:\unsloth-workspace\models\qwopus-v3")
)
REAL_ASSEMBLED = ROOT / "sft-data-gen" / "workspace" / "assembled" / "w200_v3_20260911_sparkpen_sft2.jsonl"
REAL_IDS = (
    "w200_v3_daily_rel_001_u02",
    "w200_v3_fantasy_002_u03",
    "w200_v3_comedy_003_u02",
    "w200_v3_profession_004_u04",
)


@pytest.fixture(scope="module")
def tokenizer() -> Any:
    transformers = pytest.importorskip("transformers")
    if not TOKENIZER_ROOT.is_dir():
        pytest.skip(f"本地 tokenizer 不存在：{TOKENIZER_ROOT}")
    if importlib.util.find_spec("jinja2") is None:
        pytest.skip("当前解释器缺少 chat template 所需的 jinja2")
    # 这里只需要 tokenizer 和 chat template；直接加载 tokenizer 不触碰视觉处理器或模型权重。
    try:
        return transformers.AutoTokenizer.from_pretrained(str(TOKENIZER_ROOT), local_files_only=True)
    except Exception as exc:
        pytest.skip(f"当前解释器无法加载本地 tokenizer：{exc}")


def _messages(*, assistant: str, user: str = "请写一个短故事。") -> list[dict[str, str]]:
    return [
        {"role": "system", "content": "你是一个只输出成品的写作测试器。"},
        {"role": "user", "content": user},
        {"role": "assistant", "content": assistant},
    ]


def _valid_assistant(body: str = "雨停了，窗台留下细小的水痕。") -> str:
    return f"<conception>保持当前单元的视角和收束。</conception>\n\n{body}"


class _FakeEncoding:
    def __init__(self, ids: list[int], offsets: list[tuple[int, int]]) -> None:
        self.ids = ids
        self.offsets = offsets


class _FakeBatch(dict[str, Any]):
    def __init__(self, ids: list[int], offsets: list[tuple[int, int]]) -> None:
        super().__init__(
            input_ids=ids,
            attention_mask=[1] * len(ids),
            offset_mapping=offsets,
        )
        self.encodings = [_FakeEncoding(ids, offsets)]


class _FakeTokenizer:
    """只覆盖 P3 路由所需的确定性模板，不加载模型或 GPU。"""

    eos_token = "<|im_end|>"
    eos_token_id = 9001
    all_special_tokens = ["<|im_start|>", "<|im_end|>"]

    def apply_chat_template(self, messages: Any, **kwargs: Any) -> Any:
        system, user = messages[0]["content"], messages[1]["content"]
        prefix = (
            f"<|im_start|>system\n{system}<|im_end|>\n"
            f"<|im_start|>user\n{user}<|im_end|>\n"
            f"<|im_start|>assistant\n"
        )
        assistant = messages[2].get("content") if len(messages) == 3 else None
        if kwargs.get("add_generation_prompt") is True or assistant is None:
            rendered = prefix + "<think>\n\n"
        else:
            rendered = prefix + "<think>\n\n</think>\n\n" + assistant + "<|im_end|>\n"
        if kwargs.get("tokenize") is not True:
            return rendered
        ids: list[int] = []
        offsets: list[tuple[int, int]] = []
        index = 0
        special = self.eos_token
        while index < len(rendered):
            if rendered.startswith(special, index):
                ids.append(self.eos_token_id)
                offsets.append((index, index + len(special)))
                index += len(special)
            else:
                ids.append(ord(rendered[index]))
                offsets.append((index, index + 1))
                index += 1
        return _FakeBatch(ids, offsets)


def test_empty_template_think_is_ignored_and_final_content_eos_are_supervised(tokenizer: Any) -> None:
    full_ids, labels, stats = LABELS.final_only_v1_labels(
        tokenizer,
        _messages(assistant=_valid_assistant("第一行。\n第二行，含有中文和 Unicode：雪、é。")),
    )

    assert len(full_ids) == len(labels)
    assert stats["recipe"] == "final_only_v1"
    assert stats["think_tokens"] > 0
    assert stats["supervised_tokens"] > stats["body_tokens"]
    assert stats["body_tokens"] == stats["supervised_body_tokens"]
    assert stats["eos_in_supervision"] is True
    assert labels[stats["eos_token_index"]] == full_ids[stats["eos_token_index"]]


def test_think_strategy_is_separate_from_legacy(tokenizer: Any) -> None:
    with_think = _messages(
        assistant="<think>旧路径允许的叙事规划。</think>\n\n" + _valid_assistant(),
    )
    # 历史路径仍按旧规则接受非空 think；新配方明确拒绝把它当成成品。
    P3.assistant_labels(tokenizer, with_think)
    with pytest.raises(LABELS.FinalOnlyLabelError) as exc_info:
        LABELS.final_only_v1_labels(tokenizer, with_think)
    assert exc_info.value.code == "think_in_assistant"

    # 旧路径对模板自动补出的空 think 前缀无法稳定构造，而新路径可无歧义监督成品。
    _, labels, _ = LABELS.final_only_v1_labels(tokenizer, _messages(assistant=_valid_assistant()))
    assert any(value != -100 for value in labels)


def test_p3_explicit_route_uses_final_only_mask_and_eos(tokenizer: Any) -> None:
    messages = _messages(assistant=_valid_assistant("第一句。\n第二句。"))
    full_ids, labels, first_supervised = P3.assistant_labels(
        tokenizer,
        messages,
        label_recipe="final_only_v1",
    )

    assert len(full_ids) == len(labels)
    assert first_supervised > 0
    assert all(value == -100 for value in labels[:first_supervised])
    assert any(value != -100 for value in labels[first_supervised:])
    assert tokenizer.eos_token_id in labels[first_supervised:]

    audit = P3.template_audit(
        tokenizer,
        [{"id": "final-only-route", "messages": messages}],
        max_seq_length=len(full_ids) + 1,
        label_recipe="final_only_v1",
    )
    assert audit["status"] == "PASS", audit["failures"]
    assert audit["label_recipe"] == "final_only_v1"
    assert audit["samples"][0]["label_recipe"] == "final_only_v1"
    assert audit["minimal_probe"]["label_recipe"] == "final_only_v1"


def test_p3_route_runs_without_model_or_gpu() -> None:
    tokenizer = _FakeTokenizer()
    messages = _messages(assistant=_valid_assistant("第一句。\n第二句。"))
    full_ids, labels, first_supervised = P3.assistant_labels(
        tokenizer,
        messages,
        label_recipe="final_only_v1",
    )

    assert len(full_ids) == len(labels)
    assert all(value == -100 for value in labels[:first_supervised])
    assert tokenizer.eos_token_id in labels[first_supervised:]
    assert labels[-2] == tokenizer.eos_token_id or tokenizer.eos_token_id in labels

    legacy_messages = _messages(
        assistant="<think>旧路径。</think>\n\n" + _valid_assistant()
    )
    legacy_ids, legacy_labels, legacy_prompt = P3.assistant_labels(tokenizer, legacy_messages)
    assert len(legacy_ids) == len(legacy_labels)
    assert all(value == -100 for value in legacy_labels[:legacy_prompt])
    assert any(value != -100 for value in legacy_labels[legacy_prompt:])


def test_p3_default_route_remains_legacy(tokenizer: Any) -> None:
    messages = _messages(
        assistant="<think>旧路径的规划。</think>\n\n" + _valid_assistant()
    )
    full_ids, labels, prompt_length = P3.assistant_labels(tokenizer, messages)

    assert len(full_ids) == len(labels)
    assert prompt_length > 0
    assert all(value == -100 for value in labels[:prompt_length])
    assert any(value != -100 for value in labels[prompt_length:])


def test_p3_cli_exposes_explicit_label_recipe(monkeypatch: Any) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        ["p3_training_smoke.py", "--label-recipe", "final_only_v1"],
    )
    assert P3.parse_args().label_recipe == "final_only_v1"


def test_repeated_user_text_unicode_and_newlines_are_not_boundary_guesses(tokenizer: Any) -> None:
    user = "用户原文：请保留“雨停了”这句，并检查重复文本。"
    body = f"正文再次出现用户原文：{user}\n第二行保留换行。"
    full_ids, labels, stats = LABELS.final_only_v1_labels(
        tokenizer,
        _messages(assistant=_valid_assistant(body), user=user),
    )
    assert stats["body_characters"] == len("\n\n" + body)
    assert stats["body_tokens"] == stats["supervised_body_tokens"]
    assert sum(value != -100 for value in labels) > 0
    assert len(full_ids) == len(labels)


@pytest.mark.parametrize(
    ("assistant", "code"),
    [
        ("<conception>设计</conception>\n\n", "body_empty"),
        ("只有正文，没有设计块。", "conception_count"),
        ("<conception>设计</conception>\n\n<think>正文内推理</think>", "think_in_assistant"),
        (
            "<conception>一</conception>\n\n正文。<conception>二</conception>",
            "conception_count",
        ),
        (
            "前置文字\n<conception>设计</conception>\n\n正文。",
            "conception_position",
        ),
    ],
)
def test_invalid_final_content_fails_closed(tokenizer: Any, assistant: str, code: str) -> None:
    with pytest.raises(LABELS.FinalOnlyLabelError) as exc_info:
        LABELS.final_only_v1_labels(tokenizer, _messages(assistant=assistant))
    assert exc_info.value.code == code


def test_tools_and_multiple_assistant_messages_are_rejected(tokenizer: Any) -> None:
    tool_message = _messages(assistant=_valid_assistant())
    tool_message[-1]["tool_calls"] = []
    with pytest.raises(LABELS.FinalOnlyLabelError) as exc_info:
        LABELS.final_only_v1_labels(tokenizer, tool_message)
    assert exc_info.value.code == "tools"

    multiple_assistants = _messages(assistant=_valid_assistant())
    multiple_assistants.append({"role": "assistant", "content": "第二条。"})
    with pytest.raises(LABELS.FinalOnlyLabelError) as exc_info:
        LABELS.final_only_v1_labels(tokenizer, multiple_assistants)
    assert exc_info.value.code == "message_layout"

    with pytest.raises(LABELS.FinalOnlyLabelError) as exc_info:
        LABELS.final_only_v1_labels(tokenizer, _messages(assistant=_valid_assistant()), tools=[{"name": "x"}])
    assert exc_info.value.code == "tools"


@pytest.mark.parametrize("marker", ["<|im_start|>", "<|im_end|>", "<|endoftext|>"])
def test_retained_message_control_tokens_are_rejected(tokenizer: Any, marker: str) -> None:
    with pytest.raises(LABELS.FinalOnlyLabelError) as exc_info:
        LABELS.final_only_v1_labels(
            tokenizer,
            _messages(assistant=_valid_assistant(f"正文不应保留 {marker}。")),
        )
    assert exc_info.value.code == "control_token_in_assistant"


def test_four_frozen_real_contexts_accept_an_artificial_short_finished_work(tokenizer: Any) -> None:
    if not REAL_ASSEMBLED.is_file():
        pytest.skip(f"冻结真实 context 不存在：{REAL_ASSEMBLED}")
    rows = {
        row["id"]: row
        for row in (
            json.loads(line)
            for line in REAL_ASSEMBLED.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    }
    missing = [sample_id for sample_id in REAL_IDS if sample_id not in rows]
    if missing:
        pytest.skip(f"冻结真实 context 缺少：{missing}")

    for sample_id in REAL_IDS:
        row = rows[sample_id]
        assert row.get("tools") == []
        messages = copy.deepcopy(row["messages"][:2])
        messages.append(
            {
                "role": "assistant",
                "content": _valid_assistant(
                    f"人工短正确作品（{sample_id}）。\n动作在当前单元自然收束，保留 Unicode：灯、é。"
                ),
            }
        )
        full_ids, labels, stats = LABELS.final_only_v1_labels(tokenizer, messages)
        assert len(full_ids) == len(labels)
        assert stats["offsets_verified"] is True
        assert stats["template_verified"] is True
        assert stats["body_tokens"] == stats["supervised_body_tokens"]
        assert labels[stats["eos_token_index"]] == full_ids[stats["eos_token_index"]]


class _BrokenEncoding:
    def __init__(self, ids: list[int], offsets: list[tuple[int, int]]) -> None:
        self.ids = ids
        self.offsets = offsets


class _BrokenBatch(dict[str, Any]):
    def __init__(
        self,
        source: Any,
        *,
        omit_offsets: bool = False,
        cross_boundary_at: int | None = None,
    ) -> None:
        super().__init__(source)
        ids = [int(value) for value in source["input_ids"]]
        offsets = [tuple(value) for value in source["offset_mapping"]]
        if cross_boundary_at is not None:
            start_index = next(index for index, item in enumerate(offsets) if item[0] == cross_boundary_at)
            previous_start, _ = offsets[start_index - 1]
            current_start, current_end = offsets[start_index]
            offsets[start_index - 1] = (previous_start, current_start + 1)
            offsets[start_index] = (current_start + 1, current_end)
        if omit_offsets:
            self.pop("offset_mapping", None)
        else:
            self["offset_mapping"] = offsets
        self.encodings = [_BrokenEncoding(ids, offsets)]


class _BrokenTokenizer:
    def __init__(self, base: Any, *, omit_offsets: bool = False, cross_boundary: bool = False) -> None:
        self.base = base
        self.omit_offsets = omit_offsets
        self.cross_boundary = cross_boundary
        self.eos_token = base.eos_token
        self.eos_token_id = base.eos_token_id

    def apply_chat_template(self, messages: Any, **kwargs: Any) -> Any:
        result = self.base.apply_chat_template(messages, **kwargs)
        if kwargs.get("tokenize") is True:
            boundary_start = None
            if self.cross_boundary:
                rendered = self.base.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=False,
                    tools=None,
                )
                system_text = messages[0]["content"]
                user_text = messages[1]["content"]
                prefix = (
                    f"<|im_start|>system\n{system_text}<|im_end|>\n"
                    f"<|im_start|>user\n{user_text}<|im_end|>\n"
                    f"<|im_start|>assistant\n"
                )
                boundary_start = len(prefix) + len("<think>\n\n</think>\n\n")
            return _BrokenBatch(
                result,
                omit_offsets=self.omit_offsets,
                cross_boundary_at=boundary_start,
            )
        return result


def test_missing_offsets_and_cross_boundary_tokens_fail_closed(tokenizer: Any) -> None:
    messages = _messages(assistant=_valid_assistant())
    broken_missing = _BrokenTokenizer(tokenizer, omit_offsets=True)
    with pytest.raises(LABELS.FinalOnlyLabelError) as exc_info:
        LABELS.final_only_v1_labels(broken_missing, messages)
    assert exc_info.value.code == "offset_missing"

    broken_cross = _BrokenTokenizer(tokenizer, cross_boundary=True)
    with pytest.raises(LABELS.FinalOnlyLabelError) as exc_info:
        LABELS.final_only_v1_labels(broken_cross, messages)
    assert exc_info.value.code in {"cross_boundary_token", "offset_missing"}
