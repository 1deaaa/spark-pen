"""公开回归补集与原文合并的 CPU 契约测试。"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from independent_eval import continue_public_dev as subject
from sparkbench.measurement import derive_seed, digest_json


def test_subset_preserves_full_rows_and_rejects_drift():
    full = [{"task_id": name, "messages": [{"role": "user", "content": name}]} for name in ("a", "b")]
    assert subject.select_remaining(full, [full[0]]) == [full[1]]
    with pytest.raises(ValueError, match="原样子集"):
        subject.select_remaining(full, [{"task_id": "a", "messages": []}])
    with pytest.raises(ValueError, match="重复"):
        subject.select_remaining(full + [full[0]], [])


def make_runs(tmp_path, monkeypatch):
    full = [{"task_id": name, "messages": [{"role": "user", "content": name}]} for name in ("a", "b")]
    monkeypatch.setattr(subject, "frozen_inputs", lambda: (full, full[:1], full[1:]))
    for root, tasks in (("old", full[:1]), ("new", full[1:])):
        for side, filename in (("baseline", "baseline_generations.jsonl"), ("b1", "sft_generations.jsonl")):
            for seed in (3407, 3408):
                run = tmp_path / root / side / f"seed-{seed}"
                config = {key: "fixed" for key in subject.CONFIG_KEYS}
                subject.write_json(run / "run_config.json", config)
                subject.write_json(run / "environment.json", {key: "fixed" for key in subject.ENV_KEYS})
                rows = [{"task_id": t["task_id"], "actual_seed": derive_seed(t, seed), "repeat_seed": seed,
                         "messages_sha256": digest_json(t["messages"]), "prompt_token_ids_sha256": t["task_id"],
                         "template_sha256": "fixed", "decoding": {"temperature": 0.6},
                         "model_path": "base", "adapter_path": side,
                         "requested_max_new_tokens": 12288, "effective_max_new_tokens": 12288,
                         "content": "格式失败也保留的原文"} for t in tasks]
                subject.write_jsonl(run / "eval" / filename, rows)
    return tmp_path / "new/b1/seed-3407/eval/sft_generations.jsonl"


def test_prepare_and_assemble_do_not_modify_generations(tmp_path, monkeypatch):
    source = make_runs(tmp_path, monkeypatch)
    original = source.read_bytes()
    assert subject.execute(tmp_path / "old", tmp_path / "package")["status"] == "PREPARED_NOT_RUN"
    result = subject.execute(tmp_path / "old", tmp_path / "assembled", tmp_path / "new")
    assert result["status"] == "ASSEMBLED"
    rows = subject.load_jsonl(tmp_path / "assembled/b1/seed-3407.jsonl")
    assert [r["task_id"] for r in rows] == ["a", "b"]
    assert source.read_bytes() == original
    with pytest.raises(ValueError, match="覆盖"):
        subject.execute(tmp_path / "old", tmp_path / "assembled", tmp_path / "new")


@pytest.mark.parametrize("damage", ["missing", "duplicate", "seed", "prompt", "template", "config", "error", "pair", "environment", "identity"])
def test_assemble_rejects_invalid_evidence(tmp_path, monkeypatch, damage):
    source = make_runs(tmp_path, monkeypatch)
    rows = subject.load_jsonl(source)
    if damage == "missing": rows = []
    if damage == "duplicate": rows *= 2
    if damage == "seed": rows[0]["actual_seed"] += 1
    if damage == "prompt": rows[0]["messages_sha256"] = "drift"
    if damage == "template": rows[0]["template_sha256"] = "drift"
    if damage == "error": rows[0]["error"] = {"message": "OOM"}
    if damage == "pair": rows[0]["prompt_token_ids_sha256"] = "drift"
    if damage == "identity": rows[0]["adapter_path"] = "wrong"
    if damage == "environment":
        env = source.parents[1] / "environment.json"
        subject.write_json(env, {key: "drift" for key in subject.ENV_KEYS})
    if damage == "config":
        config = source.parents[1] / "run_config.json"
        value = json.loads(config.read_text(encoding="utf-8"))
        value["eval_weight_dtype"] = "int8"
        subject.write_json(config, value)
    subject.write_jsonl(source, rows)
    with pytest.raises(ValueError):
        subject.execute(tmp_path / "old", tmp_path / "assembled", tmp_path / "new")
    assert not (tmp_path / "assembled").exists()
