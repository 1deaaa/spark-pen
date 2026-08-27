"""文学 Agent 原始候选硬门禁回归测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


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


def test_valid_candidate_passes(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(_candidate(3200), encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "PASS"
    assert verdict["measured_chars"] == 3200


def test_below_minimum_is_rejected(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    (candidate_dir / "case_001.md").write_text(_candidate(2800), encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "REJECT"
    assert "length_below_min:2800<3000" in verdict["reasons"]


def test_production_meta_is_rejected(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)
    text = _candidate(3200, think="根据用户要求完成返修并检查字数。")
    (candidate_dir / "case_001.md").write_text(text, encoding="utf-8")

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "REJECT"
    assert any(reason.startswith("production_meta:") for reason in verdict["reasons"])


def test_missing_candidate_is_rejected(tmp_path: Path) -> None:
    candidate_dir = tmp_path / "candidates"
    candidate_dir.mkdir()
    commissions = tmp_path / "commissions.jsonl"
    _write_commission(commissions)

    verdict = RAW_AUDIT.audit_directory(candidate_dir, commissions)[0]

    assert verdict["verdict"] == "REJECT"
    assert verdict["reasons"] == ["candidate_missing"]
