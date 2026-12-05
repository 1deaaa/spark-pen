"""训练前核实完整序列，并用公共分块器选择有出处的真实前文末窗。"""

from __future__ import annotations

import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "benchmark"))

from sparkbench.contract import import_sparkarc_story_modules
from final_only_labels import final_only_v1_labels

HISTORY_PROFILE = "real_previous_last_window_1024_v1"
HISTORY_TOKENS = 1024
TRAIN_WINDOW = 16384


def previous_window(source: Path, tokenizer, mode: str) -> tuple[str, dict]:
    _arc, novel, _metrics = import_sparkarc_story_modules()
    from core.file_ingest.chunking import TokenTextSplitter

    class ExactSplitter(TokenTextSplitter):
        def estimate(self, text):
            return len(tokenizer.encode(text, add_special_tokens=False))

    raw = source.read_bytes()
    body = novel.clean_novel_visible_text(raw.decode("utf-8-sig"))
    if mode == "script":
        from story.arc_safety import sanitize_arc_for_ai_context
        body = sanitize_arc_for_ai_context(body, allow_visual_illustration=False, allowed_background_ids=set())
    heading = "【真实前文末窗节选，非全文；未展示原文另行保留，不得推断新事件】\n"
    budget = HISTORY_TOKENS - len(tokenizer.encode(heading, add_special_tokens=False)) - 8
    chunks = ExactSplitter(chunk_tokens=budget, min_tokens=1, max_tokens=budget).split(body)
    if not chunks:
        raise ValueError("真实前文没有可用正文")
    selected = heading + chunks[-1].text
    tokens = len(tokenizer.encode(selected, add_special_tokens=False))
    if tokens > HISTORY_TOKENS:
        raise ValueError("公共分块器的实测末窗超过指定预算")
    return selected, {"profile": HISTORY_PROFILE, "source_path": str(source.resolve()),
                      "source_sha256": hashlib.sha256(raw).hexdigest(), "source_chars": len(body),
                      "selection": "last_native_chunk", "chunk_index": chunks[-1].index,
                      "chunk_count": len(chunks), "selected_tokens": tokens,
                      "full_history_injected": len(chunks) == 1, "target_rewritten": False}


def training_shape(record: dict, tokenizer) -> dict:
    ids, labels, stats = final_only_v1_labels(tokenizer, record["messages"])
    return {"full_tokens": len(ids), "supervised_tokens": sum(value != -100 for value in labels),
            "eos_supervised": stats["eos_in_supervision"], "window": TRAIN_WINDOW,
            "fits_window": len(ids) <= TRAIN_WINDOW, "target_truncated": False}
