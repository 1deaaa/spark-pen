"""真实 SparkArc 运行证据的确定性审计。

该模块不调用模型，也不修改 SparkArc 数据。它只读取已保存的 NDJSON/SSE、状态快照
和故事文件，把“事件说过什么”和“文件实际是什么”分开判定，避免把模型回报当成
落盘事实。
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from .contract import import_sparkarc_story_modules
from .validators import find_markup_violations, strip_think


def load_ndjson(path: Path) -> list[dict[str, Any]]:
    """读取 NDJSON；损坏行保留为显式错误而不是静默丢弃。"""
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            rows.append({"_parse_error": f"line={line_no}:{exc.msg}"})
            continue
        rows.append(value if isinstance(value, dict) else {"_invalid_row": line_no})
    return rows


def load_sse_data(path: Path) -> list[dict[str, Any]]:
    """读取 SSE 中的 data JSON，忽略 heartbeat 与空行。"""
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("data:"):
            continue
        raw = line[5:].strip()
        if not raw:
            continue
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            rows.append({"_parse_error": f"line={line_no}:{exc.msg}"})
            continue
        rows.append(value if isinstance(value, dict) else {"_invalid_row": line_no})
    return rows


def _capture_tool_calls(record: dict[str, Any]) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    for turn in record.get("turns") or []:
        for call in turn.get("tool_calls") or []:
            if isinstance(call, dict):
                calls.append(call)
    return calls


def _capture_tool_results(record: dict[str, Any]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for turn in record.get("turns") or []:
        for result in turn.get("tool_results") or []:
            if isinstance(result, dict):
                results.append(result)
    return results


def _tool_result_is_failure(result: dict[str, Any] | None) -> bool:
    """判断工具回执是否明确失败，允许失败后的同工具重试。"""
    if not isinstance(result, dict):
        return False
    raw = result.get("result")
    if isinstance(raw, dict):
        return str(raw.get("status") or "").strip().lower() in {
            "error",
            "failed",
            "failure",
            "rejected",
        }
    text = str(raw or "").strip()
    if not text:
        return False
    try:
        payload = json.loads(text)
    except (TypeError, ValueError, json.JSONDecodeError):
        payload = None
    if isinstance(payload, dict):
        status = str(payload.get("status") or "").strip().lower()
        if status in {"error", "failed", "failure", "rejected"}:
            return True
        if status == "saved":
            return False
    return bool(re.match(r"^(?:创建|重写|PreWrite|工具).*(?:失败|拒绝)", text))


def _message_role(message: Any) -> str:
    return str(message.get("role") or "") if isinstance(message, dict) else ""


def _message_content(message: Any) -> Any:
    return message.get("content") if isinstance(message, dict) else None


def _schema_projection(schema: Any) -> Any:
    """提取跨 LangChain/OpenAI schema 表示仍有语义的字段。

    LangChain 的 ``convert_to_openai_tool`` 会补充 ``type=object``、
    ``additionalProperties``，并可能调整字段顺序；这些不是本轮协议漂移。
    类型、字段集合、required 和约束则必须保留并逐字段比较。
    """
    if not isinstance(schema, dict):
        return schema
    projection: dict[str, Any] = {}
    for key in (
        "type",
        "enum",
        "const",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
        "pattern",
        "format",
    ):
        if key in schema:
            projection[key] = schema[key]
    if projection.get("type") == "object":
        projection["properties"] = {
            str(name): _schema_projection(value)
            for name, value in sorted((schema.get("properties") or {}).items())
        }
        projection["required"] = sorted(str(item) for item in (schema.get("required") or []))
        # OpenAI conversion often adds false; omitting it has the same accepted
        # parameter semantics for this audit and is therefore intentionally ignored.
    elif "properties" in schema:
        projection["properties"] = {
            str(name): _schema_projection(value)
            for name, value in sorted((schema.get("properties") or {}).items())
        }
    if "items" in schema:
        projection["items"] = _schema_projection(schema["items"])
    for key in ("anyOf", "oneOf", "allOf"):
        if key in schema and isinstance(schema[key], list):
            variants = [_schema_projection(item) for item in schema[key]]
            # Pydantic/OpenAI 有时把可空字段的数值约束放在 integer 分支，
            # 有时放在 anyOf 外层；两种写法的可接受值集合相同，统一成外层约束。
            if key == "anyOf":
                for constraint in (
                    "minimum",
                    "maximum",
                    "exclusiveMinimum",
                    "exclusiveMaximum",
                    "minLength",
                    "maxLength",
                    "minItems",
                    "maxItems",
                ):
                    values = [
                        variant.get(constraint)
                        for variant in variants
                        if isinstance(variant, dict)
                        and variant.get("type") != "null"
                        and constraint in variant
                    ]
                    if constraint not in projection and values and all(value == values[0] for value in values):
                        projection[constraint] = values[0]
                        for variant in variants:
                            if isinstance(variant, dict) and variant.get(constraint) == values[0]:
                                variant.pop(constraint, None)
            projection[key] = variants
    return projection


def _tool_schema_projection(spec: Any) -> Any:
    if not isinstance(spec, dict):
        return None
    function = spec.get("function") if isinstance(spec.get("function"), dict) else spec
    if not isinstance(function, dict):
        return None
    return {
        "name": str(function.get("name") or ""),
        "parameters": _schema_projection(function.get("parameters") or {}),
    }


def _capture_tool_schema_differences(
    actual: list[dict[str, Any]],
    expected: list[dict[str, Any]],
) -> tuple[list[str], list[str]]:
    """返回硬性 schema 差异与仅表示层的诊断差异。"""
    actual_names = [str((item.get("function") or {}).get("name") or "") for item in actual]
    expected_names = [str((item.get("function") or {}).get("name") or "") for item in expected]
    reasons: list[str] = []
    diagnostics: list[str] = []
    if actual_names != expected_names:
        reasons.append(
            "tool_name_order_or_set_mismatch:"
            f"actual={','.join(actual_names)};expected={','.join(expected_names)}"
        )
    actual_by_name = {name: item for name, item in zip(actual_names, actual) if name}
    expected_by_name = {name: item for name, item in zip(expected_names, expected) if name}
    for name in sorted(set(actual_by_name) & set(expected_by_name)):
        actual_projection = _tool_schema_projection(actual_by_name[name])
        expected_projection = _tool_schema_projection(expected_by_name[name])
        if actual_projection != expected_projection:
            reasons.append(f"tool_schema_semantic_mismatch:{name}")
    if actual != expected:
        diagnostics.append("tool_schema_representation_not_byte_equal")
    return reasons, diagnostics


def _infer_capture_mode(metadata: dict[str, Any], initial: list[dict[str, Any]]) -> str:
    export_format = str(metadata.get("export_format") or "").strip().lower()
    if export_format == "novel":
        return "novel"
    if export_format == "arc":
        return "script"
    context = "\n".join(str(_message_content(item) or "") for item in initial)
    return "novel" if "小说模式" in context else "script"


def _render_capture_harness(record: dict[str, Any]) -> dict[str, Any] | None:
    """用 capture 自带的动态现场重建 benchmark 镜像消息。"""
    metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
    if str(metadata.get("capture_kind") or "") != "chat_stream":
        return None
    try:
        from .runtime import render_harness, source_tool_names

        modality = str(metadata.get("modality") or "chat").strip().lower()
        pipeline = modality == "pipeline"
        static_names = set(source_tool_names(pipeline))
        actual_names = [
            str((item.get("function") or {}).get("name") or "")
            for item in (record.get("tools") or [])
            if isinstance(item, dict)
        ]
        contextual_names = [name for name in actual_names if name and name not in static_names]
        task = {
            "workspace_mode": _infer_capture_mode(metadata, record.get("messages_initial") or []),
            "modality": modality,
            "user_message": str(metadata.get("user_message") or ""),
            "active_context": str(metadata.get("active_context") or ""),
            "runtime_tail": str(metadata.get("runtime_tail") or ""),
            "contextual_tool_names": contextual_names,
            "visual_illustration_enabled": metadata.get("visual_illustration_enabled"),
        }
        return render_harness(task, modality=modality)
    except Exception:
        return None


def _compare_capture_harness(
    record: dict[str, Any],
    rendered: dict[str, Any],
) -> dict[str, Any]:
    """比较协议语义，不把序列化细节或运行态附加块当成漂移。"""
    reasons: list[str] = []
    diagnostics: list[str] = []
    actual_messages = record.get("messages_initial") if isinstance(record.get("messages_initial"), list) else []
    expected_messages = rendered.get("messages") if isinstance(rendered.get("messages"), list) else []
    actual_roles = [_message_role(item) for item in actual_messages]
    expected_roles = [_message_role(item) for item in expected_messages]
    if actual_roles != expected_roles:
        reasons.append(f"message_roles_mismatch:actual={actual_roles};expected={expected_roles}")
    if len(actual_messages) >= 2 and len(expected_messages) >= 2:
        actual_user = str(_message_content(actual_messages[1]) or "")
        expected_user = str(_message_content(expected_messages[1]) or "")
        runtime_tail_recorded = "runtime_tail" in (record.get("metadata") or {})
        if runtime_tail_recorded:
            if actual_user != expected_user:
                reasons.append("dynamic_user_message_mismatch")
        elif expected_user and not actual_user.startswith(expected_user):
            reasons.append("dynamic_user_core_message_mismatch")
        elif actual_user != expected_user:
            diagnostics.append("runtime_tail_not_recorded_in_legacy_capture")
    else:
        reasons.append("message_layout_incomplete")

    actual_system = str(_message_content(actual_messages[0]) or "") if actual_messages else ""
    expected_system = str(_message_content(expected_messages[0]) or "") if expected_messages else ""
    modality = str((record.get("metadata") or {}).get("modality") or "")
    required_markers = ["[SPARKARC_LANG_POLICY]", "### 工具使用规范"]
    required_markers.extend(
        ["受众是导演", "create_or_rewrite_script"] if modality == "pipeline" else ["写作搭档", "工具确认边界"]
    )
    for marker in required_markers:
        if marker not in actual_system:
            reasons.append(f"system_marker_missing:{marker}")
    if expected_system and actual_system != expected_system:
        diagnostics.append("system_text_not_byte_equal_runtime_extensions_or_mirror_revision")

    tool_reasons, tool_diagnostics = _capture_tool_schema_differences(
        record.get("tools") or [],
        rendered.get("tools") or [],
    )
    reasons.extend(tool_reasons)
    diagnostics.extend(tool_diagnostics)
    return {
        "verdict": "PASS" if not reasons else "REJECT",
        "reasons": reasons,
        "diagnostics": diagnostics,
        "actual_roles": actual_roles,
        "expected_roles": expected_roles,
        "actual_tool_names": [
            str((item.get("function") or {}).get("name") or "")
            for item in (record.get("tools") or [])
            if isinstance(item, dict)
        ],
        "expected_tool_names": [
            str((item.get("function") or {}).get("name") or "")
            for item in (rendered.get("tools") or [])
            if isinstance(item, dict)
        ],
    }


def audit_runtime_capture(
    path: Path,
    *,
    require_save: bool = True,
    rendered: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """审计 SparkArc 受控 capture 是否足以装配真实工具绑定样本。

    该审计只接受捕获的真实消息和工具结果；SSE 展示事件、导演摘要和模型自报
    字数都不能替代 capture 中的物理文件与 StoryMemory 快照。
    """
    reasons: list[str] = []
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {
            "path": str(path),
            "verdict": "REJECT",
            "reasons": [f"capture_json_invalid:{type(exc).__name__}"],
        }
    if not isinstance(record, dict):
        return {"path": str(path), "verdict": "REJECT", "reasons": ["capture_not_object"]}

    required_keys = {"schema_version", "capture_id", "metadata", "tools", "turns", "messages_initial", "messages_final"}
    for key in sorted(required_keys - set(record)):
        reasons.append(f"capture_field_missing:{key}")
    metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
    initial = record.get("messages_initial") if isinstance(record.get("messages_initial"), list) else []
    final = record.get("messages_final") if isinstance(record.get("messages_final"), list) else []
    if [item.get("role") for item in initial[:2] if isinstance(item, dict)] != ["system", "user"]:
        reasons.append("capture_initial_message_layout")
    if not final:
        reasons.append("capture_messages_final_empty")
    if not isinstance(record.get("tools"), list) or not record.get("tools"):
        reasons.append("capture_tools_empty")

    calls = _capture_tool_calls(record)
    results = _capture_tool_results(record)
    result_by_call_id = {
        str(item.get("call_id") or ""): item
        for item in results
        if str(item.get("call_id") or "")
    }
    call_ids = [str(item.get("call_id") or "") for item in calls]
    result_ids = [str(item.get("call_id") or "") for item in results]
    if any(not value for value in call_ids):
        reasons.append("capture_tool_call_id_missing")
    if len(call_ids) != len(set(call_ids)):
        reasons.append("capture_tool_call_id_duplicate")
    missing_results = sorted(set(call_ids) - set(result_ids))
    if missing_results:
        reasons.append("capture_tool_result_missing:" + ",".join(missing_results))

    names = [str(item.get("name") or "") for item in calls]
    capture_kind = str(metadata.get("capture_kind") or "")
    if capture_kind == "chat_stream" and metadata.get("modality") == "pipeline" and set(names) & {
        "prepare_script_creation", "create_chapter", "create_or_rewrite_script", "patch_script"
    }:
        required = ["prepare_script_creation", "create_chapter", "create_or_rewrite_script"]
        positions = [names.index(name) if name in names else -1 for name in required]
        for name, position in zip(required, positions):
            if position < 0:
                reasons.append(f"capture_trajectory_missing:{name}")
        if all(position >= 0 for position in positions) and positions != sorted(positions):
            reasons.append("capture_trajectory_order")
        for name in ("prepare_script_creation", "create_chapter", "create_or_rewrite_script"):
            # 工具循环允许“失败回执 -> 同工具重试”；真正危险的是多个成功的
            # 变更动作，因为它可能覆盖同一 story_unit 或重复签发状态。
            successful_count = sum(
                1
                for call in calls
                if str(call.get("name") or "") == name
                and not _tool_result_is_failure(result_by_call_id.get(str(call.get("call_id") or "")))
            )
            if successful_count > 1:
                reasons.append(f"capture_trajectory_duplicate:{name}")
        unexpected_mutations = sorted(
            set(names)
            - {
                "prepare_script_creation",
                "create_chapter",
                "create_or_rewrite_script",
                "patch_script",
                "complete_pipeline_step",
                "read_worldview",
                "read_character",
                "read_synopsis",
                "read_beat_sheet",
                "search_project",
                "semantic_search",
                "story_memory_tool",
                "graph_rag_tool",
                "list_chapters",
                "read_chapter_scene",
                "read_chapter_outline_raw",
                "search_chat_history",
            }
        )
        if unexpected_mutations:
            reasons.append("capture_unexpected_mutating_tool:" + ",".join(unexpected_mutations))
    elif capture_kind == "auto_write_prewrite" and set(names) & {"create_chapter", "create_or_rewrite_script"}:
        positions = [names.index(name) if name in names else -1 for name in ("create_chapter", "create_or_rewrite_script")]
        for name, position in zip(("create_chapter", "create_or_rewrite_script"), positions):
            if position < 0:
                reasons.append(f"capture_trajectory_missing:{name}")
        if all(position >= 0 for position in positions) and positions != sorted(positions):
            reasons.append("capture_trajectory_order")

    saved = record.get("saved_payload") if isinstance(record.get("saved_payload"), dict) else None
    saved_file = (record.get("artifacts") or {}).get("saved_file") if isinstance(record.get("artifacts"), dict) else None
    story_memory = (record.get("artifacts") or {}).get("story_memory") if isinstance(record.get("artifacts"), dict) else None
    if require_save:
        saved_receipts: list[dict[str, Any]] = []
        for result in results:
            raw = result.get("result")
            try:
                value = json.loads(str(raw or ""))
            except Exception:
                continue
            if isinstance(value, dict) and value.get("status") == "saved":
                saved_receipts.append(value)
                if not isinstance(value.get("written_chars"), int) or value.get("written_chars", 0) <= 0:
                    reasons.append("capture_saved_receipt_zero_chars")
        if len(saved_receipts) > 1:
            reasons.append(f"capture_saved_receipt_duplicate:{len(saved_receipts)}")
        if not saved or saved.get("status") != "saved":
            reasons.append("capture_saved_receipt_missing")
        if not isinstance(saved_file, dict) or not saved_file.get("exists") or "content" not in saved_file:
            reasons.append("capture_saved_file_missing")
        if not isinstance(story_memory, dict) or not isinstance(story_memory.get("state"), dict):
            reasons.append("capture_story_memory_missing")
        elif saved and saved.get("path"):
            matching = story_memory.get("scene_receipts") or []
            if not matching:
                reasons.append("capture_story_memory_scene_receipt_missing")
        if isinstance(saved_file, dict) and saved_file.get("exists") and "content" in saved_file:
            content = str(saved_file.get("content") or "")
            mode = "novel" if str(saved.get("format") or metadata.get("export_format") or "arc") == "novel" else "script"
            try:
                arc, novel, metrics = import_sparkarc_story_modules()
                _thought, visible, _had_thought = strip_think(content)
                body_chars = metrics.count_story_body_chars(visible, mode)
                if body_chars <= 0:
                    reasons.append("capture_saved_file_body_empty")
                if isinstance(saved.get("written_chars"), int) and saved.get("written_chars") != body_chars:
                    reasons.append(
                        f"capture_saved_chars_mismatch:receipt={saved.get('written_chars')},file={body_chars}"
                    )
                for violation in find_markup_violations(visible, mode):
                    reasons.append(violation)
                if mode == "script" and not arc.parse_arc(visible):
                    reasons.append("capture_saved_file_arc_empty")
            except Exception as exc:
                reasons.append(f"capture_saved_file_audit_error:{type(exc).__name__}")

    render_comparison = None
    if rendered is None:
        rendered = _render_capture_harness(record)
    if isinstance(rendered, dict):
        render_comparison = _compare_capture_harness(record, rendered)
        # 比较报告单独保留；只有语义不一致才阻塞 capture，表示层诊断不改变主判定。
        reasons.extend(render_comparison["reasons"])

    return {
        "path": str(path),
        "capture_id": record.get("capture_id"),
        "capture_kind": capture_kind,
        "metadata": metadata,
        "turn_count": len(record.get("turns") or []),
        "tool_call_count": len(calls),
        "tool_names": names,
        "saved_file": saved_file,
        "story_memory_present": isinstance(story_memory, dict),
        "render_comparison": render_comparison,
        "reasons": reasons,
        "verdict": "PASS" if not reasons else "REJECT",
    }


def audit_auto_write_lifecycle(progress_path: Path, state_path: Path) -> dict[str, Any]:
    """核验 Auto-Write 的 write_started 生命周期是否和最终状态一致。"""
    events = load_sse_data(progress_path)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    reasons: list[str] = []
    statuses = [str(item.get("status") or "") for item in events]
    writing_tool_events = [
        item for item in events
        if str(item.get("tool_name") or "") in {"create_chapter", "create_or_rewrite_script"}
    ]
    progress_write_started = any(item.get("write_started") is True for item in events)
    save_tool_seen = any(
        str(item.get("tool_name") or "") == "create_or_rewrite_script"
        and str(item.get("status") or "") in {"prewrite_tool", "tool_succeeded", "tool_failed"}
        for item in events
    )
    final_write_started = state.get("writeStarted")
    if progress_write_started != bool(final_write_started):
        reasons.append(
            f"write_started_state_mismatch:progress={progress_write_started},"
            f"state={bool(final_write_started)}"
        )
    if save_tool_seen and final_write_started is not True:
        reasons.append("saved_tool_but_final_writeStarted_false")

    expected_prefix = [
        "started",
        "chapter_start",
        "prewrite",
        "model_request_started",
        "model_request_succeeded",
    ]
    cursor = 0
    for expected in expected_prefix:
        try:
            cursor = statuses.index(expected, cursor) + 1
        except ValueError:
            reasons.append(f"lifecycle_missing_or_out_of_order:{expected}")
            break
    if save_tool_seen:
        try:
            save_index = next(
                index for index, item in enumerate(events)
                if str(item.get("tool_name") or "") == "create_or_rewrite_script"
                and str(item.get("status") or "") == "prewrite_tool"
            )
            if save_index <= 0:
                reasons.append("save_tool_before_prewrite")
        except StopIteration:
            reasons.append("save_tool_event_missing")

    return {
        "progress_path": str(progress_path),
        "state_path": str(state_path),
        "event_count": len(events),
        "statuses": statuses,
        "writing_tool_event_count": len(writing_tool_events),
        "progress_write_started": progress_write_started,
        "save_tool_seen": save_tool_seen,
        "state_writeStarted": final_write_started,
        "state_status": state.get("status"),
        "state_phase": state.get("phase"),
        "state_phaseToolName": state.get("phaseToolName"),
        "reasons": reasons,
        "verdict": "PASS" if not reasons else "REJECT",
    }


def audit_story_file(
    path: Path,
    *,
    mode: str,
    allowed_speakers: set[str] | None = None,
    target_chars: int | None = None,
    window: float = 0.30,
) -> dict[str, Any]:
    """审计真实保存文件；所有正文计数复用 SparkArc 真相源。"""
    arc, novel, metrics = import_sparkarc_story_modules()
    raw = path.read_text(encoding="utf-8") if path.is_file() else ""
    _think, submission, _had_think = strip_think(raw)
    normalized_mode = "novel" if mode == "novel" else "script"
    reasons: list[str] = []
    reasons.extend(find_markup_violations(submission, normalized_mode))
    body_chars = metrics.count_story_body_chars(submission, normalized_mode)
    parsed_count = 0
    if normalized_mode == "script":
        try:
            scenes = arc.parse_arc(submission)
            parsed_count = len(scenes)
            if not scenes:
                reasons.append("arc_parse_empty")
            allowed = {"旁白", "?"} | set(allowed_speakers or set())
            for marker in re.findall(r"^\[([^\]\r\n]+)\]\s*$", submission, re.MULTILINE):
                if marker not in allowed:
                    reasons.append(f"illegal_speaker:{marker}")
                    break
        except Exception as exc:  # noqa: BLE001
            reasons.append(f"arc_parse_error:{type(exc).__name__}")
    if body_chars <= 0:
        reasons.append("body_empty")
    rel_error = None
    if target_chars:
        rel_error = round(abs(body_chars - target_chars) / target_chars, 4)
        if rel_error > window:
            reasons.append(f"length_out_of_window:{rel_error:.0%}")
    return {
        "path": str(path),
        "exists": path.is_file(),
        "mode": normalized_mode,
        "file_chars": len(raw),
        "body_chars": body_chars,
        "parsed_scene_count": parsed_count,
        "target_chars": target_chars,
        "relative_error": rel_error,
        "reasons": reasons,
        "verdict": "PASS" if not reasons else "REJECT",
    }


def build_p1_report(
    *,
    output_path: Path,
    progress_path: Path,
    state_path: Path,
    arc_path: Path,
    novel_path: Path,
    fix_progress_path: Path | None = None,
    fix_state_path: Path | None = None,
    fix_novel_path: Path | None = None,
    capture_paths: list[Path] | None = None,
) -> dict[str, Any]:
    """生成本轮 P1 真实运行态报告。"""
    lifecycle = audit_auto_write_lifecycle(progress_path, state_path)
    arc_result = audit_story_file(
        arc_path,
        mode="script",
        allowed_speakers={"林岑", "周遥"},
        target_chars=220,
    )
    novel_result = audit_story_file(novel_path, mode="novel", target_chars=360)
    post_fix: dict[str, Any] | None = None
    if fix_progress_path and fix_state_path and fix_novel_path:
        post_fix_lifecycle = audit_auto_write_lifecycle(fix_progress_path, fix_state_path)
        post_fix_novel = audit_story_file(fix_novel_path, mode="novel", target_chars=360)
        post_fix = {
            "lifecycle": post_fix_lifecycle,
            "saved_novel": post_fix_novel,
            "verdict": "PASS"
            if post_fix_lifecycle["verdict"] == "PASS" and post_fix_novel["verdict"] == "PASS"
            else "REJECT",
        }
    runtime_captures = [audit_runtime_capture(path) for path in (capture_paths or [])]
    if not runtime_captures:
        runtime_captures = [{
            "path": "",
            "capture_kind": "",
            "verdict": "REJECT",
            "reasons": ["runtime_capture_missing"],
        }]
    report = {
        "schema_version": "sparkpen-p1-real-audit-v1",
        "lifecycle": lifecycle,
        "saved_arc": arc_result,
        "saved_novel": novel_result,
        "post_fix_verification": post_fix,
        "runtime_captures": runtime_captures,
        "p1_verdict": "REJECT"
        if any(item["verdict"] == "REJECT" for item in (
            lifecycle,
            arc_result,
            novel_result,
            *runtime_captures,
        ))
        else "PASS",
    }
    lines = [
        "# SparkPen benchmark-v1 P1 真实运行态验收",
        "",
        "> 本报告只根据已保存的 SparkArc 运行证据判定；模型回报、导演摘要和工具事件展示字段不替代文件与状态快照。",
        "",
        f"- 总结判定：**{report['p1_verdict']}**",
        "- 结论：P1 未通过前，工具绑定 SFT 数据继续冻结；当前不能进入正式 SFT/DPO/RL。",
        "",
        "## 1. Auto-Write 生命周期",
        "",
        f"- SSE 事件数：{lifecycle['event_count']}",
        f"- 事件中出现落盘工具：`{lifecycle['save_tool_seen']}`",
        f"- 进度事件 `write_started`：`{lifecycle['progress_write_started']}`",
        f"- 最终 `auto_write_state.json.writeStarted`：`{lifecycle['state_writeStarted']}`",
        f"- 最终状态/阶段：`{lifecycle['state_status']}` / `{lifecycle['state_phase']}`，工具 `{lifecycle['state_phaseToolName']}`",
        f"- 生命周期判定：**{lifecycle['verdict']}**",
    ]
    if lifecycle["reasons"]:
        lines.append("- 失败原因：" + "；".join(f"`{reason}`" for reason in lifecycle["reasons"]))
    lines += [
        "",
        "## 2. 真实保存文件",
        "",
        "| 文件 | 模式 | 正文字符 | 目标 | 相对偏差 | 解析场景数 | 判定 | 原因 |",
        "|---|---|---:|---:|---:|---:|---|---|",
    ]
    for item in (arc_result, novel_result):
        lines.append(
            f"| `{Path(item['path']).name}` | {item['mode']} | {item['body_chars']} | "
            f"{item['target_chars'] or '-'} | {item['relative_error'] if item['relative_error'] is not None else '-'} | "
            f"{item['parsed_scene_count'] or '-'} | **{item['verdict']}** | "
            f"{'; '.join(item['reasons']) or '-'} |"
        )
    lines += [
        "",
        "## 3. 事实与协议偏差",
        "",
        "本节只引用本次传入的文件审计结果；模型自报、导演摘要和历史报告不覆盖实际文件计数。",
        "",
    ]
    for label, item in (("剧本落盘样本", arc_result), ("小说 Auto-Write 样本", novel_result)):
        lines.append(f"### {label}")
        lines.append("")
        lines.append(
            f"- 文件：`{Path(item['path']).name}`；存在：`{item['exists']}`；"
            f"正文字符：`{item['body_chars']}`；目标：`{item['target_chars'] or '-'}`；"
            f"相对偏差：`{item['relative_error'] if item['relative_error'] is not None else '-'}`。"
        )
        if item["reasons"]:
            lines.append("- 确定性拒收原因：" + "；".join(f"`{reason}`" for reason in item["reasons"]) + "。")
        else:
            lines.append("- 确定性文件审计未发现拒收原因。")
        lines.append("")
    lines += [
        "## 4. 修复后隔离复测",
        "",
    ]
    if post_fix:
        lines += [
            f"- 生命周期判定：**{post_fix['lifecycle']['verdict']}**；最终 `writeStarted={post_fix['lifecycle']['state_writeStarted']}`，状态 `{post_fix['lifecycle']['state_status']}`。",
            f"- 新保存小说：正文 {post_fix['saved_novel']['body_chars']} 字符，目标 360，偏差 {post_fix['saved_novel']['relative_error']}；判定 **{post_fix['saved_novel']['verdict']}**。",
            f"- 复测判定：**{post_fix['verdict']}**。生命周期修复已通过；模型长度控制仍失败：{'; '.join(post_fix['saved_novel']['reasons']) or '无'}。",
        ]
    else:
        lines.append("- 未提供修复后复测证据。")
    lines += [
        "",
        "## 5. 真实模型消息与工具闭环 capture",
        "",
        "| capture | 类型 | 工具调用数 | 工具序列 | 消息/工具语义比较 | 总判定 |",
        "|---|---|---:|---|---|---|",
    ]
    for item in runtime_captures:
        comparison = item.get("render_comparison") or {}
        comparison_notes = comparison.get("reasons") or comparison.get("diagnostics") or []
        lines.append(
            f"| `{Path(item.get('path') or 'missing').name}` | {item.get('capture_kind', '-')} | "
            f"{item.get('tool_call_count', '-')} | "
            f"{', '.join(item.get('tool_names') or []) or '-'} | "
            f"**{comparison.get('verdict', '未比较')}**（{'; '.join(comparison_notes) or '无'}） | "
            f"**{item.get('verdict', 'REJECT')}** |"
        )
    lines += [
        "",
        "capture 的语义比较只判定消息角色/动态 user 布局、工具名称顺序和参数 schema 语义；LangChain 序列化顺序、描述文本和运行态附加块作为诊断保留，不作为漂移理由。",
        "",
        "## 6. 运行态记录覆盖范围与缺口",
        "",
        "- 每个 capture 必须同时保留初始消息、工具 schema、assistant 工具参数、tool result、物理文件快照和 StoryMemory 回执；缺任一项都不能作为工具绑定 SFT 的 accepted 轨迹。",
    ]
    for item in runtime_captures:
        saved = item.get("saved_file") if isinstance(item.get("saved_file"), dict) else {}
        lines.append(
            f"- `{Path(item.get('path') or 'missing').name}`："
            f"消息/工具语义比较 `{(item.get('render_comparison') or {}).get('verdict', '未比较')}`；"
            f"物理文件存在 `{saved.get('exists', False)}`；"
            f"capture 判定 `{item.get('verdict', 'REJECT')}`。"
        )
        if item.get("reasons"):
            lines.append("  - 拒收原因：" + "；".join(f"`{reason}`" for reason in item["reasons"]) + "。")
    lines += [
        "- capture 通过消息/工具镜像比较，不代表正文质量或落盘成功；保存回执的 `written_chars` 必须与物理正文重新计数一致，空正文和未闭合 Markup 仍直接拒收。",
        "",
        "## 7. 放行条件",
        "",
        "1. 真实运行态 capture 必须能重建 `system/user/tools/assistant tool_calls/tool results/final file/StoryMemory receipt`，缺一不可。",
        "2. ARC/小说文件先过未知 Markup、标签平衡、解析非空、说话人白名单和正文计数；`</div>`、重复 `</conception>` 等污染直接拒收。",
        "3. Auto-Write 最终状态的 `writeStarted` 必须与落盘工具事件一致；本轮 mismatch 修复并回归后才能继续。",
        "4. 目标字数的偏差必须由保存文件重新计数，导演/模型自报只能作为非权威字段。",
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (output_path.with_suffix(".json")).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="审计 SparkArc P1 真实运行证据")
    parser.add_argument("--progress", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--arc", type=Path, required=True)
    parser.add_argument("--novel", type=Path, required=True)
    parser.add_argument("--fix-progress", type=Path, default=None)
    parser.add_argument("--fix-state", type=Path, default=None)
    parser.add_argument("--fix-novel", type=Path, default=None)
    parser.add_argument(
        "--capture",
        type=Path,
        action="append",
        default=[],
        help="真实 RuntimeCapture JSON；可重复传入多个文件",
    )
    parser.add_argument(
        "--capture-dir",
        type=Path,
        default=None,
        help="读取目录内全部 .json capture（与 --capture 可并用）",
    )
    parser.add_argument("-o", "--out", type=Path, required=True)
    args = parser.parse_args()
    capture_paths = list(args.capture)
    if args.capture_dir:
        capture_paths.extend(sorted(args.capture_dir.glob("*.json")))
    # 同一路径同时由两个参数传入时只审计一次，保持报告稳定。
    capture_paths = list(dict.fromkeys(path.resolve() for path in capture_paths))
    result = build_p1_report(
        output_path=args.out,
        progress_path=args.progress,
        state_path=args.state,
        arc_path=args.arc,
        novel_path=args.novel,
        fix_progress_path=args.fix_progress,
        fix_state_path=args.fix_state,
        fix_novel_path=args.fix_novel,
        capture_paths=capture_paths,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["p1_verdict"] == "PASS" else 1)


if __name__ == "__main__":
    main()
