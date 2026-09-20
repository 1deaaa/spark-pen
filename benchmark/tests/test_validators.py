"""正式回归测试：validator 门禁 + prompt 渲染不变量。

守护对象：
- length_smoke 任务矩阵结构（24 题、12/12 分布、反差题 ≥6、无残留占位符）；
- fixture 的预期通过/失败原因与实际完全一致（benchmark-v0 验收标准）；
- 正文计数经由 SparkArc 真相源（contract.import_sparkarc_story_modules 可用）。

本测试禁止：调用真实模型、访问网络。
运行：cd !spark-pen && python -m pytest benchmark/tests -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH_ROOT))

from sparkbench.contract import import_sparkarc_story_modules  # noqa: E402
from sparkbench.prompts import build_messages  # noqa: E402
from sparkbench.tasks import build_tasks  # noqa: E402
from sparkbench.validators import strip_think, validate_output  # noqa: E402


def test_sparkarc_truth_modules_importable():
    arc, novel, metrics = import_sparkarc_story_modules()
    assert hasattr(arc, "parse_arc")
    assert hasattr(novel, "clean_novel_visible_text")
    assert metrics.count_story_body_chars("雨夜他推开门abc。", "novel") == 9


def test_task_matrix_frozen():
    tasks = build_tasks()
    assert len(tasks) == 24
    assert sum(t["workspace_mode"] == "novel" for t in tasks) == 12
    assert sum(t["workspace_mode"] == "script" for t in tasks) == 12
    contrast = [t for t in tasks if t["story_tags"].get("length_hint") in ("长篇", "短篇")]
    assert len(contrast) >= 6
    ids = [t["task_id"] for t in tasks]
    assert len(set(ids)) == 24


def test_prompts_rendered_without_leftover_placeholders():
    for t in build_tasks():
        sys_msg = t["messages"][0]["content"]
        usr_msg = t["messages"][1]["content"]
        assert sys_msg.strip() and usr_msg.strip(), t["task_id"]
        for leftover in ("{worldview}", "{roles}", "{guidance}", "{arc_example}",
                         "{length_instruction}", "{base.", "{quality."):
            assert leftover not in sys_msg, (t["task_id"], leftover)
            assert leftover not in usr_msg, (t["task_id"], leftover)


def test_empty_style_profile_uses_sparkarc_fallback():
    task = build_tasks()[0]
    task["seed"] = {**task["seed"], "style_profile": ""}
    messages = build_messages(task)
    rendered = "\n".join(message["content"] for message in messages)
    assert "用户未提供参考风格档案。请根据故事主题、世界观氛围和角色特质，自行选择最合适的文笔风格进行创作。" in rendered


def test_fixtures_match_expected_gates():
    fixtures = BENCH_ROOT / "fixtures" / "outputs"
    cases = json.loads((fixtures / "cases.json").read_text(encoding="utf-8"))
    tasks = build_tasks()
    seeds = {"novel": tasks[0], "script": tasks[12]}
    for case in cases:
        text = (fixtures / case["file"]).read_text(encoding="utf-8")
        task = seeds[case["mode"]]
        result = validate_output(task, text, {"completion_tokens": 800}, "stop")
        assert set(result["failures"]) == set(case["expect_failures"]), (
            case["file"],
            sorted(result["failures"]),
            sorted(case["expect_failures"]),
        )


def test_strip_think_isolation():
    think, submission, had = strip_think("<think>\n规划\n</think>\n\n# 标题\n正文")
    assert had and "规划" in think and "规划" not in submission and "# 标题" in submission
    think2, submission2, had2 = strip_think("直接输出")
    assert not had2 and submission2 == "直接输出"


def test_padded_fixture_flags_repetition_diagnostics():
    fixtures = BENCH_ROOT / "fixtures" / "outputs"
    tasks = build_tasks()
    text = (fixtures / "novel_padded.txt").read_text(encoding="utf-8")
    result = validate_output(tasks[0], text, {"completion_tokens": 800}, "stop")
    assert result["hard_pass"], "注水不是硬失败，必须走诊断"
    assert result["dup_para_ratio"] > 0.5, "整段复读必须显著高于正常正文（正常≈0）"
    assert result["ngram_repeat"] > 0.5


def test_arc_structure_labels_do_not_count_as_duplicate_paragraphs():
    fixtures = BENCH_ROOT / "fixtures" / "outputs"
    task = build_tasks()[12]
    text = (fixtures / "arc_good.txt").read_text(encoding="utf-8")

    result = validate_output(task, text, {"completion_tokens": 800}, "stop")

    assert result["hard_pass"]
    assert result["dup_para_ratio"] == 0.0


def test_arc_duplicate_visible_paragraph_still_counts_as_repetition():
    fixtures = BENCH_ROOT / "fixtures" / "outputs"
    task = build_tasks()[12]
    text = (fixtures / "arc_good.txt").read_text(encoding="utf-8")
    repeated = "周慎行下车的时候，臂弯里夹着一只棕色旧皮箱。皮箱的铜扣磨得发亮，边角用胶布缠过两圈。"
    text = text.replace(
        "[旁白]\n他开锁进屋。",
        f"[旁白]\n{repeated}\n\n[旁白]\n他开锁进屋。",
    )

    result = validate_output(task, text, {"completion_tokens": 800}, "stop")

    assert result["hard_pass"]
    assert result["dup_para_ratio"] > 0.0
