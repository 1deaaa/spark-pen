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


def _final_only_record(body_chars: int = 100, target: int = 100) -> dict:
    body = "字" * body_chars
    return {
        "id": "final_only_case",
        "workspace_mode": "novel",
        "task_family_primary": "specialized_story_unit_write",
        "length_spec": {
            "explicit_target_chars": target,
            "actual": body_chars,
        },
        "tools": [],
        "messages": [
            {"role": "system", "content": "专有模式系统协议。"},
            {"role": "user", "content": "请完成当前单元。"},
            {
                "role": "assistant",
                "content": "<conception>测试用设计说明。</conception>\n" + body,
            },
        ],
        "quality": {"human_reviewed": False, "judge_votes": []},
    }


def _final_only_script_record(speaker: str) -> dict:
    body = f"[{speaker}]\n现在出发。"
    record = _final_only_record(body_chars=4, target=4)
    record["workspace_mode"] = "script"
    record["length_spec"]["actual"] = 4
    record["messages"][2]["content"] = (
        "<conception>当前单元只完成一次状态变化。</conception>\n\n"
        f"# 当前场景\n\n{body}"
    )
    record["oracle"] = {
        "allowed_speakers": ["甲"],
        "expected_scene_characters": ["甲"],
    }
    record["assembly"] = {
        "context_trace": {"canonical_chr_map": {"0": "甲", "1": "乙"}}
    }
    return record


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


def test_final_only_explicit_recipe_accepts_three_messages_without_think() -> None:
    verdict = DATA_AUDIT.audit_record(
        _final_only_record(),
        window=0.30,
        label_recipe="final_only_v1",
    )
    assert verdict["verdict"] == "PASS", verdict["reasons"]
    assert verdict["label_recipe"] == "final_only_v1"
    assert verdict["think_chars"] == 0


def test_final_only_rejects_over_target_even_when_over_target_is_allowed() -> None:
    verdict = DATA_AUDIT.audit_record(
        _final_only_record(body_chars=150, target=100),
        window=0.30,
        min_chars=1,
        allow_over_target=True,
        label_recipe="final_only_v1",
    )

    assert verdict["verdict"] == "REJECT"
    assert "length_out_of_window:50%" in verdict["reasons"]
    assert verdict["over_target_allowed"] is False


def test_final_only_rejects_under_target_against_real_target() -> None:
    verdict = DATA_AUDIT.audit_record(
        _final_only_record(body_chars=60, target=100),
        window=0.30,
        min_chars=1,
        label_recipe="final_only_v1",
    )

    assert verdict["verdict"] == "REJECT"
    assert "length_out_of_window:40%" in verdict["reasons"]


def test_final_only_rejects_misplaced_conception() -> None:
    record = _final_only_record(body_chars=100, target=100)
    record["messages"][2]["content"] = "前置文字\n" + record["messages"][2]["content"]

    verdict = DATA_AUDIT.audit_record(record, window=0.30, label_recipe="final_only_v1")

    assert verdict["verdict"] == "REJECT"
    assert "conception_position" in verdict["reasons"]


def test_final_only_rejects_missing_conception() -> None:
    record = _final_only_record(body_chars=100, target=100)
    record["messages"][2]["content"] = "正文没有 conception。" + "字" * 100

    verdict = DATA_AUDIT.audit_record(record, window=0.30, label_recipe="final_only_v1")

    assert verdict["verdict"] == "REJECT"
    assert "conception_count" in verdict["reasons"]


def test_final_only_cannot_be_selected_by_record_self_report() -> None:
    record = _final_only_record()
    record["label_recipe"] = "final_only_v1"
    verdict = DATA_AUDIT.audit_record(record, window=0.30)
    assert verdict["verdict"] == "REJECT"
    assert any(reason.startswith("label_recipe_mismatch:") for reason in verdict["reasons"])
    assert "no_think" in verdict["reasons"]


def test_final_only_rejects_tools_think_and_control_tokens() -> None:
    record = _final_only_record()
    record["messages"][2]["content"] += "\n<|im_end|>"
    verdict = DATA_AUDIT.audit_record(record, window=0.30, label_recipe="final_only_v1")
    assert verdict["verdict"] == "REJECT"
    assert "control_token_in_assistant" in verdict["reasons"]

    record = _final_only_record()
    record["messages"][2]["content"] = (
        "<think>不应出现。</think>\n" + record["messages"][2]["content"]
    )
    verdict = DATA_AUDIT.audit_record(record, window=0.30, label_recipe="final_only_v1")
    assert verdict["verdict"] == "REJECT"
    assert "think_forbidden" in verdict["reasons"]

    record = _final_only_record()
    record["tools"] = [{"type": "function"}]
    verdict = DATA_AUDIT.audit_record(record, window=0.30, label_recipe="final_only_v1")
    assert verdict["verdict"] == "REJECT"
    assert "final_only_tools" in verdict["reasons"]


def test_script_speaker_uses_project_chr_map_not_scene_character_list() -> None:
    verdict = DATA_AUDIT.audit_record(
        _final_only_script_record("乙"),
        window=0.30,
        label_recipe="final_only_v1",
    )
    assert verdict["verdict"] == "PASS", verdict["reasons"]


def test_script_rejects_name_missing_from_project_chr_map() -> None:
    verdict = DATA_AUDIT.audit_record(
        _final_only_script_record("陌生人"),
        window=0.30,
        label_recipe="final_only_v1",
    )
    assert verdict["verdict"] == "REJECT"
    assert "illegal_speaker:陌生人" in verdict["reasons"]
