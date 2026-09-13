"""对 formal runner 的 baseline/SFT 原始生成做离线确定性评分和对比。"""

from __future__ import annotations

import argparse
import hashlib
import json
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
    expected = manifest.get("tasks_sha256")
    if manifest.get("status") != "FROZEN" or manifest.get("immutable") is not True:
        raise RuntimeError(f"评测输入 manifest 不是不可变冻结状态：{path}")
    if expected != actual:
        raise RuntimeError(f"评测输入 hash 漂移：{actual} != {expected}")
    return manifest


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

    rows = load_jsonl(path)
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


def compare(
    tasks_path: Path,
    baseline_path: Path,
    sft_path: Path,
    output: Path,
    *,
    eval_manifest: Path | None = None,
    max_seq_length: int = 16384,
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
        "baseline_sha256": sha256_file(baseline_path),
        "sft_path": str(sft_path),
        "sft_sha256": sha256_file(sft_path),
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
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--sft", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--eval-manifest", type=Path, default=None)
    parser.add_argument("--max-seq-length", type=int, default=16384)
    args = parser.parse_args()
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
