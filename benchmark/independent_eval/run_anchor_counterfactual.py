"""运行单条本地 Q8 时间锚点反事实题并保存完整确定性审计。"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path


BENCH_ROOT = Path(__file__).resolve().parents[1]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from sparkbench.client import ChatClient  # noqa: E402
from sparkbench.prompts import build_messages  # noqa: E402
from sparkbench.validators import validate_output  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8081/v1")
    parser.add_argument("--model", default="qwopus-v3-q8_0")
    parser.add_argument("--seed", type=int, default=3407)
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--max-tokens", type=int, default=12288)
    args = parser.parse_args()

    task_path = args.task.resolve()
    rows = [json.loads(line) for line in task_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) != 1:
        raise ValueError(f"反事实任务必须恰好 1 条，实际 {len(rows)} 条")
    task = rows[0]
    if task.get("split") != "local_counterfactual_v1":
        raise ValueError("task split 不是 local_counterfactual_v1")
    if build_messages(task) != task["messages"]:
        raise ValueError("反事实任务无法由当前 prompt renderer 重建")
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"拒绝覆盖已有输出目录：{output}")
    output.mkdir(parents=True, exist_ok=True)
    (output / "run_config.json").write_text(
        json.dumps(
            {
                "schema_version": "sparkpen-anchor-counterfactual-run-v1",
                "task": str(task_path),
                "task_id": task["task_id"],
                "endpoint": args.endpoint,
                "model": args.model,
                "temperature": args.temperature,
                "top_p": args.top_p,
                "max_tokens": args.max_tokens,
                "seed": args.seed,
                "context_size_requested": 65536,
                "purpose": "仅检验重复计时对白的本地反事实效应，不作 SFT 增益或文学质量结论",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    started = time.time()
    client = ChatClient(
        endpoint=args.endpoint,
        model_name=args.model,
        temperature=args.temperature,
        top_p=args.top_p,
        max_tokens=args.max_tokens,
        timeout=1800,
    )
    response = client.chat(task["messages"], seed=args.seed)
    (output / "raw_response.json").write_text(
        json.dumps({"task_id": task["task_id"], "run_role": "baseline_q8_counterfactual", "response": response}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    result = validate_output(task, response["content"], response["usage"], response["finish_reason"])
    result.update(
        {
            "run_role": "baseline_q8_counterfactual",
            "wall_time_s": round(time.time() - started, 3),
            "context_size_requested": 65536,
            "counterfactual_source": task["counterfactual"],
        }
    )
    (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
