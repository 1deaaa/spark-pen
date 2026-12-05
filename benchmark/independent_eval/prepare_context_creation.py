"""冻结新项目的真实专有模式输入；不调用文学上游或读取 blind。"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sft-data-gen"))
sys.path.insert(0, str(ROOT / "benchmark"))

from assemble_w200_v2 import load_project_task
from independent_eval.freeze_eval import sha256_file, write_json, write_jsonl
from sparkarc_scriptwriter_context import (
    build_scriptwriter_input, find_sparkarc_root, capture_specialized_messages, frozen_specialized_messages,
)
from sparkbench.measurement import digest_json
from sparkbench.prompts import build_chr_reference, build_messages

CASES = ROOT / "benchmark/tasks/context_creation_v1/cases.json"


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")


def seed_files(case: dict) -> dict[str, str | dict | list]:
    """测试项目事实转换为真实文件格式；不存在参考文学答案。"""
    chars = {"-1": {"name": "旁白", "content": "旁白叙述。"},
             "-2": {"name": "?", "content": "身份尚未揭示的真实说话人。"}}
    chars.update({str(i): person for i, person in enumerate(case["people"])})
    names = ", ".join(p["name"] for p in case["people"])
    units = [
        ("入场", case["prior"], "此前尚未交接", case["pre"]),
        (case["title"], case["goal"], case["pre"], case["post"]),
        ("核验", case["next"], case["post"], "经实际核验后才能取得新的证据"),
        ("安排", case["ending"], "已有后续核验结果", "依据实际证据决定处理方式"),
    ]
    outline = [f"@title {case['title']}", f"@summary {case['goal']}", "@theme 证据与行动", "",
               f"## Chapter 1: {case['group']}", "在局部行动中保留尚未核实的信息。", ""]
    beats = ["@arc 由分歧转向有限协作，再通过实际核验推进。", ""]
    for i, (title, action, before, after) in enumerate(units, 1):
        fields = {"情绪": "戒备与试探", "张力": "medium", "登场": names,
                  "对应节拍": str(i), "地点": case["location"], "时间": case["time"],
                  "前置状态": before, "目标": action, "冲突": case["conflict"],
                  "转折": case["turn"] if i == 2 else action, "后置状态": after,
                  "知情前": case["before"] if i <= 2 else "以此前实际获得的证据为准",
                  "知情后": case["after"] if i == 2 else "只能确认本单元已经发生的事实",
                  "禁止铺垫": case["forbid"] if i == 2 else "不提前完成下一单元的行动"}
        outline.extend([f"### {title}", *[f"> {key}：{value}" for key, value in fields.items()], action, ""])
        beat_fields = {"类型": "状态推进", "情感目标": "有限协作", "张力": "medium",
                       "前置状态": before, "触发": case["conflict"], "选择/行动": action,
                       "后置状态": after, "揭示": "无" if i <= 2 else action,
                       "知情变化": fields["知情后"]}
        beats.extend([f"---beat {i}", *[f"> {key}：{value}" for key, value in beat_fields.items()], action, ""])
    return {
        "seed_index.json": {"project_seed_id": case["id"], "split": "dev",
                            "source_license": "synthetic", "style_imitation": False,
                            "workspace_mode": case["mode"], "chapter_index": 0, "scene_index": 1},
        ".sparkarc/settings.json": {"story_tags": {"workspace_mode": case["mode"], "style": None,
            "genres": ["现实题材"], "tones": ["克制"], "worldviews": ["当代"],
            "pov": "第三人称限知", "length_hint": "长篇", "scene_length_hint": "expanded",
            "scene_target_chars": 2600}, "active_inspiration_id": None},
        "世界观.txt": f"# {case['title']}\n\n## 行动条件\n{case['world']}\n\n## 作者全局信息\n{case['secret']}",
        "chr/characters.json": chars, "character_relations.json": [],
        "梗概.txt": f"@title {case['title']}\n@logline {case['goal']}\n@theme 证据与行动\n@pov 第三人称限知\n@chapters 1\n\n{case['next']}\n{case['ending']}",
        "节拍表.txt": "\n".join(beats), "大纲.txt": "\n".join(outline),
    }


def live_messages(task: dict) -> tuple[list[dict], dict]:
    """校验旧镜像差异，并使用当前真实加载器返回的 system/user。"""
    from agents.agent_utils import load_prompt
    from agents.language_policy import prepend_prompt_language_policy
    from agents.agent_style.utils import format_style_profile_for_prompt
    from agents.prompt_preferences import get_quality_default_preference
    from sparkbench import prompts

    seed = task["seed"]
    mode = task["workspace_mode"]
    kwargs = {key: seed.get(key) or "" for key in
              ("worldview", "roles", "full_outline", "narrative_memory", "context")}
    kwargs.update(guidance=task["guidance"], style_profile=format_style_profile_for_prompt(None),
                  feedback="None", story_tags=task["story_tags_text"],
                  length_instruction=prompts._NO_SEGMENT_NOVEL if mode == "novel" else prompts._NO_SEGMENT_SCRIPT)
    if mode == "script":
        kwargs.update(chr_reference=build_chr_reference(seed["chr_map"]),
                      arc_example=(find_sparkarc_root() / "server/ARC_AI_Format.arc").read_text(encoding="utf-8"))
    actual = load_prompt("scriptwriter", "generate_novel" if mode == "novel" else None, **kwargs)
    mirrored = build_messages(task)
    raw_quality = prompts.quality_preference()
    live_quality = get_quality_default_preference("scriptwriter")
    if raw_quality.strip() != live_quality:
        raise ValueError("质量偏好内容发生未登记漂移")
    adjusted = [{"role": m["role"], "content": prepend_prompt_language_policy(
                 m["content"].replace(raw_quality, live_quality))
                 if m["role"] == "system" else m["content"]} for m in mirrored]
    result = [{"role": role, "content": actual[role]} for role in ("system", "user")]
    if result != adjusted:
        difference = "\n".join(difflib.unified_diff(
            json.dumps(adjusted, ensure_ascii=False, indent=2).splitlines(),
            json.dumps(result, ensure_ascii=False, indent=2).splitlines(), n=1))
        raise ValueError("真实 prompt 与镜像差异：" + difference[:12000])
    return result, {"legacy_sha256": digest_json(mirrored), "live_sha256": digest_json(result),
                    "language_policy_added": mirrored != result,
                    "quality_preference_edge_whitespace_normalized": raw_quality != live_quality}


def prepare(output: Path, *, capture_specialized: bool = False, cases_path: Path = CASES) -> dict:
    if output.exists():
        raise ValueError("拒绝覆盖既有冻结评测")
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    if len(cases) != 8 or len({c["id"] for c in cases}) != 8:
        raise ValueError("必须冻结八个独立项目")
    if any(not c["id"].isascii() or any(not (ch.isalnum() or ch in "_-") for ch in c["id"]) for c in cases):
        raise ValueError("项目ID包含不安全路径字符")
    tasks, inputs, cards, drifts = [], [], [], []
    for case in cases:
        seed_dir = output / "seeds" / case["id"]
        for name, value in seed_files(case).items():
            if isinstance(value, str):
                write_text(seed_dir / name, value)
            else:
                write_json(seed_dir / name, value)
        previous = f"# 入场\n\n{case['prior']}" if case["mode"] == "novel" else f"# 入场\n\n[旁白]\n{case['prior']}"
        previous_path = output / "request-context" / (case["id"] + ".txt")
        write_text(previous_path, previous)
        commission = {"id": case["id"] + "_u02", "project_seed_id": case["id"],
                      "mode": case["mode"], "story_unit": "unit_01_02", "story_group_id": "group_01",
                      "chapter_name": case["group"], "scene_name": case["title"],
                      "target_chars": 2600, "length_tier": "expanded", "must_stop_after_current_unit": True}
        frozen = build_scriptwriter_input(seed_dir, commission, request_context=previous)
        task = load_project_task({"project_seed_id": case["id"]}, commission, {commission["id"]: frozen})
        messages, drift = live_messages(task)
        if capture_specialized:
            frozen["model_input"] = capture_specialized_messages(frozen["author_input"])
            messages = frozen_specialized_messages(task, frozen)
            drift["captured_sha256"] = digest_json(messages)
        if previous not in frozen["author_input"]["context"]:
            raise ValueError("真实手动生产上下文未保留显式前文")
        visible_input = "\n".join(m["content"] for m in messages)
        quotes = {key: case[key] for key in ("secret", "pre", "post", "before", "after", "forbid")}
        if any(text not in visible_input for text in quotes.values()):
            raise ValueError("评测事实没有真实注入，不得评价模型")
        task.update(schema_version="sparkpen-independent-eval-v1", task_id=commission["id"],
                    project_id=case["id"], project_seed_id=case["id"], split="context_creation_v1_dev",
                    modality="specialized", messages=messages, tools=[],
                    length_spec={"kind": "explicit", "validator_target": 2600, "validator_unit": "chars"},
                    story_scope={"output_granularity": "story_unit", "must_stop_after_current_unit": True,
                                 "story_group_id": "group_01", "story_unit_id": "unit_01_02"})
        tasks.append(task)
        inputs.append(frozen)
        cards.append({"task_id": task["task_id"], "project_id": case["id"], "checks": case["checks"],
                      "source_quotes": quotes, "reference_answer": None, "judge": "main_agent_evidence_review",
                      "previous_context_source": str(previous_path), "previous_context_sha256": sha256_file(previous_path)})
        drifts.append({"task_id": task["task_id"], **drift})
    write_jsonl(output / "tasks.jsonl", tasks)
    write_jsonl(output / "scriptwriter_inputs.jsonl", inputs)
    write_jsonl(output / "fact-cards.jsonl", cards)
    write_json(output / "contract_drift_report.json", {"status": "EXPLAINED", "rows": drifts,
        "scope": "新任务使用真实 load_prompt；旧渲染器和旧分数未改；显式前文经真实手动 context_pack 注入",
        "not_measured": ["导演工具闭环", "已吸收 StoryMemory 的真实性", "通用文学净收益"]})
    sparkarc = find_sparkarc_root()
    source_paths = ["server/agents/prompts/scriptwriter.yaml", "server/agents/project_context.py",
        "server/agents/prompts/quality_profiles/scriptwriter.yaml",
        "server/agents/routes/production.py", "server/agents/agent_scriptwriter.py",
        "server/agents/agent_utils.py", "server/agents/language_policy.py",
        "server/agents/prompt_preferences.py", "server/agents/agent_style/utils.py",
        "server/story/arc_parser.py", "server/story/novel_parser.py", "server/story/text_metrics.py",
        "server/ARC_AI_Format.arc"]
    write_json(output / "truth_sources.json", {"root": str(sparkarc),
        "files": {p: sha256_file(sparkarc / p) for p in source_paths},
        "prompt_renderer": "agents.agent_utils.load_prompt", "tools": [],
        "scope": "专有工作模式；不声称涵盖导演PreWrite工具运行"})
    report = {"status": "PREPARED_NOT_EVALUATED", "project_count": len(tasks), "repeat_seeds": [3407, 3408],
              "prompt_profile": "sparkarc-specialized-capture-v1" if capture_specialized else "live-loader-only-v1",
              "generation_count_per_candidate": 16, "source_path": str(cases_path.resolve()),
              "source_sha256": sha256_file(cases_path),
              "tasks_sha256": sha256_file(output / "tasks.jsonl"), "blind_read": False,
              "author": "主Agent原创评测事实，不是教师训练正文", "training_disjoint_required": True}
    write_json(output / "manifest.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--capture-specialized", action="store_true")
    parser.add_argument("--cases", type=Path, default=CASES)
    args = parser.parse_args()
    print(json.dumps(prepare(args.output, capture_specialized=args.capture_specialized, cases_path=args.cases), ensure_ascii=False))
