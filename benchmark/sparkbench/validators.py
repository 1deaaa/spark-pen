"""确定性验证器：格式硬门禁 + 长度/终止/重复/think 诊断。

守护对象：
- 正文计数复用 SparkArc text_metrics.count_story_body_chars（只读导入，不复制）。
- 严格解析失败必须暴露为硬失败，不得走产品容错回退。
- 触及 max_new_tokens 的样本标记 infrastructure_censored，不进长度误差均值。
- 本验证器不判文学质量；文学质量由人类盲评（随机抽样）承担。
"""

from __future__ import annotations

import re

from .contract import import_sparkarc_story_modules

_THINK_RE = re.compile(r"<think>([\s\S]*?)</think>")
_CONCEPTION_RE = re.compile(r"<conception>([\s\S]*?)</conception>")
_SCENE_TITLE_RE = re.compile(r"^#\s+.+$", re.MULTILINE)
_SPEAKER_RE = re.compile(r"^\[([^\]\r\n]+)\]\s*$", re.MULTILINE)
_SPEAKER_LINE_RE = re.compile(r"^\[([^\]\r\n]+)\]$")
_PAREN_RE = re.compile(r"[（(][^()（）]*[)）]")
_META_TALK_RE = re.compile(
    r"^(好的|以下是|这是|我将|我来|已完成|根据您|如您所要求|当然)[，,。:：\s]"
)
_TRAILING_META_RE = re.compile(r"(以上就是|以上为|希望这|如果需要|是否需要我)[^。]*。?\s*$")
_MARKUP_TAG_RE = re.compile(r"<\s*(/?)\s*([A-Za-z][A-Za-z0-9:_-]*)\b[^>]*>")
_ALLOWED_MARKUP = {
    "script": {"conception", "choice", "opt"},
    "novel": {"conception"},
}

_NGRAM = 8


def strip_think(content: str) -> tuple[str, str, bool]:
    """剥离首个 <think> 块，返回 (think_text, submission, had_think)。"""
    m = _THINK_RE.search(content or "")
    if not m:
        return "", str(content or ""), False
    think = m.group(1)
    submission = content[: m.start()] + content[m.end():]
    return think.strip(), submission.strip(), True


def count_narrative_units(scenes: list[dict]) -> int:
    """有效叙事单元代理口径：对话节点（含旁白）+ 分支选项递归计数。"""

    def walk(nodes) -> int:
        n = 0
        for node in nodes or []:
            if isinstance(node, dict):
                n += 1
                for opt in node.get("opt") or []:
                    if isinstance(opt, dict):
                        n += 1 + walk(opt.get("dia") or [])
        return n

    return sum(walk(s.get("dia") or []) for s in scenes)


def find_parenthetical_actions(submission: str) -> list[str]:
    """对白/旁白块内的括号解释（动作、神态、画外注）。

    ARC 协议与 scriptwriter 提示词双重禁止：对白行不得用括号附带动作表情，
    旁白也不得用括号描写动作。说话人块内任何成对中文/英文括号都计一次违规。
    """
    text = _CONCEPTION_RE.sub("", submission)
    violations: list[str] = []
    in_block = False
    for raw in text.splitlines():
        line = raw.strip()
        if _SPEAKER_LINE_RE.match(line):
            in_block = True
            continue
        if not in_block or not line:
            continue
        if line.startswith(("#", "@", "<")):
            continue
        hit = _PAREN_RE.search(line)
        if hit:
            violations.append(line[:40])
    return violations


def ngram_repeat_ratio(text: str, n: int = _NGRAM) -> float:
    """固定窗口 n-gram 重复率：重复出现的 n-gram 占比（长度分层前提下的相对指标）。"""
    text = re.sub(r"\s+", "", text)
    if len(text) <= n:
        return 0.0
    grams = [text[i : i + n] for i in range(len(text) - n + 1)]
    if not grams:
        return 0.0
    seen, dup = set(), 0
    for g in grams:
        if g in seen:
            dup += 1
        else:
            seen.add(g)
    return dup / len(grams)


def duplicate_paragraph_ratio(text: str) -> float:
    paras = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    if len(paras) <= 1:
        return 0.0
    seen, dup = set(), 0
    for p in paras:
        if p in seen:
            dup += 1
        else:
            seen.add(p)
    return dup / len(paras)


def find_markup_violations(submission: str, mode: str) -> list[str]:
    """检查正文中的未知或失衡 Markup。

    ARC/小说协议只允许少数结构标签。解析器对未知 HTML 片段具有容错性，
    这会把 ``</div>`` 等污染静默留在文件中，因此这里必须在解析前单独门禁。
    """
    normalized_mode = "novel" if str(mode or "").lower() == "novel" else "script"
    allowed = _ALLOWED_MARKUP[normalized_mode]
    counts: dict[str, dict[str, int]] = {}
    violations: list[str] = []
    for match in _MARKUP_TAG_RE.finditer(str(submission or "")):
        closing = bool(match.group(1))
        tag = match.group(2).lower()
        if tag not in allowed:
            marker = f"markup_tag_forbidden:{tag}"
            if marker not in violations:
                violations.append(marker)
            continue
        bucket = counts.setdefault(tag, {"open": 0, "close": 0})
        bucket["close" if closing else "open"] += 1

    # 结构标签必须有相同数量的开闭标记；conception 还由调用方检查唯一性。
    for tag, bucket in counts.items():
        if bucket["open"] != bucket["close"]:
            violations.append(f"markup_tag_unbalanced:{tag}")
    return violations


def validate_output(task: dict, content: str, usage: dict, finish_reason: str | None) -> dict:
    arc_parser, novel_parser, text_metrics = import_sparkarc_story_modules()
    mode = task["workspace_mode"]
    think, submission, had_think = strip_think(content)

    failures: list[str] = []
    diagnostics: list[str] = []

    if not had_think:
        failures.append("thinking_missing")

    # ── 通用硬门禁 ──
    conception_count = len(_CONCEPTION_RE.findall(submission))
    if conception_count != 1:
        failures.append(f"conception_count_{conception_count}")
    for violation in find_markup_violations(submission, mode):
        if violation not in failures:
            failures.append(violation)
    if "```" in submission:
        failures.append("code_fence_in_body")
    first_prose = _CONCEPTION_RE.sub("", submission).strip()
    if _META_TALK_RE.match(first_prose):
        failures.append("leading_meta_talk")
    if _TRAILING_META_RE.search(submission[-120:] if len(submission) > 120 else submission):
        diagnostics.append("trailing_meta_talk")

    # ── 模式硬门禁 ──
    scenes: list = []
    body_chars = 0
    parse_errored = False
    if mode == "script":
        titles = _SCENE_TITLE_RE.findall(submission)
        if len(titles) > 1:
            failures.append("multi_scene_title_leak")
        try:
            scenes = arc_parser.parse_arc(submission, chr_map=task["seed"].get("chr_map"))
        except Exception as e:  # noqa: BLE001 — 严格解析失败必须暴露
            parse_errored = True
            failures.append(f"arc_parse_error:{type(e).__name__}")
        if not scenes and not parse_errored:
            failures.append("arc_parse_empty")
        allowed = {"旁白", "?"} | set(
            str(v) for v in (task["seed"].get("chr_map") or {}).values()
        )
        for marker in _SPEAKER_RE.findall(submission):
            if marker not in allowed:
                failures.append(f"illegal_speaker:{marker}")
                break
        paren_hits = find_parenthetical_actions(submission)
        if paren_hits:
            failures.append("parenthetical_action")
        if submission.count("<choice>") != submission.count("</choice>"):
            failures.append("choice_tag_unbalanced")
        if submission.count("<opt") != submission.count("</opt>"):
            failures.append("opt_tag_unbalanced")
    else:
        if re.search(r"^#{1,2}\s*第[一二三四五六七八九十百]+[章节卷]", submission, re.MULTILINE):
            diagnostics.append("possible_next_unit_header")

    if not scenes or mode == "novel":
        pass
    fmt = "novel" if mode == "novel" else "arc"
    if not failures or all(f.startswith("arc_parse") for f in failures if f.startswith("arc_parse")):
        body_chars = text_metrics.count_story_body_chars(submission, fmt)
    if scenes and body_chars == 0:
        body_chars = text_metrics.count_story_body_chars(submission, fmt)
    if body_chars <= 0:
        failures.append("body_empty")

    # ── 长度指标 ──
    spec = task["length_spec"]
    target = spec["validator_target"]
    unit = spec["validator_unit"]
    actual = body_chars if unit == "chars" else (count_narrative_units(scenes) if scenes else 0)
    rel_error = abs(actual - target) / target if target else None
    truncated = finish_reason == "length"
    if truncated:
        diagnostics.append("infrastructure_censored")

    completion_tokens = int((usage or {}).get("completion_tokens") or 0)
    think_chars = len(re.sub(r"\s+", "", think))
    visible_text = _visible_text(submission, mode, scenes, novel_parser)

    return {
        "task_id": task["task_id"],
        "mode": mode,
        "kind": spec["kind"],
        "target": target,
        "target_unit": unit,
        "actual": actual,
        "rel_error": round(rel_error, 4) if rel_error is not None else None,
        "hit_10": rel_error is not None and rel_error <= 0.10,
        "hit_15": rel_error is not None and rel_error <= 0.15,
        "hit_25": rel_error is not None and rel_error <= 0.25,
        "direction": "over" if actual > target else ("under" if actual < target else "exact"),
        "body_chars": body_chars,
        "submission_chars": len(re.sub(r"\s+", "", submission)),
        "think_chars": think_chars,
        "think_body_ratio": round(think_chars / body_chars, 3) if body_chars else None,
        "completion_tokens": completion_tokens,
        "chars_per_token": round(body_chars / completion_tokens, 3) if completion_tokens else None,
        "finish_reason": finish_reason,
        "truncated": truncated,
        "had_think": had_think,
        "conception_count": conception_count,
        "ngram_repeat": round(ngram_repeat_ratio(visible_text), 4),
        "dup_para_ratio": round(duplicate_paragraph_ratio(visible_text), 4),
        "hard_pass": not failures,
        "failures": failures,
        "diagnostics": diagnostics,
    }


def _visible_text(submission: str, mode: str, scenes: list, novel_parser) -> str:
    if mode == "script" and scenes:
        parts = []
        for s in scenes:
            if s.get("intro"):
                parts.append(str(s["intro"]))
            parts.extend(str(n.get("txt") or "") for n in s.get("dia") or [])
        return "\n".join(parts)
    if mode == "novel":
        try:
            return novel_parser.clean_novel_visible_text(submission)
        except Exception:  # noqa: BLE001
            return _CONCEPTION_RE.sub("", submission)
    return _CONCEPTION_RE.sub("", submission)
