from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "benchmark" / "independent_eval" / "adapter_diagnostic_gate.py"
SPEC = importlib.util.spec_from_file_location("adapter_diagnostic_gate", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def make_inputs(tmp_path: Path) -> tuple[Path, Path]:
    model = tmp_path / "model"
    adapter = tmp_path / "adapter"
    model.mkdir()
    adapter.mkdir()
    write_json(model / "config.json", {"model_type": "qwen3_5"})
    write_json(model / "model.safetensors.index.json", {"weight_map": {}})
    (model / "model-00001-of-00001.safetensors").write_bytes(b"model")
    (adapter / "adapter_model.safetensors").write_bytes(b"adapter")
    return model, adapter


def make_report(tmp_path: Path, task_id: str, *, limit_hit: bool, eos_found: bool) -> Path:
    report = tmp_path / f"{task_id}-report.json"
    write_json(
        report,
        {
            "status": "PASS",
            "generation": {
                "results": [
                    {
                        "task_id": task_id,
                        "completion_tokens": 100,
                        "requested_max_new_tokens": 1024,
                        "effective_max_new_tokens": 1024,
                        "generation_limit_hit": limit_hit,
                        "eos_token_found": eos_found,
                        "finish_reason": "length" if limit_hit else "stop",
                    }
                ]
            },
        },
    )
    return report


def test_select_task_rejects_blind(tmp_path: Path) -> None:
    source = tmp_path / "tasks.jsonl"
    source.write_text('{"task_id":"blind_x"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="blind"):
        MODULE.select_task(source, "blind_x", tmp_path / "selected.jsonl")


def test_loop_limit_hit_stops_before_cloud(tmp_path: Path) -> None:
    model, adapter = make_inputs(tmp_path)
    decision_path = tmp_path / "decision.json"
    decision = MODULE.evaluate_gate(
        make_report(tmp_path, "dev_loop", limit_hit=True, eos_found=False),
        "dev_loop",
        "loop",
        decision_path,
        model,
        adapter,
    )
    assert decision["status"] == "STOP_TRAINING_PATH_REPRODUCED"
    assert decision_path.is_file()


def test_positive_eos_authorizes_matching_cloud_inputs(tmp_path: Path) -> None:
    model, adapter = make_inputs(tmp_path)
    decision_path = tmp_path / "decision.json"
    decision = MODULE.evaluate_gate(
        make_report(tmp_path, "dev_good", limit_hit=False, eos_found=True),
        "dev_good",
        "positive",
        decision_path,
        model,
        adapter,
    )
    assert decision["status"] == "PROCEED_CLOUD_MERGE"
    verified = MODULE.verify_cloud_input(decision_path, model, adapter)
    assert verified["status"] == "PASS"


def test_cloud_verification_rejects_changed_adapter(tmp_path: Path) -> None:
    model, adapter = make_inputs(tmp_path)
    decision_path = tmp_path / "decision.json"
    MODULE.evaluate_gate(
        make_report(tmp_path, "dev_good", limit_hit=False, eos_found=True),
        "dev_good",
        "positive",
        decision_path,
        model,
        adapter,
    )
    (adapter / "adapter_model.safetensors").write_bytes(b"changed")
    with pytest.raises(ValueError, match="adapter"):
        MODULE.verify_cloud_input(decision_path, model, adapter)


def test_adapter_tree_hash_orders_by_explicit_posix_relative_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = tmp_path / "adapter"
    adapter.mkdir()
    (adapter / "README.md").write_text("readme", encoding="utf-8")
    (adapter / "adapter_config.json").write_text("config", encoding="utf-8")

    original_sorted = sorted
    observed_keys: list[object] = []

    def recording_sorted(iterable, *args, **kwargs):
        observed_keys.append(kwargs.get("key"))
        return original_sorted(iterable, *args, **kwargs)

    monkeypatch.setattr(MODULE, "sorted", recording_sorted, raising=False)
    digest = MODULE._sha256_tree(adapter)
    assert len(digest) == 64
    assert observed_keys and callable(observed_keys[0])
