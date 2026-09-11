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
