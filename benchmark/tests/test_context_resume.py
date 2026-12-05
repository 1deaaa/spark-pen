"""续跑合并只复用完成的响应，不补写未完成题目。"""
import copy
import json
import sys
from argparse import Namespace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from independent_eval.summarize_context_creation import collect_side
from independent_eval.run_context_creation import evaluate_one


class Tokenizer:
    def apply_chat_template(self, *args, **kwargs):
        return "<|im_start|>assistant\n<think>\n"

    def encode(self, text, **kwargs):
        return list(text.encode())


def fixture_rows():
    task = {"task_id": "synthetic", "project_id": "test", "workspace_mode": "novel", "seed": {},
        "messages": [{"role": "user", "content": "写作"}],
        "length_spec": {"kind": "explicit", "validator_target": 100, "validator_unit": "chars"}}
    class Session:
        def post(self, url, **kwargs):
            class Response:
                def raise_for_status(self):
                    pass

                def json(self):
                    return {"stop_type": "eos", "content": "<conception>测试。</conception>\n他关上门。",
                        "tokens_evaluated": 20, "tokens_predicted": 30, "generation_settings": kwargs["json"]}
            return Response()
    return task, [evaluate_one(Session(), "http://localhost", task, Tokenizer(), seed, "b1") for seed in (3407, 3408)]


def write_run(path, rows):
    path.mkdir()
    (path / "run_config.json").write_text(json.dumps({"tasks_sha256": "frozen", "sides": ["b1"]}), encoding="utf8")
    (path / "generations.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf8")


def test_merge_completed_rows_without_claiming_old_terminal(tmp_path):
    task, rows = fixture_rows()
    paths = [tmp_path / "interrupted", tmp_path / "resume"]
    for path, row in zip(paths, rows):
        write_run(path, [row])
    assert len(collect_side(paths, "b1", [task], "frozen")) == 2
    assert not (paths[0] / "terminal.json").exists()


def test_custom_hash_cannot_relabel_candidate_as_b1(tmp_path, monkeypatch):
    from independent_eval import run_context_creation as runner
    monkeypatch.setattr(runner, "sha256_file", lambda _: "candidate-hash")
    args = Namespace(endpoint="http://127.0.0.1:8092", output=tmp_path / "unused",
        adapter=tmp_path / "adapter", adapter_sha256="candidate-hash", sides=["b1"])
    with pytest.raises(ValueError, match="B1标签"):
        runner.run(args)


@pytest.mark.parametrize("change", ["duplicate", "missing", "seed", "message", "content", "stop", "package"])
def test_refuse_invalid_resume_evidence(tmp_path, change):
    task, rows = fixture_rows()
    rows = copy.deepcopy(rows)
    if change == "duplicate":
        rows[1] = rows[0]
    elif change == "missing":
        rows = rows[:1]
    elif change == "seed":
        rows[1]["actual_seed"] += 1
    elif change == "message":
        rows[1]["messages_sha256"] = "wrong"
    elif change == "content":
        rows[1]["content"] = "伪造正文"
    elif change == "stop":
        rows[1]["natural_eos"] = False
    write_run(tmp_path / "run", rows)
    with pytest.raises(ValueError):
        collect_side([tmp_path / "run"], "b1", [task], "wrong" if change == "package" else "frozen")


@pytest.mark.parametrize("damage", [None, "input", "adapter", "duplicate", "missing"])
def test_three_side_comparison_requires_complete_matched_rows(tmp_path, damage):
    from independent_eval.compare_context_candidates import compare
    from independent_eval.freeze_eval import sha256_file
    task, original = fixture_rows()
    package = tmp_path / "package"
    package.mkdir()
    (package / "tasks.jsonl").write_text(json.dumps(task) + "\n", encoding="utf8")
    sha = sha256_file(package / "tasks.jsonl")
    (package / "manifest.json").write_text(json.dumps({"tasks_sha256": sha}), encoding="utf8")
    sources = {}
    for side in ("baseline", "b1", "candidate"):
        rows = copy.deepcopy(original)
        for row in rows:
            row["side"] = side
            row["raw_response"]["generation_settings"]["lora"] = [{"id": 0, "scale": 0.0 if side == "baseline" else 1.0}]
        if side == "candidate":
            if damage == "input":
                rows[1]["prompt_token_ids_sha256"] = "other"
            elif damage == "duplicate":
                rows.append(rows[0])
            elif damage == "missing":
                rows.pop()
        path = tmp_path / side
        write_run(path, rows)
        (path / "run_config.json").write_text(json.dumps({"tasks_sha256": sha, "sides": [side],
            "adapter_sha256": side, "engine_properties": {"model_path": "base"}}), encoding="utf8")
        sources[side] = [path]
    if damage == "adapter":
        path = tmp_path / "new_adapter"
        write_run(path, [])
        (path / "run_config.json").write_text(json.dumps({"tasks_sha256": sha, "sides": ["candidate"],
            "adapter_sha256": "changed", "engine_properties": {"model_path": "base"}}), encoding="utf8")
        sources["candidate"].append(path)
    if damage is not None:
        with pytest.raises(ValueError):
            compare(package, sources, tmp_path / "comparison")
    else:
        result = compare(package, sources, tmp_path / "comparison")
        assert result["status"] == "PAIRED_RESPONSE_METADATA_VERIFIED"
        assert all(s["n"] == 2 for s in result["sides"].values())
        assert not (sources["b1"][0] / "terminal.json").exists()
        with pytest.raises(ValueError, match="覆盖"):
            compare(package, sources, tmp_path / "comparison")
