import hashlib
import inspect
import json
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmark.independent_eval.offline_compare import (  # noqa: E402
    compare,
    load_eval_manifest,
    load_generation_rows,
    score_generations,
    sha256_generation_input,
)


def test_offline_scoring_defaults_to_full_eval_context() -> None:
    assert inspect.signature(score_generations).parameters["max_seq_length"].default == 65_536
    assert inspect.signature(compare).parameters["max_seq_length"].default == 65_536


def test_load_run_eval_directory(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True)
    (run_dir / "run_config.json").write_text('{"max_tokens": 3072}', encoding="utf-8")
    (raw_dir / "task_a.json").write_text(
        json.dumps(
            {
                "task_id": "task_a",
                "response": {
                    "content": "正文",
                    "finish_reason": "stop",
                    "usage": {"prompt_tokens": 10, "completion_tokens": 20},
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    rows = load_generation_rows(run_dir)
    assert rows == [
        {
            "task_id": "task_a",
            "content": "正文",
            "finish_reason": "stop",
            "prompt_tokens": 10,
            "completion_tokens": 20,
            "prompt_plus_completion_tokens": 30,
            "effective_max_new_tokens": 3072,
            "generation_limit_hit": False,
        }
    ]
    assert sha256_generation_input(run_dir) == sha256_generation_input(run_dir)


def test_load_split_manifest(tmp_path: Path) -> None:
    tasks = tmp_path / "dev.jsonl"
    tasks.write_text('{"task_id":"task_a"}\n', encoding="utf-8")
    digest = hashlib.sha256(tasks.read_bytes()).hexdigest()
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "status": "frozen_task_definitions_only",
                "generated_files": {"dev": {"sha256": digest}},
            }
        ),
        encoding="utf-8",
    )

    loaded = load_eval_manifest(manifest, tasks)
    assert loaded is not None
    assert loaded["status"] == "frozen_task_definitions_only"


def test_score_generations_reports_conditional_length_response(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tasks = tmp_path / "dev.jsonl"
    generations = tmp_path / "sft.jsonl"
    tasks.write_text("{}\n", encoding="utf-8")
    generations.write_text("{}\n", encoding="utf-8")
    rows = [
        {
            "task_id": "low",
            "side": "sft",
            "split": "dev",
            "project_id": "p1",
            "mode": "script",
            "target": 1200,
            "actual": 1100,
            "format_pass": True,
            "length_fit_30": True,
            "hard_pass": True,
            "failures": [],
            "diagnostics": [],
            "rel_error": 0.0833,
            "body_chars": 1100,
            "ngram_repeat": 0.1,
            "dup_para_ratio": 0.0,
            "completion_tokens": 1000,
            "finish_reason": "stop",
            "truncated": False,
            "generation_limit_hit": False,
            "prompt_tokens": 100,
            "effective_max_new_tokens": 6144,
        },
        {
            "task_id": "high",
            "side": "sft",
            "split": "dev",
            "project_id": "p1",
            "mode": "script",
            "target": 3600,
            "actual": 3300,
            "format_pass": True,
            "length_fit_30": True,
            "hard_pass": True,
            "failures": [],
            "diagnostics": [],
            "rel_error": 0.0833,
            "body_chars": 3300,
            "ngram_repeat": 0.2,
            "dup_para_ratio": 0.0,
            "completion_tokens": 3000,
            "finish_reason": "stop",
            "truncated": False,
            "generation_limit_hit": False,
            "prompt_tokens": 100,
            "effective_max_new_tokens": 6144,
        },
    ]
    monkeypatch.setattr(
        "benchmark.independent_eval.offline_compare.load_eval_manifest",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        "benchmark.independent_eval.offline_compare.load_tasks",
        lambda _path: {"low": {}, "high": {}},
    )
    monkeypatch.setattr(
        "benchmark.independent_eval.offline_compare._score_side",
        lambda *_args, **_kwargs: (
            rows,
            {
                "task_count": 2,
                "hard_pass": 2,
                "format_pass": 2,
                "length_fit_30": 2,
                "truncated": 0,
            },
        ),
    )

    result = score_generations(tasks, generations, tmp_path / "score", max_seq_length=65536)
    assert result["summary"]["usable"] == 2
    assert result["summary"]["strict_arc"] == 2
    assert result["length_control"]["monotonic_pairs_pass"] == 1
    assert result["length_control"]["target_actual_pearson"] == 1.0
    assert (tmp_path / "score" / "score.json").is_file()
