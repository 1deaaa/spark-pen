"""真实事件审计的纯函数回归测试。"""

from __future__ import annotations

import json
import copy
from pathlib import Path

from sparkbench.real_audit import audit_auto_write_lifecycle, audit_runtime_capture, audit_story_file
from sparkbench.runtime import render_harness


def test_auto_write_detects_final_state_write_started_drift(tmp_path: Path) -> None:
    progress = tmp_path / "progress.sse"
    progress.write_text(
        "\n".join(
            [
                'data: {"status":"started"}',
                'data: {"status":"model_request_started","write_started":false}',
                'data: {"status":"prewrite_tool","tool_name":"create_or_rewrite_script","write_started":true}',
                'data: {"status":"tool_succeeded","tool_name":"create_or_rewrite_script","write_started":true}',
            ]
        ),
        encoding="utf-8",
    )
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"status": "chapter_paused", "writeStarted": False}), encoding="utf-8")
    result = audit_auto_write_lifecycle(progress, state)
    assert result["verdict"] == "REJECT"
    assert "saved_tool_but_final_writeStarted_false" in result["reasons"]


def test_story_file_rejects_unknown_markup(tmp_path: Path) -> None:
    story = tmp_path / "scene.arc"
    story.write_text(
        "# 场景\n<conception>只写一个动作。</conception>\n\n[旁白]\n门开了。</div>",
        encoding="utf-8",
    )
    result = audit_story_file(story, mode="script", allowed_speakers=set())
    assert result["verdict"] == "REJECT"
    assert "markup_tag_forbidden:div" in result["reasons"]


def test_runtime_capture_compares_semantics_not_langchain_serialization(tmp_path: Path) -> None:
    task = {
        "workspace_mode": "script",
        "modality": "pipeline",
        "user_message": "请完成当前 story_unit。",
        "active_context": "【世界观】只用于测试。",
        "runtime_tail": "### 本轮运行态信息\n- 测试尾部",
        "contextual_tool_names": ["search_chat_history"],
    }
    rendered = render_harness(task, modality="pipeline")
    capture = tmp_path / "capture.json"
    capture.write_text(
        json.dumps(
            {
                "schema_version": "sparkarc-runtime-capture-v1",
                "capture_id": "test-capture",
                "metadata": {
                    "capture_kind": "chat_stream",
                    "modality": "pipeline",
                    "user_message": task["user_message"],
                    "active_context": task["active_context"],
                    "runtime_tail": task["runtime_tail"],
                },
                "tools": rendered["tools"],
                "turns": [],
                "messages_initial": rendered["messages"],
                "messages_final": rendered["messages"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    result = audit_runtime_capture(capture, require_save=False)
    assert result["verdict"] == "PASS"
    assert result["render_comparison"]["verdict"] == "PASS"
    assert "tool_schema_representation_not_byte_equal" not in result["reasons"]


def test_runtime_capture_rejects_semantic_tool_schema_drift(tmp_path: Path) -> None:
    task = {
        "workspace_mode": "script",
        "modality": "pipeline",
        "user_message": "请完成当前 story_unit。",
        "active_context": "【世界观】只用于测试。",
    }
    rendered = render_harness(task, modality="pipeline")
    actual_tools = copy.deepcopy(rendered["tools"])
    actual_tools[0]["function"]["parameters"]["required"] = []
    capture = tmp_path / "capture.json"
    capture.write_text(
        json.dumps(
            {
                "schema_version": "sparkarc-runtime-capture-v1",
                "capture_id": "test-capture-drift",
                "metadata": {
                    "capture_kind": "chat_stream",
                    "modality": "pipeline",
                    "user_message": task["user_message"],
                    "active_context": task["active_context"],
                },
                "tools": actual_tools,
                "turns": [],
                "messages_initial": rendered["messages"],
                "messages_final": rendered["messages"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    result = audit_runtime_capture(capture, require_save=False)
    assert result["verdict"] == "REJECT"
    assert "tool_schema_semantic_mismatch:prepare_script_creation" in result["reasons"]


def test_runtime_capture_allows_failed_tool_retry_but_rejects_two_successes(tmp_path: Path) -> None:
    task = {
        "workspace_mode": "script",
        "modality": "pipeline",
        "user_message": "请完成当前 story_unit。",
        "active_context": "【世界观】只用于测试。",
        "runtime_tail": "### 本轮运行态信息\n- 测试尾部",
    }
    rendered = render_harness(task, modality="pipeline")
    save_path = "一 · 开端/1-1 初遇.__spark__chap=001.scene=001.order=001001.arc"
    content = "# 1-1 初遇\n<conception>以物件推进。</conception>\n\n[旁白]\n门开了。"
    from sparkbench.contract import import_sparkarc_story_modules

    _arc, _novel, metrics = import_sparkarc_story_modules()
    measured = metrics.count_story_body_chars(content, "script")

    def call(name: str, call_id: str, args: dict) -> dict:
        return {"name": name, "call_id": call_id, "index": 0, "args": args}

    def result(name: str, call_id: str, value: str) -> dict:
        return {"name": name, "call_id": call_id, "result": value}

    success_payload = json.dumps(
        {"status": "saved", "format": "arc", "path": save_path, "written_chars": measured},
        ensure_ascii=False,
    )
    base = {
        "schema_version": "sparkarc-runtime-capture-v1",
        "capture_id": "retry-capture",
        "metadata": {
            "capture_kind": "chat_stream",
            "modality": "pipeline",
            "workspace_mode": "script",
            "user_id": "test",
            "project_name": "demo",
            "user_message": task["user_message"],
            "active_context": task["active_context"],
            "runtime_tail": task["runtime_tail"],
            "export_format": "arc",
        },
        "tools": rendered["tools"],
        "messages_initial": rendered["messages"],
        "messages_final": rendered["messages"],
        "saved_payload": {
            "status": "saved",
            "format": "arc",
            "path": save_path,
            "written_chars": measured,
        },
        "artifacts": {
            "saved_file": {
                "exists": True,
                "content": content,
                "relative_path": save_path,
            },
            "story_memory": {
                "state": {"version": "0.1"},
                "scene_receipts": [{"source_path": save_path}],
            },
        },
    }
    base["turns"] = [
        {
            "ordinal": 1,
            "tool_calls": [call("prepare_script_creation", "pre", {})],
            "tool_results": [result("prepare_script_creation", "pre", '{"status":"ready"}')],
        },
        {
            "ordinal": 2,
            "tool_calls": [call("create_chapter", "group", {})],
            "tool_results": [result("create_chapter", "group", "剧幕已创建")],
        },
        {
            "ordinal": 3,
            "tool_calls": [call("create_or_rewrite_script", "save-failed", {})],
            "tool_results": [result("create_or_rewrite_script", "save-failed", "创建/重写剧本失败：正文不合法")],
        },
        {
            "ordinal": 4,
            "tool_calls": [call("create_or_rewrite_script", "save-ok", {})],
            "tool_results": [result("create_or_rewrite_script", "save-ok", success_payload)],
        },
    ]
    capture = tmp_path / "retry.json"
    capture.write_text(json.dumps(base, ensure_ascii=False), encoding="utf-8")
    accepted = audit_runtime_capture(capture)
    assert accepted["verdict"] == "PASS", accepted["reasons"]

    duplicate = json.loads(capture.read_text(encoding="utf-8"))
    duplicate["turns"].append({
        "ordinal": 5,
        "tool_calls": [call("create_or_rewrite_script", "save-ok-2", {})],
        "tool_results": [result("create_or_rewrite_script", "save-ok-2", success_payload)],
    })
    capture.write_text(json.dumps(duplicate, ensure_ascii=False), encoding="utf-8")
    rejected = audit_runtime_capture(capture)
    assert rejected["verdict"] == "REJECT"
    assert "capture_trajectory_duplicate:create_or_rewrite_script" in rejected["reasons"]
