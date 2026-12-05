"""补测合并必须保留完整公开题与失败原文。"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from independent_eval.prefix_followup import ordered_complete


def test_merge_restores_task_order_without_rewriting_content():
    a = {'task_id': 'a', 'content': '失败原文'}
    b = {'task_id': 'b', 'content': '另一篇'}
    result = ordered_complete([[b], [a]], [{'task_id': 'a'}, {'task_id': 'b'}])
    assert result == [a, b] and result[0] is a


@pytest.mark.parametrize('parts', [[[{'task_id': 'a'}]],
    [[{'task_id': 'a'}], [{'task_id': 'a'}]],
    [[{'task_id': 'a'}, {'task_id': 'b'}, {'task_id': 'c'}]]])
def test_merge_rejects_missing_duplicate_or_extra(parts):
    with pytest.raises(ValueError):
        ordered_complete(parts, [{'task_id': 'a'}, {'task_id': 'b'}])
