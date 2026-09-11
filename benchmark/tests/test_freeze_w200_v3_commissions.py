"""W200 v3 项目控制目标的冻结映射回归测试。"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = ROOT / "sft-data-gen" / "freeze_w200_v3_commissions.py"
SPEC = importlib.util.spec_from_file_location("sparkpen_freeze_w200_v3_commissions", SCRIPT_PATH)
assert SPEC and SPEC.loader
FREEZE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FREEZE)


PROJECT_TARGETS = {
    "w200_v3_daily_rel_001": ("novel", 600),
    "w200_v3_fantasy_002": ("novel", 800),
    "w200_v3_comedy_003": ("script", 1200),
    "w200_v3_profession_004": ("script", 1600),
}


@pytest.mark.parametrize(
    ("project_seed_id", "workspace_mode", "control_target"),
    [
        (project_seed_id, workspace_mode, control_target)
        for project_seed_id, (workspace_mode, control_target) in PROJECT_TARGETS.items()
    ],
)
def test_each_w200_v3_project_has_its_frozen_control_target(
    project_seed_id: str,
    workspace_mode: str,
    control_target: int,
) -> None:
    targets = FREEZE._targets_for_project(project_seed_id, workspace_mode)

    assert targets == (1800, 2600, 3600, control_target)


@pytest.mark.parametrize(
    ("project_seed_id", "workspace_mode", "control_target"),
    [
        (project_seed_id, workspace_mode, control_target)
        for project_seed_id, (workspace_mode, control_target) in PROJECT_TARGETS.items()
    ],
)
def test_build_rows_uses_project_target_mapping(
    project_seed_id: str,
    workspace_mode: str,
    control_target: int,
) -> None:
    outline_path = ROOT / "sft-data-gen" / "workspace" / "seeds" / project_seed_id / "大纲.txt"

    commissions, _oracles = FREEZE._build_rows(
        project_seed_id=project_seed_id,
        workspace_mode=workspace_mode,
        outline_path=outline_path,
    )

    assert [row["target_chars"] for row in commissions] == [1800, 2600, 3600, control_target]


def test_unknown_project_does_not_inherit_a_mode_default() -> None:
    with pytest.raises(ValueError, match="未注册 W200 v3 项目目标"):
        FREEZE._targets_for_project("w200_v3_unknown", "novel")


def test_project_mode_mismatch_fails_explicitly() -> None:
    with pytest.raises(ValueError, match="项目模式不匹配"):
        FREEZE._targets_for_project("w200_v3_fantasy_002", "script")


def _explicit_fixture_config(project_seed_id: str = "seed_config_fixture") -> dict:
    return {
        "project_seed_id": project_seed_id,
        "workspace_mode": "script",
        "target_chars": [1800, 2600, 3600, 1200],
    }


def _copy_valid_seed_fixture(tmp_path: Path, project_seed_id: str) -> Path:
    source = ROOT / "sft-data-gen" / "workspace" / "seeds" / "w200_v3_comedy_003"
    seed_dir = tmp_path / "seed"
    for source_path in source.rglob("*"):
        destination = seed_dir / source_path.relative_to(source)
        if source_path.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source_path.read_bytes())
    index_path = seed_dir / "seed_index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["project_seed_id"] = project_seed_id
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return seed_dir


def test_explicit_project_config_requires_real_seed_gate_and_freezes_each_target(tmp_path: Path) -> None:
    project_seed_id = "seed_config_fixture"
    seed_dir = _copy_valid_seed_fixture(tmp_path, project_seed_id)
    config = _explicit_fixture_config(project_seed_id)

    commissions, oracles = FREEZE._build_rows(
        project_seed_id=project_seed_id,
        workspace_mode="script",
        outline_path=seed_dir / "大纲.txt",
        project_config=config,
    )

    assert [row["target_chars"] for row in commissions] == [1800, 2600, 3600, 1200]
    assert [row["control_target"] for row in commissions] == [False, False, False, True]
    assert [row["id"] for row in commissions] == [row["id"] for row in oracles]


def test_explicit_project_config_cli_entry_writes_fixture_outputs(tmp_path: Path, monkeypatch) -> None:
    project_seed_id = "seed_cli_fixture"
    seed_dir = _copy_valid_seed_fixture(tmp_path, project_seed_id)
    config_path = tmp_path / "project-config.json"
    config_path.write_text(
        json.dumps(_explicit_fixture_config(project_seed_id), ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    commissions_path = tmp_path / "commissions.jsonl"
    oracles_path = tmp_path / "oracles.jsonl"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "freeze_w200_v3_commissions.py",
            "--seed-dir",
            str(seed_dir),
            "--project-seed-id",
            project_seed_id,
            "--workspace-mode",
            "script",
            "--project-config",
            str(config_path),
            "--commissions-output",
            str(commissions_path),
            "--oracle-output",
            str(oracles_path),
        ],
    )

    FREEZE.main()

    rows = [json.loads(line) for line in commissions_path.read_text(encoding="utf-8").splitlines() if line]
    assert [row["target_chars"] for row in rows] == [1800, 2600, 3600, 1200]


def test_explicit_project_config_rejects_seed_parser_failure(tmp_path: Path) -> None:
    project_seed_id = "seed_invalid_fixture"
    source = ROOT / "sft-data-gen" / "workspace" / "seeds" / "w200_scope_daily_001"
    seed_dir = tmp_path / "seed"
    for source_path in source.rglob("*"):
        destination = seed_dir / source_path.relative_to(source)
        if source_path.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source_path.read_bytes())
    index_path = seed_dir / "seed_index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["project_seed_id"] = project_seed_id
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    config = {
        "project_seed_id": project_seed_id,
        "workspace_mode": "novel",
        "target_chars": [1800, 2600, 3600, 1200],
    }

    with pytest.raises(ValueError, match="seed_parser_gate"):
        FREEZE._build_rows(
            project_seed_id=project_seed_id,
            workspace_mode="novel",
            outline_path=seed_dir / "大纲.txt",
            project_config=config,
        )


@pytest.mark.parametrize(
    "config",
    [
        {"project_seed_id": "x", "workspace_mode": "script"},
        {"project_seed_id": "x", "workspace_mode": "script", "target_chars": [1800, 2600, 3600]},
        {"project_seed_id": "x", "workspace_mode": "script", "target_chars": [1800, 2600, 3600, None]},
    ],
)
def test_explicit_project_config_never_infers_missing_targets(config: dict) -> None:
    with pytest.raises(ValueError, match="target_chars"):
        FREEZE._normalize_project_config(config)
