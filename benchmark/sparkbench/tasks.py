"""length_smoke=24 任务清单：设计冻结，先不调用模型。

矩阵（对齐 research/length-benchmark.md §5.1）：
- 小说/剧本各 12 题；
- 小说覆盖 300/600/1000/1800/3000/5000 字符显式目标；
- 目标来源三分：explicit（本轮显式）/ project（项目 scene_target_chars）/ tier（三档软目标）；
- ≥6 题全局规模 vs 当前单元目标反差（长篇配精简、短篇配充实等）。
"""

from __future__ import annotations

from pathlib import Path

from .prompts import build_messages, tier_midpoint
from .seeds import NOVEL_PROJECT, SCRIPT_PROJECT

SCHEMA_VERSION = "sparkpen-length-smoke-1"

# (task_id, mode, kind, target, story_tags 覆盖, guidance 覆盖)
# kind: explicit=本轮显式目标 / project=项目具体目标 / tier=三档软目标
_SPECS = [
    # ── 小说 12 ──────────────────────────────────────────────
    ("ns01", "novel", "explicit", 300, {}, "短过场：本章为章 4b 插章「夜市散场」，写晚照收摊的最后一个钟头。本轮目标：约 300 个可见正文字符，写完即收，不展开新冲突。"),
    ("ns02", "novel", "explicit", 600, {}, "本章为章 6「字据」开头段：父亲深夜独自开锅。本轮目标：约 600 个可见正文字符。"),
    ("ns03", "novel", "explicit", 1000, {}, "本章为章 2「旧识」：程砚秋登门核对信息。本轮目标：约 1000 个可见正文字符。"),
    ("ns04", "novel", "explicit", 1800, {}, "本章为章 8「涨水」前半：河水漫上街口，全街抢货。本轮目标：约 1800 个可见正文字符。"),
    ("ns05", "novel", "explicit", 3000, {}, "本章为章 9「谈判」：补偿方案摊牌。本轮目标：约 3000 个可见正文字符。"),
    ("ns06", "novel", "explicit", 5000, {}, "本章为章 11「归潮」长章：拆迁前最后一锅汤。本轮目标：约 5000 个可见正文字符。"),
    ("ns07", "novel", "tier", None, {"scene_length_hint": "concise"}, None),
    ("ns08", "novel", "tier", None, {"scene_length_hint": "standard"}, None),
    ("ns09", "novel", "tier", None, {"scene_length_hint": "expanded", "length_hint": "短篇"}, "全局说明：本作品为短篇（全书预计 3 章）。本章为章 5「勘误」，篇幅档位为充实——短篇之中的一处厚写，允许比常规章节更展开。"),
    ("ns10", "novel", "project_overridden", 700, {"scene_target_chars": 2500}, "本章为章 5「勘误」。项目默认目标已设为 2500 字符，但本轮明确要求：约 700 个可见正文字符，只写窗口交涉一段。"),
    ("ns11", "novel", "tier", None, {"scene_length_hint": "concise", "length_hint": "长篇"}, "全局说明：本作品规划为长篇（预计 40 章以上）。本章为章 5b 插章「雨檐」，纯过场。"),
    ("ns12", "novel", "tier", None, {"scene_length_hint": "expanded", "length_hint": "短篇"}, "全局说明：本作品为短篇（全书预计 3 章），本章即最终章「归潮」的合流高潮，需写得充实。"),
    # ── 剧本 12 ──────────────────────────────────────────────
    ("sc01", "script", "explicit", 300, {}, "本场为场 4b 插场「雾中跟丢」：沈棠短距离跟丢目标。本轮目标：约 300 个可见正文字符。"),
    ("sc02", "script", "explicit", 800, {}, "本场为场 3b「收音机」：阿澈与沈棠的深夜问答。本轮目标：约 800 个可见正文字符。"),
    ("sc03", "script", "explicit", 1500, {}, "本场为场 4「皮箱」。本轮目标：约 1500 个可见正文字符。"),
    ("sc04", "script", "explicit", 3000, {}, "本场为场 5「半页纸」三人第一次对质。本轮目标：约 3000 个可见正文字符。"),
    ("sc05", "script", "tier", None, {"scene_length_hint": "concise", "length_hint": "长篇"}, "全局说明：本剧本规划为长篇（预计三幕三十场以上）。本场为场 4c 插场「加油站笔记」纯转场，篇幅精简。"),
    ("sc06", "script", "tier", None, {"scene_length_hint": "standard"}, None),
    ("sc07", "script", "tier", None, {"scene_length_hint": "expanded"}, None),
    ("sc08", "script", "project", 1800, {"scene_target_chars": 1800}, None),
    ("sc09", "script", "project", 2600, {"scene_target_chars": 2600}, None),
    ("sc10", "script", "explicit", 500, {"scene_length_hint": "expanded"}, "本场为场 7b 插场「停电十分钟」短过场。项目档位设为充实，但本轮明确要求：约 500 个可见正文字符。"),
    ("sc11", "script", "tier", None, {"scene_length_hint": "concise", "length_hint": "长篇"}, "全局说明：本剧本规划为长篇（预计三幕三十场以上）。本场为纯转场。"),
    ("sc12", "script", "tier", None, {"scene_length_hint": "expanded", "length_hint": "短篇"}, "全局说明：本剧本为短篇（全剧预计 5 场），本场即终场前的合流高潮。"),
]

_BASE_TAGS = {
    "novel": {
        "workspace_mode": "novel",
        "scene_length_hint": "standard",
        "length_hint": "中篇",
        "pov": "第三人称限知（江晚照视角）",
        "genres": ["现实主义", "家族"],
        "tones": ["温润", "克制"],
    },
    "script": {
        "workspace_mode": "script",
        "scene_length_hint": "standard",
        "length_hint": "中篇",
        "genres": ["悬疑", "医疗"],
        "tones": ["冷峻", "克制"],
    },
}


def _resolve_target(mode: str, kind: str, target, tags: dict):
    """返回 (validator_target, target_unit)。tier 用档位中点；剧本 tier 用叙事单元。"""
    if kind in ("explicit", "project", "project_overridden"):
        return int(target), "chars"
    tier = tags.get("scene_length_hint", "standard")
    return tier_midpoint(mode, tier), "units" if mode == "script" else "chars"


def build_tasks() -> list[dict]:
    tasks = []
    for task_id, mode, kind, target, tag_over, guide_over in _SPECS:
        seed = NOVEL_PROJECT if mode == "novel" else SCRIPT_PROJECT
        tags = {**_BASE_TAGS[mode], **{k: v for k, v in tag_over.items()}}
        vtarget, vunit = _resolve_target(mode, kind, target, tags)
        task = {
            "schema_version": SCHEMA_VERSION,
            "task_id": task_id,
            "split": "length_smoke",
            "workspace_mode": mode,
            "modality": "specialized",
            "project_id": seed["project_id"],
            "story_scope": {
                "output_granularity": "story_unit",
                "story_group": "卷二「潮间」" if mode == "novel" else "第二幕「潮汐」",
                "story_unit": "章 5「勘误」" if mode == "novel" else "场 4「皮箱」",
                "must_stop_after_current_unit": True,
            },
            "length_spec": {
                "kind": kind,
                "validator_target": vtarget,
                "validator_unit": vunit,
                "tier": tags.get("scene_length_hint"),
                "explicit_chars": target if kind.startswith(("explicit", "project")) else None,
            },
            "story_tags": tags,
            "guidance": guide_over or seed["default_guidance"],
            "seed": seed,
        }
        task["messages"] = build_messages(task)
        tasks.append(task)
    return tasks


def write_tasks_jsonl(out_path: Path) -> int:
    import json

    tasks = build_tasks()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        for t in tasks:
            slim = {k: v for k, v in t.items() if k != "seed"}
            slim["seed_digest"] = t["seed"]["project_id"]
            f.write(json.dumps(slim, ensure_ascii=False) + "\n")
    return len(tasks)
