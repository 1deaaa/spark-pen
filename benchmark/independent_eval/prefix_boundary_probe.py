"""准备训练前缀对齐实验并核验配对结果；只读取公开 dev，不加载模型权重。"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1]
ROOT = BENCH.parent
sys.path.insert(0, str(BENCH))
from independent_eval.continue_public_dev import CONFIG_KEYS, ENV_KEYS, DEV_SHA, checked_rows
from independent_eval.freeze_eval import load_jsonl, sha256_file, write_json, write_jsonl
from independent_eval import offline_compare
from sparkbench.measurement import digest_json

SELECTED = ("dev_real_01_l2600", "dev_real_02_l1800", "dev_real_06_l1200", "dev_real_07_l3600")
DEV = BENCH / "tasks/independent_eval_v1/dev.jsonl"
TRAIN = ROOT / ".tmp/b1-20260914/retries/attempt-011/b1-combined-32.jsonl"
TRAIN_SHA = "acab25ebe4b52faa4748974f13c151be06aff75d6acb25188bef4b2efd118d5f"
OLD = ROOT / "artifacts/public-dev-continuation-20261006/assembled/b1"
MODE = "train-empty-think"


def runner_module():
    spec = importlib.util.spec_from_file_location("prefix_probe_runner", ROOT / "sft-data-gen/formal_sft_runner.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def select_tasks(rows: list[dict]) -> list[dict]:
    by_id = {row["task_id"]: row for row in rows}
    if len(by_id) != len(rows) or not set(SELECTED) <= set(by_id):
        raise ValueError("公开任务重复或代表题缺失")
    return [by_id[key] for key in SELECTED]


def prepare(output: Path, model: Path) -> dict:
    if output.exists():
        raise ValueError("拒绝覆盖已准备的实验包")
    if sha256_file(DEV) != DEV_SHA or sha256_file(TRAIN) != TRAIN_SHA:
        raise ValueError("冻结训练或公开 dev 身份漂移")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
    runner = runner_module()
    train_rows, dev_rows = load_jsonl(TRAIN), load_jsonl(DEV)
    if len(train_rows) != 32 or len(dev_rows) != 8:
        raise ValueError("真实 B1 或 dev 规模漂移")
    alignment = []
    for row in train_rows:
        full, labels, first = runner.p3.assistant_labels(tokenizer, row["messages"], label_recipe="final_only_v1")
        ids, prefix = runner.eval_prompt_tokens(tokenizer, row["messages"][:-1], prefix_mode=MODE)
        original, _ = runner.eval_prompt_tokens(tokenizer, row["messages"][:-1])
        if ids != full[:first] or prefix != "<think>\n\n</think>\n\n":
            raise ValueError(f"训练首个监督 token 之前的完整前缀不匹配：{row['id']}")
        if original == ids or labels[first] == -100:
            raise ValueError("未形成预注册前缀差异或监督起点无效")
        alignment.append({"id": row["id"], "template_tokens": len(original),
                          "aligned_tokens": len(ids), "first_supervised_token": first,
                          "token_prefix_exact": True})
    ignored_switch = all(
        tokenizer.apply_chat_template(row["messages"], tokenize=False, add_generation_prompt=True) ==
        tokenizer.apply_chat_template(row["messages"], tokenize=False, add_generation_prompt=True, enable_thinking=False)
        for row in dev_rows
    )
    if not ignored_switch:
        raise ValueError("本地模板已支持思考开关，须重新评估实验设计")
    selected, sources, control_hashes, budgets = select_tasks(dev_rows), {}, {}, []
    # 用真实 tokenizer 对全部既有公开结果作输入指纹验证，避免同名模板假配对。
    for seed in (3407, 3408):
        path = OLD / f"seed-{seed}.jsonl"
        old = checked_rows(path, dev_rows, seed)
        sources[str(seed)] = sha256_file(path)
        for row in old:
            task = next(t for t in dev_rows if t["task_id"] == row["task_id"])
            ids, _ = runner.eval_prompt_tokens(tokenizer, task["messages"])
            if digest_json(ids) != row["prompt_token_ids_sha256"] or digest_json(tokenizer.chat_template) != row["template_sha256"]:
                raise ValueError("本地 tokenizer 与既有云端结果指纹不同")
        control_path = output / "control" / f"seed-{seed}.jsonl"
        write_jsonl(control_path, [r for r in old if r["task_id"] in SELECTED])
        control_hashes[str(seed)] = sha256_file(control_path)
    for task in selected:
        ids, _ = runner.eval_prompt_tokens(tokenizer, task["messages"], prefix_mode=MODE)
        original, _ = runner.eval_prompt_tokens(tokenizer, task["messages"])
        if len(ids) != len(original) + 2:
            raise ValueError("公开任务前缀不是已审计的两个 token 增量")
        if len(ids) + 12288 > 65536:
            raise ValueError("无法保留完整输出预算，拒绝截断")
        budgets.append({"task_id": task["task_id"], "prefilled_prompt_tokens": len(ids)})
    write_jsonl(output / "tasks.jsonl", selected)
    manifest = {"status": "PREPARED_NOT_RUN", "experiment": "b1-train-empty-think-v1",
                "dev_sha256": DEV_SHA, "train_sha256": TRAIN_SHA,
                "tasks_sha256": sha256_file(output / "tasks.jsonl"),
                "selected_task_ids": list(SELECTED), "repeat_seeds": [3407, 3408],
                "new_generation_count": 8, "blind_read": False, "weights_loaded": False,
                "template_sha256": digest_json(tokenizer.chat_template),
                "enable_thinking_false_ignored": ignored_switch,
                "training_prefix_alignment": alignment, "budgets": budgets,
                "source_control_sha256": sources, "package_control_sha256": control_hashes,
                "eval_prefix_mode": MODE}
    write_json(output / "manifest.json", manifest)
    return manifest


def verify_pair(old: dict, new: dict) -> None:
    for key in ("task_id", "actual_seed", "messages_sha256", "template_sha256", "decoding",
                "model_path", "adapter_path", "requested_max_new_tokens", "effective_max_new_tokens"):
        if key not in old or key not in new or old[key] != new[key]:
            raise ValueError(f"配对配置漂移：{key}")
    if old.get("eval_prefix_mode", "template") != "template" or new.get("eval_prefix_mode") != MODE:
        raise ValueError("实验前缀模式不匹配")
    if old.get("assistant_prefix") != "<think>\n" or new.get("assistant_prefix") != "<think>\n\n</think>\n\n":
        raise ValueError("预填前缀漂移")
    if old["prompt_token_ids_sha256"] == new["prompt_token_ids_sha256"]:
        raise ValueError("输入 token 未形成干预差异")
    if new["prompt_tokens"] != old["prompt_tokens"] + 2:
        raise ValueError("不是已审计的两个 token 增量")
    if new.get("content") != new["assistant_prefix"] + new.get("raw_continuation", ""):
        raise ValueError("保存正文不是原始 continuation 与实际前缀的完整重建")


def compare(package: Path, result: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("拒绝覆盖比较结果")
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    if manifest["tasks_sha256"] != sha256_file(package / "tasks.jsonl"):
        raise ValueError("实验任务文件漂移")
    tasks = load_jsonl(package / "tasks.jsonl")
    if tuple(row["task_id"] for row in tasks) != SELECTED or manifest.get("eval_prefix_mode") != MODE:
        raise ValueError("预注册任务或前缀模式漂移")
    summaries = {}
    for seed in (3407, 3408):
        old_path = package / "control" / f"seed-{seed}.jsonl"
        if sha256_file(old_path) != manifest["package_control_sha256"][str(seed)]:
            raise ValueError("对照原文包漂移")
        new_run = result / f"seed-{seed}"
        new_path = new_run / "eval/sft_generations.jsonl"
        old, new = checked_rows(old_path, tasks, seed), checked_rows(new_path, tasks, seed)
        old_by_id = {row["task_id"]: row for row in old}
        for row in new:
            verify_pair(old_by_id[row["task_id"]], row)
        # 对照来自原四题或补集，各自必须与新进程同环境、同精度。
        config = json.loads((new_run / "run_config.json").read_text(encoding="utf-8"))
        env = json.loads((new_run / "environment.json").read_text(encoding="utf-8"))
        if config.get("eval_prefix_mode") != MODE:
            raise ValueError("进程配置未记录干预")
        for root in (ROOT / "artifacts/measurement-review-20261004/hf-matched/m1-bf16-matched-20261004",
                     ROOT / "artifacts/public-dev-continuation-20261006/result"):
            source_run = root / "b1" / f"seed-{seed}"
            old_config = json.loads((source_run / "run_config.json").read_text(encoding="utf-8"))
            old_env = json.loads((source_run / "environment.json").read_text(encoding="utf-8"))
            if any(old_config[k] != config.get(k) for k in CONFIG_KEYS) or config.get("performance_probe"):
                raise ValueError("新旧配置不同，不能归因于前缀")
            if any(old_env[k] != env.get(k) for k in ENV_KEYS):
                raise ValueError("新旧依赖版本漂移")
        summaries[str(seed)] = offline_compare.compare(
            tasks_path=package / "tasks.jsonl", baseline_path=old_path, sft_path=new_path,
            output=output / f"seed-{seed}", max_seq_length=65536,
        )
    summary = {"comparison": "同一 B1 的模板思考与空思考预填；不是基座对 SFT 增量",
               "summaries": summaries, "literary_review": "NOT_DONE", "product_gate": "NOT_EVALUATED"}
    write_json(output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--model", type=Path, required=True)
    prep.add_argument("--output", type=Path, required=True)
    check = sub.add_parser("compare")
    check.add_argument("--package", type=Path, required=True)
    check.add_argument("--result", type=Path, required=True)
    check.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    value = prepare(args.output, args.model) if args.command == "prepare" else compare(args.package, args.result, args.output)
    print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
