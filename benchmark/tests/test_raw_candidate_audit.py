"""文学 Agent 原始候选硬门禁回归测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
AUDIT_PATH = ROOT / "sft-data-gen" / "raw_candidate_audit.py"
SPEC = importlib.util.spec_from_file_location("sparkpen_raw_candidate_audit", AUDIT_PATH)
assert SPEC and SPEC.loader
RAW_AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RAW_AUDIT)


def _write_commission(path: Path, *, target: int = 3200) -> None:
    row = {
        "id": "case_001",
        "mode": "novel",
        "target_chars": target,
    }
    path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")


def _candidate(chars: int, *, think: str = "守住当前单元边界。") -> str:
    return (
        f"<think>{think}</think>\n\n"
        "<conception>当前单元只完成一次状态变化。</conception>\n\n"
        + "字" * chars
    )


def _candidate_with_body(chars: int, body: str, *, think: str = "守住当前单元边界。") -> str:
    prefix = (
        f"<think>{think}</think>\n\n"
        "<conception>当前单元只完成一次状态变化。</conception>\n\n"
    )
    return prefix + body + "字" * max(0, chars - len(body))


def _final_only_candidate(chars: int, body: str = "") -> str:
    return (
        "<conception>当前单元只完成一次状态变化。</conception>\n\n"
        + (body or "字" * chars)
    )


def _script_candidate(body: str) -> str:
    return (
        "<conception>当前单元只完成一次状态变化。</conception>\n\n"
        "# 当前场景\n\n" + body
    )


def test_valid_candidate_passes(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(_candidate(3200), encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "PASS"
    assert verdict["measured_chars"] == 3200
    assert verdict["review_flags"] == []


def test_below_minimum_is_rejected(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(_candidate(2800), encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "REJECT"
    assert "length_below_min:2800<3000" in verdict["reasons"]


def test_production_meta_is_review_flag_only(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    text = _candidate_with_body(
        3200,
        "‘上一章’留下的误会没有人愿意先解释。她翻到‘本文’末尾，笑着说：‘返修先放一放。’\n",
    )
    (candidate_dir / "case_001.md").write_text(text, encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "PASS"
    assert verdict["reasons"] == []
    terms = {flag["term"] for flag in verdict["review_flags"]}
    assert {"上一章", "本文", "返修"} <= terms
    assert all(flag["context"] for flag in verdict["review_flags"])


def test_natural_meta_word_is_not_a_hard_failure(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    text = _candidate_with_body(3200, "本文只写当前单元，上一章的事实不在本轮重述。\n")
    (candidate_dir / "case_001.md").write_text(text, encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "PASS"
    assert verdict["reasons"] == []
    terms = {flag["term"] for flag in verdict["review_flags"]}
    assert {"本文", "上一章"} <= terms


def test_format_and_length_failures_remain_hard_gates(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(
        _candidate(2800, think="根据用户要求完成返修。") + "```",
        encoding="utf-8",
    )

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "REJECT"
    assert "length_below_min:2800<3000" in verdict["reasons"]
    assert "code_fence" in verdict["reasons"]
    assert any(flag["term"] == "返修" for flag in verdict["review_flags"])


def test_missing_think_is_rejected(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(
        "<conception>当前单元只完成一次状态变化。</conception>\n\n" + "字" * 3200,
        encoding="utf-8",
    )

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "REJECT"
    assert "think_count_0" in verdict["reasons"]


def test_final_only_explicit_recipe_accepts_no_think(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(_final_only_candidate(3200), encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(
        candidate_dir,
        commissions,
        label_recipe="final_only_v1",
    )[0]

    assert verdict["verdict"] == "PASS", verdict["reasons"]
    assert verdict["label_recipe"] == "final_only_v1"
    assert verdict["diagnostics"]["think_chars"] == 0


def test_final_only_rejects_over_target_even_when_over_target_is_allowed(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions, target=3200)
    (candidate_dir / "case_001.md").write_text(_final_only_candidate(4200), encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(
        candidate_dir,
        commissions,
        min_chars=1,
        allow_over_target=True,
        label_recipe="final_only_v1",
    )[0]

    assert verdict["verdict"] == "REJECT"
    assert "length_out_of_window:31%" in verdict["reasons"]


def test_final_only_rejects_under_target_against_real_target(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions, target=3200)
    (candidate_dir / "case_001.md").write_text(_final_only_candidate(2000), encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(
        candidate_dir,
        commissions,
        min_chars=1,
        label_recipe="final_only_v1",
    )[0]

    assert verdict["verdict"] == "REJECT"
    assert "length_out_of_window:38%" in verdict["reasons"]


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        ("前置文字\n" + _final_only_candidate(3200), "conception_position"),
        ("正文没有 conception。" + "字" * 3200, "conception_count"),
    ],
)
def test_final_only_conception_must_be_unique_and_at_start(
    tmp_path: Path,
    content: str,
    reason: str,
) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(content, encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(
        candidate_dir,
        commissions,
        label_recipe="final_only_v1",
    )[0]

    assert verdict["verdict"] == "REJECT"
    assert reason in verdict["reasons"]


def test_final_only_rejects_think_and_control_tokens(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(
        "<think>不应进入成品。</think>\n\n" + _final_only_candidate(3200),
        encoding="utf-8",
    )
    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions, label_recipe="final_only_v1")[0]
    assert verdict["verdict"] == "REJECT"
    assert "think_forbidden" in verdict["reasons"]

    (candidate_dir / "case_001.md").write_text(
        _final_only_candidate(3200) + "\n<|im_end|>", encoding="utf-8"
    )
    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions, label_recipe="final_only_v1")[0]
    assert verdict["verdict"] == "REJECT"
    assert "control_token_in_assistant" in verdict["reasons"]


def test_multiple_conceptions_are_rejected(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    text = _candidate(3200).replace(
        "</conception>",
        "</conception>\n<conception>不应出现第二个 conception。</conception>",
        1,
    )
    (candidate_dir / "case_001.md").write_text(text, encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "REJECT"
    assert "conception_count_2" in verdict["reasons"]


def test_novel_arc_marker_is_rejected(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(
        _candidate_with_body(3200, "@intro\n\n正文继续。\n"),
        encoding="utf-8",
    )

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "REJECT"
    assert "arc_marker_in_novel" in verdict["reasons"]


def test_think_too_long_is_rejected(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(
        _candidate(3200, think="计划" * 401),
        encoding="utf-8",
    )

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "REJECT"
    assert any(reason.startswith("think_too_long:") for reason in verdict["reasons"])


def test_missing_candidate_is_rejected(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "REJECT"
    assert verdict["reasons"] == ["candidate_missing"]


def test_script_rejects_parenthetical_action_and_unknown_project_speaker(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    row = {"id": "case_001", "mode": "script", "target_chars": 20}
    commissions.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    (candidate_dir / "case_001.arc").write_text(
        _script_candidate("[甲]\n（抬头）不能再等。\n\n[陌生人]\n现在出发。"),
        encoding="utf-8",
    )

    verdict = RAW_AUDIT.audit_directory(
        candidate_dir,
        commissions,
        min_chars=1,
        window=1.0,
        label_recipe="final_only_v1",
        allowed_speakers={"甲", "乙"},
    )[0]

    assert verdict["verdict"] == "REJECT"
    assert "parenthetical_action" in verdict["reasons"]
    assert "illegal_speaker:陌生人" in verdict["reasons"]
