"""使用真实 SparkArc Markup 解析器校验项目种子。

这个脚本只负责确定性协议检查，不替文学模型决定故事内容。三类文本先由
``server.story.outline_parser`` 解析，再检查 SparkPen 种子契约要求的字段。
无论通过还是拒绝，都会写出结构化报告；退出码 0 表示通过，1 表示拒绝，2
表示 gate 自身无法运行。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
SPARKARC_ROOT = SCRIPT_DIR.parent.parent
SERVER_DIR = SPARKARC_ROOT / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))


REQUIRED_FILES = (
    "seed_index.json",
    ".sparkarc/settings.json",
    "世界观.txt",
    "chr/characters.json",
    "character_relations.json",
    "梗概.txt",
    "节拍表.txt",
    "大纲.txt",
)
TEXT_FILES = ("世界观.txt", "梗概.txt", "节拍表.txt", "大纲.txt")
TEMPLATE_RESIDUES = ("无则写无", "无则写'无'", "无则写‘无’", "无则写“无”", '无则写"无"')
BEAT_FIELDS = (
    "beat_type",
    "emotional_goal",
    "tension_level",
    "pre_state",
    "trigger",
    "choice_or_action",
    "post_state",
    "reveal",
    "knowledge_change",
)
OUTLINE_FIELDS = (
    "mood",
    "tension",
    "characters",
    "location",
    "time",
    "pre_state",
    "objective",
    "conflict",
    "turn",
    "post_state",
    "knowledge_before",
    "knowledge_after",
    "forbidden_setup",
)


def _relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _issue(
    errors: list[dict[str, Any]],
    code: str,
    message: str,
    *,
    file: str | None = None,
    path: str | None = None,
) -> None:
    item: dict[str, Any] = {"code": code, "message": message}
    if file:
        item["file"] = file
    if path:
        item["path"] = path
    errors.append(item)


def _read_json(path: Path, errors: list[dict[str, Any]], file: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:  # pragma: no cover - 具体错误已经写进报告
        _issue(errors, "invalid_json", f"JSON 无法解析：{exc}", file=file)
        return None


def _check_seed_files(root: Path, errors: list[dict[str, Any]]) -> set[str]:
    actual: set[str] = set()
    if not root.is_dir():
        _issue(errors, "seed_directory_missing", f"种子目录不存在：{root}")
        return actual

    for path in root.rglob("*"):
        if path.is_file():
            actual.add(_relative(path, root))

    required = set(REQUIRED_FILES)
    for relative in REQUIRED_FILES:
        path = root / Path(relative)
        if not path.is_file():
            _issue(errors, "missing_file", f"种子缺少文件：{relative}", file=relative)
        elif path.stat().st_size == 0:
            _issue(errors, "empty_file", f"种子文件为空：{relative}", file=relative)

    for relative in sorted(actual - required):
        _issue(errors, "unexpected_file", f"种子目录出现协议之外的文件：{relative}", file=relative)
    return actual


def _check_index_and_settings(
    root: Path,
    project_seed_id: str,
    workspace_mode: str,
    errors: list[dict[str, Any]],
) -> None:
    index_path = root / "seed_index.json"
    if index_path.is_file():
        index = _read_json(index_path, errors, "seed_index.json")
        if not isinstance(index, dict):
            _issue(errors, "invalid_json_shape", "seed_index.json 顶层必须是对象", file="seed_index.json")
        else:
            if _text(index.get("project_seed_id")) != project_seed_id:
                _issue(errors, "seed_id_mismatch", "seed_index.project_seed_id 不符", file="seed_index.json")
            if _text(index.get("workspace_mode")) != workspace_mode:
                _issue(errors, "workspace_mode_mismatch", "seed_index.workspace_mode 不符", file="seed_index.json")

    settings_path = root / ".sparkarc/settings.json"
    if settings_path.is_file():
        settings = _read_json(settings_path, errors, ".sparkarc/settings.json")
        if not isinstance(settings, dict):
            _issue(errors, "invalid_json_shape", "settings.json 顶层必须是对象", file=".sparkarc/settings.json")
        else:
            tags = settings.get("story_tags")
            if not isinstance(tags, dict):
                _issue(errors, "story_tags_missing", "settings.story_tags 必须是对象", file=".sparkarc/settings.json")
            else:
                if _text(tags.get("workspace_mode")) != workspace_mode:
                    _issue(
                        errors,
                        "workspace_mode_mismatch",
                        "settings.story_tags.workspace_mode 不符",
                        file=".sparkarc/settings.json",
                    )
                if tags.get("style") is not None:
                    _issue(errors, "style_binding_present", "种子不应提供 style profile", file=".sparkarc/settings.json")
            if settings.get("active_inspiration_id") is not None:
                _issue(
                    errors,
                    "inspiration_present",
                    "种子不应提供 inspiration",
                    file=".sparkarc/settings.json",
                )


def _check_characters_and_relations(root: Path, errors: list[dict[str, Any]]) -> dict[str, Any]:
    characters_path = root / "chr/characters.json"
    characters: dict[str, Any] = {}
    if characters_path.is_file():
        value = _read_json(characters_path, errors, "chr/characters.json")
        if not isinstance(value, dict):
            _issue(errors, "invalid_json_shape", "characters.json 顶层必须是对象", file="chr/characters.json")
        else:
            characters = value
            for key, record in value.items():
                if not re.fullmatch(r"-?\d+", str(key)):
                    _issue(
                        errors,
                        "invalid_character_id",
                        f"角色 key 不是数字 ID：{key}",
                        file="chr/characters.json",
                        path=str(key),
                    )
                if not isinstance(record, dict) or not _text(record.get("name")) or not _text(record.get("content")):
                    _issue(
                        errors,
                        "incomplete_character",
                        f"角色记录不完整：{key}",
                        file="chr/characters.json",
                        path=str(key),
                    )
            for required_id in ("-1", "-2"):
                if required_id not in value:
                    _issue(
                        errors,
                        "reserved_character_missing",
                        f"缺少保留角色：{required_id}",
                        file="chr/characters.json",
                    )

    relations_path = root / "character_relations.json"
    if relations_path.is_file():
        relations = _read_json(relations_path, errors, "character_relations.json")
        if not isinstance(relations, list):
            _issue(errors, "invalid_relations", "character_relations.json 顶层必须是数组", file="character_relations.json")
        else:
            for index, relation in enumerate(relations):
                path = str(index)
                if not isinstance(relation, dict):
                    _issue(errors, "invalid_relation", "关系记录必须是对象", file="character_relations.json", path=path)
                    continue
                source = _text(relation.get("source"))
                target = _text(relation.get("target"))
                if not re.fullmatch(r"-?\d+", source) or source not in characters:
                    _issue(errors, "relation_source_missing", f"关系 source 无效：{source}", file="character_relations.json", path=path)
                if not re.fullmatch(r"-?\d+", target) or target not in characters:
                    _issue(errors, "relation_target_missing", f"关系 target 无效：{target}", file="character_relations.json", path=path)
                if not _text(relation.get("relation")):
                    _issue(errors, "relation_name_missing", "关系缺少 relation", file="character_relations.json", path=path)
    return characters


def _parse_texts(root: Path, errors: list[dict[str, Any]]) -> dict[str, Any]:
    try:
        from story.outline_parser import (  # type: ignore
            parse_beat_sheet_markup,
            parse_outline_markup,
            parse_synopsis_markup,
        )
    except Exception as exc:  # pragma: no cover - 环境故障由调用方报告
        raise RuntimeError(f"无法导入真实 SparkArc 解析器：{exc}") from exc

    parsed: dict[str, Any] = {}
    raw_values: dict[str, str] = {}
    for filename in TEXT_FILES:
        path = root / filename
        if path.is_file():
            try:
                raw_values[filename] = path.read_text(encoding="utf-8")
            except Exception as exc:
                _issue(errors, "text_read_failed", f"文本无法读取：{exc}", file=filename)

    synopsis_path = root / "梗概.txt"
    if synopsis_path.is_file() and "梗概.txt" in raw_values:
        try:
            synopsis = parse_synopsis_markup(raw_values["梗概.txt"])
            parsed["synopsis"] = synopsis
            for field, parsed_field in (
                ("title", "title"),
                ("logline", "logline"),
                ("theme", "themes"),
                ("pov", "narrative_pov"),
                ("synopsis_text", "synopsis_text"),
            ):
                value = synopsis.get(parsed_field)
                if isinstance(value, list):
                    present = bool([item for item in value if _text(item)])
                else:
                    present = bool(_text(value))
                if not present:
                    _issue(errors, "synopsis_field_missing", f"梗概缺少必需字段：{field}", file="梗概.txt", path=parsed_field)
        except Exception as exc:
            _issue(errors, "synopsis_parse_failed", f"梗概解析失败：{exc}", file="梗概.txt")

    beat_path = root / "节拍表.txt"
    if beat_path.is_file() and "节拍表.txt" in raw_values:
        try:
            beats_result = parse_beat_sheet_markup(raw_values["节拍表.txt"])
            parsed["beats"] = beats_result
            beats = beats_result.get("beats") if isinstance(beats_result, dict) else None
            if not isinstance(beats, list) or len(beats) < 4:
                _issue(errors, "beat_count_too_low", "节拍表至少需要 4 个 beat", file="节拍表.txt")
            else:
                for index, beat in enumerate(beats):
                    path = f"beats[{index}]"
                    if not isinstance(beat, dict):
                        _issue(errors, "invalid_beat", "节拍记录必须是对象", file="节拍表.txt", path=path)
                        continue
                    for field in BEAT_FIELDS:
                        if not _text(beat.get(field)):
                            _issue(errors, "beat_field_missing", f"节拍缺少必需字段：{field}", file="节拍表.txt", path=f"{path}.{field}")
                    if not _text(beat.get("narrative_action")):
                        _issue(errors, "beat_body_missing", "节拍缺少散文内容", file="节拍表.txt", path=path)
        except Exception as exc:
            _issue(errors, "beat_parse_failed", f"节拍表解析失败：{exc}", file="节拍表.txt")

    outline_path = root / "大纲.txt"
    if outline_path.is_file() and "大纲.txt" in raw_values:
        try:
            outline = parse_outline_markup(raw_values["大纲.txt"])
            parsed["outline"] = outline
            for field in ("title", "summary", "mainTheme"):
                if not _text(outline.get(field)):
                    _issue(errors, "outline_meta_missing", f"大纲缺少必需字段：{field}", file="大纲.txt", path=field)
            nodes = outline.get("nodes") if isinstance(outline, dict) else None
            if not isinstance(nodes, list) or not nodes:
                _issue(errors, "outline_group_missing", "大纲至少需要一个逻辑分组", file="大纲.txt")
            else:
                scenes: list[dict[str, Any]] = []
                for chapter_index, chapter in enumerate(nodes):
                    if not isinstance(chapter, dict):
                        _issue(errors, "invalid_outline_group", "大纲逻辑分组必须是对象", file="大纲.txt", path=f"nodes[{chapter_index}]")
                        continue
                    for scene_index, scene in enumerate(chapter.get("children") or []):
                        if isinstance(scene, dict):
                            scenes.append(scene)
                        else:
                            _issue(errors, "invalid_story_unit", "大纲 story_unit 必须是对象", file="大纲.txt", path=f"nodes[{chapter_index}].children[{scene_index}]")
                if len(scenes) < 4:
                    _issue(errors, "outline_unit_count_too_low", "大纲至少需要 4 个 story_unit", file="大纲.txt")
                for index, scene in enumerate(scenes):
                    path = f"story_units[{index}]"
                    for field in OUTLINE_FIELDS:
                        value = scene.get(field)
                        if field == "characters":
                            present = isinstance(value, list) and bool([item for item in value if _text(item)])
                        else:
                            present = bool(_text(value))
                        if not present:
                            _issue(errors, "outline_field_missing", f"story_unit 缺少必需字段：{field}", file="大纲.txt", path=f"{path}.{field}")
        except Exception as exc:
            _issue(errors, "outline_parse_failed", f"大纲解析失败：{exc}", file="大纲.txt")

    for filename, raw in raw_values.items():
        for residue in TEMPLATE_RESIDUES:
            if residue in raw:
                _issue(errors, "literal_template_residue", f"文本残留模板字面量：{residue}", file=filename)
                break
    return parsed


def validate_seed(root: Path, project_seed_id: str, workspace_mode: str) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    actual = _check_seed_files(root, errors)
    _check_index_and_settings(root, project_seed_id, workspace_mode, errors)
    _check_characters_and_relations(root, errors)
    try:
        parsed = _parse_texts(root, errors)
    except RuntimeError as exc:
        _issue(errors, "parser_unavailable", str(exc))
        parsed = {}

    beats = parsed.get("beats", {}).get("beats", []) if isinstance(parsed.get("beats"), dict) else []
    outline = parsed.get("outline", {}) if isinstance(parsed.get("outline"), dict) else {}
    nodes = outline.get("nodes") if isinstance(outline, dict) else []
    unit_count = sum(len(node.get("children") or []) for node in nodes if isinstance(node, dict)) if isinstance(nodes, list) else 0
    synopsis = parsed.get("synopsis", {}) if isinstance(parsed.get("synopsis"), dict) else {}
    report: dict[str, Any] = {
        "schema_version": "sparkpen-seed-parser-gate-v1",
        "project_seed_id": project_seed_id,
        "workspace_mode": workspace_mode,
        "seed_directory": str(root),
        "parser_module": str(SERVER_DIR / "story/outline_parser.py"),
        "required_file_count": len(REQUIRED_FILES),
        "actual_file_count": len(actual),
        "parsed_counts": {
            "synopsis_title": _text(synopsis.get("title")),
            "beats": len(beats) if isinstance(beats, list) else 0,
            "outline_groups": len(nodes) if isinstance(nodes, list) else 0,
            "outline_story_units": unit_count,
        },
        "passed": not errors,
        "decision": "pass" if not errors else "reject",
        "errors": errors,
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="使用真实 SparkArc 解析器校验 SparkPen 项目种子")
    parser.add_argument("--seed-dir", type=Path, required=True)
    parser.add_argument("--project-seed-id", required=True)
    parser.add_argument("--workspace-mode", choices=("novel", "script"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        report = validate_seed(args.seed_dir.resolve(), args.project_seed_id, args.workspace_mode)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception as exc:  # pragma: no cover - 只处理 gate 自身的不可预期故障
        report = {
            "schema_version": "sparkpen-seed-parser-gate-v1",
            "project_seed_id": args.project_seed_id,
            "workspace_mode": args.workspace_mode,
            "seed_directory": str(args.seed_dir),
            "passed": False,
            "decision": "blocked",
            "errors": [{"code": "gate_failed", "message": str(exc)}],
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False))
        return 2

    print(json.dumps({"passed": report["passed"], "decision": report["decision"], "errors": len(report["errors"])}, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
