"""W200 v3 项目控制目标的冻结映射回归测试。"""

from __future__ import annotations

import importlib.util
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
