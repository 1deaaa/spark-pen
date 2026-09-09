"""benchmark-v1 运行态渲染和 Scriptwriter 工具闭环回归测试。"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BENCHMARK = ROOT / "benchmark"
sys.path.insert(0, str(BENCHMARK))

from sparkbench.contract import import_sparkarc_story_modules  # noqa: E402
from sparkbench.runtime import (  # noqa: E402
    build_v1_demo_tasks,
    source_tool_names,
    tool_schema,
    validate_rendered_payload,
)


AUDIT_PATH = ROOT / "sft-data-gen" / "data_audit.py"
SPEC = importlib.util.spec_from_file_location("sparkpen_data_audit_runtime", AUDIT_PATH)
assert SPEC and SPEC.loader
DATA_AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DATA_AUDIT)


def test_v1_four_modalities_are_source_backed() -> None:
    tasks = build_v1_demo_tasks()
    assert {(task["modality"], task["workspace_mode"]) for task in tasks} == {
        ("pipeline", "script"),
        ("chat", "script"),
        ("pipeline", "novel"),
        ("chat", "novel"),
    }
    for task in tasks:
        assert validate_rendered_payload(
            task,
            modality=task["modality"],
            workspace_mode=task["workspace_mode"],
        ) == []
        assert len(task["messages"][0]["content"]) > 1200
        assert task["messages"][1]["content"].rfind("### 当前创作上下文") >= 0
        assert task["messages"][1]["content"].rfind("### 本轮用户请求") > task["messages"][1]["content"].rfind("### 当前创作上下文")
        names = [item["function"]["name"] for item in task["tools"]]
        assert names == list(source_tool_names(task["modality"] == "pipeline"))
        if task["modality"] == "pipeline":
            assert "complete_pipeline_step" in names
        else:
            assert "complete_pipeline_step" not in names


def test_tool_schema_preserves_optional_and_default_factory_fields() -> None:
    """关键工具参数不能因 AST 镜像丢失可选性或 null 类型。"""
    prewrite = tool_schema("prepare_script_creation")["function"]["parameters"]
    assert "scene_characters" not in prewrite["required"]
    assert prewrite["properties"]["chapter_name"]["description"].startswith("这是历史兼容字段")

    save = tool_schema("create_or_rewrite_script")["function"]["parameters"]
    target = save["properties"]["target_chars"]
    assert {branch.get("type") for branch in target["anyOf"]} == {"integer", "null"}
    assert "nullable" not in target


def _valid_pipeline_record() -> dict:
    task = next(
        item for item in build_v1_demo_tasks()
        if item["modality"] == "pipeline" and item["workspace_mode"] == "script"
    )
    raw_body = (BENCHMARK / "fixtures" / "outputs" / "arc_good.txt").read_text(encoding="utf-8")
    _thought, body, _had_thought = DATA_AUDIT.strip_think(raw_body)
    _arc, _novel, metrics = import_sparkarc_story_modules()
    measured = metrics.count_story_body_chars(body, "arc")
    seed = task["seed"]

    def assistant(call_id: str, name: str, arguments: dict, thought: str) -> dict:
        return {
            "role": "assistant",
            "content": f"<think>{thought}</think>",
            "tool_calls": [{
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)},
            }],
        }

    messages = [*task["messages"]]
    messages.extend([
        assistant(
            "call_pre",
            "prepare_script_creation",
            {
                "task_description": "写作皮箱场景并在当前单元收束。",
                "chapter_name": "雾中追索",
                "scene_name": "皮箱",
                "scene_guidance": "远距确认皮箱后撤离。",
                "scene_characters": ["沈棠", "周慎行"],
            },
            "先锁定当前单元和名称。",
        ),
        {"role": "tool", "tool_call_id": "call_pre", "content": json.dumps({"status": "ready"}, ensure_ascii=False)},
        assistant("call_group", "create_chapter", {"chapter_name": "雾中追索"}, "名称已冻结，创建 story_group。"),
        {"role": "tool", "tool_call_id": "call_group", "content": "story_group 已创建。"},
        assistant(
            "call_save",
            "create_or_rewrite_script",
            {
                "chapter_name": "雾中追索",
                "work_name": "皮箱",
                "target_chars": measured,
                "overwrite_content": body,
            },
            "正文完成，调用保存工具。",
        ),
        {"role": "tool", "tool_call_id": "call_save", "content": json.dumps({
            "status": "saved",
            "format": "arc",
            "path": "二 · 雾中追索/2-2 皮箱.arc",
            "written_chars": measured,
            "target_chars": measured,
        }, ensure_ascii=False)},
        assistant("call_done", "complete_pipeline_step", {}, "落盘成功，提交流水线完成标记。"),
        {"role": "tool", "tool_call_id": "call_done", "content": "__PIPELINE_STEP_COMPLETE__"},
    ])
    record = {
        "id": "runtime_valid_001",
        "schema_version": "sparkpen-sft-2",
        "task_family_primary": "harness_tool_trajectory",
        "workspace_mode": "script",
        "modality": "pipeline",
        "completion_mode": "silent_continue",
        "length_spec": {
            "explicit_target_chars": measured,
            "actual": measured,
        },
        "oracle": {"allowed_speakers": list(seed["chr_map"].values())},
        "tools": task["tools"],
        "render_meta": task["render_meta"],
        "messages": messages,
        "quality": {"human_reviewed": False, "judge_votes": []},
    }
    return record


def test_valid_tool_trajectory_passes() -> None:
    verdict = DATA_AUDIT.audit_record(_valid_pipeline_record(), window=0.30)
    assert verdict["verdict"] == "PASS", verdict["reasons"]
    assert verdict["measured_chars"] == verdict["declared_chars"]


def test_missing_create_chapter_is_rejected() -> None:
    record = _valid_pipeline_record()
    record["messages"] = [
        message for message in record["messages"]
        if not (
            message.get("tool_calls")
            and message["tool_calls"][0]["function"]["name"] == "create_chapter"
        )
        and not (message.get("role") == "tool" and message.get("tool_call_id") == "call_group")
    ]
    verdict = DATA_AUDIT.audit_record(record, window=0.30)
    assert verdict["verdict"] == "REJECT"
    assert "trajectory_missing:create_chapter" in verdict["reasons"]


def test_wrong_order_is_rejected() -> None:
    record = _valid_pipeline_record()
    save_assistant = next(message for message in record["messages"] if message.get("tool_calls") and message["tool_calls"][0]["function"]["name"] == "create_or_rewrite_script")
    save_result = next(message for message in record["messages"] if message.get("tool_call_id") == "call_save")
    record["messages"].remove(save_assistant)
    record["messages"].remove(save_result)
    group_assistant = next(message for message in record["messages"] if message.get("tool_calls") and message["tool_calls"][0]["function"]["name"] == "create_chapter")
    group_result = next(message for message in record["messages"] if message.get("tool_call_id") == "call_group")
    insert_at = next(index for index, message in enumerate(record["messages"]) if message.get("tool_calls") and message["tool_calls"][0]["function"]["name"] == "prepare_script_creation") + 1
    record["messages"][insert_at:insert_at] = [save_assistant, save_result, group_assistant, group_result]
    verdict = DATA_AUDIT.audit_record(record, window=0.30)
    assert verdict["verdict"] == "REJECT"
    assert "trajectory_order" in verdict["reasons"]


def test_fake_saved_text_and_wrong_written_chars_are_rejected() -> None:
    record = _valid_pipeline_record()
    save_result = next(message for message in record["messages"] if message.get("tool_call_id") == "call_save")
    save_result["content"] = "saved"
    verdict = DATA_AUDIT.audit_record(record, window=0.30)
    assert verdict["verdict"] == "REJECT"
    assert "save_receipt_not_json" in verdict["reasons"]

    record = _valid_pipeline_record()
    save_result = next(message for message in record["messages"] if message.get("tool_call_id") == "call_save")
    payload = json.loads(save_result["content"])
    payload["written_chars"] += 1
    save_result["content"] = json.dumps(payload, ensure_ascii=False)
    verdict = DATA_AUDIT.audit_record(record, window=0.30)
    assert verdict["verdict"] == "REJECT"
    assert any(reason.startswith("save_written_chars_mismatch:") for reason in verdict["reasons"])


def test_unknown_markup_is_rejected_even_when_arc_parser_is_tolerant() -> None:
    record = _valid_pipeline_record()
    save_call = next(
        message for message in record["messages"]
        if message.get("tool_calls")
        and message["tool_calls"][0]["function"]["name"] == "create_or_rewrite_script"
    )
    arguments = json.loads(save_call["tool_calls"][0]["function"]["arguments"])
    arguments["overwrite_content"] += "\n</div>"
    save_call["tool_calls"][0]["function"]["arguments"] = json.dumps(arguments, ensure_ascii=False)
    verdict = DATA_AUDIT.audit_record(record, window=0.30)
    assert verdict["verdict"] == "REJECT"
    assert "markup_tag_forbidden:div" in verdict["reasons"]


def test_tool_body_must_not_be_repeated_in_assistant_content() -> None:
    record = _valid_pipeline_record()
    save_call = next(
        message for message in record["messages"]
        if message.get("tool_calls")
        and message["tool_calls"][0]["function"]["name"] == "create_or_rewrite_script"
    )
    body = json.loads(save_call["tool_calls"][0]["function"]["arguments"])["overwrite_content"]
    save_call["content"] += "\n" + body
    verdict = DATA_AUDIT.audit_record(record, window=0.30)
    assert verdict["verdict"] == "REJECT"
    assert "assistant_content_duplicates_tool_body" in verdict["reasons"]
