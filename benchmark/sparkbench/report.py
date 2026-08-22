"""报告生成：机器可读 results.jsonl + 中文摘要 summary.md + 人工评审抽样。"""

from __future__ import annotations

import json
import statistics
from pathlib import Path


def _fmt_pct(x: float | None) -> str:
    return f"{x * 100:.1f}%" if x is not None else "-"


def write_summary(out_dir: Path, results: list[dict], run_id: str,
                  client_args: dict, sample_ids: set[str]) -> None:
    valid = [r for r in results if "request_error" not in ",".join(r.get("failures", []))]
    censored = [r for r in valid if r.get("truncated")]
    measurable = [r for r in valid if not r.get("truncated")]
    novel = [r for r in measurable if r["mode"] == "novel"]
    script = [r for r in measurable if r["mode"] == "script"]

    def agg(rows: list[dict]) -> dict:
        if not rows:
            return {}
        errs = [r["rel_error"] for r in rows if r["rel_error"] is not None]
        return {
            "n": len(rows),
            "hard_pass_rate": sum(1 for r in rows if r["hard_pass"]) / len(rows),
            "hit_15": sum(1 for r in rows if r["hit_15"]) / len(rows),
            "hit_10": sum(1 for r in rows if r["hit_10"]) / len(rows),
            "median_rel_error": statistics.median(errs) if errs else None,
            "over": sum(1 for r in rows if r["direction"] == "over"),
            "under": sum(1 for r in rows if r["direction"] == "under"),
        }

    a_all, a_novel, a_script = agg(measurable), agg(novel), agg(script)

    lines = [
        f"# {run_id} · length_smoke 摘要",
        "",
        f"- 任务数：{len(results)}（小说 12 / 剧本 12）",
        f"- 请求失败：{len(results) - len(valid)}",
        f"- 基础设施截断（infrastructure_censored，不计入长度均值）：{len(censored)}",
        f"- 采样参数：temperature={client_args.get('temperature')} top_p={client_args.get('top_p')} "
        f"max_tokens={client_args.get('max_tokens')} seed={client_args.get('seed')}",
        "",
        "## 汇总指标（剔除截断样本）",
        "",
        "| 分组 | n | 硬门禁通过率 | Hit@15% | Hit@10% | 中位相对误差 | 过长/过短 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, a in (("全部", a_all), ("小说(chars)", a_novel), ("剧本(units)", a_script)):
        if not a:
            continue
        lines.append(
            f"| {name} | {a['n']} | {_fmt_pct(a['hard_pass_rate'])} | {_fmt_pct(a['hit_15'])} "
            f"| {_fmt_pct(a['hit_10'])} | {_fmt_pct(a['median_rel_error'])} "
            f"| {a['over']}/{a['under']} |"
        )

    lines += [
        "",
        "## think 诊断",
        "",
        f"- thinking 缺失题数：{sum(1 for r in valid if not r.get('had_think'))}",
        f"- think/正文字符比中位数：{statistics.median([r['think_body_ratio'] for r in measurable if r.get('think_body_ratio') is not None]) or '-'}",
        "",
        "## 逐题明细",
        "",
        "| task | mode | kind | target | actual | rel_err | Hit@15 | hard | failures |",
        "|---|---|---|---:|---:|---:|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r['task_id']} | {r.get('mode')} | {r.get('kind')} | {r.get('target')} | "
            f"{r.get('actual')} | {r.get('rel_error')} | {'✓' if r.get('hit_15') else '✗'} | "
            f"{'✓' if r.get('hard_pass') else '✗'} | {','.join(r.get('failures', [])) or '-'} |"
        )
    lines += ["", f"人工评审抽样：{', '.join(sorted(sample_ids)) or '-'}（见 human_review/）", ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def write_human_review(out_dir: Path, tasks: list[dict], sample_ids: set[str]) -> None:
    """随机抽样导出：完整 think + 正文 + 任务参数，供负责人盲评文学质量。"""
    import re

    from .validators import strip_think

    review_dir = out_dir / "human_review"
    review_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "raw"
    for task in tasks:
        if task["task_id"] not in sample_ids:
            continue
        raw_path = raw_dir / f"{task['task_id']}.json"
        if not raw_path.is_file():
            continue
        resp = json.loads(raw_path.read_text(encoding="utf-8"))["response"]
        think, submission, _ = strip_think(resp["content"])
        body = re.sub(r"<conception>[\s\S]*?</conception>", "", submission).strip()
        md = [
            f"# {task['task_id']} · 人工评审",
            "",
            f"- 模式：{'小说' if task['workspace_mode'] == 'novel' else '剧本'}"
            f"｜目标：{task['length_spec']['kind']} = "
            f"{task['length_spec']['validator_target']} {task['length_spec']['validator_unit']}",
            f"- 场景任务：{task['guidance']}",
            "",
            "## 模型思考链（评审参考，不作为正文）",
            "",
            think or "（无）",
            "",
            "## 正文",
            "",
            body,
        ]
        (review_dir / f"{task['task_id']}.md").write_text("\n".join(md), encoding="utf-8")
