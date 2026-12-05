"""前文选取在生成前披露，完整训练target从不被截短。"""

import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sft-data-gen"))
import context_training_budget as budget


class CharTokenizer:
    def encode(self, text, **kwargs):
        return list(text)


def test_previous_window_has_true_source_retained_end_and_explicit_excerpt_notice(tmp_path):
    source = tmp_path / "previous.md"
    raw = "<conception>这是规划，不能当已发生事实。</conception>\n\n" + "甲没有开门。\n\n" * 500 + "乙把钥匙收回口袋。"
    source.write_text(raw, encoding="utf-8")
    selected, meta = budget.previous_window(source, CharTokenizer(), "novel")
    assert "非全文" in selected
    assert selected.endswith("乙把钥匙收回口袋。")
    assert "这是规划" not in selected
    assert len(selected) <= 1024
    assert meta["source_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert meta["chunk_count"] > 1
    assert meta["target_rewritten"] is False
    assert source.read_text(encoding="utf-8") == raw


def test_arc_history_keeps_speaker_markup_and_has_no_planning_metadata(tmp_path):
    source = tmp_path / "previous.arc"
    source.write_text("<conception>仅规划。</conception>\n\n# 门前\n\n[甲]\n门还没开。", encoding="utf-8")
    selected, meta = budget.previous_window(source, CharTokenizer(), "script")
    assert "[甲]" in selected and "门还没开。" in selected
    assert "仅规划" not in selected
    assert meta["full_history_injected"] is True


@pytest.mark.parametrize("size,expected", [(16384, True), (16385, False)])
def test_full_sequence_boundary_does_not_trim_target(monkeypatch, size, expected):
    messages = [{"role": "assistant", "content": "原稿保持不变"}]
    def fake_labels(tokenizer, actual):
        assert actual is messages
        return [1] * size, [-100] * 100 + [2] * (size - 100), {"eos_in_supervision": True}
    monkeypatch.setattr(budget, "final_only_v1_labels", fake_labels)
    result = budget.training_shape({"messages": messages}, object())
    assert result["fits_window"] is expected
    assert result["full_tokens"] == size
    assert result["target_truncated"] is False
