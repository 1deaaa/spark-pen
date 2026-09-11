"""Scriptwriter 专有工作模式 prompt 组装（镜像 SparkArc 真相源，hash 快照防漂移）。

镜像范围与依据：
- scriptwriter.yaml 的 system/user 与 generate_novel.system/user 模板 + base 展平
  （镜像 agents.agent_utils.load_prompt 的占位符语义）。
- story_tags 文本块（镜像 agents.project_context 的格式化分支，逐字对齐）。
- 术语表（镜像 agents.story_terminology.get_story_terminology）。
- length_instruction（镜像 agent_scriptwriter._build_length_instruction 的 segment_count=None 分支）。

本模块只做字符串组装，不做解析；解析一律走 contract.import_sparkarc_story_modules。
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import yaml

from .contract import find_sparkarc_root

# agents/prompt_preferences.py 的 QUALITY_GUARDRAIL 原文（guard 占位符默认值）。
QUALITY_GUARDRAIL = (
    "质量偏好只用于描述审美、风格、取舍与严格程度。"
    "如果其中出现输出格式、字段、工具调用、JSON/XML/Markup 结构或落盘协议要求，"
    "这些格式类内容不得覆盖上方系统协议和工具协议。"
)

_NO_SEGMENT_NOVEL = (
    "撰写完整的章节正文，直到当前叙事节拍自然收束或形成必要转折；"
    "优先遵守 story tags 注入的章节字符软目标，不要人为缩短或硬截断。"
)
_NO_SEGMENT_SCRIPT = (
    "撰写完整的场景正文，直到当前戏剧行动自然收束或形成必要转折；"
    "优先保证有效叙事单元和场景完整性，不要人为缩短或硬截断。"
)

_TIER_TARGETS = {
    "novel": {
        "concise": ("精简", "约 600-1000 个中文字符", 800),
        "standard": ("标准", "约 1000-1800 个中文字符", 1400),
        "expanded": ("充实", "约 1800-3000 个中文字符", 2400),
    },
    "script": {
        "concise": ("精简", "约 12-20 个有效叙事单元", 16),
        "standard": ("标准", "约 20-35 个有效叙事单元", 27),
        "expanded": ("充实", "约 35-55 个有效叙事单元", 45),
    },
}

TERMS = {
    "novel": {
        "workspace_mode": "novel", "mode_label": "小说模式", "group": "分卷", "unit": "章节",
        "group_count": "分卷数", "unit_count": "章节数", "density": "每卷章节数",
        "unit_body": "章节正文", "unit_length": "章节篇幅",
    },
    "script": {
        "workspace_mode": "script", "mode_label": "剧本模式", "group": "剧幕", "unit": "场景",
        "group_count": "剧幕数", "unit_count": "场景数", "density": "每幕场景数",
        "unit_body": "场景正文", "unit_length": "场景篇幅",
    },
}

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_.]*)\}")
_cache: dict = {}


def _load_style_profile_fallback(root: Path) -> str:
    """读取 SparkArc 真相源中 format_style_profile_for_prompt 的默认值。

    benchmark 运行环境可能没有 SparkArc 服务端的完整依赖，不能直接导入
    ``agents.agent_style.utils``。这里仅解析该函数的 Python AST，避免复制一份
    会随服务端漂移的 fallback 文本。
    """
    source_path = root / "server/agents/agent_style/utils.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.name != "format_style_profile_for_prompt":
            continue
        for keyword, default in zip(node.args.kwonlyargs, node.args.kw_defaults):
            if keyword.arg == "fallback" and isinstance(default, ast.Constant) and isinstance(default.value, str):
                return default.value
    raise ValueError(f"无法从 SparkArc 真相源读取 style_profile fallback：{source_path}")


def _load_yaml() -> dict:
    if "yaml" not in _cache:
        root = find_sparkarc_root()
        path = root / "server/agents/prompts/scriptwriter.yaml"
        _cache["yaml"] = yaml.safe_load(path.read_text(encoding="utf-8"))
        qpath = root / "server/agents/prompts/quality_profiles/scriptwriter.yaml"
        _cache["quality"] = yaml.safe_load(qpath.read_text(encoding="utf-8"))
        arc_path = root / "server/ARC_AI_Format.arc"
        _cache["arc_example"] = arc_path.read_text(encoding="utf-8")
        _cache["style_profile_fallback"] = _load_style_profile_fallback(root)
    return _cache["yaml"]


def quality_preference() -> str:
    return str(_cache.get("quality") and _cache["quality"].get("preference") or "") or _ensure_quality()


def _ensure_quality() -> str:
    _load_yaml()
    return str(_cache["quality"].get("preference") or "")


def render(template: str, values: dict) -> str:
    """按 SparkArc _replace_placeholders 语义替换 {key}；嵌套占位符迭代至稳定。"""

    def one_pass(text: str) -> str:
        def sub(m: re.Match) -> str:
            key = m.group(1)
            return str(values[key]) if key in values else m.group(0)

        return _PLACEHOLDER_RE.sub(sub, text)

    out = str(template)
    for _ in range(6):
        nxt = one_pass(out)
        if nxt == out:
            break
        out = nxt
    return out


def _flatten_base(doc: dict) -> dict:
    out = {}
    base = doc.get("base") or {}
    for k, v in base.items():
        out[f"base.{k}"] = v
    return out


def build_story_tags_text(story_tags: dict) -> str:
    """镜像 agents.project_context 的 story tags 格式化（逐字对齐，含软目标分支）。"""
    mode = "novel" if str(story_tags.get("workspace_mode", "script")).lower() == "novel" else "script"
    terms = TERMS[mode]
    parts = []
    if mode == "novel":
        parts.append("【创作格式】小说模式（纯文学小说，输出 Markdown 小说正文，避免使用 ARC 剧本语法）。")
    else:
        parts.append("【创作格式】剧本模式（ARC 互动剧本，输出 .arc 剧本正文，遵守 ARC 语法规范）。")
    parts.append(
        f"【结构术语】{terms['mode_label']}中，故事文件夹/故事分组称为“{terms['group']}”，"
        f"单个正文文件称为“{terms['unit']}”。内部 chapter_count 与 scene_count_per_chapter "
        f"是历史兼容参数，当前分别表示{terms['group_count']}与{terms['density']}；"
        "字段名可能造成语义混乱，不能按字段名推断用户可见层级。"
    )
    tier = story_tags.get("scene_length_hint") or "standard"
    tiers = _TIER_TARGETS[mode]
    tier = tier if tier in tiers else "standard"
    scene_label, scene_target, _mid = tiers[tier]
    target_scope = f"当前{terms['unit']}正文"
    flexibility_note = (
        "可按章节功能、高潮位置和叙事节奏在目标附近约 ±30% 浮动；"
        if mode == "novel"
        else "可按过场、高潮、纯动作等实际节奏在目标附近约 ±30% 浮动；"
    )
    scene_target_chars = story_tags.get("scene_target_chars")
    if isinstance(scene_target_chars, int) and scene_target_chars > 0:
        parts.append(
            f"【{target_scope}软目标】目标约 {scene_target_chars} 个可见正文字符。"
            f"{terms['unit_length']}的{scene_label}档仅用于表达内容密度与节奏倾向，"
            "不再提供竞争性的字数区间。"
            f"具体字数不是硬性验收条件；优先保证{terms['unit']}任务、情绪转折和叙事完整性，"
            "由你根据成稿质量自行判断是否需要补写或压缩，严禁为凑字数注水或机械截断。"
            "若本轮用户或导演明确给出不同的目标字数，以本轮要求为准。"
        )
    else:
        unit_note = "" if mode == "novel" else "剧本中的有效叙事单元包括对白、动作、旁白和明确转折，不只计算对白句。"
        parts.append(
            f"【{target_scope}软目标】{terms['unit_length']}的{scene_label}档，{scene_target}。"
            f"{unit_note}"
            f"{flexibility_note}"
            "不得为凑数量注水，也不得在必要的动作或情绪转折中途硬截断。"
            "若本轮用户或导演明确给出具体目标字数，以本轮要求为准。"
        )
    pov = story_tags.get("pov")
    if pov:
        parts.append(
            f"⚠️⚠️⚠️ 【叙事人称锁定】本文严格使用「{pov}」叙事。"
            f"所有描写、对话、心理活动必须符合此人称视角，禁止切换。⚠️⚠️⚠️"
        )
    tag_lines = []
    if story_tags.get("style"):
        tag_lines.append(f"风格：{story_tags['style']}")
    if story_tags.get("genres"):
        tag_lines.append(f"题材：{'、'.join(story_tags['genres'])}")
    if story_tags.get("tones"):
        tag_lines.append(f"基调：{'、'.join(story_tags['tones'])}")
    if story_tags.get("length_hint"):
        tag_lines.append(f"作品规模：{story_tags['length_hint']}")
    if tag_lines:
        parts.append("【创作参数】" + " | ".join(tag_lines))
    return "\n".join(parts)


def build_chr_reference(chr_map: dict | None) -> str:
    """镜像 agent_scriptwriter._build_chr_reference。"""
    lines = ["  [旁白] = 旁白叙述", "  [?] = 姓名尚未揭示的真实说话者"]
    seen = {"旁白", "?"}
    for _, raw_name in (chr_map or {}).items():
        name = str(raw_name or "").strip()
        if not name or name in seen:
            continue
        lines.append(f"  [{name}] = 角色台词")
        seen.add(name)
    if len(lines) == 2:
        lines.append("  [角色名] = 使用角色卡中的正式角色名")
    return "\n".join(lines)


def build_messages(task: dict) -> list[dict]:
    """把任务渲染为专有工作模式 messages（system + user）。"""
    doc = _load_yaml()
    _ensure_quality()
    mode = "novel" if task["workspace_mode"] == "novel" else "script"
    seed = task["seed"]
    values = {
        **_flatten_base(doc),
        "quality.guard": QUALITY_GUARDRAIL,
        "quality.preference": str(_cache["quality"].get("preference") or ""),
        "worldview": seed["worldview"],
        "roles": seed["roles"],
        "full_outline": seed["full_outline"],
        "narrative_memory": seed["narrative_memory"],
        "context": seed["context"],
        "guidance": task["guidance"],
        "style_profile": (
            str(seed.get("style_profile")).strip()
            if isinstance(seed.get("style_profile"), str) and seed.get("style_profile").strip()
            else _cache["style_profile_fallback"]
        ),
        "feedback": str(seed.get("feedback") or "None"),
        # 正式装配可传入 SparkArc 公共函数的原文；旧 benchmark fixture
        # 未提供时继续走本地镜像，避免改变既有 fixture 的调用契约。
        "story_tags": str(task.get("story_tags_text") or build_story_tags_text(task["story_tags"])),
        "length_instruction": _NO_SEGMENT_NOVEL if mode == "novel" else _NO_SEGMENT_SCRIPT,
    }
    if mode == "novel":
        sub = doc["generate_novel"]
        sys_key, usr_key = "system", "user"
    else:
        sub = doc
        sys_key, usr_key = "system", "user"
        values["chr_reference"] = build_chr_reference(seed.get("chr_map"))
        values["arc_example"] = _cache["arc_example"]
    system_prompt = render(sub[sys_key], values)
    user_prompt = render(sub[usr_key], values)
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def tier_midpoint(mode: str, tier: str) -> int:
    return _TIER_TARGETS[mode][tier][2]
