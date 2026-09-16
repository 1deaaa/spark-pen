from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "benchmark" / "independent_eval" / "b7_length_eos_audit.py"
SPEC = importlib.util.spec_from_file_location("b7_length_eos_audit", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_eos_status_reports_contract_inference_without_fake_index_observation() -> None:
    result = MODULE.eos_label_status(
        {
            "eos_in_assistant_target": True,
            "assistant_target_nonempty": True,
            "truncation": "none_by_parser",
        },
        "final_only_v1",
    )

    assert result["eos_supervised"] is True
    assert result["eos_last_effective_label"] == "INFERRED_TRUE"
    assert result["eos_last_effective_label_direct_index_available"] is False


def test_length_distribution_keeps_signed_error_and_short_count() -> None:
    rows = [
        {"target_chars": 3600, "actual_chars": 1800, "actual_target_ratio": 0.5},
        {"target_chars": 3600, "actual_chars": 3960, "actual_target_ratio": 1.1},
    ]

    result = MODULE.length_distribution(rows)

    assert result["under_count"] == 1
    assert result["over_count"] == 1
    assert result["severe_short_below_70_count"] == 1
    assert result["within_30_count"] == 1
    assert result["signed_relative_error"]["min"] == -0.5


def test_project_summary_ignores_equal_target_pairs_and_finds_inversion() -> None:
    rows = [
        {
            "id": "a",
            "project_seed_id": "p",
            "source_batch": "r2",
            "mode": "novel",
            "target_chars": 1800,
            "actual_chars": 2200,
            "actual_target_ratio": 2200 / 1800,
            "full_tokens": 1,
            "prompt_tokens": 1,
            "assistant_target_tokens": 1,
            "ngram_repeat": 0.0,
            "dup_para_ratio": 0.0,
            "body_dup_para_ratio": 0.0,
            "ending_last_300_ngram_repeat": 0.0,
            "ending_last_300_dup_para_ratio": 0.0,
            "ending_last_paragraph_chars": 10,
            "ending_cross_sample_max_jaccard": 0.0,
            "ending_exact_duplicate": False,
            "eos_supervised": True,
            "eos_last_effective_label": "INFERRED_TRUE",
            "eos_last_effective_label_direct_index_available": False,
            "truncation": "none_by_parser",
            "body_count_consistent": True,
            "target_consistent": True,
        },
        {
            "id": "b",
            "project_seed_id": "p",
            "source_batch": "r2",
            "mode": "novel",
            "target_chars": 1800,
            "actual_chars": 2100,
            "actual_target_ratio": 2100 / 1800,
            "full_tokens": 1,
            "prompt_tokens": 1,
            "assistant_target_tokens": 1,
            "ngram_repeat": 0.0,
            "dup_para_ratio": 0.0,
            "body_dup_para_ratio": 0.0,
            "ending_last_300_ngram_repeat": 0.0,
            "ending_last_300_dup_para_ratio": 0.0,
            "ending_last_paragraph_chars": 10,
            "ending_cross_sample_max_jaccard": 0.0,
            "ending_exact_duplicate": False,
            "eos_supervised": True,
            "eos_last_effective_label": "INFERRED_TRUE",
            "eos_last_effective_label_direct_index_available": False,
            "truncation": "none_by_parser",
            "body_count_consistent": True,
            "target_consistent": True,
        },
        {
            "id": "c",
            "project_seed_id": "p",
            "source_batch": "r2",
            "mode": "novel",
            "target_chars": 3600,
            "actual_chars": 2150,
            "actual_target_ratio": 2150 / 3600,
            "full_tokens": 1,
            "prompt_tokens": 1,
            "assistant_target_tokens": 1,
            "ngram_repeat": 0.0,
            "dup_para_ratio": 0.0,
            "body_dup_para_ratio": 0.0,
            "ending_last_300_ngram_repeat": 0.0,
            "ending_last_300_dup_para_ratio": 0.0,
            "ending_last_paragraph_chars": 10,
            "ending_cross_sample_max_jaccard": 0.0,
            "ending_exact_duplicate": False,
            "eos_supervised": True,
            "eos_last_effective_label": "INFERRED_TRUE",
            "eos_last_effective_label_direct_index_available": False,
            "truncation": "none_by_parser",
            "body_count_consistent": True,
            "target_consistent": True,
        },
    ]

    result = MODULE._project_summary(rows)["p"]

    assert result["strict_target_increasing_pairs"] == 2
    assert result["monotonicity_inversions"] == 1
    assert result["monotonic_non_decreasing"] is False
