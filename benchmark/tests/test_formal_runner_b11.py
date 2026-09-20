"""正式 runner 对 B11 loss 配置的 dry-run 接线回归。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = ROOT / "sft-data-gen" / "formal_sft_runner.py"
SPEC = importlib.util.spec_from_file_location("sparkpen_formal_runner_b11", RUNNER_PATH)
assert SPEC and SPEC.loader
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


def _args(*extra: str):
    return RUNNER.parse_args(
        [
            "prelaunch",
            "--data", "data.jsonl",
            "--commissions", "commissions.jsonl",
            "--model", "model",
            "--run-dir", "run",
            "--max-seq-length", "16384",
            *extra,
        ]
    )


def test_uniform_is_default_and_preserves_builtin_path() -> None:
    args = _args()
    config = RUNNER.build_config(args)
    assert config["loss"]["scheme"] == "uniform"
    assert config["loss"]["normalization"] == "weighted_mean_over_valid_causal_targets"


def test_explicit_eos_and_tail_parameters_are_recorded() -> None:
    eos = _args("--loss-scheme", "eos", "--eos-weight", "4")
    assert RUNNER.build_config(eos)["loss"]["scheme"] == "eos"
    assert RUNNER.build_config(eos)["loss"]["eos_weight"] == 4.0

    tail = _args("--loss-scheme", "tail", "--tail-tokens", "128", "--tail-weight", "3")
    config = RUNNER.build_config(tail)
    assert config["loss"]["scheme"] == "tail"
    assert config["loss"]["tail_tokens"] == 128
    assert config["loss"]["tail_weight"] == 3.0


def test_tail_scheme_requires_positive_window() -> None:
    with pytest.raises(SystemExit):
        _args("--loss-scheme", "tail", "--tail-tokens", "0")


def test_evaluate_sentinel_mode_is_explicit_and_uses_short_guard() -> None:
    args = RUNNER.parse_args(
        [
            "evaluate",
            "--model", "model",
            "--adapter", "adapter",
            "--eval-data", "dev.jsonl",
            "--run-dir", "run",
            "--run-role", "sft",
            "--execute",
            "--sentinel-mode",
            "--sentinel-min-short-chars", "840",
        ]
    )
    assert args.sentinel_mode is True
    assert args.sentinel_min_short_chars == 840


def _evaluate_args(*extra: str):
    return RUNNER.parse_args(
        [
            "evaluate",
            "--model", "model",
            "--adapter", "adapter",
            "--eval-data", "dev.jsonl",
            "--run-dir", "run",
            "--run-role", "sft",
            "--execute",
            *extra,
        ]
    )


def test_evaluate_sampling_defaults_to_greedy() -> None:
    args = _evaluate_args()
    assert args.temperature == 0.0
    assert args.top_p == 1.0
    assert RUNNER.build_eval_sampling_config(args.temperature, args.top_p) == {
        "temperature": 0.0,
        "top_p": 1.0,
        "do_sample": False,
        "mode": "greedy",
    }


def test_evaluate_sampling_config_accepts_explicit_sampling() -> None:
    args = _evaluate_args("--temperature", "0.6", "--top-p", "0.95")
    assert RUNNER.build_eval_sampling_config(args.temperature, args.top_p) == {
        "temperature": 0.6,
        "top_p": 0.95,
        "do_sample": True,
        "mode": "sampling",
    }


@pytest.mark.parametrize(
    "extra",
    [
        ("--temperature", "-0.1"),
        ("--temperature", "2.1"),
        ("--temperature", "nan"),
        ("--top-p", "0"),
        ("--top-p", "1.1"),
        ("--top-p", "inf"),
    ],
)
def test_evaluate_sampling_rejects_invalid_values(extra: tuple[str, str]) -> None:
    with pytest.raises(SystemExit):
        _evaluate_args(*extra)
