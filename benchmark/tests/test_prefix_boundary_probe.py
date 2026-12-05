"""训练前缀实验的无 GPU 身份与配对边界测试。"""

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from independent_eval import prefix_boundary_probe as probe
from sparkbench.measurement import derive_seed, digest_json


def pair():
    old = {"task_id": "demo", "actual_seed": 12, "messages_sha256": "messages",
           "template_sha256": "template", "decoding": {"temperature": 0.6},
           "model_path": "model", "adapter_path": "b1", "requested_max_new_tokens": 12288,
           "effective_max_new_tokens": 12288, "prompt_tokens": 100,
           "prompt_token_ids_sha256": "old", "assistant_prefix": "<think>\n"}
    new = copy.deepcopy(old)
    new.update(eval_prefix_mode=probe.MODE, prompt_token_ids_sha256="new", prompt_tokens=102,
               assistant_prefix="<think>\n\n</think>\n\n", raw_continuation="<conception>方案</conception>正文")
    new["content"] = new["assistant_prefix"] + new["raw_continuation"]
    return old, new


def test_pair_allows_only_audited_prefill_difference():
    probe.verify_pair(*pair())


@pytest.mark.parametrize("key,value", [("actual_seed", 13), ("messages_sha256", "changed"),
    ("model_path", "another"), ("adapter_path", "b10"), ("decoding", {}),
    ("effective_max_new_tokens", 3072), ("eval_prefix_mode", "template"),
    ("prompt_tokens", 103), ("prompt_token_ids_sha256", "old"),
    ("content", "补写标题后正文"), ("assistant_prefix", "<conception>")])
def test_pair_rejects_unapproved_changes(key, value):
    old, new = pair()
    new[key] = value
    with pytest.raises(ValueError):
        probe.verify_pair(old, new)


def test_task_selection_keeps_whole_rows_and_fixed_order():
    rows = [{"task_id": key, "messages": [{"role": "user", "content": key}]} for key in reversed(probe.SELECTED)]
    selected = probe.select_tasks(rows)
    assert [r["task_id"] for r in selected] == list(probe.SELECTED)
    assert all(any(r is source for source in rows) for r in selected)
    with pytest.raises(ValueError):
        probe.select_tasks(rows + [rows[0]])


def test_compare_uses_existing_scorer_and_checks_run_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(probe, "ROOT", tmp_path)
    package, result = tmp_path / "package", tmp_path / "result"
    tasks = [{"task_id": key, "messages": [{"role": "user", "content": key}]} for key in probe.SELECTED]
    probe.write_jsonl(package / "tasks.jsonl", tasks)
    control_hashes = {}
    calls = []

    def fake_compare(tasks_path, baseline_path, sft_path, output, *, max_seq_length):
        assert max_seq_length == 65536
        assert tasks_path == package / "tasks.jsonl"
        assert baseline_path.is_file() and sft_path.is_file()
        calls.append(output)
        return {"status": "PASS"}

    monkeypatch.setattr(probe.offline_compare, "compare", fake_compare)
    for seed in (3407, 3408):
        old_rows, new_rows = [], []
        for task in tasks:
            old, new = pair()
            for row in (old, new):
                row.update(task_id=task["task_id"], repeat_seed=seed, actual_seed=derive_seed(task, seed),
                           messages_sha256=digest_json(task["messages"]))
            old_rows.append(old)
            new_rows.append(new)
        control = package / "control" / f"seed-{seed}.jsonl"
        probe.write_jsonl(control, old_rows)
        control_hashes[str(seed)] = probe.sha256_file(control)
        run = result / f"seed-{seed}"
        probe.write_jsonl(run / "eval/sft_generations.jsonl", new_rows)
        config = {k: "same" for k in probe.CONFIG_KEYS}
        config["performance_probe"] = False
        probe.write_json(run / "run_config.json", {**config, "eval_prefix_mode": probe.MODE})
        env = {k: "same" for k in probe.ENV_KEYS}
        probe.write_json(run / "environment.json", env)
        for root in (tmp_path / "artifacts/measurement-review-20261004/hf-matched/m1-bf16-matched-20261004",
                     tmp_path / "artifacts/public-dev-continuation-20261006/result"):
            source = root / "b1" / f"seed-{seed}"
            probe.write_json(source / "run_config.json", config)
            probe.write_json(source / "environment.json", env)
    probe.write_json(package / "manifest.json", {"tasks_sha256": probe.sha256_file(package / "tasks.jsonl"),
        "eval_prefix_mode": probe.MODE, "package_control_sha256": control_hashes})
    report = probe.compare(package, result, tmp_path / "comparison")
    assert len(calls) == 2 and report["literary_review"] == "NOT_DONE"
    config_path = result / "seed-3408/run_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["eval_weight_dtype"] = "changed"
    probe.write_json(config_path, config)
    with pytest.raises(ValueError, match="新旧配置不同"):
        probe.compare(package, result, tmp_path / "comparison-drift")
