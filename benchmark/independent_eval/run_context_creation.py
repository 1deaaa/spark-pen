"""本地单引擎、显式 LoRA 比例的真实上下文配对评测。"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from independent_eval.freeze_eval import load_jsonl, sha256_file, write_json
from sparkbench.measurement import derive_seed, digest_json, q8_decoding
from sparkbench.validators import validate_output

B1_GGUF_SHA = "6eeb41026c6c96e832884e0da11d92c14a1895a5889d97ac13cc76377028e068"


def verify_effective(raw: dict, payload: dict) -> None:
    effective = raw.get("generation_settings") or {}
    for key in (*q8_decoding(0.6, 0.95), "seed", "n_predict", "lora"):
        actual, expected = effective.get(key), payload[key]
        if isinstance(expected, float):
            if not isinstance(actual, (float, int)) or not math.isclose(actual, expected, abs_tol=1e-6):
                raise ValueError(f"实际解码参数不符：{key}")
        elif actual != expected:
            raise ValueError(f"实际解码参数不符：{key}")

def prompt_ids(tokenizer, messages: list[dict]) -> tuple[list[int], str]:
    rendered = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    if not rendered.endswith("<|im_start|>assistant\n<think>\n"):
        raise ValueError("不是已确认的 Qwopus 模板，不能套用空思考模式")
    suffix = "\n</think>\n\n"
    return tokenizer.encode(rendered + suffix, add_special_tokens=False), "<think>\n" + suffix


def evaluate_one(session, endpoint: str, task: dict, tokenizer, repeat_seed: int, side: str) -> dict:
    if side not in {"baseline", "b1", "candidate"}:
        raise ValueError("未知候选身份")
    ids, prefix = prompt_ids(tokenizer, task["messages"])
    if len(ids) + 12288 > 65536:
        raise ValueError("完整请求超出冻结窗口，不允许静默截断")
    decoding = q8_decoding(0.6, 0.95, 40, 0.05)
    lora = [{"id": 0, "scale": 0.0 if side == "baseline" else 1.0}]
    payload = {"prompt": ids, "n_predict": 12288, "seed": derive_seed(task, repeat_seed),
               "stream": False, "cache_prompt": False, "lora": lora, **decoding}
    started = time.monotonic()
    response = session.post(endpoint.rstrip("/") + "/completion", json=payload, timeout=1800)
    response.raise_for_status()
    raw = response.json()
    verify_effective(raw, payload)
    stop = raw.get("stop_type")
    if stop not in {"eos", "limit", "word"}:
        raise ValueError(f"生成终态无法确定：{stop!r}")
    content = prefix + str(raw.get("content") or "")
    finish = {"eos": "stop", "limit": "length", "word": "stop_word"}[stop]
    usage = {"prompt_tokens": raw.get("tokens_evaluated"), "completion_tokens": raw.get("tokens_predicted")}
    return {"task_id": task["task_id"], "project_id": task["project_id"], "side": side,
            "repeat_seed": repeat_seed, "actual_seed": payload["seed"], "lora": lora,
            "messages_sha256": digest_json(task["messages"]), "prompt_token_ids_sha256": digest_json(ids),
            "prompt_tokens": len(ids), "decoding": decoding, "prefix_mode": "train-empty-think",
            "continuation": raw.get("content") or "", "content": content, "finish_reason": finish,
            "stop_type": stop, "natural_eos": stop == "eos", "usage": usage,
            "wall_time_s": round(time.monotonic() - started, 3), "raw_response": raw,
            "machine": validate_output(task, content, usage, finish),
            "semantic_verdict": "PENDING_MAIN_AGENT_REVIEW"}


def run(args) -> dict:
    if urlparse(args.endpoint).hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("本入口只允许已授权的本机服务")
    if args.output.exists():
        raise ValueError("拒绝覆盖已有运行")
    adapter_sha = sha256_file(args.adapter)
    if adapter_sha != args.adapter_sha256:
        raise ValueError("adapter SHA256 与显式身份声明不符")
    if "b1" in args.sides and adapter_sha != B1_GGUF_SHA:
        raise ValueError("B1标签只能用于已核验B1，其他adapter须使用candidate标签")
    tasks = load_jsonl(args.package / "tasks.jsonl")
    manifest = json.loads((args.package / "manifest.json").read_text(encoding="utf-8"))
    if sha256_file(args.package / "tasks.jsonl") != manifest["tasks_sha256"]:
        raise ValueError("任务身份漂移")
    if args.ids:
        requested = set(args.ids)
        tasks = [t for t in tasks if t["task_id"] in requested]
        if {t["task_id"] for t in tasks} != requested:
            raise ValueError("指定任务不存在")
    session = requests.Session()
    session.trust_env = False
    health = session.get(args.endpoint + "/health", timeout=10)
    health.raise_for_status()
    adapters = session.get(args.endpoint + "/lora-adapters", timeout=10)
    adapters.raise_for_status()
    loaded = adapters.json()
    if not isinstance(loaded, list) or len(loaded) != 1 or loaded[0].get("id") != 0:
        raise ValueError("必须仅载入当前经核验的 LoRA，adapter id=0")
    if Path(loaded[0].get("path", "")).resolve() != args.adapter.resolve():
        raise ValueError("实际加载的 LoRA 路径不符")
    props_response = session.get(args.endpoint + "/props", timeout=10)
    props_response.raise_for_status()
    props = props_response.json()
    if props.get("model_ftype") != "Q8_0" or props.get("total_slots") != 1:
        raise ValueError("引擎不是冻结的 Q8_0/单slot配置")
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    args.output.mkdir(parents=True)
    write_json(args.output / "run_config.json", {"package": str(args.package.resolve()),
        "tasks_sha256": manifest["tasks_sha256"], "model": str(args.model), "endpoint": args.endpoint,
        "adapter": str(args.adapter), "adapter_sha256": adapter_sha,
        "tokenizer_template_sha256": digest_json(tokenizer.chat_template), "sides": args.sides,
        "repeat_seeds": args.seeds, "task_ids": [t["task_id"] for t in tasks], "loaded_loras": loaded,
        "engine_properties": props,
        "backend": "llama.cpp Q8_0 + standalone LoRA（非 true merge 等价证明）",
        "prefix_mode": "train-empty-think", "max_new_tokens": 12288, "context_window": 65536})
    rows, failure = [], None
    try:
        with (args.output / "generations.jsonl").open("x", encoding="utf-8") as handle:
            for side in args.sides:
                for task in tasks:
                    for seed in args.seeds:
                        row = evaluate_one(session, args.endpoint, task, tokenizer, seed, side)
                        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                        handle.flush()
                        rows.append(row)
    except Exception as exc:
        failure = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        terminal = {"status": "FAILED" if failure else "COMPLETED", "completed": len(rows),
                    "expected": len(tasks) * len(args.seeds) * len(args.sides), "error": failure}
        temporary = args.output / "terminal.json.tmp"
        write_json(temporary, terminal)
        temporary.replace(args.output / "terminal.json")
        session.close()
    return terminal


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8092")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--sides", nargs="+", choices=("baseline", "b1", "candidate"), default=["baseline", "b1"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[3407, 3408])
    parser.add_argument("--adapter-sha256", default=B1_GGUF_SHA)
    print(json.dumps(run(parser.parse_args()), ensure_ascii=False))
