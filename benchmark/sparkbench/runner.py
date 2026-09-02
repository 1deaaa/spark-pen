"""length_smoke 运行器。

用法：
    python -m sparkbench.runner build-tasks
    python -m sparkbench.runner selfcheck
    python -m sparkbench.runner run --endpoint http://127.0.0.1:8080/v1 --model qwopus-v3-q8 \
        --sample 6 --seed 2088

run 产物（reports/<run_id>/）：
    raw/<task_id>.json      原始请求响应
    results.jsonl           每题验证结果
    summary.md              中文摘要
    human_review/           随机抽样全文（供负责人盲评）
    contract_snapshot.json  真相源 hash（漂移审计）
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime
from pathlib import Path

from .client import ChatClient
from .contract import write_contract_snapshot
from .report import write_human_review, write_summary
from .runtime import build_v1_demo_tasks, validate_rendered_payload
from .tasks import build_tasks, write_tasks_jsonl

BENCH_ROOT = Path(__file__).resolve().parent.parent
TASKS_PATH = BENCH_ROOT / "tasks" / "length_smoke.jsonl"
REPORTS_ROOT = BENCH_ROOT / "reports"


def cmd_build_tasks(_args) -> None:
    n = write_tasks_jsonl(TASKS_PATH)
    print(f"已写入 {n} 题至 {TASKS_PATH}")


def cmd_selfcheck(_args) -> None:
    """无模型验收：任务渲染 + fixture 验证全链路。"""
    tasks = build_tasks()
    assert len(tasks) == 24, f"length_smoke 应为 24 题，实际 {len(tasks)}"
    novel = [t for t in tasks if t["workspace_mode"] == "novel"]
    script = [t for t in tasks if t["workspace_mode"] == "script"]
    assert len(novel) == 12 and len(script) == 12
    contrast = [t for t in tasks if t["story_tags"].get("length_hint") in ("长篇", "短篇")]
    assert len(contrast) >= 6, f"反差题应 ≥6，实际 {len(contrast)}"
    for t in tasks:
        sys_msg, usr_msg = t["messages"][0]["content"], t["messages"][1]["content"]
        assert sys_msg.strip() and usr_msg.strip(), f"{t['task_id']} prompt 为空"
        for key in ("{worldview}", "{roles}", "{guidance}", "{arc_example}", "{base."):
            assert key not in usr_msg and key not in sys_msg, f"{t['task_id']} 残留占位符 {key}"
        if t["workspace_mode"] == "script":
            assert "【创作格式】剧本模式" in usr_msg
        else:
            assert "【创作格式】小说模式" in usr_msg

    from .validators import validate_output

    fixtures = Path(__file__).resolve().parent.parent / "fixtures" / "outputs"
    cases = json.loads((fixtures / "cases.json").read_text(encoding="utf-8"))
    mode_map = {"novel": "novel", "script": "script"}
    seeds_by_mode = {"novel": tasks[0], "script": tasks[12]}
    all_ok = True
    for case in cases:
        text = (fixtures / case["file"]).read_text(encoding="utf-8")
        task = seeds_by_mode[mode_map[case["mode"]]]
        result = validate_output(task, text, {"completion_tokens": 800}, case.get("finish_reason", "stop"))
        expect = set(case["expect_failures"])
        got = set(result["failures"])
        status = "PASS" if got == expect else "FAIL"
        if got != expect:
            all_ok = False
        print(f"  [{status}] {case['file']}: expect={sorted(expect)} got={sorted(got)}")
    if not all_ok:
        sys.exit(1)
    v1_tasks = build_v1_demo_tasks()
    v1_errors = []
    for task in v1_tasks:
        errors = validate_rendered_payload(
            task,
            modality=task["modality"],
            workspace_mode=task["workspace_mode"],
        )
        if errors:
            v1_errors.append((task["id"], errors))
        print(f"  [{'PASS' if not errors else 'FAIL'}] {task['id']}: "
              f"tools={len(task['tools'])} system_chars={len(task['messages'][0]['content'])}")
    if v1_errors:
        for task_id, errors in v1_errors:
            print(f"    {task_id}: {errors}")
        sys.exit(1)
    print(f"selfcheck 通过：24 题 v0 渲染 + {len(cases)} 个 v0 fixture + {len(v1_tasks)} 个 v1 运行态 demo")


def cmd_run(args) -> None:
    tasks = build_tasks()
    run_id = args.run_id or f"B0-{datetime.now().strftime('%Y%m%d-%H%M')}"
    out_dir = REPORTS_ROOT / run_id
    (out_dir / "raw").mkdir(parents=True, exist_ok=True)
    write_contract_snapshot(out_dir)

    client = ChatClient(
        endpoint=args.endpoint,
        model_name=args.model,
        temperature=args.temperature,
        top_p=args.top_p,
        max_tokens=args.max_tokens,
    )

    results = []
    for i, task in enumerate(tasks, 1):
        print(f"[{i}/{len(tasks)}] {task['task_id']} ...", flush=True)
        seed = args.seed + (0 if task["workspace_mode"] == "novel" else 1)
        try:
            resp = client.chat(task["messages"], seed=seed)
        except Exception as e:  # noqa: BLE001 — 单题失败不中断整轮
            print(f"    请求失败: {e}")
            results.append({"task_id": task["task_id"], "hard_pass": False,
                            "failures": [f"request_error:{type(e).__name__}"]})
            continue
        (out_dir / "raw" / f"{task['task_id']}.json").write_text(
            json.dumps({"task_id": task["task_id"], "response": resp}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        from .validators import validate_output

        result = validate_output(task, resp["content"], resp["usage"], resp["finish_reason"])
        result["wall_time_s"] = resp.get("wall_time_s")
        results.append(result)
        print(f"    hard_pass={result['hard_pass']} actual={result['actual']}{task['length_spec']['validator_unit']}"
              f" target={result['target']}{task['length_spec']['validator_unit']} err={result['rel_error']}")

    with open(out_dir / "results.jsonl", "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    rng = random.Random(args.seed)
    sample_ids = {r["task_id"] for r in rng.sample(results, min(args.sample, len(results)))}
    write_summary(out_dir, results, run_id, client_args=vars(args), sample_ids=sample_ids)
    write_human_review(out_dir, tasks, sample_ids)
    print(f"完成：{out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(prog="sparkbench")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build-tasks").set_defaults(func=cmd_build_tasks)
    sub.add_parser("selfcheck").set_defaults(func=cmd_selfcheck)
    p_run = sub.add_parser("run")
    p_run.add_argument("--endpoint", required=True, help="如 http://127.0.0.1:8080/v1")
    p_run.add_argument("--model", default="qwopus-v3-q8_0")
    p_run.add_argument("--temperature", type=float, default=0.6)
    p_run.add_argument("--top-p", type=float, default=0.95)
    p_run.add_argument("--max-tokens", type=int, default=12288)
    p_run.add_argument("--seed", type=int, default=2088)
    p_run.add_argument("--sample", type=int, default=6, help="人工评审抽样数")
    p_run.add_argument("--run-id", default=None)
    p_run.set_defaults(func=cmd_run)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
