"""B11 数据/token 统计脚本的关联与权重口径回归。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
AUDIT_PATH = ROOT / "benchmark" / "independent_eval" / "b11_loss_audit.py"
SPEC = importlib.util.spec_from_file_location("sparkpen_b11_loss_audit", AUDIT_PATH)
assert SPEC and SPEC.loader
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def _preflight() -> dict:
    return {
        "status": "PASS",
        "samples": [
            {
                "id": "p1_u01",
                "template": {
                    "full_tokens": 120,
                    "prompt_tokens": 80,
                    "assistant_target_tokens": 40,
                    "prompt_all_ignored": True,
                    "eos_in_assistant_target": True,
                },
            },
            {
                "id": "p2_u04",
                "template": {
                    "full_tokens": 160,
                    "prompt_tokens": 80,
                    "assistant_target_tokens": 80,
                    "prompt_all_ignored": True,
                    "eos_in_assistant_target": True,
                },
            },
        ],
    }


def _data() -> list[dict]:
    return [
        {
            "id": "p1_u01",
            "workspace_mode": "novel",
            "story_scope": {"story_unit_id": "u01"},
            "length_spec": {"explicit_target_chars": 1200},
        },
        {
            "id": "p2_u04",
            "workspace_mode": "script",
            "story_scope": {"story_unit_id": "u04"},
            "length_spec": {"explicit_target_chars": 900},
        },
    ]


def _sources() -> list[dict]:
    return [
        {"id": "p1_u01", "source_batch": "r2"},
        {"id": "p2_u04", "source_batch": "r2_stop_anchor"},
    ]


def test_profile_reports_sample_and_token_pool_dilution() -> None:
    profile = AUDIT._profile(
        [40, 80],
        scheme="uniform",
        eos_weight=4.0,
        tail_tokens=10,
        tail_weight=4.0,
    )
    assert profile["sample_count"] == 2
    assert profile["sample_mean_weighted_eos_share"] == (1 / 40 + 1 / 80) / 2
    assert profile["token_pool_weighted_eos_share"] == 2 / 120


def test_build_report_joins_preflight_data_and_source_map(tmp_path: Path) -> None:
    preflight_path = tmp_path / "preflight.json"
    data_path = tmp_path / "data.jsonl"
    source_path = tmp_path / "source.jsonl"
    preflight_path.write_text(json.dumps(_preflight()), encoding="utf-8")
    data_path.write_text(
        "\n".join(json.dumps(row) for row in _data()) + "\n",
        encoding="utf-8",
    )
    source_path.write_text(
        "\n".join(json.dumps(row) for row in _sources()) + "\n",
        encoding="utf-8",
    )
    report = AUDIT.build_report(
        preflight=_preflight(),
        data_rows=_data(),
        source_rows=_sources(),
        preflight_path=preflight_path,
        data_path=data_path,
        source_map_path=source_path,
        tail_windows=[8, 16],
        eos_weight=4.0,
        tail_weight=4.0,
    )
    assert report["status"] == "PASS"
    assert report["token_statistics"]["target_tokens_total"] == 120
    assert report["groups"]["mode"]["novel"]["sample_count"] == 1
    assert report["groups"]["unit_role"]["u04"]["sample_count"] == 1
    assert report["config"]["values_are_not_frozen"] is True
