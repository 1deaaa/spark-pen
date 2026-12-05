"""为专有模式作者会话生成可审阅的输入投影。

该模块只消费已经冻结的 ``author_input``，并直接调用装配器使用的
``benchmark.sparkbench.prompts.build_messages``。它不读取 oracle、旧稿或评审
材料，也不生成正文。
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
PEN_ROOT = SCRIPT_DIR.parent
BENCH_ROOT = PEN_ROOT / "benchmark"
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from assemble_w200_v2 import load_project_task  # noqa: E402
from sparkbench.prompts import build_messages  # noqa: E402
from sparkarc_scriptwriter_context import (  # noqa: E402
    SCRIPTWRITER_INPUT_SCHEMA,
    find_sparkarc_root,
    load_frozen_inputs,
    frozen_specialized_messages,
)


PROJECTION_SCHEMA = "sparkpen-specialized-input-v1"
_SAFE_COMMISSION_FIELDS = (
    "id",
    "project_seed_id",
    "family",
    "mode",
    "story_group_id",
    "story_unit",
    "chapter_name",
    "scene_name",
    "target_chars",
    "length_kind",
    "length_tier",
    "variant",
    "must_stop_after_current_unit",
    "control_target",
)
_FORBIDDEN_KEYS = {
    "oracle",
    "oracle_id",
    "oracle_manifest",
    "actual",
    "validators",
    "judge_votes",
    "review",
    "reviews",
    "provenance",
}


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _write_text(path: Path, value: str) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value.encode("utf-8")
    path.write_bytes(raw)
    return {"path": str(path.resolve()), "bytes": len(raw), "sha256": _sha256_bytes(raw)}


def _write_json(path: Path, value: Any) -> dict[str, Any]:
    return _write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def _assert_no_forbidden_keys(value: Any, *, path: str = "$", allow_commission_id: bool = False) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = str(key).strip().lower()
            if normalized in _FORBIDDEN_KEYS:
                raise ValueError(f"专有输入投影包含禁止字段：{path}.{key}")
            _assert_no_forbidden_keys(child, path=f"{path}.{key}", allow_commission_id=allow_commission_id)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _assert_no_forbidden_keys(child, path=f"{path}[{index}]", allow_commission_id=allow_commission_id)


def safe_commission_projection(commission: dict[str, Any]) -> dict[str, Any]:
    """保留单条委任的身份、目标和输出语义，去掉 oracle/审计字段。"""
    projected = {
        key: copy.deepcopy(commission[key])
        for key in _SAFE_COMMISSION_FIELDS
        if key in commission
    }
    if not projected.get("id") or not projected.get("project_seed_id"):
        raise ValueError("委任缺少 id 或 project_seed_id")
    if "target_chars" not in projected or int(projected["target_chars"]) <= 0:
        raise ValueError(f"委任目标非法：{projected.get('id')}")
    _assert_no_forbidden_keys(projected)
    return projected


def build_specialized_projection(
    *,
    commission: dict[str, Any],
    frozen_row: dict[str, Any],
    output_dir: Path,
    candidate_relative_path: str,
    candidate_absolute_path: str,
) -> dict[str, Any]:
    """用冻结 author_input 生成完整专有模式 system/user 投影。"""
    commission_id = str(commission.get("id") or "")
    if str(frozen_row.get("schema_version") or "") != SCRIPTWRITER_INPUT_SCHEMA:
        raise ValueError(f"冻结输入 schema 不符：{commission_id}")
    if str(frozen_row.get("commission_id") or "") != commission_id:
        raise ValueError(f"冻结输入 commission_id 不一致：{commission_id}")

    author_input = copy.deepcopy(frozen_row.get("author_input") or {})
    if str(author_input.get("commission_id") or "") != commission_id:
        raise ValueError(f"author_input commission_id 不一致：{commission_id}")
    if str(author_input.get("project_seed_id") or "") != str(commission.get("project_seed_id") or ""):
        raise ValueError(f"author_input 项目不一致：{commission_id}")
    if str(author_input.get("workspace_mode") or "") != str(commission.get("mode") or ""):
        raise ValueError(f"author_input 模式不一致：{commission_id}")
    story_tags = author_input.get("story_tags") or {}
    if int(story_tags.get("scene_target_chars") or 0) != int(commission.get("target_chars") or 0):
        raise ValueError(f"author_input 目标与 commission 不一致：{commission_id}")

    # 与正式装配完全相同：load_project_task 从冻结行恢复 task，随后调用唯一 renderer。
    task = load_project_task(
        {"project_seed_id": commission["project_seed_id"], "candidate_dir": "workspace/candidates"},
        commission,
        {commission_id: frozen_row},
    )
    messages = frozen_specialized_messages(task, frozen_row)
    if [message.get("role") for message in messages] != ["system", "user"]:
        raise ValueError(f"专有 renderer 返回的消息布局不符：{commission_id}")
    if any(not str(message.get("content") or "") for message in messages):
        raise ValueError(f"专有 renderer 返回空消息：{commission_id}")

    sparkarc_root = find_sparkarc_root()
    arc_path = sparkarc_root / "server" / "ARC_AI_Format.arc"
    arc_text = arc_path.read_text(encoding="utf-8") if arc_path.is_file() else ""
    capture = frozen_row.get("model_input") or {}
    if capture:
        from story.arc_safety import sanitize_arc_for_ai_context
        arc_text = sanitize_arc_for_ai_context(
            arc_text, allow_visual_illustration=False, allowed_background_ids=set())
    joined_messages = "\n".join(str(message.get("content") or "") for message in messages)
    renderer_contains_arc_reference = bool(arc_text and arc_text in joined_messages)
    if capture and commission.get("mode") == "script" and not renderer_contains_arc_reference:
        raise ValueError("真实捕获的ARC示例不完整，禁止另外暴露未清洗示例补救")

    projected_commission = safe_commission_projection(commission)
    renderer_path = (Path(capture["producer_source"]) if capture
                     else BENCH_ROOT / "sparkbench/prompts.py")
    _assert_no_forbidden_keys(author_input)
    _assert_no_forbidden_keys(messages)
    package = {
        "schema_version": PROJECTION_SCHEMA,
        "scriptwriter_input_schema": SCRIPTWRITER_INPUT_SCHEMA,
        "commission": projected_commission,
        "author_input": author_input,
        "messages": messages,
        "output": {
            "candidate_relative_path": candidate_relative_path.replace("\\", "/"),
            "candidate_absolute_path": str(Path(candidate_absolute_path).resolve()),
            "mode": str(commission.get("mode") or ""),
            "expected_filename": Path(candidate_relative_path).name,
        },
        "renderer": {
            "module": "agents.agent_scriptwriter" if capture else "benchmark.sparkbench.prompts",
            "function": (frozen_row.get("model_input") or {}).get("producer") or "build_messages",
            "profile": (frozen_row.get("model_input") or {}).get("profile") or "legacy_mirror",
            "source_file": str(renderer_path.resolve()),
            "source_sha256": capture.get("producer_source_sha256") or _sha256_bytes(renderer_path.read_bytes()),
            "renderer_contains_arc_reference": renderer_contains_arc_reference,
            "arc_reference_required": str(commission.get("mode") or "") == "script"
            and not renderer_contains_arc_reference,
        },
    }

    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "author_input.json", author_input)
    _write_json(output_dir / "commission.json", projected_commission)
    _write_json(output_dir / "messages.json", package)
    _write_text(output_dir / "system.md", str(messages[0]["content"]))
    _write_text(output_dir / "user.md", str(messages[1]["content"]))
    files = {
        name: {
            "path": str((output_dir / name).resolve()),
            "bytes": (output_dir / name).stat().st_size,
            "sha256": _sha256_bytes((output_dir / name).read_bytes()),
        }
        for name in ("author_input.json", "commission.json", "messages.json", "system.md", "user.md")
    }
    manifest = {
        "schema_version": PROJECTION_SCHEMA,
        "commission_id": commission_id,
        "project_seed_id": str(commission["project_seed_id"]),
        "mode": str(commission.get("mode") or ""),
        "target_chars": int(commission["target_chars"]),
        "candidate_relative_path": candidate_relative_path.replace("\\", "/"),
        "candidate_absolute_path": str(Path(candidate_absolute_path).resolve()),
        "author_input_source": "frozen_scriptwriter_inputs.author_input",
        "renderer": package["renderer"],
        "message_files": {
            "system": files["system.md"],
            "user": files["user.md"],
        },
        "files": files,
        "arc_reference_required": package["renderer"]["arc_reference_required"],
        "oracle_exposed": False,
        "review_material_exposed": False,
    }
    _write_json(output_dir / "projection-manifest.json", manifest)
    return manifest


def _main() -> None:
    parser = argparse.ArgumentParser(description="生成专有模式的离线作者输入投影")
    parser.add_argument("--scriptwriter-inputs", type=Path, required=True)
    parser.add_argument("--commissions", type=Path, required=True)
    parser.add_argument("--commission-id", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--candidate-relative-path", required=True)
    parser.add_argument("--candidate-absolute-path", required=True)
    args = parser.parse_args()

    rows = load_frozen_inputs(args.scriptwriter_inputs.resolve())
    commissions = [
        json.loads(line)
        for line in args.commissions.resolve().read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    matches = [row for row in commissions if str(row.get("id") or "") == args.commission_id]
    if len(matches) != 1:
        raise ValueError(f"委任 ID 不唯一或不存在：{args.commission_id}")
    frozen_row = rows.get(args.commission_id)
    if frozen_row is None:
        raise ValueError(f"冻结 author_input 不存在：{args.commission_id}")
    manifest = build_specialized_projection(
        commission=matches[0],
        frozen_row=frozen_row,
        output_dir=args.output_dir,
        candidate_relative_path=args.candidate_relative_path,
        candidate_absolute_path=args.candidate_absolute_path,
    )
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    _main()
