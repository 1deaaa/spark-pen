from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "benchmark"))

from independent_eval.create_anchor_counterfactual import (
    COUNTERFACTUAL_ANCHOR,
    ORIGINAL_ANCHOR,
    build_counterfactual,
    load_source,
)


def test_anchor_counterfactual_changes_only_guidance() -> None:
    root = Path(__file__).resolve().parents[1]
    source, _ = load_source(root / "tasks" / "independent_eval_v1" / "dev.jsonl")
    task, manifest = build_counterfactual(source)
    assert task["task_id"] != source["task_id"]
    assert task["seed"] == source["seed"]
    assert task["messages"][0] == source["messages"][0]
    assert task["evaluation_contract"] == source["evaluation_contract"]
    assert ORIGINAL_ANCHOR not in task["guidance"]
    assert COUNTERFACTUAL_ANCHOR in task["guidance"]
    assert task["messages"][1] != source["messages"][1]
    assert manifest["changed_fields"] == ["guidance"]
