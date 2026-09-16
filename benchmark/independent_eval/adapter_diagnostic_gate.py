"""为首轮 adapter 两题诊断生成冻结子集、判定结果并校验云端输入。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


FORMAT_VERSION = "sparkpen-adapter-diagnostic-v1"
MECHANICAL_REPEAT_THRESHOLD = 0.5

BENCH_ROOT = Path(__file__).resolve().parents[1]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON 顶层必须是对象：{path}")
    return value


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError(f"JSONL 第 {line_number} 行不是对象：{path}")
        rows.append(value)
    return rows


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows)
    path.write_text(payload, encoding="utf-8")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _sha256_tree(path: Path) -> str:
    if not path.is_dir():
        raise FileNotFoundError(f"adapter 目录不存在：{path}")
    digest = hashlib.sha256()
    files = sorted(
        (item for item in path.rglob("*") if item.is_file()),
        key=lambda item: item.relative_to(path).as_posix(),
    )
    if not files:
        raise ValueError(f"adapter 目录为空：{path}")
    for item in files:
        relative = item.relative_to(path).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        digest.update(bytes.fromhex(_sha256_file(item)))
    return digest.hexdigest()


def _model_identity(model: Path) -> dict[str, Any]:
    if not model.is_dir():
        raise FileNotFoundError(f"模型目录不存在：{model}")
    config_path = model / "config.json"
    if not config_path.is_file():
        raise FileNotFoundError(f"模型缺少 config.json：{model}")
    config = _read_json(config_path)
    identity: dict[str, Any] = {
        "model_type": config.get("model_type"),
        "config_sha256": _sha256_file(config_path),
    }
    for filename in ("model.safetensors.index.json", "tokenizer_config.json"):
        candidate = model / filename
        identity[f"{filename}_sha256"] = _sha256_file(candidate) if candidate.is_file() else None
    weight_files = sorted(
        item.name
        for item in model.iterdir()
        if item.is_file() and item.suffix in {".safetensors", ".bin"}
    )
    identity["weight_files"] = weight_files
    return identity


def _resolve_report_path(report_path: Path, value: Any) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        return None
    path = Path(value)
    return path if path.is_absolute() else report_path.parent / path


def _find_task_for_report(task_source: Path | None, task_id: str) -> dict[str, Any] | None:
    """只从调用方显式提供的公开 dev 源读取任务，拒绝由报告路径隐式选集。"""

    if task_source is None or not task_source.is_file():
        return None
    if any(part.lower() == "blind" for part in task_source.parts) or task_source.name.lower() == "blind.jsonl":
        raise ValueError(f"诊断任务源疑似 blind，拒绝读取：{task_source}")
    rows = _read_jsonl(task_source)
    matches = [row for row in rows if str(row.get("task_id") or row.get("id")) == task_id]
    if len(matches) != 1:
        raise ValueError(f"评测任务文件中 {task_id} 必须唯一匹配，实际 {len(matches)} 条")
    task = matches[0]
    split = str(task.get("split") or "")
    if split != "independent_eval_v1_dev":
        raise ValueError(f"adapter 诊断只允许公开 dev，实际 split={split!r}")
    return task


def _generation_row(report_path: Path, report: dict[str, Any], task_id: str) -> dict[str, Any] | None:
    generation = report.get("generation")
    if not isinstance(generation, dict):
        return None
    path = _resolve_report_path(report_path, generation.get("generations_path"))
    if path is None or not path.is_file():
        return None
    rows = _read_jsonl(path)
    matches = [row for row in rows if str(row.get("task_id")) == task_id]
    if len(matches) != 1:
        raise ValueError(f"原始生成文件中 {task_id} 必须唯一匹配，实际 {len(matches)} 条")
    return matches[0]


def _mechanical_loop(ngram_repeat: Any, dup_para_ratio: Any) -> bool | None:
    values = []
    for value in (ngram_repeat, dup_para_ratio):
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            values.append(float(value))
    if not values:
        return None
    return any(value >= MECHANICAL_REPEAT_THRESHOLD for value in values)


def _diagnostic_metrics(
    report_path: Path,
    report: dict[str, Any],
    task_id: str,
    summary_row: dict[str, Any],
    task_source: Path | None,
) -> dict[str, Any]:
    """从现有正文验证器提取字符、重复和截断证据，不复制其算法。"""

    direct_keys = {"actual_chars", "ngram_repeat", "dup_para_ratio"}
    if direct_keys.issubset(summary_row):
        metrics = {
            "status": "PASS",
            "source": "eval_report_generation_results",
            "actual_chars": summary_row.get("actual_chars"),
            "body_chars": summary_row.get("body_chars", summary_row.get("actual_chars")),
            "ngram_repeat": summary_row.get("ngram_repeat"),
            "dup_para_ratio": summary_row.get("dup_para_ratio"),
            "hard_pass": summary_row.get("hard_pass"),
            "validator_failures": summary_row.get("validator_failures", []),
            "truncated": bool(summary_row.get("truncated", summary_row.get("generation_limit_hit"))),
        }
        metrics["mechanical_loop"] = _mechanical_loop(metrics["ngram_repeat"], metrics["dup_para_ratio"])
        return metrics

    try:
        task = _find_task_for_report(task_source, task_id)
        raw = _generation_row(report_path, report, task_id)
        if task is None or raw is None or not isinstance(raw.get("content"), str):
            return {"status": "NOT_AVAILABLE", "reason": "eval_data 或 raw generation 缺失"}
        from sparkbench.validators import validate_output

        validated = validate_output(
            task,
            raw["content"],
            {"completion_tokens": raw.get("completion_tokens")},
            raw.get("finish_reason"),
        )
        metrics = {
            "status": "PASS",
            "source": "sparkbench.validators.validate_output",
            "actual_chars": validated.get("actual"),
            "body_chars": validated.get("body_chars"),
            "ngram_repeat": validated.get("ngram_repeat"),
            "dup_para_ratio": validated.get("dup_para_ratio"),
            "hard_pass": validated.get("hard_pass"),
            "validator_failures": validated.get("failures", []),
            "truncated": bool(validated.get("truncated")),
        }
        metrics["mechanical_loop"] = _mechanical_loop(metrics["ngram_repeat"], metrics["dup_para_ratio"])
        return metrics
    except Exception as exc:  # 保留评测报告，并让调用方决定是否继续
        return {
            "status": "ERROR",
            "reason": f"{type(exc).__name__}: {exc}",
        }


def select_task(source: Path, task_id: str, output: Path) -> dict[str, Any]:
    if "blind" in task_id.lower():
        raise ValueError(f"诊断不得选择 blind 任务：{task_id}")
    matches = [row for row in _read_jsonl(source) if str(row.get("task_id") or row.get("id")) == task_id]
    if len(matches) != 1:
        raise ValueError(f"任务 {task_id} 必须唯一匹配，实际 {len(matches)} 条")
    _write_jsonl(output, matches)
    return {
        "status": "PASS",
        "task_id": task_id,
        "source": str(source.resolve()),
        "source_sha256": _sha256_file(source),
        "output": str(output.resolve()),
        "output_sha256": _sha256_file(output),
    }


def evaluate_gate(
    report_path: Path,
    task_id: str,
    phase: str,
    decision_path: Path,
    model: Path,
    adapter: Path,
    task_source: Path | None = None,
    *,
    allow_cloud_merge: bool = True,
) -> dict[str, Any]:
    report = _read_json(report_path)
    if report.get("status") != "PASS":
        raise ValueError(f"HF 评测报告未通过：{report.get('status')}")
    generation = report.get("generation")
    if not isinstance(generation, dict):
        raise ValueError("HF 评测报告缺少 generation")
    results = generation.get("results")
    if not isinstance(results, list) or len(results) != 1 or not isinstance(results[0], dict):
        raise ValueError("HF 哨兵报告必须且只能包含一条结果")
    row = results[0]
    if str(row.get("task_id")) != task_id:
        raise ValueError(f"HF 哨兵任务不一致：期望 {task_id}，实际 {row.get('task_id')}")
    if phase not in {"loop", "positive"}:
        raise ValueError(f"未知诊断阶段：{phase}")

    limit_hit = bool(row.get("generation_limit_hit"))
    eos_found = bool(row.get("eos_token_found"))
    metrics = _diagnostic_metrics(report_path, report, task_id, row, task_source)
    if limit_hit:
        status = "STOP_TRAINING_PATH_REPRODUCED" if phase == "loop" else "STOP_POSITIVE_CONTROL_FAILED"
        reason = "HF INT8 + adapter 在哨兵预算内触及生成上限，部署转换前已复现终止故障。"
    elif not eos_found:
        status = "STOP_AMBIGUOUS_TERMINATION"
        reason = "HF INT8 + adapter 未触顶但没有观察到 EOS；结果不足以授权后续付费归因。"
    elif phase == "loop":
        status = "PROCEED_POSITIVE_CONTROL"
        reason = "已知循环题在短预算内自然 EOS，继续本地正对照。"
    elif allow_cloud_merge:
        status = "PROCEED_CLOUD_MERGE"
        reason = "两类本地哨兵均可自然终止，部署转换仍是竞争解释，可进入云端 BF16 merge。"
    else:
        status = "PASS_LOCAL_POSITIVE_CONTROL"
        reason = "本地正对照自然 EOS；本次仅作 checkpoint 诊断，不授权云端 merge。"

    decision = {
        "format_version": FORMAT_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "phase": phase,
        "cloud_merge_authorized": status == "PROCEED_CLOUD_MERGE",
        "reason": reason,
        "task": {
            "task_id": task_id,
            "completion_tokens": row.get("completion_tokens"),
            "requested_max_new_tokens": row.get("requested_max_new_tokens"),
            "effective_max_new_tokens": row.get("effective_max_new_tokens"),
            "generation_limit_hit": limit_hit,
            "eos_token_found": eos_found,
            "finish_reason": row.get("finish_reason"),
            "actual_chars": metrics.get("actual_chars"),
            "body_chars": metrics.get("body_chars"),
            "ngram_repeat": metrics.get("ngram_repeat"),
            "dup_para_ratio": metrics.get("dup_para_ratio"),
            "mechanical_loop": metrics.get("mechanical_loop"),
            "truncated": bool(metrics.get("truncated", limit_hit)),
            "diagnostic_metrics": metrics,
        },
        "evidence": {
            "eval_report": str(report_path.resolve()),
            "eval_report_sha256": _sha256_file(report_path),
            "adapter_tree_sha256": _sha256_tree(adapter),
            "model_identity": _model_identity(model),
        },
        "performance": {
            "wall_time_seconds": report.get("elapsed_seconds"),
            "generation_elapsed_seconds": generation.get("elapsed_seconds"),
            "round_peak_memory": generation.get("round_peak_memory"),
            "peak_allocated_request": generation.get("peak_allocated_request"),
            "peak_reserved_request": generation.get("peak_reserved_request"),
            "memory_after_base_load": report.get("memory_after_base_load"),
            "memory_after_adapter_load": report.get("memory_after_adapter_load"),
            "final_memory": report.get("final_memory"),
        },
    }
    generations_path = _resolve_report_path(report_path, generation.get("generations_path"))
    if generations_path is not None and generations_path.is_file():
        decision["evidence"]["generations"] = {
            "path": str(generations_path.resolve()),
            "sha256": _sha256_file(generations_path),
        }
    run_config_path = report_path.parent / "run_config.json"
    if run_config_path.is_file():
        decision["evidence"]["run_config"] = {
            "path": str(run_config_path.resolve()),
            "sha256": _sha256_file(run_config_path),
        }
    _write_json(decision_path, decision)
    return decision


def verify_cloud_input(decision_path: Path, model: Path, adapter: Path) -> dict[str, Any]:
    decision = _read_json(decision_path)
    if decision.get("format_version") != FORMAT_VERSION:
        raise ValueError(f"诊断决定版本不兼容：{decision.get('format_version')}")
    if (
        decision.get("status") != "PROCEED_CLOUD_MERGE"
        or decision.get("phase") != "positive"
        or decision.get("cloud_merge_authorized") is not True
    ):
        raise ValueError(f"本地诊断未授权云端 merge：{decision.get('status')}")
    evidence = decision.get("evidence")
    if not isinstance(evidence, dict):
        raise ValueError("诊断决定缺少 evidence")
    actual_adapter = _sha256_tree(adapter)
    if evidence.get("adapter_tree_sha256") != actual_adapter:
        raise ValueError("云端 adapter 与本地诊断使用的 adapter 指纹不一致")
    actual_model = _model_identity(model)
    if evidence.get("model_identity") != actual_model:
        raise ValueError("云端模型 checkpoint 身份与本地诊断不一致")
    return {
        "status": "PASS",
        "decision": str(decision_path.resolve()),
        "adapter_tree_sha256": actual_adapter,
        "model_identity": actual_model,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SparkPen adapter 两题诊断门")
    sub = parser.add_subparsers(dest="command", required=True)

    select = sub.add_parser("select", help="从冻结 dev 选择一条非 blind 哨兵")
    select.add_argument("--source", type=Path, required=True)
    select.add_argument("--task-id", required=True)
    select.add_argument("--output", type=Path, required=True)

    gate = sub.add_parser("gate", help="判定单题 HF adapter 报告")
    gate.add_argument("--report", type=Path, required=True)
    gate.add_argument("--task-id", required=True)
    gate.add_argument("--phase", choices=("loop", "positive"), required=True)
    gate.add_argument("--decision", type=Path, required=True)
    gate.add_argument("--model", type=Path, required=True)
    gate.add_argument("--adapter", type=Path, required=True)
    gate.add_argument("--tasks", type=Path, default=None, help="公开 dev 任务源；不提供则不计算正文诊断指标")
    gate.add_argument("--local-only", action="store_true", help="只生成本地诊断结论，禁止授权云端 merge")

    verify = sub.add_parser("verify-cloud-input", help="校验本地决定和云端模型/adapter 身份")
    verify.add_argument("--decision", type=Path, required=True)
    verify.add_argument("--model", type=Path, required=True)
    verify.add_argument("--adapter", type=Path, required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.command == "select":
        result = select_task(args.source, args.task_id, args.output)
    elif args.command == "gate":
        result = evaluate_gate(
            args.report,
            args.task_id,
            args.phase,
            args.decision,
            args.model,
            args.adapter,
            args.tasks,
            allow_cloud_merge=not args.local_only,
        )
    else:
        result = verify_cloud_input(args.decision, args.model, args.adapter)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
