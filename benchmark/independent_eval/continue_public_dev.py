"""从冻结公开 dev 准备补集，并校验合并既有与新增生成；不读取 blind。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BENCH))
from independent_eval.freeze_eval import load_jsonl, sha256_file, write_json, write_jsonl
from sparkbench.measurement import derive_seed, digest_json

ROOT = BENCH.parent
DEV = BENCH / "tasks/independent_eval_v1/dev.jsonl"
OLD_TASKS = ROOT / "artifacts/measurement-review-20261003/m1-package/tasks.jsonl"
OLD_ROOT = ROOT / "artifacts/measurement-review-20261004/hf-matched/m1-bf16-matched-20261004"
DEV_SHA = "0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9"
OLD_SHA = "0c7c972af471db83c4e47212665581600cf4a87f7d3e1a1d2839dda327bc25b3"
CONFIG_KEYS = ("model", "adapter", "eval_weight_dtype", "compute_dtype", "load_in_8bit",
               "load_in_4bit", "eval_max_seq_length", "eval_max_new_tokens",
               "eval_batch_size", "eval_attention_backend", "sampling", "seed", "performance_probe")
PAIR_KEYS = ("actual_seed", "messages_sha256", "prompt_token_ids_sha256", "template_sha256",
             "decoding", "requested_max_new_tokens", "effective_max_new_tokens")
ENV_KEYS = ("torch", "torch_cuda", "transformers", "unsloth", "peft", "bitsandbytes")


def select_remaining(full: list[dict], previous: list[dict]) -> list[dict]:
    def index(rows):
        result = {r["task_id"]: r for r in rows}
        if len(result) != len(rows):
            raise ValueError("任务 ID 重复")
        return result

    tasks, old = index(full), index(previous)
    for key, row in old.items():
        if key not in tasks or digest_json(row) != digest_json(tasks[key]):
            raise ValueError(f"既有任务不再是冻结 dev 的原样子集：{key}")
    return [row for row in full if row["task_id"] not in old]


def checked_rows(path: Path, tasks: list[dict], seed: int) -> list[dict]:
    rows = load_jsonl(path)
    expected = {t["task_id"]: t for t in tasks}
    if len(rows) != len(expected) or {r["task_id"] for r in rows} != set(expected):
        raise ValueError(f"生成重复、缺行或额外题目：{path}")
    for row in rows:
        task = expected[row["task_id"]]
        if row.get("error") or row.get("repeat_seed") != seed:
            raise ValueError(f"请求错误或 repeat seed 漂移：{path}")
        if row.get("actual_seed") != derive_seed(task, seed):
            raise ValueError(f"逐题随机种子漂移：{path}")
        if row.get("messages_sha256") != digest_json(task["messages"]):
            raise ValueError(f"原始消息漂移：{path}")
        if any(key not in row for key in PAIR_KEYS):
            raise ValueError(f"缺失配对身份字段：{path}")
    return rows


def frozen_inputs() -> tuple[list[dict], list[dict], list[dict]]:
    if sha256_file(DEV) != DEV_SHA or sha256_file(OLD_TASKS) != OLD_SHA:
        raise ValueError("冻结任务文件哈希漂移")
    full, old = load_jsonl(DEV), load_jsonl(OLD_TASKS)
    remaining = select_remaining(full, old)
    if (len(full), len(old), len(remaining)) != (8, 4, 4):
        raise ValueError("公开 dev 补集规模不符")
    return full, old, remaining


def execute(old_root: Path, output: Path, new_root: Path | None = None) -> dict:
    full, old, remaining = frozen_inputs()
    if output.exists():
        raise ValueError("拒绝覆盖已有输出目录")
    sources, combined = {}, {}
    for side, filename in (("baseline", "baseline_generations.jsonl"), ("b1", "sft_generations.jsonl")):
        for seed in (3407, 3408):
            old_run = old_root / side / f"seed-{seed}"
            old_file = old_run / "eval" / filename
            rows = checked_rows(old_file, old, seed)
            sources[f"{side}/{seed}/old"] = sha256_file(old_file)
            if new_root:
                new_run = new_root / side / f"seed-{seed}"
                old_config = json.loads((old_run / "run_config.json").read_text(encoding="utf-8"))
                new_config = json.loads((new_run / "run_config.json").read_text(encoding="utf-8"))
                if any(key not in old_config or old_config[key] != new_config.get(key) for key in CONFIG_KEYS):
                    raise ValueError(f"新旧运行配置不一致：{side}/{seed}")
                old_env = json.loads((old_run / "environment.json").read_text(encoding="utf-8"))
                new_env = json.loads((new_run / "environment.json").read_text(encoding="utf-8"))
                if any(key not in old_env or old_env[key] != new_env.get(key) for key in ENV_KEYS):
                    raise ValueError(f"新旧依赖环境不一致：{side}/{seed}")
                new_file = new_run / "eval" / filename
                rows += checked_rows(new_file, remaining, seed)
                sources[f"{side}/{seed}/new"] = sha256_file(new_file)
                if len({r['template_sha256'] for r in rows}) != 1 or len({digest_json(r['decoding']) for r in rows}) != 1:
                    raise ValueError("新旧模板或有效解码漂移")
                for key in ("model_path", "adapter_path"):
                    if any(key not in row for row in rows) or len({r[key] for r in rows}) != 1:
                        raise ValueError(f"新旧模型身份漂移：{side}/{seed}/{key}")
                by_id = {r["task_id"]: r for r in rows}
                combined[(side, seed)] = [by_id[t["task_id"]] for t in full]
    if new_root:
        for seed in (3407, 3408):
            for base, sft in zip(combined[("baseline", seed)], combined[("b1", seed)]):
                if any(base[key] != sft[key] for key in PAIR_KEYS):
                    raise ValueError(f"模型间配对身份不一致：{base['task_id']}/{seed}")
    manifest = {"schema_version": "sparkpen-public-dev-continuation-v1",
                "status": "ASSEMBLED" if new_root else "PREPARED_NOT_RUN",
                "dev_sha256": DEV_SHA, "previous_tasks_sha256": OLD_SHA,
                "remaining_task_ids": [r["task_id"] for r in remaining],
                "remaining_tasks_digest": digest_json(remaining), "source_hashes": sources,
                "new_generation_count": 16, "blind_read": False}
    write_jsonl(output / "tasks.jsonl", remaining)
    for (side, seed), rows in combined.items():
        write_jsonl(output / side / f"seed-{seed}.jsonl", rows)
    write_json(output / "manifest.json", manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-root", type=Path, default=OLD_ROOT)
    parser.add_argument("--new-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(execute(args.old_root, args.output, args.new_root), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
