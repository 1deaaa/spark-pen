"""SparkPen 数据闸机：对装配后的 SFT JSONL 记录做零信任确定性审计。

守护对象：
- 一切以实测为准：正文字数由 count_story_body_chars（SparkArc 真相源）重算，
  与记录自报的 length_spec.actual / 回执 written_chars 不一致即判 metadata_fabricated。
- 正文/协议门禁复用 benchmark sparkbench v0.2 validators（含括号铁律）。
- 不过闸的记录不得进入文学评审与 accepted。

用法：
    python data_audit.py <records.jsonl> [--window 0.30] [-o verdicts.jsonl]
    python data_audit.py <records.jsonl> --min-chars 3000 --allow-over-target

退出码：全部通过 0；存在拒收 1（供管线 CI 使用）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_BENCH = Path(__file__).resolve().parent.parent / "benchmark"
sys.path.insert(0, str(_BENCH))

from sparkbench.contract import import_sparkarc_story_modules  # noqa: E402
from sparkbench.validators import (  # noqa: E402
    count_narrative_units,
    find_parenthetical_actions,
    strip_think,
)

import re  # noqa: E402

_CONCEPTION_RE = re.compile(r"<conception>([\s\S]*?)</conception>")
_SCENE_TITLE_RE = re.compile(r"^#\s+.+$", re.MULTILINE)
_SPEAKER_RE = re.compile(r"^\[([^\]\r\n]+)\]\s*$", re.MULTILINE)
_ENGLISH_RATIO = re.compile(r"[A-Za-z]")


def _iter_tool_calls(record: dict):
    for m in record.get("messages", []):
        if m.get("role") != "assistant":
            continue
        for c in m.get("tool_calls") or []:
            f = c.get("function", c) or {}
            raw = f.get("arguments")
            try:
                args = json.loads(raw) if isinstance(raw, str) else (raw or {})
            except Exception:
                args = {"_unparsed": str(raw)[:80]}
            yield f.get("name") or "?", args if isinstance(args, dict) else {}


def _extract_body(record: dict) -> tuple[str, str]:
    """返回 (body_source, body_text)。不同主类的正文藏在不同位置。"""
    family = record.get("task_family_primary", "")
    calls = list(_iter_tool_calls(record))
    if family == "local_patch_or_continue":
        for name, args in calls:
            if name == "patch_script":
                return "patch.replace_text", str(args.get("replace_text") or "")
    for name, args in calls:
        if name == "create_or_rewrite_script":
            return "overwrite_content", str(args.get("overwrite_content") or "")
    assistants = [m for m in record.get("messages", []) if m.get("role") == "assistant" and m.get("content")]
    return "final_assistant", assistants[-1]["content"] if assistants else ""


def audit_record(
    record: dict,
    window: float,
    min_chars: int | None = None,
    allow_over_target: bool = False,
) -> dict:
    arc, novel, metrics = import_sparkarc_story_modules()
    rid = record.get("id", "?")
    mode = record.get("workspace_mode", "script")
    family = record.get("task_family_primary", "")
    fails: list[str] = []

    source, raw = _extract_body(record)
    fmt = "novel" if mode == "novel" else "arc"
    # think 属于承载它的 assistant 消息；工具参数里的正文（overwrite_content/
    # replace_text）在真实运行时不含 think，think 门禁查 assistant 消息而非正文。
    assistant_texts = [str(m.get("content") or "") for m in record.get("messages", []) if m.get("role") == "assistant"]
    all_think = "\n".join(t for t, _s, _h in (strip_think(t) for t in assistant_texts) if t)
    had_think = bool(all_think)
    body_think, submission, _ = strip_think(raw)
    if body_think and source != "final_assistant":
        fails.append("think_inside_tool_body")

    # ── 创作类正文门禁（chat/conflict 无正文要求则跳过）──
    body_required = family not in ("chat_collaboration", "conflict_or_blocked")
    measured = metrics.count_story_body_chars(submission, fmt) if submission else 0

    if body_required:
        if not had_think:
            fails.append("no_think")
        conc = submission.count("<conception>")
        if conc != 1:
            fails.append(f"conception_count_{conc}")
        if measured <= 0:
            fails.append("body_empty")
        think_flat = len(re.sub(r"\s+", "", all_think))
        if measured and think_flat and think_flat / max(measured, 1) > 0.8:
            fails.append("think_overweight")
        if mode == "script" and measured:
            if find_parenthetical_actions(submission):
                fails.append("parenthetical_action")
            titles = _SCENE_TITLE_RE.findall(submission)
            if len(titles) != 1:
                fails.append(f"scene_titles_{len(titles)}")
            allowed = {"旁白", "?"} | set((record.get("oracle") or {}).get("allowed_speakers", []))
            for marker in _SPEAKER_RE.findall(submission):
                if marker not in allowed:
                    fails.append(f"illegal_speaker:{marker}")
                    break
            try:
                if not arc.parse_arc(submission):
                    fails.append("arc_parse_empty")
            except Exception as e:
                fails.append(f"arc_parse_error:{type(e).__name__}")

    # ── 元数据零信任：实测 vs 自报 ──
    ls = record.get("length_spec") or {}
    declared = ls.get("actual")
    if body_required and isinstance(declared, int) and measured > 0:
        if abs(declared - measured) / measured > 0.02:
            fails.append(f"metadata_fabricated:declared={declared},measured={measured}")

    # ── 长度策略 ──
    target = ls.get("explicit_target_chars")
    if target is None and isinstance(ls.get("acceptable_min"), int):
        target = (ls["acceptable_min"] + ls.get("acceptable_max", ls["acceptable_min"])) // 2
    rel_err = None
    if body_required and target and measured:
        rel_err = abs(measured - target) / target
        over_target = measured > target
        if rel_err > window and not (allow_over_target and over_target):
            fails.append(f"length_out_of_window:{rel_err:.0%}")
    if body_required and min_chars is not None and measured < min_chars:
        fails.append(f"length_below_min:{measured}<{min_chars}")

    # ── 工具轨迹协议 ──
    names = [n for n, _ in _iter_tool_calls(record)]
    if family == "harness_tool_trajectory" or "create_or_rewrite_script" in names:
        pre = next((a for n, a in _iter_tool_calls(record) if n == "prepare_script_creation"), None)
        wr = next((a for n, a in _iter_tool_calls(record) if n == "create_or_rewrite_script"), None)
        if pre is None or wr is None:
            fails.append("trajectory_incomplete")
        elif (pre.get("scene_name"), pre.get("chapter_name")) != (wr.get("work_name"), wr.get("chapter_name")):
            fails.append("name_mismatch")
        tool_msgs = [str(m.get("content", "")) for m in record.get("messages", []) if m.get("role") == "tool"]
        receipt = next((t for t in tool_msgs if "saved" in t), None)
        if receipt is None:
            fails.append("no_saved_receipt")
        elif isinstance(declared, int) and f"{declared}" not in receipt:
            fails.append("receipt_chars_mismatch")
    if family == "local_patch_or_continue":
        if any(n == "prepare_script_creation" for n, _ in _iter_tool_calls(record)):
            fails.append("patch_with_prewrite")

    # ── 输入侧保真：system 必须是真相源全量渲染，禁止手写摘要 ──
    system_msg = next((str(m.get("content") or "") for m in record.get("messages", []) if m.get("role") == "system"), "")
    has_tool_calls = bool(names) if (names := [n for n, _ in _iter_tool_calls(record)]) else False
    if has_tool_calls or family in ("harness_tool_trajectory", "chat_collaboration", "length_control"):
        if len(system_msg) < 1200:
            fails.append(f"system_summary_not_rendered:len={len(system_msg)}")
        # 标记集按模态区分：pipeline 系看导演受众声明，chat 系看搭档人设声明
        if family == "chat_collaboration":
            markers = ("写作搭档", "当你决定调用工具", "工具补充规则")
        else:
            markers = ("受众是导演", "当你决定调用工具", "工具补充规则")
        for marker in markers:
            if marker not in system_msg:
                fails.append(f"system_missing:{marker}")
    # tools 字段必须是合法 OpenAI function schema
    for t in record.get("tools") or []:
        fn = (t or {}).get("function") or {}
        if not isinstance(t, dict) or t.get("type") != "function" \
                or not fn.get("name") or not isinstance(fn.get("parameters"), dict):
            fails.append(f"tool_schema_invalid:{str(fn.get('name'))[:30]}")
            break

    # ── 评审证据 ──
    q = record.get("quality") or {}
    if q.get("human_reviewed") and not (q.get("judge_votes") or []):
        fails.append("review_evidence_missing")

    return {
        "id": rid,
        "family": family,
        "body_source": source,
        "measured_chars": measured,
        "declared_chars": declared,
        "target": target,
        "rel_err": round(rel_err, 3) if rel_err is not None else None,
        "length_direction": (
            "over" if target and measured > target
            else "under" if target and measured < target
            else "exact" if target and measured == target
            else None
        ),
        "minimum_chars": min_chars,
        "over_target_allowed": bool(allow_over_target and target and measured > target),
        "think_chars": len(re.sub(r"\s+", "", all_think)),
        "verdict": "PASS" if not fails else "REJECT",
        "reasons": fails,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--window", type=float, default=0.30)
    ap.add_argument(
        "--min-chars",
        type=int,
        default=None,
        help="创作类正文的绝对最低可见字符数；不改变委任目标，仅额外执行下限门禁。",
    )
    ap.add_argument(
        "--allow-over-target",
        action="store_true",
        help="超过委任目标时只记录偏差，不因超过长度窗口拒收；低于目标仍按 --window 检查。",
    )
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument(
        "--commissions", default=None,
        help="委任清单 JSONL（阶段 0 先于生成写就：每行 {id, target_chars, family, mode}）。"
        "提供后逐条核对 target 与委任一致；不提供则警告 target 真实性未验证。",
    )
    args = ap.parse_args()
    if args.min_chars is not None and args.min_chars <= 0:
        ap.error("--min-chars 必须为正整数")

    commissions: dict[str, dict] = {}
    if args.commissions:
        for line in Path(args.commissions).read_text(encoding="utf-8").splitlines():
            if line.strip():
                c = json.loads(line)
                commissions[c["id"]] = c
    else:
        print("⚠ 未提供 --commissions：length_spec.target 的真实性无法验证（回填目标将无法检出）\n")

    verdicts = []
    for path in args.paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            v = audit_record(
                record,
                args.window,
                min_chars=args.min_chars,
                allow_over_target=args.allow_over_target,
            )
            if args.commissions:
                c = commissions.get(v["id"])
                if c is None:
                    v["reasons"].append("commission_missing")
                else:
                    ls = record.get("length_spec") or {}
                    if ls.get("explicit_target_chars") != c.get("target_chars"):
                        v["reasons"].append(
                            f"target_deviation:commission={c.get('target_chars')},"
                            f"declared={ls.get('explicit_target_chars')}"
                        )
                v["verdict"] = "PASS" if not v["reasons"] else "REJECT"
            verdicts.append(v)

    for v in verdicts:
        mark = "PASS" if v["verdict"] == "PASS" else "REJECT"
        print(f"[{mark}] {v['id']} measured={v['measured_chars']} declared={v['declared_chars']} "
              f"target={v['target']} err={v['rel_err']} {'; '.join(v['reasons'])}")

    n_pass = sum(1 for v in verdicts if v["verdict"] == "PASS")
    policy = f"窗口 ±{args.window:.0%}"
    if args.min_chars is not None:
        policy += f"，最低 {args.min_chars} 字符"
    if args.allow_over_target:
        policy += "，超目标仅记录"
    print(f"\n审计汇总：{n_pass}/{len(verdicts)} 通过（{policy}）")
    if args.out:
        Path(args.out).write_text(
            "\n".join(json.dumps(v, ensure_ascii=False) for v in verdicts), encoding="utf-8"
        )
    sys.exit(0 if n_pass == len(verdicts) else 1)


if __name__ == "__main__":
    main()
