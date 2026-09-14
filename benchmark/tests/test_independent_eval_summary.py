from __future__ import annotations

import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH_ROOT.parent))

from benchmark.independent_eval.run_eval import summarize_results  # noqa: E402


def test_summary_keeps_protocol_pass_separate_from_truncation_and_usability():
    rows = [
        {"mode": "script", "hard_pass": True, "truncated": True, "rel_error": 0.01, "failures": []},
        {"mode": "script", "hard_pass": True, "truncated": False, "rel_error": 0.20, "failures": []},
        {"mode": "novel", "hard_pass": True, "truncated": False, "rel_error": 0.50, "failures": []},
        {
            "mode": "novel",
            "hard_pass": False,
            "failures": ["request_error:TimeoutError"],
        },
    ]
    summary = summarize_results(rows, "sft", "dev")
    assert summary["hard_pass"] == 3
    assert summary["complete"] == 2
    assert summary["complete_hard_pass"] == 2
    assert summary["length_fit_30"] == 1
    assert summary["usable"] == 1
    assert summary["truncated"] == 1
    assert summary["request_errors"] == 1
    assert summary["by_mode"]["script"]["usable"] == 1
