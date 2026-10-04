"""运行已冻结的独立评测任务；不修改任务定义，不写入训练目录。"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path


HERE = Path(__file__).resolve()
BENCH_ROOT = HERE.parents[1]
PEN_ROOT = BENCH_ROOT.parent
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize_results(results: list[dict], run_role: str, split: str) -> dict:
    def is_request_error(row: dict) -> bool:
        return any(str(f).startswith("request_error:") for f in row.get("failures", []))

    def is_complete(row: dict) -> bool:
        return (not is_request_error(row) and not bool(row.get("truncated"))
                and row.get("stop_source") not in {"unknown", "loop_detected_abort", "cancelled", "request_error"})

    def is_length_fit(row: dict) -> bool:
        rel_error = row.get("rel_error")
        return is_complete(row) and isinstance(rel_error, (int, float)) and rel_error <= 0.30

    def is_usable(row: dict) -> bool:
        return bool(row.get("hard_pass")) and is_length_fit(row)

    def aggregate(rows: list[dict]) -> dict:
        return {
            "count": len(rows),
            "hard_pass": sum(bool(row.get("hard_pass")) for row in rows),
            "complete": sum(is_complete(row) for row in rows),
            "complete_hard_pass": sum(bool(row.get("hard_pass")) and is_complete(row) for row in rows),
            "length_fit_30": sum(is_length_fit(row) for row in rows),
            "usable": sum(is_usable(row) for row in rows),
            "truncated": sum(bool(row.get("truncated")) for row in rows),
        }

    return {
        "schema_version": "sparkpen-independent-eval-summary-v2",
        "run_role": run_role,
        "split": split,
        "task_count": len(results),
        "request_errors": sum(is_request_error(row) for row in results),
        **{key: value for key, value in aggregate(results).items() if key != "count"},
        "by_mode": {
            mode: aggregate([row for row in results if row.get("mode") == mode])
            for mode in ("novel", "script")
        },
        "metric_notes": {
            "hard_pass": "确定性协议/格式门通过；不单独排除生成上限截断",
            "complete": "请求成功且 finish_reason 不是 length",
            "length_fit_30": "完整结束且正文字符相对误差不超过 30%",
            "usable": "hard_pass AND complete AND length_fit_30",
        },
    }


def run(args: argparse.Namespace) -> int:
    from sparkbench.client import ChatClient
    from sparkbench.measurement import request_metadata, q8_decoding
    from sparkbench.contract import write_contract_snapshot
    from sparkbench.validators import validate_output
    from independent_eval.freeze_eval import validate_frozen_files

    task_path = Path(args.tasks).resolve()
    tasks = load_jsonl(task_path)
    if args.split not in {"dev", "blind"}:
        raise ValueError("--split 只能为 dev 或 blind")
    expected_marker = f"independent_eval_v1_{args.split}"
    if any(task.get("split") != expected_marker for task in tasks):
        raise ValueError(f"任务文件不是 {expected_marker} 冻结任务")
    out_dir = Path(args.output).resolve()
    decoding = q8_decoding(args.temperature, args.top_p, getattr(args, "top_k", 40), getattr(args, "min_p", 0.05))
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "raw").mkdir(exist_ok=True)
    write_contract_snapshot(out_dir)
    (out_dir / "run_config.json").write_text(
        json.dumps(
            {
                "split": args.split,
                "tasks": str(task_path),
                "tasks_sha256": __import__("hashlib").sha256(task_path.read_bytes()).hexdigest(),
                "run_role": args.run_role,
                "endpoint": args.endpoint,
                "model_alias": args.model,
                "temperature": args.temperature,
                "top_p": args.top_p,
                "max_tokens": args.max_tokens,
                "seed": args.seed,
                "seed_policy": "case-sha256-v1",
                "decoding": decoding,
                "model_file_sha256": getattr(args, "model_file_sha256", None),
                "template_sha256": getattr(args, "template_sha256", None),
                "model_identity_hidden_for_review": True,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    if args.dry_run:
        print(f"DRY-RUN PASS: {len(tasks)} tasks, output={out_dir}")
        return 0

    client = ChatClient(
        endpoint=args.endpoint,
        model_name=args.model,
        temperature=args.temperature,
        top_p=args.top_p,
        max_tokens=args.max_tokens,
        top_k=decoding["top_k"], min_p=decoding["min_p"],
    )
    results = []
    for index, task in enumerate(tasks, 1):
        print(f"[{index}/{len(tasks)}] {task['task_id']}", flush=True)
        started = time.time()
        metadata = request_metadata(task, args.seed, task["messages"], decoding)
        metadata.update({"model_alias": args.model, "max_tokens": args.max_tokens,
                         "model_file_sha256": getattr(args, "model_file_sha256", None),
                         "template_sha256": getattr(args, "template_sha256", None)})
        try:
            response = client.chat(task["messages"], seed=metadata["actual_seed"])
            raw = {
                "task_id": task["task_id"],
                "response": response,
                "run_role": args.run_role,
                **metadata,
            }
            (out_dir / "raw" / f"{task['task_id']}.json").write_text(
                json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            result = validate_output(task, response["content"], response["usage"], response["finish_reason"])
            result["wall_time_s"] = round(time.time() - started, 3)
            result["run_role"] = args.run_role
            result["stop_source"] = {"stop": "backend_stop", "length": "length_cap"}.get(response["finish_reason"], "unknown")
        except Exception as exc:  # 单题失败保留证据，整轮继续
            result = {
                "task_id": task["task_id"],
                "run_role": args.run_role,
                "hard_pass": False,
                "failures": [f"request_error:{type(exc).__name__}"],
                "error": str(exc),
                "wall_time_s": round(time.time() - started, 3),
                "stop_source": "request_error",
            }
        result.update(metadata)
        results.append(result)

    (out_dir / "results.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in results), encoding="utf-8"
    )
    summary = summarize_results(results, args.run_role, args.split)
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="运行 SparkPen 独立 dev/blind 评测")
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--split", choices=("dev", "blind"), required=True)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--run-role", choices=("baseline", "sft"), required=True)
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--top-k", type=int, default=40)
    parser.add_argument("--min-p", type=float, default=0.05)
    parser.add_argument("--model-file-sha256")
    parser.add_argument("--template-sha256")
    parser.add_argument("--max-tokens", type=int, default=12288)
    parser.add_argument("--seed", type=int, default=20260913)
    parser.add_argument("--dry-run", action="store_true")
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
