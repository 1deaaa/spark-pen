"""文学 Agent 原始候选硬门禁。

本脚本只检查机器可确定的事实，不判断文学质量。正文计数与可见文本清理复用
SparkArc 真相源；重复率复用 SparkPen benchmark。文学 Agent 可在写完 Markdown/ARC
原稿后直接运行本脚本，失败时按样本 ID 返工，无需等待 JSONL 装配。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


PEN_ROOT = Path(__file__).resolve().parent.parent
BENCH_ROOT = PEN_ROOT / "benchmark"
SFT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH_ROOT))
if str(SFT_ROOT) not in sys.path:
    sys.path.insert(0, str(SFT_ROOT))

from sparkbench.contract import import_sparkarc_story_modules  # noqa: E402
from final_only_labels import (  # noqa: E402
    FinalOnlyLabelError,
    validate_final_only_conception,
)
from sparkbench.validators import (  # noqa: E402
    duplicate_paragraph_ratio,
    find_parenthetical_actions,
    ngram_repeat_ratio,
    strip_think,
)
from length_policy import LENGTH_POLICIES, FROZEN_WINDOW, audit_length, validate_length_policy


_THINK_RE = re.compile(r"<think>[\s\S]*?</think>")
_CONCEPTION_RE = re.compile(r"<conception>[\s\S]*?</conception>")
_PRODUCTION_META_RE = re.compile(
    r"(AI味|返修|审查意见|评审要求|用户要求|提示词|字数检查|"
    r"上一章|下一章|本文|该场景|按设定|根据指令)"
)
_ARC_MARKER_RE = re.compile(r"^(?:@intro|\[[^\]\r\n]+\])\s*$", re.MULTILINE)
_SPEAKER_RE = re.compile(r"^\[([^\]\r\n]+)\]\s*$", re.MULTILINE)
_CONTROL_TOKEN_RE = re.compile(
    r"<\|(?:im_start|im_end|endoftext|assistant|user|system|tool|"
    r"start_header_id|end_header_id|eot_id)\|>"
)
LABEL_RECIPES = ("legacy", "final_only_v1")


def validate_label_recipe(label_recipe: str) -> str:
    """只接受显式外部选择的标注配方；记录内容不能改变此值。"""
    normalized = str(label_recipe or "").strip()
    if normalized not in LABEL_RECIPES:
        raise ValueError(f"未知 label_recipe：{label_recipe!r}；可选值：{LABEL_RECIPES}")
    return normalized


def _production_meta_review_flags(raw: str) -> list[dict[str, str]]:
    """记录可能的生产元话语，供人工复核，不把自然语言词命中当作硬失败。"""
    flags: list[dict[str, str]] = []
    for match in _PRODUCTION_META_RE.finditer(raw):
        start = max(0, match.start() - 24)
        end = min(len(raw), match.end() + 24)
        context = re.sub(r"\s+", " ", raw[start:end]).strip()
        flags.append(
            {
                "type": "production_meta",
                "term": match.group(0),
                "context": context,
            }
        )
    return flags


def load_commissions(path: Path) -> list[dict]:
    """按委任文件顺序读取任务，拒绝重复 ID。"""
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    ids = [str(row.get("id") or "") for row in rows]
    if any(not rid for rid in ids):
        raise ValueError("委任存在空 id")
    if len(ids) != len(set(ids)):
        raise ValueError("委任存在重复 id")
    return rows


def audit_candidate(
    path: Path,
    commission: dict,
    *,
    min_chars: int,
    window: float,
    allow_over_target: bool,
    max_think_chars: int,
    label_recipe: str = "legacy",
    allowed_speakers: set[str] | None = None,
    length_policy: str = FROZEN_WINDOW,
) -> dict:
    """审计单个原稿，返回可写入 JSONL 的判定记录。"""
    label_recipe = validate_label_recipe(label_recipe)
    length_policy = validate_length_policy(length_policy)
    _arc, novel, metrics = import_sparkarc_story_modules()
    raw = path.read_text(encoding="utf-8") if path.is_file() else ""
    reasons: list[str] = []

    if not path.is_file():
        reasons.append("candidate_missing")
        return {
            "id": commission["id"],
            "path": str(path),
            "measured_chars": 0,
            "target": commission.get("target_chars"),
            "rel_err": None,
            "verdict": "REJECT",
            "reasons": reasons,
            "review_flags": [],
            "diagnostics": {},
            "label_recipe": label_recipe,
        }

    think_count = len(_THINK_RE.findall(raw))
    conception_count = len(_CONCEPTION_RE.findall(raw))
    if label_recipe == "legacy":
        if think_count != 1:
            reasons.append(f"think_count_{think_count}")
    elif "<think>" in raw or "</think>" in raw:
        reasons.append("think_forbidden")
    if label_recipe == "final_only_v1" and _CONTROL_TOKEN_RE.search(raw):
        reasons.append("control_token_in_assistant")
    if label_recipe == "final_only_v1":
        try:
            validate_final_only_conception(raw)
        except FinalOnlyLabelError as exc:
            reasons.append(exc.code)
    elif conception_count != 1:
        reasons.append(f"conception_count_{conception_count}")
    if "```" in raw:
        reasons.append("code_fence")

    think, submission, _had_think = strip_think(raw)
    # 这些词可能是生产元话语，也可能是合法叙事内容。只作为后置复核
    # 线索，不参与硬拒绝，也不触发自动修稿。
    review_flags = _production_meta_review_flags(raw)

    mode = str(commission.get("mode") or "novel")
    fmt = "novel" if mode == "novel" else "arc"
    if mode == "novel" and _ARC_MARKER_RE.search(submission):
        reasons.append("arc_marker_in_novel")
    if mode == "script":
        if find_parenthetical_actions(submission):
            reasons.append("parenthetical_action")
        if allowed_speakers is not None:
            allowed = {"旁白", "?"} | {
                str(name).strip() for name in allowed_speakers if str(name).strip()
            }
            for marker in _SPEAKER_RE.findall(submission):
                if marker not in allowed:
                    reasons.append(f"illegal_speaker:{marker}")
                    break

    measured = metrics.count_story_body_chars(submission, fmt)
    target = int(commission.get("target_chars") or 0)
    rel_err = abs(measured - target) / target if target else None
    length_reasons, minimum, over_allowed = audit_length(
        measured, target, window=window, min_chars=min_chars,
        allow_over_target=allow_over_target, label_recipe=label_recipe, policy=length_policy,
    )
    reasons.extend(length_reasons)

    try:
        visible = novel.clean_novel_visible_text(submission) if mode == "novel" else submission
    except Exception:  # noqa: BLE001 - 诊断失败不能掩盖其他硬门禁
        visible = _CONCEPTION_RE.sub("", submission)

    think_chars = len(re.sub(r"\s+", "", think))
    if label_recipe == "legacy" and think_chars > max_think_chars:
        reasons.append(f"think_too_long:{think_chars}>{max_think_chars}")

    diagnostics = {
        "think_chars": think_chars,
        "ngram_repeat": round(ngram_repeat_ratio(visible), 4),
        "duplicate_paragraph_ratio": round(duplicate_paragraph_ratio(visible), 4),
        "length_direction": (
            "over" if target and measured > target
            else "under" if target and measured < target
            else "exact" if target and measured == target
            else None
        ),
    }
    return {
        "id": commission["id"],
        "path": str(path),
        "measured_chars": measured,
        "target": target or None,
        "rel_err": round(rel_err, 4) if rel_err is not None else None,
        "verdict": "PASS" if not reasons else "REJECT",
        "reasons": reasons,
        "review_flags": review_flags,
        "diagnostics": diagnostics,
        "label_recipe": label_recipe,
        "length_policy": length_policy,
        "minimum_chars": minimum,
        "over_target_allowed": over_allowed,
    }


def audit_directory(
    candidate_dir: Path,
    commissions_path: Path,
    *,
    min_chars: int = 3000,
    window: float = 0.30,
    allow_over_target: bool = True,
    max_think_chars: int = 800,
    label_recipe: str = "legacy",
    allowed_speakers: set[str] | None = None,
    length_policy: str = FROZEN_WINDOW,
) -> list[dict]:
    """按委任 ID 审计目录；小说用 .md，剧本用 .arc。"""
    label_recipe = validate_label_recipe(label_recipe)
    verdicts = []
    for commission in load_commissions(commissions_path):
        suffix = ".md" if commission.get("mode") == "novel" else ".arc"
        path = candidate_dir / f"{commission['id']}{suffix}"
        verdicts.append(
            audit_candidate(
                path,
                commission,
                min_chars=min_chars,
                window=window,
                allow_over_target=allow_over_target,
                max_think_chars=max_think_chars,
                label_recipe=label_recipe,
                allowed_speakers=allowed_speakers,
                length_policy=length_policy,
            )
        )
    return verdicts


def main() -> None:
    parser = argparse.ArgumentParser(description="审计文学 Agent 生成的原始正文候选")
    parser.add_argument("candidate_dir", type=Path)
    parser.add_argument("--commissions", type=Path, required=True)
    parser.add_argument("--min-chars", type=int, default=3000)
    parser.add_argument("--window", type=float, default=0.30)
    parser.add_argument("--reject-over-target", action="store_true")
    parser.add_argument("--max-think-chars", type=int, default=800)
    parser.add_argument("--label-recipe", choices=LABEL_RECIPES, default="legacy")
    parser.add_argument("--length-policy", choices=LENGTH_POLICIES, default=FROZEN_WINDOW)
    parser.add_argument(
        "--allowed-speaker",
        action="append",
        default=None,
        help="剧本模式可用的项目角色正式名；可重复传入。旁白与 ? 由审计器自动加入。",
    )
    parser.add_argument("-o", "--out", type=Path)
    args = parser.parse_args()

    if args.min_chars <= 0:
        parser.error("--min-chars 必须为正整数")
    if args.window < 0:
        parser.error("--window 不能为负数")

    verdicts = audit_directory(
        args.candidate_dir,
        args.commissions,
        min_chars=args.min_chars,
        window=args.window,
        allow_over_target=not args.reject_over_target,
        max_think_chars=args.max_think_chars,
        label_recipe=args.label_recipe,
        allowed_speakers=set(args.allowed_speaker) if args.allowed_speaker is not None else None,
        length_policy=args.length_policy,
    )
    for verdict in verdicts:
        reasons = "; ".join(verdict["reasons"])
        review_flags = "; ".join(
            str(flag.get("term") or "")
            for flag in (verdict.get("review_flags") or [])
        )
        print(
            f"[{verdict['verdict']}] {verdict['id']} "
            f"measured={verdict['measured_chars']} target={verdict['target']} "
            f"err={verdict['rel_err']} {reasons}"
            + (f" review_flags={review_flags}" if review_flags else "")
        )

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            "\n".join(json.dumps(row, ensure_ascii=False) for row in verdicts) + "\n",
            encoding="utf-8",
        )

    passed = sum(row["verdict"] == "PASS" for row in verdicts)
    print(f"\n原稿审计汇总：{passed}/{len(verdicts)} 通过")
    raise SystemExit(0 if passed == len(verdicts) else 1)


if __name__ == "__main__":
    main()
