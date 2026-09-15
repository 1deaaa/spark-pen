"""合并真实 capture 的独立性选择门测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path


MODULE_PATH = Path(__file__).parents[1] / "audit_combined_real_captures.py"
SPEC = importlib.util.spec_from_file_location("audit_combined_real_captures", MODULE_PATH)
assert SPEC and SPEC.loader
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def _pass_item(
    capture_id: str,
    project_name: str,
    *,
    source: str = "legacy-captures-recheck",
    saved_target: str | None = None,
    saved_relative_target: str | None = None,
) -> dict:
    relative_path = saved_relative_target or f"一 · 组/{project_name}.arc"
    absolute_path = saved_target or (
        f"D:\\captures\\{project_name}\\stories\\{relative_path}"
    )
    return {
        "source": source,
        "capture_id": capture_id,
        "capture_path": f"D:\\captures\\{capture_id}.json",
        "capture_sha256": f"sha-{capture_id}",
        "project_name": project_name,
        "verdict": "PASS",
        "filename_id_match": True,
        "saved": {
            "file": {
                "absolute_path": absolute_path,
                "relative_path": relative_path,
                "exists_in_capture": True,
                "exists_on_disk": True,
                "snapshot_sha256_matches_content": True,
                "path_project_match": True,
                "relative_path_match": True,
                "snapshot_content_matches_disk": True,
            }
        },
        "snapshot_file_audit": {"verdict": "PASS"},
        "file_audit": {"verdict": "PASS"},
        "story_memory": {
            "present": True,
            "state_present": True,
            "state_project_matches_capture": True,
            "matching_scene_receipt_count": 1,
        },
    }


def test_selection_gate_skips_duplicate_project_and_saved_target() -> None:
    duplicate_target = "D:\\captures\\p1_scriptwriter\\stories\\same.arc"
    items = [
        _pass_item(
            "a-old",
            "p1_scriptwriter",
            saved_target=duplicate_target,
            saved_relative_target="一 · 组/same.arc",
        ),
        _pass_item(
            "b-old",
            "p1_scriptwriter",
            saved_target=duplicate_target,
            saved_relative_target="一 · 组/same.arc",
        ),
        _pass_item("z-old", "p1_novel"),
    ]
    items.extend(
        _pass_item(
            f"new-{index:02d}",
            f"p2_real_capture_20260915_script_{index:02d}",
            source="new-20260915",
        )
        for index in range(1, 11)
    )

    result = AUDIT.selection_gate(items)

    assert result["status"] == "PASS"
    assert result["selected_count"] == 12
    assert result["selected_project_count"] == 12
    assert result["selected_saved_target_count"] == 12
    assert result["selected_identity_duplicates"] == {
        "project_duplicates": {},
        "saved_target_duplicates": {},
        "saved_absolute_path_duplicates": {},
        "saved_relative_path_duplicates": {},
        "capture_id_duplicates": {},
        "capture_path_duplicates": {},
        "capture_sha256_duplicates": {},
    }
    assert result["selected_new_capture_ids"] == [f"new-{index:02d}" for index in range(1, 11)]
    assert result["omitted_old_pass_capture_ids"] == ["b-old"]
    assert result["selection_exclusions"] == [
        {
            "capture_id": "b-old",
            "project_name": "p1_scriptwriter",
            "reasons": [
                "project_name_duplicate",
                "saved_target_duplicate",
                "saved_absolute_path_duplicate",
                "saved_relative_path_duplicate",
            ],
        }
    ]


def test_selection_gate_rejects_when_only_eleven_independent_passes_exist() -> None:
    items = [
        _pass_item("old-1", "p1_scriptwriter"),
        *[
            _pass_item(
                f"new-{index:02d}",
                f"p2_real_capture_20260915_script_{index:02d}",
                source="new-20260915",
            )
            for index in range(1, 10)
        ],
    ]

    result = AUDIT.selection_gate(items)

    assert result["status"] == "FAIL"
    assert result["selected_count"] == 10
    assert result["selected_project_count"] == 10
    assert result["selected_saved_target_count"] == 10


def test_identity_report_exposes_duplicate_project_and_saved_target() -> None:
    shared_target = "D:\\captures\\same\\stories\\same.arc"
    items = [
        _pass_item(
            "one",
            "same-project",
            saved_target=shared_target,
            saved_relative_target="一 · 组/same.arc",
        ),
        _pass_item(
            "two",
            "same-project",
            saved_target=shared_target,
            saved_relative_target="一 · 组/same.arc",
        ),
    ]

    result = AUDIT.identity_report(items, items)

    assert result["project_duplicates"] == {"same-project": ["one", "two"]}
    assert result["saved_target_duplicates"]
    assert result["new_project_duplicates"] == ["same-project"]
    assert result["new_saved_target_duplicates"]


def test_selection_gate_rejects_duplicate_absolute_or_relative_path_independently() -> None:
    absolute_duplicate = "D:\\captures\\shared\\stories\\one.arc"
    relative_duplicate = "一 · 组/1-1 场景.__spark__chap=001.scene=001.order=001001.arc"
    items = [
        _pass_item("absolute-1", "project-absolute-1", saved_target=absolute_duplicate),
        _pass_item("absolute-2", "project-absolute-2", saved_target=absolute_duplicate),
        _pass_item("relative-1", "project-relative-1"),
        _pass_item("relative-2", "project-relative-2"),
    ]
    items[1]["saved"]["file"]["relative_path"] = "一 · 组/1-2 场景.arc"
    items[2]["saved"]["file"]["relative_path"] = relative_duplicate
    items[3]["saved"]["file"]["relative_path"] = relative_duplicate
    items[3]["saved"]["file"]["absolute_path"] = "D:\\captures\\different\\stories\\two.arc"
    for index in range(1, 13):
        unique = _pass_item(f"unique-{index:02d}", f"unique-project-{index:02d}")
        unique["saved"]["file"]["absolute_path"] = (
            f"D:\\captures\\unique-{index:02d}\\stories\\unique-{index:02d}.arc"
        )
        unique["saved"]["file"]["relative_path"] = f"一 · 组/unique-{index:02d}.arc"
        items.append(unique)

    result = AUDIT.selection_gate(items)

    assert result["status"] == "PASS"
    assert result["selected_count"] == 12
    assert result["selected_identity_duplicates"] == {
        "project_duplicates": {},
        "saved_target_duplicates": {},
        "saved_absolute_path_duplicates": {},
        "saved_relative_path_duplicates": {},
        "capture_id_duplicates": {},
        "capture_path_duplicates": {},
        "capture_sha256_duplicates": {},
    }
    assert result["selection_exclusions"] == [
        {
            "capture_id": "absolute-2",
            "project_name": "project-absolute-2",
            "reasons": ["saved_absolute_path_duplicate"],
        },
        {
            "capture_id": "relative-2",
            "project_name": "project-relative-2",
            "reasons": ["saved_relative_path_duplicate"],
        },
    ]
