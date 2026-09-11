"""为无工具专有成品构造 ``final_only_v1`` 监督 mask。

这个配方是离线资格实验，不改变历史 ``assistant_labels``。它只接受严格的
``system/user/assistant`` 三消息，并且只监督最终 assistant 的 conception、正文和
EOS。模板自动补出的空 think 区域、消息控制区和 EOS 后的换行都会被忽略。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, NoReturn


RECIPE_NAME = "final_only_v1"
_IM_START = "<|im_start|>"
_IM_END = "<|im_end|>"
_THINK_BLOCK = "<think>\n\n</think>\n\n"
_ALLOWED_MESSAGE_KEYS = {"role", "content"}
_CONTROL_TOKEN_FALLBACKS = (
    "<|im_start|>",
    "<|im_end|>",
    "<|endoftext|>",
    "<|assistant|>",
    "<|user|>",
    "<|system|>",
    "<|tool|>",
    "<|start_header_id|>",
    "<|end_header_id|>",
    "<|eot_id|>",
)


class FinalOnlyLabelError(ValueError):
    """带稳定拒绝码的 fail-closed 标注错误。"""

    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{RECIPE_NAME}:{code}: {detail}")


def _reject(code: str, detail: str) -> NoReturn:
    raise FinalOnlyLabelError(code, detail)


def _one_dimensional(value: Any, *, field: str) -> list[Any]:
    """把单条 BatchEncoding 字段规整为一维，并拒绝隐式批处理。"""

    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, (tuple, list)) and len(value) == 1 and isinstance(value[0], list):
        value = value[0]
    if not isinstance(value, (tuple, list)):
        _reject("encoding_shape", f"{field} 不是一维序列")
    if any(isinstance(item, (tuple, list)) for item in value):
        _reject("encoding_shape", f"{field} 仍包含批次维度")
    return list(value)


def _offsets(value: Any) -> list[tuple[int, int]]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, (tuple, list)) and len(value) == 1 and isinstance(value[0], list):
        value = value[0]
    if not isinstance(value, (tuple, list)):
        _reject("offset_missing", "offset_mapping 不是一维序列")
    raw = list(value)
    parsed: list[tuple[int, int]] = []
    for index, item in enumerate(raw):
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            _reject("offset_missing", f"offset_mapping[{index}] 不是二元区间")
        start, end = item
        if not isinstance(start, int) or not isinstance(end, int):
            _reject("offset_missing", f"offset_mapping[{index}] 含非整数边界")
        parsed.append((start, end))
    return parsed


def _validate_messages(
    messages: Any,
    *,
    tools: Sequence[Any] | None,
    documents: Sequence[Any] | None,
) -> tuple[str, str, str]:
    if not isinstance(messages, (list, tuple)) or len(messages) != 3:
        _reject("message_layout", "只允许 system/user/assistant 三条消息")
    if tools:
        _reject("tools", "final_only_v1 不接受 tools")
    if documents:
        _reject("tools", "final_only_v1 不接受 documents")

    roles = [message.get("role") if isinstance(message, Mapping) else None for message in messages]
    if roles != ["system", "user", "assistant"]:
        _reject("message_layout", f"消息角色必须严格为 system/user/assistant，实际为 {roles!r}")

    contents: list[str] = []
    for index, message in enumerate(messages):
        if not isinstance(message, Mapping):
            _reject("message_layout", f"第 {index} 条消息不是对象")
        extra_keys = set(message) - _ALLOWED_MESSAGE_KEYS
        if extra_keys:
            _reject("tools", f"第 {index} 条消息包含未允许字段：{sorted(map(str, extra_keys))}")
        content = message.get("content")
        if not isinstance(content, str):
            _reject("message_content", f"第 {index} 条消息 content 必须是字符串")
        contents.append(content)
    return contents[0], contents[1], contents[2]


def validate_final_only_conception(content: str) -> tuple[int, str]:
    """校验 final_only_v1 成品的 conception 位置并返回正文区间。

    这是不依赖 tokenizer 的协议真相源；原稿审计、装配后审计和标签器都必须
    复用它，避免各层对“唯一且置顶”的定义漂移。
    """

    if content.count("<conception>") != 1 or content.count("</conception>") != 1:
        _reject("conception_count", "最终 assistant 必须有且只有一个 conception 块")
    if not content.startswith("<conception>"):
        _reject("conception_position", "conception 必须从最终 assistant 内容开头开始")

    opening_length = len("<conception>")
    closing_start = content.find("</conception>", opening_length)
    if closing_start < 0:
        _reject("conception_missing", "缺少 conception 闭合标签")
    conception_end = closing_start + len("</conception>")
    conception_text = content[opening_length:closing_start]
    body = content[conception_end:]
    if not conception_text.strip():
        _reject("conception_empty", "conception 内容不能为空")
    if not body.strip():
        _reject("body_empty", "正文内容不能为空")
    return conception_end, body


def _validate_assistant_content(content: str, *, tokenizer: Any) -> tuple[int, str]:
    if "<think>" in content or "</think>" in content:
        _reject("think_in_assistant", "最终 assistant 正文不得包含 think 标签")
    control_tokens = set(_CONTROL_TOKEN_FALLBACKS)
    for token in getattr(tokenizer, "all_special_tokens", ()) or ():
        if isinstance(token, str) and token:
            control_tokens.add(token)
    retained = sorted(token for token in control_tokens if token in content)
    if retained:
        _reject(
            "control_token_in_assistant",
            f"最终 assistant 不得保留消息控制 token：{retained!r}",
        )
    return validate_final_only_conception(content)


def _span_indices(
    offsets: list[tuple[int, int]],
    start: int,
    end: int,
    *,
    name: str,
) -> list[int]:
    if start >= end:
        _reject("span_empty", f"{name} 区间为空")
    indices: list[int] = []
    for index, (token_start, token_end) in enumerate(offsets):
        if token_end <= start or token_start >= end:
            continue
        if token_start < start or token_end > end:
            _reject(
                "cross_boundary_token",
                f"token {index} 跨越 {name} 边界：({token_start}, {token_end}) vs ({start}, {end})",
            )
        indices.append(index)
    if not indices:
        _reject("no_supervision", f"{name} 没有对应 token")
    return indices


def _overlap_indices(
    offsets: list[tuple[int, int]],
    start: int,
    end: int,
    *,
    name: str,
) -> list[int]:
    """收集成品内部区间的相交 token；允许单 token 合并跨过 conception/body。"""

    if start >= end:
        _reject("span_empty", f"{name} 区间为空")
    indices = [
        index
        for index, (token_start, token_end) in enumerate(offsets)
        if token_end > start and token_start < end
    ]
    if not indices:
        _reject("no_supervision", f"{name} 没有对应 token")
    return indices


def final_only_v1_labels(
    tokenizer: Any,
    messages: list[dict[str, Any]],
    *,
    tools: Sequence[Any] | None = None,
    documents: Sequence[Any] | None = None,
) -> tuple[list[int], list[int], dict[str, Any]]:
    """用一次完整模板分词构造 ``final_only_v1`` mask。

    返回 ``(input_ids, labels, stats)``。模板结构、offset 覆盖或消息协议有任何
    不确定性都会抛出 ``FinalOnlyLabelError``，绝不通过猜测补齐边界。
    """

    system_text, user_text, assistant_text = _validate_messages(
        messages,
        tools=tools,
        documents=documents,
    )
    conception_end, body = _validate_assistant_content(assistant_text, tokenizer=tokenizer)

    eos_token = getattr(tokenizer, "eos_token", None)
    eos_token_id = getattr(tokenizer, "eos_token_id", None)
    if eos_token != _IM_END or eos_token_id is None:
        _reject("template_eos", "本配方要求 eos_token 为 <|im_end|> 且存在 eos_token_id")
    try:
        eos_token_id = int(eos_token_id)
    except (TypeError, ValueError):
        _reject("template_eos", "eos_token_id 不是整数")

    rendered = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=False,
        tools=None,
    )
    if not isinstance(rendered, str):
        _reject("template_render", "完整模板渲染结果不是字符串")

    prefix = (
        f"{_IM_START}system\n{system_text}{_IM_END}\n"
        f"{_IM_START}user\n{user_text}{_IM_END}\n"
        f"{_IM_START}assistant\n"
    )
    content_start = len(prefix) + len(_THINK_BLOCK)
    eos_start = content_start + len(assistant_text)
    eos_end = eos_start + len(_IM_END)
    expected_rendered = prefix + _THINK_BLOCK + assistant_text + f"{_IM_END}\n"
    if rendered != expected_rendered:
        _reject("template_suffix", "模板没有严格生成预期的空 think、成品和 EOS 后缀")
    if rendered[content_start:eos_start] != assistant_text or rendered[eos_start:eos_end] != _IM_END:
        _reject("template_boundary", "assistant 内容或 EOS 边界与模板渲染不一致")

    try:
        encoded = tokenizer.apply_chat_template(
            messages,
            tokenize=True,
            add_generation_prompt=False,
            return_dict=True,
            tokenizer_kwargs={"return_offsets_mapping": True},
            tools=None,
        )
    except Exception as exc:
        _reject("offset_missing", f"完整 tokenization 无法返回 offsets：{exc}")
    if not isinstance(encoded, Mapping) or "input_ids" not in encoded or "offset_mapping" not in encoded:
        _reject("offset_missing", "完整 tokenization 缺少 input_ids 或 offset_mapping")

    full_ids_raw = _one_dimensional(encoded["input_ids"], field="input_ids")
    try:
        full_ids = [int(value) for value in full_ids_raw]
    except (TypeError, ValueError):
        _reject("raw_ids_mismatch", "input_ids 含无法转换为整数的值")
    offsets = _offsets(encoded["offset_mapping"])
    if not full_ids or len(full_ids) != len(offsets):
        _reject("raw_ids_mismatch", "input_ids 与 offset_mapping 长度不一致或为空")

    # BatchEncoding 的 backend Encoding 是同一次分词的原始逐项结果；对其做逐项
    # 比对，防止后续逻辑误用重新分词、切片或最长公共前缀推导出的 ID。
    encodings = getattr(encoded, "encodings", None)
    if not encodings or len(encodings) != 1:
        _reject("raw_ids_mismatch", "完整 tokenization 缺少单条 backend Encoding")
    backend_encoding = encodings[0]
    backend_ids = [int(value) for value in list(backend_encoding.ids)]
    backend_offsets = [tuple(item) for item in list(backend_encoding.offsets)]
    if len(backend_ids) != len(full_ids) or len(backend_offsets) != len(offsets):
        _reject("raw_ids_mismatch", "BatchEncoding 与 backend Encoding 长度不一致")
    for index, (raw_id, backend_id) in enumerate(zip(full_ids, backend_ids)):
        if raw_id != backend_id:
            _reject("raw_ids_mismatch", f"input_ids[{index}] 与 backend Encoding.ids 不一致")
    for index, (raw_offset, backend_offset) in enumerate(zip(offsets, backend_offsets)):
        if raw_offset != backend_offset:
            _reject("offset_mismatch", f"offset_mapping[{index}] 与 backend Encoding.offsets 不一致")

    attention_mask = encoded.get("attention_mask")
    if attention_mask is not None:
        mask_values = _one_dimensional(attention_mask, field="attention_mask")
        if len(mask_values) != len(full_ids) or any(int(value) != 1 for value in mask_values):
            _reject("encoding_shape", "不允许 padding 或截断后的 attention_mask")

    covered_end = 0
    previous_start = 0
    for index, (start, end) in enumerate(offsets):
        if start < 0 or end <= start or end > len(rendered):
            _reject("offset_missing", f"offset_mapping[{index}] 越界或为空：({start}, {end})")
        if index and start < previous_start:
            _reject("offset_missing", f"offset_mapping 在 token {index} 处没有按文本顺序排列")
        if start > covered_end:
            _reject("offset_missing", f"offset_mapping 在 token {index} 处存在未覆盖文本")
        covered_end = max(covered_end, end)
        previous_start = start
    if offsets[0][0] != 0 or covered_end != len(rendered):
        _reject("offset_missing", "offset_mapping 没有完整覆盖模板渲染文本")

    think_start = len(prefix)
    think_end = content_start
    think_indices = _span_indices(offsets, think_start, think_end, name="空 think")
    # conception 与正文同属最终成品监督区。若 tokenizer 将内部边界合并到一个
    # token，仍应监督该 token；只有输入/输出与 EOS 等真实边界需要 fail closed。
    conception_indices = _overlap_indices(
        offsets, content_start, content_start + conception_end, name="conception"
    )
    body_start = content_start + conception_end
    body_indices = _overlap_indices(offsets, body_start, eos_start, name="正文")
    content_indices = _span_indices(offsets, content_start, eos_start, name="assistant 成品")
    eos_indices = _span_indices(offsets, eos_start, eos_end, name="EOS")
    if len(eos_indices) != 1 or full_ids[eos_indices[0]] != eos_token_id:
        _reject("eos_boundary", "EOS 没有作为独立的最终监督 token 出现")

    labels = [-100] * len(full_ids)
    for index in content_indices + eos_indices:
        labels[index] = full_ids[index]

    if any(labels[index] != -100 for index in think_indices):
        _reject("think_mask", "模板生成的空 think 区域被错误监督")
    if not body_indices or any(labels[index] == -100 for index in body_indices):
        _reject("no_supervision", "正文 token 没有全部进入监督区")
    if not any(value != -100 for value in labels):
        _reject("no_supervision", "输入没有任何监督 token")
    eos_index = eos_indices[0]
    if labels[eos_index] == -100:
        _reject("eos_mask", "EOS 没有进入监督区")

    allowed_indices = set(content_indices + eos_indices)
    if any(value != -100 and index not in allowed_indices for index, value in enumerate(labels)):
        _reject("mask_leak", "system/user/模板控制区出现监督泄漏")

    stats = {
        "recipe": RECIPE_NAME,
        "full_tokens": len(full_ids),
        "ignored_tokens": sum(value == -100 for value in labels),
        "supervised_tokens": sum(value != -100 for value in labels),
        "think_tokens": len(think_indices),
        "conception_tokens": len(conception_indices),
        "body_tokens": len(body_indices),
        "supervised_body_tokens": sum(labels[index] != -100 for index in body_indices),
        "eos_token_index": eos_index,
        "eos_in_supervision": labels[eos_index] != -100,
        "assistant_content_characters": len(assistant_text),
        "conception_characters": conception_end,
        "body_characters": len(body),
        "rendered_characters": len(rendered),
        "offsets_verified": True,
        "template_verified": True,
    }
    return full_ids, labels, stats


def build_final_only_labels(
    tokenizer: Any,
    messages: list[dict[str, Any]],
    *,
    tools: Sequence[Any] | None = None,
    documents: Sequence[Any] | None = None,
) -> tuple[list[int], list[int], dict[str, Any]]:
    """兼容性别名，明确表示这是最终成品监督配方。"""

    return final_only_v1_labels(tokenizer, messages, tools=tools, documents=documents)


__all__ = [
    "FinalOnlyLabelError",
    "RECIPE_NAME",
    "build_final_only_labels",
    "final_only_v1_labels",
]
