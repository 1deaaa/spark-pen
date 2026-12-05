"""汇总三方真实上下文评测，保留续跑来源与完整响应，不合成未完成结果。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from independent_eval.summarize_context_creation import collect_side, summarize
from independent_eval.freeze_eval import load_jsonl, sha256_file, write_json


def compare(package: Path, sources: dict[str, list[Path]], output: Path) -> dict:
    if output.exists():
        raise ValueError("拒绝覆盖已有三方比较")
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf8"))
    tasks_sha = sha256_file(package / "tasks.jsonl")
    if tasks_sha != manifest["tasks_sha256"]:
        raise ValueError("任务包发生漂移")
    tasks = load_jsonl(package / "tasks.jsonl")
    sides = {side: collect_side(paths, side, tasks, tasks_sha) for side, paths in sources.items()}
    baseline = sides["baseline"]
    fields = ("actual_seed", "messages_sha256", "prompt_token_ids_sha256", "decoding", "prefix_mode")
    for side, rows in sides.items():
        for k, row in rows.items():
            for field in fields:
                if row[field] != baseline[k][field]:
                    raise ValueError(f"三方配对字段不一致：{side}/{k}/{field}")
    provenance = {}
    for side, paths in sources.items():
        provenance[side] = []
        adapter_shas = set()
        models = set()
        for path in paths:
            config = json.loads((path / "run_config.json").read_text(encoding="utf8"))
            adapter_shas.add(config["adapter_sha256"])
            models.add(config["engine_properties"]["model_path"])
            terminal_path = path / "terminal.json"
            provenance[side].append({"directory": str(path.resolve()),
                "generations_sha256": sha256_file(path / "generations.jsonl"),
                "config_sha256": sha256_file(path / "run_config.json"),
                "adapter_sha256": config["adapter_sha256"],
                "terminal": json.loads(terminal_path.read_text(encoding="utf8")) if terminal_path.exists() else None})
        if len(adapter_shas) != 1 or len(models) != 1:
            raise ValueError("同一候选续跑更换了模型或adapter")
    model_paths = {json.loads((path / "run_config.json").read_text(encoding="utf8"))["engine_properties"]["model_path"]
                   for paths in sources.values() for path in paths}
    if len(model_paths) != 1:
        raise ValueError("三方未使用同一基座")
    summaries = {side: summarize(list(rows.values()), []) for side, rows in sides.items()}
    pairs = [{"task_id": k[0], "repeat_seed": k[1], **{side: {
        "eos": rows[k]["natural_eos"], "hard_format": rows[k]["machine"]["hard_pass"],
        "chars": rows[k]["machine"]["body_chars"],
        "ngram_repeat": rows[k]["machine"]["ngram_repeat"],
        "dup_para_ratio": rows[k]["machine"]["dup_para_ratio"]} for side, rows in sides.items()}}
        for k in baseline]
    result = {"status": "PAIRED_RESPONSE_METADATA_VERIFIED", "tasks_sha256": tasks_sha,
        "sides": summaries, "pairs": pairs, "provenance": provenance,
        "semantic_review": "NOT_RUN", "blind_read": False,
        "scope": "验证输入、seed、解码、基座路径与已完成响应；adapter精度和GPU放置证据须另附，非true-merge等价证明"}
    output.mkdir(parents=True)
    write_json(output / "comparison.json", result)
    for side, rows in sides.items():
        (output / f"{side}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values()), encoding="utf8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    for side in ("baseline", "b1", "candidate"):
        parser.add_argument("--" + side, type=Path, nargs="+", required=True)
    args = parser.parse_args()
    result = compare(args.package, {side: getattr(args, side) for side in ("baseline", "b1", "candidate")}, args.output)
    print(json.dumps({"status": result["status"], "sides": result["sides"]}, ensure_ascii=False, indent=2))
