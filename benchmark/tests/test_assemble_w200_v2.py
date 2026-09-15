"""W200 装配与 SparkArc 公共上下文构建器的对照测试。"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ASSEMBLER_PATH = ROOT / "sft-data-gen" / "assemble_w200_v2.py"
sys.path.insert(0, str(ASSEMBLER_PATH.parent))
SPEC = importlib.util.spec_from_file_location("sparkpen_assemble_w200_v2", ASSEMBLER_PATH)
assert SPEC and SPEC.loader
ASSEMBLER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ASSEMBLER)

PROJECTION_PATH = ROOT / "sft-data-gen" / "specialized_input_projection.py"
PROJECTION_SPEC = importlib.util.spec_from_file_location(
    "sparkpen_specialized_input_projection", PROJECTION_PATH
)
assert PROJECTION_SPEC and PROJECTION_SPEC.loader
PROJECTION = importlib.util.module_from_spec(PROJECTION_SPEC)
PROJECTION_SPEC.loader.exec_module(PROJECTION)


PROJECT = {
    "project_seed_id": "w200_v2_daily_rel_001",
    "candidate_dir": "workspace/candidates/unused",
}
COMMISSION = json.loads(
    (
        ROOT
        / "sft-data-gen"
        / "workspace"
        / "manifests"
        / "w200_v2_daily_rel_001.jsonl"
    )
    .read_text(encoding="utf-8")
    .splitlines()[0]
)


def test_context_fields_come_from_sparkarc_public_builder() -> None:
    task = ASSEMBLER.load_project_task(PROJECT, COMMISSION)
    seed = task["seed"]

    assert not seed["roles"].lstrip().startswith("{")
    assert "--- 角色: 林乔 ---" in seed["roles"]
    assert "【情感节拍表】" in seed["narrative_memory"]
    assert "梗概：" not in seed["narrative_memory"]
    assert "【当前大纲场景契约】" in seed["context"]
    assert "当前场景事实包" in seed["context"]
    assert seed["style_profile"] == (
        "用户未提供参考风格档案。请根据故事主题、世界观氛围和角色特质，自行选择最合适的文笔风格进行创作。"
    )
    assert seed["feedback"] is None
    assert seed["active_inspiration_id"] is None
    assert task["story_tags_text"].startswith("【创作格式】小说模式")


def test_oracle_is_not_in_prompt_messages() -> None:
    task = ASSEMBLER.load_project_task(PROJECT, COMMISSION)
    task["oracle_sentinel"] = "不得进入模型输入"
    messages = ASSEMBLER.build_messages(task)
    joined = "\n".join(str(message.get("content") or "") for message in messages)

    assert "不得进入模型输入" not in joined
    assert "seed_context" not in joined
    assert str(COMMISSION["id"]) in joined


def test_specialized_projection_is_renderer_equivalent_and_keeps_real_defaults(tmp_path: Path) -> None:
    frozen_path = (
        ROOT
        / "sft-data-gen"
        / "workspace"
        / "manifests"
        / "w200_v2_20260911_protocol_alignment_p3_scriptwriter_inputs_w200_v2_daily_rel_001.jsonl"
    )
    frozen = ASSEMBLER.load_frozen_inputs(frozen_path)[COMMISSION["id"]]
    manifest = PROJECTION.build_specialized_projection(
        commission=COMMISSION,
        frozen_row=frozen,
        output_dir=tmp_path,
        candidate_relative_path="workspace/candidates/check/w200_test.md",
        candidate_absolute_path=str(tmp_path / "w200_test.md"),
    )

    task = ASSEMBLER.load_project_task(
        {"project_seed_id": PROJECT["project_seed_id"], "candidate_dir": "workspace/candidates"},
        COMMISSION,
        {COMMISSION["id"]: frozen},
    )
    package = json.loads((tmp_path / "messages.json").read_text(encoding="utf-8"))
    assert package["author_input"] == frozen["author_input"]
    assert package["messages"] == ASSEMBLER.build_messages(task)
    assert (tmp_path / "system.md").read_text(encoding="utf-8") == package["messages"][0]["content"]
    assert (tmp_path / "user.md").read_text(encoding="utf-8") == package["messages"][1]["content"]
    assert "<conception>" in package["messages"][0]["content"]
    assert "<think>" not in package["messages"][0]["content"]

    assert frozen["author_input"]["feedback"] is None
    assert frozen["author_input"]["active_inspiration_id"] is None
    assert frozen["author_input"]["style_profile"]
    assert package["commission"]["target_chars"] == COMMISSION["target_chars"]
    assert "oracle_id" not in package["commission"]
    assert "oracle" not in json.dumps(package, ensure_ascii=False).lower()
    assert manifest["oracle_exposed"] is False
    assert manifest["review_material_exposed"] is False


def test_frozen_input_does_not_require_canonical_seed_directory(tmp_path: Path, monkeypatch) -> None:
    frozen_path = (
        ROOT
        / "sft-data-gen"
        / "workspace"
        / "manifests"
        / "w200_v2_20260911_protocol_alignment_p3_scriptwriter_inputs_w200_v2_daily_rel_001.jsonl"
    )
    frozen = ASSEMBLER.load_frozen_inputs(frozen_path)[COMMISSION["id"]]
    monkeypatch.setattr(ASSEMBLER, "SCRIPT_DIR", tmp_path / "no-canonical-seeds")

    task = ASSEMBLER.load_project_task(
        PROJECT,
        COMMISSION,
        {COMMISSION["id"]: frozen},
    )

    assert task["story_tags"]["scene_target_chars"] == COMMISSION["target_chars"]
