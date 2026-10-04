"""不加载模型的测量契约回归。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sparkbench.measurement import derive_seed, request_metadata, q8_decoding
from sparkbench.client import ChatClient


def test_seed_survives_order_subset_model_and_variant():
    tasks = [{"task_id": "a"}, {"task_id": "b"}]
    original = {t["task_id"]: derive_seed(t, 3407) for t in tasks}
    assert original == {t["task_id"]: derive_seed(t, 3407) for t in reversed(tasks)}
    assert original["a"] == derive_seed({"task_id": "variant", "source_task_id": "a", "model": "B10"}, 3407)
    assert original["a"] != derive_seed(tasks[0], 3408)


def test_metadata_and_explicit_neutral_penalties():
    task = {"task_id": "a"}
    decoding = q8_decoding(0.6, 0.95)
    record = request_metadata(task, 3407, [{"role": "user", "content": "正文"}], decoding)
    assert record["actual_seed"] == derive_seed(task, 3407)
    assert len(record["messages_sha256"]) == 64
    assert decoding["top_k"] == 40 and decoding["min_p"] == 0.05
    assert decoding["dry_multiplier"] == decoding["presence_penalty"] == decoding["frequency_penalty"] == 0
    assert decoding["repeat_penalty"] == 1


def test_client_transmits_all_sampling_controls(monkeypatch):
    captured = {}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": "完成"}, "finish_reason": "stop"}]}

    def post(_url, **kwargs):
        captured.update(kwargs["json"])
        return Response()

    monkeypatch.setattr("sparkbench.client.requests.post", post)
    ChatClient("http://localhost/v1", "B1").chat([], seed=123)
    assert captured["seed"] == 123
    for key, value in q8_decoding(0.6, 0.95).items():
        assert captured[key] == value


def test_q8_failure_keeps_measurement_and_continues(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from independent_eval.run_eval import run

    tasks = [{"task_id": name, "split": "independent_eval_v1_dev", "messages": [{"role": "user", "content": name}]}
             for name in ("a", "b")]
    path = tmp_path / "tasks.jsonl"
    path.write_text("\n".join(json.dumps(t) for t in tasks), encoding="utf-8")
    calls = []

    class Client:
        def __init__(self, **kwargs):
            pass

        def chat(self, messages, seed):
            calls.append(seed)
            if messages[0]["content"] == "a":
                raise RuntimeError("模拟请求错误")
            return {"content": "正文", "usage": {}, "finish_reason": "stop"}

    monkeypatch.setattr("sparkbench.client.ChatClient", Client)
    monkeypatch.setattr("sparkbench.contract.write_contract_snapshot", lambda _: None)
    monkeypatch.setattr("sparkbench.validators.validate_output", lambda *_: {"hard_pass": False, "failures": ["format"]})
    args = SimpleNamespace(tasks=path, split="dev", output=tmp_path / "out", run_role="sft",
                           endpoint="http://localhost/v1", model="b1", temperature=0.6, top_p=0.95,
                           max_tokens=12288, seed=3407, dry_run=False)
    assert run(args) == 0
    results = [json.loads(line) for line in (args.output / "results.jsonl").read_text(encoding="utf-8").splitlines()]
    assert calls == [derive_seed(t, 3407) for t in tasks]
    assert results[0]["stop_source"] == "request_error"
    assert results[1]["stop_source"] == "backend_stop"
    assert all("actual_seed" in row and "decoding" in row for row in results)
