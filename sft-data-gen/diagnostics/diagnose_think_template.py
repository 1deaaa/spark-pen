"""只读诊断 SparkArc 消息协议与本地 chat template 的 think 边界。

脚本只加载 tokenizer，在内存中构造短 fixture，并调用训练侧现有的
``assistant_labels``。它不加载模型权重、不执行 GPU、不写入任何文件。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
SFT_ROOT = HERE.parent
if str(SFT_ROOT) not in sys.path:
    sys.path.insert(0, str(SFT_ROOT))

from p3_training_smoke import assistant_labels  # noqa: E402


FIXTURES = {
    "nonempty_think": "<think>计划一句短句。</think>\n\n<conception>保持一句话。</conception>\n\n雨停了。",
    "empty_think": "<think>\n</think>\n\n<conception>保持一句话。</conception>\n\n雨停了。",
    "conception_only": "<conception>保持一句话。</conception>\n\n雨停了。",
}
BASE_MESSAGES = [
    {"role": "system", "content": "你是短 fixture 测试器。"},
    {"role": "user", "content": "请输出一个短故事。"},
]


def _ids(result: Any) -> list[int]:
    values = result["input_ids"] if isinstance(result, dict) else result.input_ids
    if hasattr(values, "tolist"):
        values = values.tolist()
    if values and isinstance(values[0], list):
        values = values[0]
    return [int(value) for value in values]


def _render(tokenizer: Any, messages: list[dict[str, str]], *, generation: bool, thinking: Any) -> str:
    kwargs = {"tokenize": False, "add_generation_prompt": generation}
    if thinking is not None:
        kwargs["enable_thinking"] = thinking
    return str(tokenizer.apply_chat_template(messages, **kwargs))


def _tokenize(tokenizer: Any, messages: list[dict[str, str]], *, generation: bool, thinking: Any) -> list[int]:
    kwargs = {"tokenize": True, "add_generation_prompt": generation, "return_dict": True}
    if thinking is not None:
        kwargs["enable_thinking"] = thinking
    return _ids(tokenizer.apply_chat_template(messages, **kwargs))


def _first_difference(left: list[int], right: list[int]) -> int | None:
    for index, (left_value, right_value) in enumerate(zip(left, right)):
        if left_value != right_value:
            return index
    return None if len(left) == len(right) else min(len(left), len(right))


class _DisableThinkingWrapper:
    """让现有 assistant_labels 在不改源码的情况下使用 enable_thinking=False。"""

    def __init__(self, tokenizer: Any) -> None:
        self._tokenizer = tokenizer
        self.eos_token_id = tokenizer.eos_token_id

    def apply_chat_template(self, messages: list[dict[str, str]], **kwargs: Any) -> Any:
        kwargs["enable_thinking"] = False
        return self._tokenizer.apply_chat_template(messages, **kwargs)


def _assistant_label_result(tokenizer: Any, messages: list[dict[str, str]], *, thinking: Any) -> dict[str, Any]:
    label_tokenizer = tokenizer if thinking is None else _DisableThinkingWrapper(tokenizer)
    try:
        full_ids, labels, prompt_length = assistant_labels(label_tokenizer, messages)
    except Exception as exc:  # noqa: BLE001 - 诊断必须保留真实失败边界
        return {"status": "error", "type": type(exc).__name__, "message": str(exc)}
    target = labels[prompt_length:]
    eos_id = tokenizer.eos_token_id
    return {
        "status": "ok",
        "full_tokens": len(full_ids),
        "prompt_tokens": prompt_length,
        "assistant_target_tokens": sum(value != -100 for value in target),
        "prompt_all_ignored": all(value == -100 for value in labels[:prompt_length]),
        "target_first_offset": prompt_length,
        "target_last_offset_exclusive": len(full_ids),
        "eos_in_target": eos_id is not None and int(eos_id) in target,
    }


def _audit_case(tokenizer: Any, name: str, content: str, thinking: Any) -> dict[str, Any]:
    messages = [*BASE_MESSAGES, {"role": "assistant", "content": content}]
    prompt_messages = messages[:-1]
    prompt_ids = _tokenize(tokenizer, prompt_messages, generation=True, thinking=thinking)
    full_ids = _tokenize(tokenizer, messages, generation=False, thinking=thinking)
    prefix_equal = full_ids[: len(prompt_ids)] == prompt_ids
    result: dict[str, Any] = {
        "fixture": name,
        "enable_thinking": "default" if thinking is None else False,
        "raw_prompt": _render(tokenizer, prompt_messages, generation=True, thinking=thinking),
        "raw_full": _render(tokenizer, messages, generation=False, thinking=thinking),
        "prompt_tokens": len(prompt_ids),
        "full_tokens": len(full_ids),
        "prefix_equal": prefix_equal,
        "first_token_diff": _first_difference(prompt_ids, full_ids),
        "eos_id": tokenizer.eos_token_id,
        "assistant_labels": _assistant_label_result(tokenizer, messages, thinking=thinking),
    }
    if prefix_equal:
        target = full_ids[len(prompt_ids) :]
        result.update(
            {
                "assistant_target_tokens": len(target),
                "target_first_offset": len(prompt_ids),
                "target_last_offset_exclusive": len(full_ids),
                "eos_in_target": tokenizer.eos_token_id is not None
                and int(tokenizer.eos_token_id) in target,
            }
        )
    else:
        result.update(
            {
                "assistant_target_tokens": None,
                "target_first_offset": None,
                "target_last_offset_exclusive": None,
                "eos_in_target": None,
            }
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="只读诊断 think/conception 与 chat template 的边界")
    parser.add_argument("--model", type=Path, required=True, help="本地 tokenizer/model 目录")
    args = parser.parse_args()

    from transformers import AutoTokenizer, __version__ as transformers_version

    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    template = str(tokenizer.chat_template or "")
    report = {
        "model_path": str(args.model.resolve()),
        "tokenizer_class": type(tokenizer).__name__,
        "transformers_version": transformers_version,
        "chat_template_sha256": hashlib.sha256(template.encode("utf-8")).hexdigest(),
        "chat_template_reads_enable_thinking": "enable_thinking" in template,
        "eos_token": tokenizer.eos_token,
        "eos_token_id": tokenizer.eos_token_id,
        "assistant_labels_source": str((SFT_ROOT / "p3_training_smoke.py").resolve()),
        "cases": [
            _audit_case(tokenizer, name, content, thinking)
            for thinking in (None, False)
            for name, content in FIXTURES.items()
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
