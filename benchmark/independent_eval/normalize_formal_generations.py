"""补回 HF ``generate`` 已消费的 assistant 内容前缀。

``formal_sft_runner`` 的原始 token continuation 仍会保存在输出行中；本工具只生成
新的派生 JSONL 和审计 manifest，不覆盖原始评测证据。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
SFT_DIR = ROOT / "sft-data-gen"
if str(SFT_DIR) not in sys.path:
    sys.path.insert(0, str(SFT_DIR))

import formal_sft_runner as runner  # noqa: E402


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_no} 不是 JSON 对象")
            rows.append(value)
    return rows


def load_tokenizer(model: Path) -> Any:
    from transformers import AutoProcessor, AutoTokenizer

    try:
        processor = AutoProcessor.from_pretrained(model, local_files_only=True)
        tokenizer = getattr(processor, "tokenizer", None)
        if tokenizer is not None:
            return tokenizer
    except Exception:  # noqa: BLE001 - 回退路径仍会给出最终加载错误
        pass
    return AutoTokenizer.from_pretrained(model, local_files_only=True)


def normalize_rows(
    generations: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    tokenizer: Any,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    task_by_id = {str(row.get("task_id") or row.get("id")): row for row in tasks}
    if len(task_by_id) != len(tasks):
        raise ValueError("评测任务 task_id 缺失或重复")

    normalized: list[dict[str, Any]] = []
    transformations: list[dict[str, str]] = []
    for row in generations:
        task_id = str(row.get("task_id") or "")
        task = task_by_id.get(task_id)
        if task is None:
            raise ValueError(f"生成结果找不到对应评测任务：{task_id!r}")
        messages = task.get("messages") or []
        prompt_messages = messages[:-1] if messages and messages[-1].get("role") == "assistant" else messages
        prefix = runner.assistant_generation_prefix(tokenizer, prompt_messages)
        original_content = str(row.get("content") or "")
        recorded_prefix = row.get("assistant_prefix")
        if recorded_prefix not in (None, "", prefix):
            raise ValueError(f"生成结果的 assistant_prefix 与当前模板冲突：{task_id!r}")
        if original_content.startswith(prefix):
            raw_continuation = str(row.get("raw_continuation") or original_content[len(prefix) :])
            action = "already_normalized"
        else:
            raw_continuation = str(row.get("raw_continuation") or original_content)
            action = "prefix_restored"
        content = prefix + raw_continuation
        updated = dict(row)
        updated.update(
            {
                "raw_continuation": raw_continuation,
                "raw_continuation_chars": len(raw_continuation),
                "assistant_prefix": prefix,
                "content": content,
                "generated_chars": len(content),
            }
        )
        normalized.append(updated)
        transformations.append({"task_id": task_id, "action": action, "assistant_prefix": prefix})
    return normalized, transformations


def main() -> int:
    parser = argparse.ArgumentParser(description="规范化 formal HF 评测的 assistant 消息信封")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    input_path = args.input.resolve()
    tasks_path = args.tasks.resolve()
    model_path = args.model.resolve()
    output_path = args.output.resolve()
    if output_path == input_path:
        raise ValueError("禁止覆盖原始生成文件")

    tokenizer = load_tokenizer(model_path)
    rows, transformations = normalize_rows(
        load_jsonl(input_path),
        load_jsonl(tasks_path),
        tokenizer,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    manifest = {
        "schema_version": "sparkpen-formal-generation-envelope-normalization-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input": str(input_path),
        "input_sha256": sha256_file(input_path),
        "tasks": str(tasks_path),
        "tasks_sha256": sha256_file(tasks_path),
        "model": str(model_path),
        "chat_template_sha256": sha256_file(model_path / "chat_template.jinja"),
        "output": str(output_path),
        "output_sha256": sha256_file(output_path),
        "row_count": len(rows),
        "transformations": transformations,
    }
    manifest_path = output_path.with_suffix(output_path.suffix + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
