"""SFT 数据闸机的长度策略回归测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
AUDIT_PATH = ROOT / "sft-data-gen" / "data_audit.py"
SPEC = importlib.util.spec_from_file_location("sparkpen_data_audit", AUDIT_PATH)
assert SPEC and SPEC.loader
DATA_AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DATA_AUDIT)


def _novel_record(body_chars: int, target: int = 100) -> dict:
    body = "字" * body_chars
    return {
        "id": "length_policy_case",
        "workspace_mode": "novel",
        "task_family_primary": "specialized_story_unit_write",
        "length_spec": {
            "explicit_target_chars": target,
            "actual": body_chars,
        },
        "messages": [
            {
                "role": "assistant",
                "content": (
                    "<think>完成当前单元，守住结束边界。</think>\n"
                    "<conception>测试用设计说明。</conception>\n" + body
                ),
            }
        ],
        "quality": {"human_reviewed": False, "judge_votes": []},
    }


def test_default_window_still_rejects_over_target() -> None:
    verdict = DATA_AUDIT.audit_record(_novel_record(150), window=0.30)
    assert verdict["verdict"] == "REJECT"
    assert "length_out_of_window:50%" in verdict["reasons"]


def test_allow_over_target_records_but_does_not_reject() -> None:
    verdict = DATA_AUDIT.audit_record(
        _novel_record(150),
        window=0.30,
        min_chars=120,
        allow_over_target=True,
    )
    assert verdict["verdict"] == "PASS"
    assert verdict["rel_err"] == 0.5
    assert verdict["length_direction"] == "over"
    assert verdict["over_target_allowed"] is True


def test_minimum_remains_hard_gate_when_over_target_is_allowed() -> None:
    verdict = DATA_AUDIT.audit_record(
        _novel_record(110, target=100),
        window=0.30,
        min_chars=120,
        allow_over_target=True,
    )
    assert verdict["verdict"] == "REJECT"
    assert "length_below_min:110<120" in verdict["reasons"]


def test_under_target_still_uses_window() -> None:
    verdict = DATA_AUDIT.audit_record(
        _novel_record(60, target=100),
        window=0.30,
        min_chars=50,
        allow_over_target=True,
    )
    assert verdict["verdict"] == "REJECT"
    assert "length_out_of_window:40%" in verdict["reasons"]
