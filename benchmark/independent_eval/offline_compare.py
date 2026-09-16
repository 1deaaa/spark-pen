"""对 formal runner 的 baseline/SFT 原始生成做离线确定性评分和对比。"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve()
BENCH_ROOT = HERE.parents[1]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))


FORMAT_FAILURE_PREFIXES = (
    "conception_count",
    "markup_tag_",
    "code_fence",
    "arc_parse_",
    "illegal_speaker",
    "parenthetical_action",
    "choice_tag_",
    "opt_tag_",
    "leading_meta_talk",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_generation_input(path: Path) -> str:
    """对单个 JSONL 或 run_eval 的配置与 raw 目录生成稳定指纹。"""

    if path.is_file():
        return sha256_file(path)
    if not path.is_dir():
        raise RuntimeError(f"生成输入不存在：{path}")
    files = [path / "run_config.json", *sorted((path / "raw").glob("*.json"))]
    if any(not item.is_file() for item in files) or len(files) == 1:
        raise RuntimeError(f"run_eval 目录不完整，无法生成指纹：{path}")
    digest = hashlib.sha256()
    for item in files:
        relative = item.relative_to(path).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(4, "big"))
        digest.update(relative)
        digest.update(bytes.fromhex(sha256_file(item)))
    return digest.hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise RuntimeError(f"生成文件不存在（生成异常）：{path}")
    rows: list[dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line_no, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError(f"第 {line_no} 行不是 JSON 对象")
                rows.append(value)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError(f"生成文件不可读（生成异常）：{path}: {exc}") from exc
    return rows


def load_tasks(path: Path) -> dict[str, dict[str, Any]]:
    tasks = load_jsonl(path)
    result: dict[str, dict[str, Any]] = {}
    for task in tasks:
        task_id = str(task.get("task_id") or "")
        if not task_id or task_id in result:
            raise RuntimeError(f"冻结任务 task_id 缺失或重复（输入漂移）：{task_id!r}")
        result[task_id] = task
    if not result:
        raise RuntimeError("冻结任务为空（输入漂移）")
    return result


def load_eval_manifest(path: Path | None, tasks_path: Path) -> dict[str, Any] | None:
    if path is None:
        return None
    if not path.is_file():
        raise RuntimeError(f"评测输入 manifest 不存在（输入漂移）：{path}")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"评测输入 manifest 不可读（输入漂移）：{path}: {exc}") from exc
    actual = sha256_file(tasks_path)
    if manifest.get("status") == "FROZEN" and manifest.get("immutable") is True:
        expected = manifest.get("tasks_sha256")
    elif manifest.get("status") == "frozen_task_definitions_only":
        split = tasks_path.stem
        expected = ((manifest.get("generated_files") or {}).get(split) or {}).get("sha256")
        if not expected:
            raise RuntimeError(f"评测输入 manifest 不含 {split} 冻结 hash：{path}")
    else:
        raise RuntimeError(f"评测输入 manifest 不是已知冻结状态：{path}")
    if expected != actual:
        raise RuntimeError(f"评测输入 hash 漂移：{actual} != {expected}")
    return manifest


def load_generation_rows(path: Path) -> list[dict[str, Any]]:
    """读取 formal 生成 JSONL，或规范化 ``run_eval`` 的运行目录。"""

    if path.is_file():
        return load_jsonl(path)
    if not path.is_dir():
        raise RuntimeError(f"生成文件或 run_eval 目录不存在（生成异常）：{path}")

    config_path = path / "run_config.json"
    raw_dir = path / "raw"
    if not config_path.is_file() or not raw_dir.is_dir():
        raise RuntimeError(f"目录不是完整 run_eval 产物：{path}")
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"run_eval 配置不可读：{config_path}: {exc}") from exc
    max_tokens = int(config.get("max_tokens") or 0)
    if max_tokens <= 0:
        raise RuntimeError(f"run_eval max_tokens 无效：{config_path}")

    rows: list[dict[str, Any]] = []
    for raw_path in sorted(raw_dir.glob("*.json")):
        try:
            raw = json.loads(raw_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"run_eval raw 不可读：{raw_path}: {exc}") from exc
        response = raw.get("response") or {}
        usage = response.get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens") or 0)
        completion_tokens = int(usage.get("completion_tokens") or 0)
        finish_reason = response.get("finish_reason")
        rows.append(
            {
                "task_id": raw.get("task_id"),
                "content": response.get("content"),
                "finish_reason": finish_reason,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "prompt_plus_completion_tokens": prompt_tokens + completion_tokens,
                "effective_max_new_tokens": max_tokens,
                "generation_limit_hit": finish_reason == "length",
            }
        )
    if not rows:
        raise RuntimeError(f"run_eval raw 目录为空：{raw_dir}")
    return rows


def _validate_generation_metadata(row: dict[str, Any], task: dict[str, Any], max_seq_length: int) -> None:
    task_id = str(task["task_id"])
    if str(row.get("task_id") or "") != task_id:
        raise RuntimeError(f"生成 task_id 不匹配（生成异常）：{task_id}")
    if not isinstance(row.get("content"), str):
        raise RuntimeError(f"生成 content 不是字符串（生成异常）：{task_id}")
    finish_reason = row.get("finish_reason")
    if finish_reason not in {"stop", "length"}:
        raise RuntimeError(f"finish_reason 无效（生成异常）：{task_id}: {finish_reason!r}")
    numeric_fields = ("prompt_tokens", "completion_tokens", "prompt_plus_completion_tokens")
    for field in numeric_fields:
        value = row.get(field)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise RuntimeError(f"生成 {field} 无效（生成异常）：{task_id}: {value!r}")
    if row["prompt_plus_completion_tokens"] != row["prompt_tokens"] + row["completion_tokens"]:
        raise RuntimeError(f"生成 token 总数不一致（生成异常）：{task_id}")
    if row["prompt_plus_completion_tokens"] > max_seq_length:
        raise RuntimeError(f"生成超出 max_seq_length（生成异常）：{task_id}")
    effective = row.get("effective_max_new_tokens")
    if not isinstance(effective, int) or isinstance(effective, bool) or effective < 0:
        raise RuntimeError(f"effective_max_new_tokens 无效（生成异常）：{task_id}")
    if row["completion_tokens"] > effective:
        raise RuntimeError(f"生成超过有效上限（生成异常）：{task_id}")
    if bool(row.get("generation_limit_hit")) != (finish_reason == "length"):
        raise RuntimeError(f"生成上限标记与 finish_reason 不一致（生成异常）：{task_id}")


def _format_failure(failure: str) -> bool:
    return str(failure).startswith(FORMAT_FAILURE_PREFIXES)


def _score_side(tasks: dict[str, dict[str, Any]], path: Path, side: str, max_seq_length: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from sparkbench.validators import validate_output

    rows = load_generation_rows(path)
    by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        task_id = str(row.get("task_id") or "")
        if task_id in by_id:
            raise RuntimeError(f"{side} 生成 task_id 重复（生成异常）：{task_id}")
        if task_id not in tasks:
            raise RuntimeError(f"{side} 生成出现未知 task_id（生成异常）：{task_id}")
        _validate_generation_metadata(row, tasks[task_id], max_seq_length)
        by_id[task_id] = row
    missing = sorted(set(tasks) - set(by_id))
    extra = sorted(set(by_id) - set(tasks))
    if missing or extra:
        raise RuntimeError(f"{side} 生成覆盖不完整（生成异常）：missing={missing}, extra={extra}")

    scored: list[dict[str, Any]] = []
    for task_id in tasks:
        task = tasks[task_id]
        row = by_id[task_id]
        result = validate_output(
            task,
            row["content"],
            {"completion_tokens": row["completion_tokens"]},
            row["finish_reason"],
        )
        format_failures = [failure for failure in result["failures"] if _format_failure(failure)]
        target = int(task["length_spec"]["validator_target"])
        length_fit = (
            not result["truncated"]
            and result["rel_error"] is not None
            and result["rel_error"] <= 0.30
        )
        scored.append(
            {
                "task_id": task_id,
                "side": side,
                "split": str(task["split"]).removeprefix("independent_eval_v1_"),
                "project_id": str(task.get("project_id") or task.get("project_seed_id") or ""),
                "mode": task["workspace_mode"],
                "target": target,
                "format_pass": not format_failures,
                "format_failures": format_failures,
                "length_fit_30": length_fit,
                "hard_pass": bool(result["hard_pass"]),
                "failures": result["failures"],
                "diagnostics": result["diagnostics"],
                "actual": result["actual"],
                "rel_error": result["rel_error"],
                "body_chars": result["body_chars"],
                "ngram_repeat": result["ngram_repeat"],
                "dup_para_ratio": result["dup_para_ratio"],
                "completion_tokens": result["completion_tokens"],
                "finish_reason": result["finish_reason"],
                "truncated": result["truncated"],
                "generation_limit_hit": bool(row["generation_limit_hit"]),
                "prompt_tokens": row["prompt_tokens"],
                "effective_max_new_tokens": row["effective_max_new_tokens"],
            }
        )
    return scored, summarize(scored)


def _group_key(row: dict[str, Any]) -> str:
    return f"{row['split']}|{row['mode']}|{row['target']}"


def _aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "count": len(rows),
        "hard_pass": sum(bool(row["hard_pass"]) for row in rows),
        "format_pass": sum(bool(row["format_pass"]) for row in rows),
        "length_fit_30": sum(bool(row["length_fit_30"]) for row in rows),
        "truncated": sum(bool(row["truncated"]) for row in rows),
        "generation_limit_hit": sum(bool(row["generation_limit_hit"]) for row in rows),
        "failure_counts": dict(sorted(Counter(failure for row in rows for failure in row["failures"]).items())),
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = _group_key(row)
        groups.setdefault(key, []).append(row)
    return {
        "task_count": len(rows),
        "hard_pass": sum(bool(row["hard_pass"]) for row in rows),
        "hard_fail": sum(not bool(row["hard_pass"]) for row in rows),
        "format_pass": sum(bool(row["format_pass"]) for row in rows),
        "length_fit_30": sum(bool(row["length_fit_30"]) for row in rows),
        "truncated": sum(bool(row["truncated"]) for row in rows),
        "by_split": {key: _aggregate([row for row in rows if row["split"] == key]) for key in ("dev", "blind")},
        "by_mode": {key: _aggregate([row for row in rows if row["mode"] == key]) for key in ("novel", "script")},
        "by_length": {
            str(key): _aggregate([row for row in rows if row["target"] == key])
            for key in sorted({int(row["target"]) for row in rows})
        },
        "by_split_mode_length": {key: _aggregate(value) for key, value in sorted(groups.items())},
        "failure_counts": dict(sorted(Counter(failure for row in rows for failure in row["failures"]).items())),
    }


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 2 or len(xs) != len(ys):
        return None
    x_mean = sum(xs) / len(xs)
    y_mean = sum(ys) / len(ys)
    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys, strict=True))
    denominator = math.sqrt(
        sum((x - x_mean) ** 2 for x in xs) * sum((y - y_mean) ** 2 for y in ys)
    )
    return round(numerator / denominator, 6) if denominator else None


def _length_control_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    complete = [row for row in rows if not row["truncated"]]
    actual_by_target: dict[str, list[int]] = {}
    for row in complete:
        actual_by_target.setdefault(str(row["target"]), []).append(int(row["actual"]))
    projects: dict[str, list[dict[str, Any]]] = {}
    for row in complete:
        projects.setdefault(str(row["project_id"]), []).append(row)
    monotonic_pairs = []
    for project_id, project_rows in sorted(projects.items()):
        ordered = sorted(project_rows, key=lambda item: int(item["target"]))
        if len(ordered) != 2:
            continue
        monotonic_pairs.append(
            {
                "project_id": project_id,
                "low_target": ordered[0]["target"],
                "low_actual": ordered[0]["actual"],
                "high_target": ordered[1]["target"],
                "high_actual": ordered[1]["actual"],
                "pass": int(ordered[1]["actual"]) > int(ordered[0]["actual"]),
            }
        )
    targets = [float(row["target"]) for row in complete]
    actuals = [float(row["actual"]) for row in complete]
    rel_errors = [float(row["rel_error"]) for row in complete if row["rel_error"] is not None]
    return {
        "complete_count": len(complete),
        "mape": round(sum(rel_errors) / len(rel_errors), 6) if rel_errors else None,
        "target_actual_pearson": _pearson(targets, actuals),
        "under": sum(int(row["actual"]) < int(row["target"]) for row in complete),
        "over": sum(int(row["actual"]) > int(row["target"]) for row in complete),
        "exact": sum(int(row["actual"]) == int(row["target"]) for row in complete),
        "actual_by_target": {
            target: {
                "count": len(values),
                "mean": round(sum(values) / len(values), 2),
                "values": values,
            }
            for target, values in sorted(actual_by_target.items(), key=lambda item: int(item[0]))
        },
        "monotonic_pairs_pass": sum(bool(row["pass"]) for row in monotonic_pairs),
        "monotonic_pairs_total": len(monotonic_pairs),
        "monotonic_pairs": monotonic_pairs,
    }


def score_generations(
    tasks_path: Path,
    generations_path: Path,
    output: Path,
    *,
    eval_manifest: Path | None = None,
    max_seq_length: int = 65_536,
) -> dict[str, Any]:
    """只评分一个 checkpoint，不要求在付费云端重复 baseline。"""

    tasks_path = tasks_path.resolve()
    generations_path = generations_path.resolve()
    output = output.resolve()
    if max_seq_length <= 0:
        raise ValueError("max_seq_length 必须为正")
    manifest = load_eval_manifest(eval_manifest.resolve() if eval_manifest else None, tasks_path)
    tasks = load_tasks(tasks_path)
    rows, summary = _score_side(tasks, generations_path, "sft", max_seq_length)
    complete = [row for row in rows if not row["truncated"]]
    usable = [row for row in rows if row["hard_pass"] and row["length_fit_30"] and not row["truncated"]]
    scripts = [row for row in rows if row["mode"] == "script"]
    novels = [row for row in rows if row["mode"] == "novel"]
    repetition_values = {
        "ngram_repeat": [float(row.get("ngram_repeat") or 0.0) for row in rows],
        "dup_para_ratio": [float(row.get("dup_para_ratio") or 0.0) for row in rows],
    }
    payload = {
        "schema_version": "sparkpen-independent-checkpoint-score-v1",
        "status": "PASS",
        "tasks_path": str(tasks_path),
        "tasks_sha256": sha256_file(tasks_path),
        "eval_manifest": str(eval_manifest.resolve()) if eval_manifest else None,
        "eval_manifest_sha256": sha256_file(eval_manifest.resolve()) if eval_manifest else None,
        "generations_path": str(generations_path),
        "generations_sha256": sha256_generation_input(generations_path),
        "max_seq_length": max_seq_length,
        "summary": {
            **summary,
            "complete": len(complete),
            "natural_eos": len(complete),
            "generation_limit_hit": len(rows) - len(complete),
            "usable": len(usable),
            "strict_arc": sum(bool(row["format_pass"]) for row in scripts),
            "strict_arc_total": len(scripts),
            "novel_format": sum(bool(row["format_pass"]) for row in novels),
            "novel_format_total": len(novels),
        },
        "length_control": _length_control_summary(rows),
        "repetition_probe": {
            name: {
                "mean": round(sum(values) / len(values), 6) if values else None,
                "max": max(values, default=None),
                "over_0_5": sum(value > 0.5 for value in values),
            }
            for name, values in repetition_values.items()
        },
        "boundary_probe": {
            "multi_scene_title_leak": sum(
                any(str(failure).startswith("multi_scene_title_leak") for failure in row["failures"])
                for row in rows
            ),
            "possible_next_unit_header": sum(
                "possible_next_unit_header" in row["diagnostics"]
                for row in rows
            ),
            "human_review_required": True,
        },
        "rows": rows,
        "metric_notes": {
            "usable": "hard_pass AND natural EOS AND Hit@30%",
            "mape": "只对自然结束结果计算；触顶结果单列为 infrastructure_censored",
            "repetition_probe": "0.5 仅标记明显复读诊断，不作为文学质量硬门",
            "boundary_probe": "脚本只能发现显式多单元线索；语义完整性与越界仍需人工复核",
        },
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "score.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "scored.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
    )
    return payload


def compare(
    tasks_path: Path,
    baseline_path: Path,
    sft_path: Path,
    output: Path,
    *,
    eval_manifest: Path | None = None,
    max_seq_length: int = 65_536,
) -> dict[str, Any]:
    tasks_path = tasks_path.resolve()
    baseline_path = baseline_path.resolve()
    sft_path = sft_path.resolve()
    output = output.resolve()
    if max_seq_length <= 0:
        raise ValueError("max_seq_length 必须为正")
    manifest = load_eval_manifest(eval_manifest.resolve() if eval_manifest else None, tasks_path)
    tasks = load_tasks(tasks_path)
    baseline_rows, baseline_summary = _score_side(tasks, baseline_path, "baseline", max_seq_length)
    sft_rows, sft_summary = _score_side(tasks, sft_path, "sft", max_seq_length)
    baseline_by_id = {row["task_id"]: row for row in baseline_rows}
    sft_by_id = {row["task_id"]: row for row in sft_rows}
    task_comparison = []
    for task_id in tasks:
        base = baseline_by_id[task_id]
        sft = sft_by_id[task_id]
        task_comparison.append(
            {
                "task_id": task_id,
                "split": base["split"],
                "mode": base["mode"],
                "target": base["target"],
                "baseline_hard_pass": base["hard_pass"],
                "sft_hard_pass": sft["hard_pass"],
                "hard_pass_delta": int(sft["hard_pass"]) - int(base["hard_pass"]),
                "baseline_format_pass": base["format_pass"],
                "sft_format_pass": sft["format_pass"],
                "baseline_length_fit_30": base["length_fit_30"],
                "sft_length_fit_30": sft["length_fit_30"],
                "baseline_finish_reason": base["finish_reason"],
                "sft_finish_reason": sft["finish_reason"],
            }
        )
    payload = {
        "schema_version": "sparkpen-independent-offline-comparison-v1",
        "status": "PASS",
        "tasks_path": str(tasks_path),
        "tasks_sha256": sha256_file(tasks_path),
        "eval_manifest": str(eval_manifest.resolve()) if eval_manifest else None,
        "eval_manifest_sha256": sha256_file(eval_manifest.resolve()) if eval_manifest else None,
        "baseline_path": str(baseline_path),
        "baseline_sha256": sha256_generation_input(baseline_path),
        "sft_path": str(sft_path),
        "sft_sha256": sha256_generation_input(sft_path),
        "max_seq_length": max_seq_length,
        "baseline": baseline_summary,
        "sft": sft_summary,
        "task_comparison": task_comparison,
        "hard_validator_failures_are_results": True,
        "human_literary_review_required": True,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "comparison.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "baseline_scored.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in baseline_rows), encoding="utf-8"
    )
    (output / "sft_scored.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in sft_rows), encoding="utf-8"
    )
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="离线评分并比较 formal runner 的 baseline/SFT 生成")
    parser.add_argument("--score-only", action="store_true", help="只评分 SFT checkpoint，不要求 baseline")
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--sft", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--eval-manifest", type=Path, default=None)
    parser.add_argument("--max-seq-length", type=int, default=65_536)
    args = parser.parse_args()
    if args.score_only:
        if args.baseline is not None:
            parser.error("--score-only 不接收 --baseline")
        result = score_generations(
            args.tasks,
            args.sft,
            args.output,
            eval_manifest=args.eval_manifest,
            max_seq_length=args.max_seq_length,
        )
    else:
        if args.baseline is None:
            parser.error("比较模式必须提供 --baseline")
        result = compare(
            args.tasks,
            args.baseline,
            args.sft,
            args.output,
            eval_manifest=args.eval_manifest,
            max_seq_length=args.max_seq_length,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
