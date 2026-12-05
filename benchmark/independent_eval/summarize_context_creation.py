"""校验本地配对运行并分开汇总机器事实与主Agent语义审阅。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from independent_eval.freeze_eval import load_jsonl, sha256_file, write_json
from independent_eval.run_context_creation import verify_effective
from sparkbench.measurement import derive_seed, digest_json, q8_decoding


def collect_side(directories: list[Path], side: str, tasks: list[dict], tasks_sha: str) -> dict:
    """合并显式指定的续跑证据；只接纳有完整响应的行，不伪造中断运行终态。"""
    expected = {(t["task_id"], seed) for t in tasks for seed in (3407, 3408)}
    task_map = {t["task_id"]: t for t in tasks}
    collected = {}
    for directory in directories:
        config = json.loads((directory / "run_config.json").read_text(encoding="utf-8"))
        if config["tasks_sha256"] != tasks_sha or side not in config["sides"]:
            raise ValueError("续跑的任务或候选配置不符")
        for row in load_jsonl(directory / "generations.jsonl"):
            if row["side"] != side:
                continue
            k = key(row)
            if k in collected or k not in expected:
                raise ValueError("续跑包含重复或未知任务")
            task = task_map[row["task_id"]]
            if row["messages_sha256"] != digest_json(task["messages"]):
                raise ValueError("续跑消息身份不符")
            if row["actual_seed"] != derive_seed(task, row["repeat_seed"]):
                raise ValueError("续跑seed身份不符")
            if row["decoding"] != q8_decoding(0.6, 0.95, 40, 0.05):
                raise ValueError("续跑改变了冻结解码")
            verify_effective(row["raw_response"], {**row["decoding"], "seed": row["actual_seed"],
                "n_predict": 12288, "lora": [{"id": 0, "scale": 0.0 if side == "baseline" else 1.0}]})
            raw = row["raw_response"]
            if row["natural_eos"] != (raw["stop_type"] == "eos") or row["stop_type"] != raw["stop_type"]:
                raise ValueError("续跑终止标记与原始响应不符")
            if row["prefix_mode"] != "train-empty-think" or row["content"] != "<think>\n\n</think>\n\n" + raw["content"]:
                raise ValueError("续跑正文与原始响应不符")
            from sparkbench.validators import validate_output
            measured = validate_output(task, row["content"], row["usage"], row["finish_reason"])
            if measured != row["machine"]:
                raise ValueError("续跑机器指标与原始正文复算不符")
            collected[k] = row
    if set(collected) != expected:
        raise ValueError("续跑合并后仍未覆盖完整矩阵")
    return collected


def key(row: dict) -> tuple[str, int]:
    return row["task_id"], row["repeat_seed"]


def check_side(directory: Path, side: str, tasks: list[dict]) -> dict:
    terminal = json.loads((directory / "terminal.json").read_text(encoding="utf-8"))
    rows = load_jsonl(directory / "generations.jsonl")
    expected = {(t["task_id"], seed) for t in tasks for seed in (3407, 3408)}
    by_key = {key(r): r for r in rows}
    if terminal.get("status") != "COMPLETED" or set(by_key) != expected or len(rows) != len(expected):
        raise ValueError("运行未完整覆盖冻结矩阵")
    task_map = {t["task_id"]: t for t in tasks}
    for r in rows:
        task = task_map[r["task_id"]]
        if r["side"] != side or r["messages_sha256"] != digest_json(task["messages"]):
            raise ValueError("候选或消息身份不符")
        if r["actual_seed"] != derive_seed(task, r["repeat_seed"]):
            raise ValueError("逐题seed身份不符")
        verify_effective(r["raw_response"], {**r["decoding"], "seed": r["actual_seed"],
                                           "n_predict": 12288,
                                           "lora": [{"id": 0, "scale": 0.0 if side == "baseline" else 1.0}]})
    return by_key


def summarize(rows: list[dict], reviews: list[dict]) -> dict:
    reviewed = {(r["task_id"], r["repeat_seed"]): r for r in reviews}
    if len(reviewed) != len(reviews) or set(reviewed) - {key(r) for r in rows}:
        raise ValueError("审阅重复或包含不属于本运行的题目")
    valid = {"SATISFIED", "VIOLATION", "UNCERTAIN", "NOT_DELIVERED"}
    if any(r.get("verdict") not in valid for r in reviews):
        raise ValueError("审阅终态未知")
    originals = {key(r): r for r in rows}
    for review in reviews:
        if any(quote not in originals[key(review)].get("content", "") for quote in review.get("evidence", [])):
            raise ValueError("审阅引文不在对应原文中")
        if review["verdict"] == "VIOLATION" and not review.get("evidence"):
            raise ValueError("确定违例必须有原文证据")
    return {"n": len(rows), "natural_eos": sum(r["natural_eos"] for r in rows),
        "limit": sum(r["stop_type"] == "limit" for r in rows),
        "hard_format": sum(r["machine"]["hard_pass"] for r in rows),
        "repeat_warning": sum(r["machine"]["ngram_repeat"] >= 0.30 or r["machine"]["dup_para_ratio"] >= 0.30 for r in rows),
        "wall_time_seconds": round(sum(r["wall_time_s"] for r in rows), 2),
        "semantic_reviewed": len(reviews),
        "semantic_satisfied": sum(r["verdict"] == "SATISFIED" for r in reviews),
        "semantic_violations": sum(r["verdict"] == "VIOLATION" for r in reviews),
        "semantic_uncertain": sum(r["verdict"] == "UNCERTAIN" for r in reviews),
        "not_delivered": sum(r["verdict"] == "NOT_DELIVERED" for r in reviews),
        "semantic_missing": [list(key(r)) for r in rows if key(r) not in reviewed],
        "length_not_used_as_semantic_failure": True}


def execute(package: Path, b1: Path, baseline: Path, review: Path, output: Path) -> dict:
    tasks = load_jsonl(package / "tasks.jsonl")
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    if sha256_file(package / "tasks.jsonl") != manifest["tasks_sha256"]:
        raise ValueError("冻结任务身份漂移")
    sides = {"b1": check_side(b1, "b1", tasks), "baseline": check_side(baseline, "baseline", tasks)}
    for k in sides["b1"]:
        a, b = sides["b1"][k], sides["baseline"][k]
        for field in ("actual_seed", "messages_sha256", "prompt_token_ids_sha256", "decoding", "prefix_mode"):
            if a[field] != b[field]:
                raise ValueError(f"配对不一致：{field}")
    reviews = json.loads(review.read_text(encoding="utf-8"))
    if any(r.get("side") not in sides for r in reviews):
        raise ValueError("审阅候选身份未知")
    result = {"status": "PAIRED_VERIFIED", "tasks_sha256": manifest["tasks_sha256"],
              "blind_read": False, "new_training_completed": False,
              "inference_path": "同一 Q8_0 基座 + standalone B1 LoRA scale=0/1，不能证明true merge等价",
              "semantic_review_method": "主Agent依据冻结事实卡阅读，非机器文学评分或独立人类盲评",
              "sides": {side: summarize(list(rows.values()), [r for r in reviews if r["side"] == side])
                        for side, rows in sides.items()}}
    write_json(output, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "b1", "baseline", "review", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(execute(args.package, args.b1, args.baseline, args.review, args.output), ensure_ascii=False, indent=2))
