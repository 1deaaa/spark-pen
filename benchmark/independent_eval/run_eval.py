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


def run(args: argparse.Namespace) -> int:
    from sparkbench.client import ChatClient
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
    )
    results = []
    for index, task in enumerate(tasks, 1):
        print(f"[{index}/{len(tasks)}] {task['task_id']}", flush=True)
        started = time.time()
        try:
            response = client.chat(task["messages"], seed=args.seed + index)
            raw = {
                "task_id": task["task_id"],
                "response": response,
                "run_role": args.run_role,
            }
            (out_dir / "raw" / f"{task['task_id']}.json").write_text(
                json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            result = validate_output(task, response["content"], response["usage"], response["finish_reason"])
            result["wall_time_s"] = round(time.time() - started, 3)
            result["run_role"] = args.run_role
        except Exception as exc:  # 单题失败保留证据，整轮继续
            result = {
                "task_id": task["task_id"],
                "run_role": args.run_role,
                "hard_pass": False,
                "failures": [f"request_error:{type(exc).__name__}"],
                "error": str(exc),
                "wall_time_s": round(time.time() - started, 3),
            }
        results.append(result)

    (out_dir / "results.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in results), encoding="utf-8"
    )
    summary = {
        "run_role": args.run_role,
        "split": args.split,
        "task_count": len(results),
        "request_errors": sum(any(str(f).startswith("request_error:") for f in row.get("failures", [])) for row in results),
        "hard_pass": sum(bool(row.get("hard_pass")) for row in results),
        "truncated": sum(bool(row.get("truncated")) for row in results),
        "by_mode": {
            mode: {
                "count": sum(row.get("mode") == mode for row in results),
                "hard_pass": sum(row.get("mode") == mode and row.get("hard_pass") for row in results),
            }
            for mode in ("novel", "script")
        },
    }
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
    parser.add_argument("--max-tokens", type=int, default=12288)
    parser.add_argument("--seed", type=int, default=20260913)
    parser.add_argument("--dry-run", action="store_true")
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())

