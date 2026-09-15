"""合并审计旧、新真实 SparkArc capture，并保留 candidate-only 边界。

脚本只读取 RuntimeCapture 和其声明的物理保存文件，不修改 capture、候选正文、
StoryMemory 或 ``workspace/accepted``。它复用 ``sparkbench.real_audit`` 的运行态
协议审计，再补充身份、磁盘文件和项目隔离检查，供 12 条真实 PASS 证据的选择复核。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
PEN_ROOT = HERE.parent
REPO_ROOT = PEN_ROOT.parent
sys.path.insert(0, str(PEN_ROOT / "benchmark"))

OLD_ROOT = REPO_ROOT / ".tmp" / "posttraining-resume-20260909"
NEW_ROOT = REPO_ROOT / ".tmp" / "posttraining-resume-20260915-real-captures"
GAP_ROOT = REPO_ROOT / ".tmp" / "real-capture-gap-20260915"
DEFAULT_OUTPUT = PEN_ROOT / ".tmp" / "r2-380-production" / "final" / "r2_380_20260915_combined_real_capture_audit.json"
TARGET_SELECTED_COUNT = 12


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} 不是 JSON 对象")
    return value


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def capture_files(root: Path) -> list[Path]:
    if not root.is_dir():
        raise FileNotFoundError(f"capture 根目录不存在：{root}")
    paths = sorted(root.glob("*.json"))
    if not paths:
        raise FileNotFoundError(f"capture 根目录为空：{root}")
    return paths


def source_label(root: Path) -> str:
    resolved = root.resolve()
    if resolved == (NEW_ROOT / "captures").resolve():
        return "new-20260915"
    if resolved == (OLD_ROOT / "captures").resolve():
        return "legacy-captures"
    if resolved == (OLD_ROOT / "captures-clean2").resolve():
        return "legacy-captures-clean2"
    if resolved == (OLD_ROOT / "captures-recheck").resolve():
        return "legacy-captures-recheck"
    if resolved == (GAP_ROOT / "captures").resolve():
        return "real-capture-gap-20260915"
    return resolved.name


def mode_for(record: dict[str, Any]) -> str:
    saved = record.get("saved_payload") if isinstance(record.get("saved_payload"), dict) else {}
    metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
    value = str(saved.get("format") or metadata.get("export_format") or "arc").lower()
    return "novel" if value in {"novel", "md", "markdown"} else "script"


def allowed_speakers(record: dict[str, Any]) -> set[str]:
    metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
    speakers = {
        str(item)
        for item in (metadata.get("scene_characters") or [])
        if str(item).strip()
    }
    reference = str(metadata.get("chr_reference") or "")
    context = str(metadata.get("active_context") or "").replace("\\n", "\n")
    speakers.update(
        match
        for match in re.findall(
            r"^\s*\[([^\]\r\n]+)\]\s*=\s*角色台词\s*$",
            f"{reference}\n{context}",
            re.MULTILINE,
        )
        if match.strip()
    )
    roles = f"{metadata.get('roles') or ''}\n{context}"
    speakers.update(
        match.strip()
        for match in re.findall(r"^\s*---\s*角色:\s*(.+?)\s*---\s*$", roles, re.MULTILINE)
        if match.strip()
    )
    return speakers


def snapshot_story_file_audit(record: dict[str, Any], content: str | None) -> dict[str, Any]:
    """直接审计 capture 内保存的正文快照，不依赖可能被后续运行覆盖的路径。"""
    if content is None:
        return {"verdict": "REJECT", "reasons": ["saved_file_snapshot_missing"]}
    from sparkbench.contract import import_sparkarc_story_modules
    from sparkbench.validators import find_markup_violations, strip_think

    mode = mode_for(record)
    _think, submission, _had_think = strip_think(content)
    reasons = list(find_markup_violations(submission, mode))
    arc, _novel, metrics = import_sparkarc_story_modules()
    body_chars = metrics.count_story_body_chars(submission, mode)
    parsed_scene_count = 0
    if mode == "script":
        try:
            scenes = arc.parse_arc(submission)
            parsed_scene_count = len(scenes)
            if not scenes:
                reasons.append("arc_parse_empty")
            speaker_names = {"旁白", "?"} | allowed_speakers(record)
            for marker in re.findall(r"^\[([^\]\r\n]+)\]\s*$", submission, re.MULTILINE):
                if marker not in speaker_names:
                    reasons.append(f"illegal_speaker:{marker}")
                    break
        except Exception as exc:  # noqa: BLE001 - 把正文解析异常保留到证据中
            reasons.append(f"arc_parse_error:{type(exc).__name__}")
    if body_chars <= 0:
        reasons.append("body_empty")
    return {
        "exists": True,
        "mode": mode,
        "file_chars": len(content),
        "body_chars": body_chars,
        "parsed_scene_count": parsed_scene_count,
        "reasons": reasons,
        "verdict": "PASS" if not reasons else "REJECT",
    }


def saved_file_summary(
    record: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
    saved_payload = record.get("saved_payload") if isinstance(record.get("saved_payload"), dict) else {}
    artifact = record.get("artifacts") if isinstance(record.get("artifacts"), dict) else {}
    snapshot = artifact.get("saved_file") if isinstance(artifact.get("saved_file"), dict) else {}
    absolute_path = Path(str(snapshot.get("absolute_path") or "")) if snapshot.get("absolute_path") else None
    disk_exists = bool(absolute_path and absolute_path.is_file())
    disk_sha256 = sha256_file(absolute_path) if disk_exists and absolute_path else None
    disk_content = absolute_path.read_text(encoding="utf-8") if disk_exists and absolute_path else None
    snapshot_content = str(snapshot.get("content") or "") if "content" in snapshot else None
    snapshot_audit = snapshot_story_file_audit(record, snapshot_content)
    project_name = str(metadata.get("project_name") or "")
    project_root = None
    path_project_match = False
    relative_path_match = False
    if absolute_path and project_name:
        path_project_match = project_name in absolute_path.parts
        try:
            project_root = next(
                parent
                for parent in absolute_path.parents
                if parent.name == project_name and parent.parent.name == "projects"
            )
            relative_path_match = (
                str(snapshot.get("relative_path") or "")
                == absolute_path.relative_to(project_root / "stories").as_posix()
            )
        except (StopIteration, ValueError):
            project_root = None
    # Windows Path.as_posix() 与 capture 中的反斜杠无关；这里用规范化字符串复核相对路径。
    if absolute_path and project_root and snapshot.get("relative_path"):
        actual_relative = str(absolute_path.relative_to(project_root / "stories")).replace("\\", "/")
        relative_path_match = actual_relative == str(snapshot.get("relative_path")).replace("\\", "/")
    file_summary = {
        "absolute_path": str(absolute_path) if absolute_path else None,
        "relative_path": snapshot.get("relative_path"),
        "exists_in_capture": bool(snapshot.get("exists")),
        "exists_on_disk": disk_exists,
        "snapshot_content_chars": len(snapshot_content) if snapshot_content is not None else None,
        "disk_content_chars": len(disk_content) if disk_content is not None else None,
        "snapshot_sha256": snapshot.get("sha256"),
        "snapshot_content_sha256": sha256_text(snapshot_content) if snapshot_content is not None else None,
        "disk_sha256": disk_sha256,
        "snapshot_sha256_matches_content": bool(
            snapshot.get("sha256")
            and snapshot_content is not None
            and snapshot.get("sha256") == sha256_text(snapshot_content)
        ),
        "disk_normalized_content_sha256": sha256_text(disk_content) if disk_content is not None else None,
        "snapshot_content_sha256_matches_disk_text": bool(
            snapshot_content is not None
            and disk_content is not None
            and sha256_text(snapshot_content) == sha256_text(disk_content)
        ),
        "snapshot_content_matches_disk": bool(
            snapshot_content is not None and disk_content is not None and snapshot_content == disk_content
        ),
        "path_project_match": path_project_match,
        "relative_path_match": relative_path_match,
        "project_root": str(project_root) if project_root else None,
    }
    saved_summary = {
        "status": saved_payload.get("status"),
        "format": saved_payload.get("format"),
        "path": saved_payload.get("path"),
        "written_chars": saved_payload.get("written_chars"),
        "target_chars": saved_payload.get("target_chars"),
        "target_source": saved_payload.get("target_source"),
        "deviation_chars": saved_payload.get("deviation_chars"),
        "content_changed_by_sanitizer": saved_payload.get("content_changed_by_sanitizer"),
        "file": file_summary,
    }
    return saved_summary, file_summary, snapshot_audit


def story_memory_summary(record: dict[str, Any], saved_file: dict[str, Any]) -> dict[str, Any]:
    artifacts = record.get("artifacts") if isinstance(record.get("artifacts"), dict) else {}
    memory = artifacts.get("story_memory") if isinstance(artifacts.get("story_memory"), dict) else {}
    state = memory.get("state") if isinstance(memory.get("state"), dict) else {}
    receipts = memory.get("scene_receipts") if isinstance(memory.get("scene_receipts"), list) else []
    relative_path = str(saved_file.get("relative_path") or "")
    matching = [
        item
        for item in receipts
        if isinstance(item, dict)
        and str(item.get("source_path") or "").replace("\\", "/") == relative_path.replace("\\", "/")
    ]
    project_name = str((record.get("metadata") or {}).get("project_name") or "")
    return {
        "present": isinstance(artifacts.get("story_memory"), dict),
        "state_present": bool(state),
        "state_project": state.get("project"),
        "state_project_matches_capture": bool(project_name and state.get("project") == project_name),
        "scene_receipt_count": len(receipts),
        "matching_scene_receipt_count": len(matching),
        "matching_scene_receipt_ids": [item.get("scene_id") for item in matching],
        "state_event_count": len(state.get("events") or []) if isinstance(state.get("events"), list) else 0,
    }


def story_file_audit(record: dict[str, Any], file_summary: dict[str, Any]) -> dict[str, Any]:
    from sparkbench.real_audit import audit_story_file

    path_text = str(file_summary.get("absolute_path") or "")
    if not path_text:
        return {"verdict": "REJECT", "reasons": ["saved_file_path_missing"]}
    result = audit_story_file(
        Path(path_text),
        mode=mode_for(record),
        allowed_speakers=allowed_speakers(record),
        target_chars=None,
    )
    return {
        "exists": result.get("exists"),
        "mode": result.get("mode"),
        "file_chars": result.get("file_chars"),
        "body_chars": result.get("body_chars"),
        "parsed_scene_count": result.get("parsed_scene_count"),
        "reasons": result.get("reasons") or [],
        "verdict": result.get("verdict"),
    }


def capture_summary(path: Path, source: str) -> dict[str, Any]:
    from sparkbench.real_audit import audit_runtime_capture

    record = read_json(path)
    capture_audit = audit_runtime_capture(path)
    metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
    saved, file_summary, snapshot_audit = saved_file_summary(record)
    story_memory = story_memory_summary(record, file_summary)
    file_audit = story_file_audit(record, file_summary)
    capture_id = str(record.get("capture_id") or "")
    filename_id_match = bool(capture_id and path.stem.endswith(f"-{capture_id}"))
    calls = [str(name) for name in (capture_audit.get("tool_names") or [])]
    return {
        "source": source,
        "capture_path": str(path.resolve()),
        "capture_sha256": sha256_file(path),
        "capture_id": capture_id,
        "filename_id_match": filename_id_match,
        "schema_version": record.get("schema_version"),
        "status": record.get("status"),
        "created_at": record.get("created_at"),
        "project_name": metadata.get("project_name"),
        "user_id": metadata.get("user_id"),
        "capture_kind": metadata.get("capture_kind"),
        "modality": metadata.get("modality"),
        "export_format": metadata.get("export_format"),
        "turn_count": capture_audit.get("turn_count"),
        "tool_call_count": capture_audit.get("tool_call_count"),
        "tool_names": calls,
        "verdict": capture_audit.get("verdict"),
        "reasons": capture_audit.get("reasons") or [],
        "saved": saved,
        "snapshot_file_audit": snapshot_audit,
        "file_audit": file_audit,
        "story_memory": story_memory,
    }


def sample_number(item: dict[str, Any]) -> int:
    project = str(item.get("project_name") or "")
    match = re.search(r"_(?:novel|script)_(\d+)$", project)
    return int(match.group(1)) if match else 10**9


def _normalized_capture_path(value: Any) -> str:
    """按当前平台规范化 capture 文件路径，避免大小写/分隔符造成假唯一。"""
    raw = str(value or "").strip()
    return os.path.normcase(os.path.normpath(raw)) if raw else ""


def _normalized_saved_target(item: dict[str, Any]) -> tuple[str, str] | None:
    """返回物理保存目标的 absolute/relative 二元组。"""
    file_info = item.get("saved", {}).get("file", {})
    absolute = _normalized_capture_path(file_info.get("absolute_path"))
    relative = str(file_info.get("relative_path") or "").replace("\\", "/").strip().casefold()
    if not absolute or not relative:
        return None
    return absolute, relative


def _normalized_saved_absolute_path(item: dict[str, Any]) -> str:
    file_info = item.get("saved", {}).get("file", {})
    return _normalized_capture_path(file_info.get("absolute_path"))


def _normalized_saved_relative_path(item: dict[str, Any]) -> str:
    file_info = item.get("saved", {}).get("file", {})
    return str(file_info.get("relative_path") or "").replace("\\", "/").strip().casefold()


def _duplicate_values(items: list[dict[str, Any]], value_getter: Any) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for item in items:
        value = str(value_getter(item) or "")
        if value:
            grouped.setdefault(value, []).append(str(item.get("capture_id") or ""))
    return {value: ids for value, ids in grouped.items() if len(ids) > 1}


def _selected_identity_duplicates(selected: list[dict[str, Any]]) -> dict[str, Any]:
    project_duplicates = _duplicate_values(selected, lambda item: item.get("project_name"))
    saved_absolute_path_duplicates = _duplicate_values(
        selected, _normalized_saved_absolute_path
    )
    saved_relative_path_duplicates = _duplicate_values(
        selected, _normalized_saved_relative_path
    )
    target_groups: dict[str, list[str]] = {}
    for item in selected:
        target = _normalized_saved_target(item)
        if target is not None:
            target_groups.setdefault(json_text(target), []).append(str(item.get("capture_id") or ""))
    target_duplicates = {value: ids for value, ids in target_groups.items() if len(ids) > 1}
    return {
        "project_duplicates": project_duplicates,
        "saved_target_duplicates": target_duplicates,
        "saved_absolute_path_duplicates": saved_absolute_path_duplicates,
        "saved_relative_path_duplicates": saved_relative_path_duplicates,
        "capture_id_duplicates": _duplicate_values(selected, lambda item: item.get("capture_id")),
        "capture_path_duplicates": _duplicate_values(selected, lambda item: item.get("capture_path")),
        "capture_sha256_duplicates": _duplicate_values(selected, lambda item: item.get("capture_sha256")),
    }


def identity_report(items: list[dict[str, Any]], new_items: list[dict[str, Any]]) -> dict[str, Any]:
    def duplicates(key: str) -> dict[str, list[str]]:
        grouped: dict[str, list[str]] = {}
        for item in items:
            value = str(item.get(key) or "")
            if value:
                grouped.setdefault(value, []).append(str(item.get("capture_id") or ""))
        return {value: ids for value, ids in grouped.items() if len(ids) > 1}

    new_projects = [str(item.get("project_name") or "") for item in new_items]
    new_project_duplicates = [project for project, count in Counter(new_projects).items() if project and count > 1]
    all_saved_paths = [
        _normalized_capture_path(item.get("saved", {}).get("file", {}).get("absolute_path")) for item in items
    ]
    selected_paths = [
        _normalized_capture_path(item.get("saved", {}).get("file", {}).get("absolute_path")) for item in new_items
    ]
    all_saved_relative_paths = [
        str(item.get("saved", {}).get("file", {}).get("relative_path") or "")
        .replace("\\", "/")
        .strip()
        .casefold()
        for item in items
    ]
    selected_relative_paths = [
        str(item.get("saved", {}).get("file", {}).get("relative_path") or "")
        .replace("\\", "/")
        .strip()
        .casefold()
        for item in new_items
    ]
    all_saved_targets = [target for item in items if (target := _normalized_saved_target(item)) is not None]
    selected_targets = [target for item in new_items if (target := _normalized_saved_target(item)) is not None]
    project_duplicates = _duplicate_values(items, lambda item: item.get("project_name"))
    return {
        "capture_id_duplicates": duplicates("capture_id"),
        "capture_sha256_duplicates": duplicates("capture_sha256"),
        "capture_path_duplicates": duplicates("capture_path"),
        "saved_path_duplicates": {
            path: [
                str(item.get("capture_id") or "")
                for item in items
                if _normalized_capture_path(item.get("saved", {}).get("file", {}).get("absolute_path")) == path
            ]
            for path, count in Counter(all_saved_paths).items()
            if path and count > 1
        },
        "saved_relative_path_duplicates": {
            path: [
                str(item.get("capture_id") or "")
                for item in items
                if _normalized_saved_relative_path(item) == path
            ]
            for path, count in Counter(all_saved_relative_paths).items()
            if path and count > 1
        },
        "project_duplicates": project_duplicates,
        "saved_target_duplicates": {
            json_text(target): [
                str(item.get("capture_id") or "")
                for item in items
                if _normalized_saved_target(item) == target
            ]
            for target, count in Counter(all_saved_targets).items()
            if count > 1
        },
        "new_project_count": len(set(project for project in new_projects if project)),
        "new_project_duplicates": sorted(new_project_duplicates),
        "new_saved_path_count": len(set(path for path in selected_paths if path)),
        "new_saved_path_duplicates": sorted(
            path for path, count in Counter(selected_paths).items() if path and count > 1
        ),
        "new_saved_relative_path_count": len(set(path for path in selected_relative_paths if path)),
        "new_saved_relative_path_duplicates": sorted(
            path for path, count in Counter(selected_relative_paths).items() if path and count > 1
        ),
        "new_saved_target_count": len(set(selected_targets)),
        "new_saved_target_duplicates": {
            json_text(target): [
                str(item.get("capture_id") or "")
                for item in new_items
                if _normalized_saved_target(item) == target
            ]
            for target, count in Counter(selected_targets).items()
            if count > 1
        },
    }


def file_closed_loop(item: dict[str, Any]) -> bool:
    file_info = item.get("saved", {}).get("file", {})
    snapshot_audit = item.get("snapshot_file_audit", {})
    base = all(
        bool(file_info.get(key))
        for key in (
            "exists_in_capture",
            "exists_on_disk",
            "snapshot_sha256_matches_content",
            "path_project_match",
            "relative_path_match",
        )
    ) and snapshot_audit.get("verdict") == "PASS"
    if item.get("source") == "new-20260915":
        return bool(
            base
            and file_info.get("snapshot_content_matches_disk")
            and item.get("file_audit", {}).get("verdict") == "PASS"
        )
    return base


def memory_closed_loop(item: dict[str, Any]) -> bool:
    memory = item.get("story_memory", {})
    return bool(
        memory.get("present")
        and memory.get("state_present")
        and memory.get("state_project_matches_capture")
        and int(memory.get("matching_scene_receipt_count") or 0) > 0
    )


def selection_gate(items: list[dict[str, Any]]) -> dict[str, Any]:
    old = [item for item in items if item.get("source") != "new-20260915"]
    new = [item for item in items if item.get("source") == "new-20260915"]
    old_pass = sorted(
        [item for item in old if item.get("verdict") == "PASS"],
        key=lambda item: str(item.get("capture_id")),
    )
    new_pass = sorted(
        (item for item in new if item.get("verdict") == "PASS"),
        key=lambda item: (sample_number(item), str(item.get("capture_id"))),
    )
    ordered_pass = old_pass + new_pass
    selected: list[dict[str, Any]] = []
    selected_projects: set[str] = set()
    selected_targets: set[tuple[str, str]] = set()
    selected_absolute_paths: set[str] = set()
    selected_relative_paths: set[str] = set()
    selection_exclusions: list[dict[str, Any]] = []
    for item in ordered_pass:
        project_name = str(item.get("project_name") or "").strip()
        target = _normalized_saved_target(item)
        reasons: list[str] = []
        if not project_name:
            reasons.append("project_name_missing")
        elif project_name in selected_projects:
            reasons.append("project_name_duplicate")
        if target is None:
            reasons.append("saved_target_missing")
        elif target in selected_targets:
            reasons.append("saved_target_duplicate")
        if target is not None and target[0] in selected_absolute_paths:
            reasons.append("saved_absolute_path_duplicate")
        if target is not None and target[1] in selected_relative_paths:
            reasons.append("saved_relative_path_duplicate")
        if reasons:
            selection_exclusions.append(
                {
                    "capture_id": item.get("capture_id"),
                    "project_name": item.get("project_name"),
                    "reasons": reasons,
                }
            )
            continue
        selected.append(item)
        selected_projects.add(project_name)
        selected_targets.add(target)
        selected_absolute_paths.add(target[0])
        selected_relative_paths.add(target[1])
        if len(selected) >= TARGET_SELECTED_COUNT:
            break
    selected_ids = [str(item.get("capture_id") or "") for item in selected]
    selected_id_set = set(selected_ids)
    omitted_new_pass = [
        str(item.get("capture_id") or "") for item in new_pass if str(item.get("capture_id") or "") not in selected_id_set
    ]
    omitted_old_pass = [
        str(item.get("capture_id") or "") for item in old_pass if str(item.get("capture_id") or "") not in selected_id_set
    ]
    checks: list[dict[str, Any]] = []
    for item in selected:
        file_info = item.get("saved", {}).get("file", {})
        file_ok = file_closed_loop(item)
        memory_ok = memory_closed_loop(item)
        checks.append(
            {
                "capture_id": item.get("capture_id"),
                "project_name": item.get("project_name"),
                "capture_verdict_pass": item.get("verdict") == "PASS",
                "filename_id_match": item.get("filename_id_match") is True,
                "file_closed_loop": file_ok,
                "story_memory_closed_loop": memory_ok,
                "snapshot_file_audit": item.get("snapshot_file_audit"),
                "current_disk_matches_snapshot": file_info.get("snapshot_content_matches_disk"),
                "current_disk_audit": item.get("file_audit", {}).get("verdict"),
                "status": "PASS"
                if item.get("verdict") == "PASS"
                and item.get("filename_id_match") is True
                and file_ok
                and memory_ok
                else "FAIL",
            }
        )
    return {
        "old_pass_count": len(old_pass),
        "new_pass_count": len(new_pass),
        "new_pass_project_names": [str(item.get("project_name") or "") for item in new_pass],
        "selected_count": len(selected),
        "selected_capture_ids": selected_ids,
        "selected_new_capture_ids": [
            str(item.get("capture_id") or "") for item in selected if item.get("source") == "new-20260915"
        ],
        "omitted_new_pass_capture_ids": omitted_new_pass,
        "omitted_old_pass_capture_ids": omitted_old_pass,
        "selection_policy": "旧来源 PASS 优先；按来源和样本编号稳定排序，项目名与 saved absolute/relative target 任一重复的 PASS 只保留第一条，随后补足 12 条；未选 PASS 仅保留为证据。",
        "selection_exclusions": selection_exclusions,
        "selected_project_count": len(selected_projects),
        "selected_saved_target_count": len(selected_targets),
        "selected_identity_duplicates": _selected_identity_duplicates(selected),
        "checks": checks,
        "status": "PASS"
        if len(selected) == TARGET_SELECTED_COUNT
        and len(selected_projects) == TARGET_SELECTED_COUNT
        and len(selected_targets) == TARGET_SELECTED_COUNT
        and len(selected_absolute_paths) == TARGET_SELECTED_COUNT
        and len(selected_relative_paths) == TARGET_SELECTED_COUNT
        and not any(_selected_identity_duplicates(selected).values())
        and all(item["status"] == "PASS" for item in checks)
        else "FAIL",
        "training_acceptance": False,
    }


def build_report(roots: list[Path], output: Path) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    source_roots: list[dict[str, Any]] = []
    seen_paths: set[Path] = set()
    for root in roots:
        label = source_label(root)
        paths = capture_files(root)
        source_roots.append({"source": label, "root": str(root.resolve()), "capture_count": len(paths)})
        for path in paths:
            resolved = path.resolve()
            if resolved in seen_paths:
                raise ValueError(f"重复 capture 路径：{resolved}")
            seen_paths.add(resolved)
            items.append(capture_summary(path, label))
    saved_path_counts = Counter(
        _normalized_capture_path(item.get("saved", {}).get("file", {}).get("absolute_path"))
        for item in items
    )
    for item in items:
        saved_path = _normalized_capture_path(item.get("saved", {}).get("file", {}).get("absolute_path"))
        item["saved"]["file"]["capture_path_reused"] = bool(saved_path and saved_path_counts[saved_path] > 1)
    identity = identity_report(items, [item for item in items if item.get("source") == "new-20260915"])
    selection = selection_gate(items)
    verdict_counts = Counter(str(item.get("verdict") or "REJECT") for item in items)
    failures = []
    for item in items:
        file_info = item.get("saved", {}).get("file", {})
        if item.get("verdict") == "PASS" and not (
            item.get("filename_id_match") is True
            and file_closed_loop(item)
            and memory_closed_loop(item)
        ):
            failures.append(str(item.get("capture_id") or ""))
    return {
        "schema_version": "sparkpen-combined-real-capture-audit-v2",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "command": "audit_combined_real_captures.py",
        "source_roots": source_roots,
        "capture_population": {
            "count": len(items),
            "verdict_counts": dict(sorted(verdict_counts.items())),
            "rejects_preserved_as_diagnostics": all(
                item.get("verdict") == "REJECT" for item in items if item.get("verdict") == "REJECT"
            ),
        },
        "identity": identity,
        "selected_evidence": selection,
        "pass_closed_loop_failures": sorted(failures),
        "captures": items,
        "status": "PASS" if selection.get("status") == "PASS" and not failures else "FAIL",
        "candidate_status": "candidate_not_accepted",
        "accepted_written": False,
        "training_authorization": False,
        "source_policy": "真实 RuntimeCapture 原文件只读审计；REJECT 保留作诊断；仅选择 capture-level PASS 且文件/StoryMemory 闭环通过、项目名与 saved absolute/relative target 均唯一的 12 条独立证据。",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="合并审计旧、新真实 SparkArc capture")
    parser.add_argument(
        "--capture-root",
        action="append",
        type=Path,
        dest="capture_roots",
        help="capture 根目录；可重复传入，默认读取旧 3 个目录和 20260915 新目录",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    roots = args.capture_roots or [
        OLD_ROOT / "captures",
        OLD_ROOT / "captures-clean2",
        OLD_ROOT / "captures-recheck",
        NEW_ROOT / "captures",
    ]
    report = build_report(roots, args.output)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": report["status"],
                "capture_count": report["capture_population"]["count"],
                "verdict_counts": report["capture_population"]["verdict_counts"],
                "selected_count": report["selected_evidence"]["selected_count"],
                "selected_new_count": len(report["selected_evidence"]["selected_new_capture_ids"]),
                "omitted_new_pass_count": len(report["selected_evidence"]["omitted_new_pass_capture_ids"]),
                "output": str(args.output.resolve()),
                "candidate_status": report["candidate_status"],
                "accepted_written": report["accepted_written"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
