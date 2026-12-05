"""核验C-SFT64冻结物并调用已有训练器；默认只读，不下载或自动开机。"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
RECIPE = {"load_in_8bit": True, "lora_r": 16, "lora_alpha": 16, "label_recipe": "final_only_v1",
          "optimizer": "AdamW8bit", "gradient_checkpointing": "standard", "max_seq_length": 16384,
          "batch_size": 1, "seed": 3407, "learning_rate": 1e-4, "epochs": 1,
          "checkpoint_every": 32, "resume_adapter": None}


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(root: Path) -> dict:
    manifest = read(root / "freeze.json")
    total = manifest.get("total_rows")
    new_count = manifest.get("new_rows")
    if (manifest.get("status") != "CANDIDATE_FROZEN_NOT_ACCEPTED"
            or new_count not in (24, 28, 32) or manifest.get("replay_rows") != 32 or total != new_count + 32
            or not manifest.get("replay_bytes_preserved") or manifest.get("training_started")):
        raise ValueError("不是已冻结的完整项目方向批+32原样回放")
    if total < 64 and manifest.get("omission_policy") not in {
        "whole_project_16k_budget_only", "whole_project_16k_budget_or_upstream_source_safety_only"
    }:
        raise ValueError("缩小配额必须显式记录完整项目预算剔除，不得默默漏样本")
    data_name = manifest.get("data_file", "train-64.jsonl")
    commissions_name = manifest.get("commissions_file", "commissions-64.jsonl")
    if (data_name, commissions_name) != (f"train-{total}.jsonl", f"commissions-{total}.jsonl"):
        raise ValueError("冻结文件名与真实数量不一致")
    required = {data_name, commissions_name, "length-policy.json", "main-review.json",
                "data-audit.jsonl", "context-preflight.json"}
    if set(manifest.get("files", {})) != required:
        raise ValueError("冻结清单缺失或包含未声明文件")
    for name, expected in manifest["files"].items():
        if digest(root / name) != expected:
            raise ValueError(f"冻结物身份漂移：{name}")
    for key, expected in RECIPE.items():
        if key not in manifest["recipe"] or manifest["recipe"][key] != expected:
            raise ValueError(f"训练配方漂移：{key}")
    if manifest["recipe"].get("steps") != total:
        raise ValueError("方向批必须恰好一轮，不以固定64步隐式重复样本")
    for filename, expected_sha in [(data_name, manifest["replay_data_sha256"]),
                                    (commissions_name, manifest["replay_commissions_sha256"])]:
        lines = (root / filename).read_bytes().splitlines(keepends=True)
        if len(lines) != total or hashlib.sha256(b"".join(lines[new_count:])).hexdigest() != expected_sha:
            raise ValueError("回放不是逐字原样保留的末32行")
        if len({json.loads(line)["id"] for line in lines}) != total:
            raise ValueError("方向批ID重复")
    preflight = read(root / "context-preflight.json")
    if (preflight["status"] != "PASS" or preflight["summary"]["total"] != total
            or preflight["summary"]["over_16384"] != 0):
        raise ValueError("完整token预检未通过")
    return manifest


def commands(root: Path, model: Path, output: Path, manifest: dict | None = None) -> list[list[str]]:
    manifest = manifest or {"data_file": "train-64.jsonl", "commissions_file": "commissions-64.jsonl", "total_rows": 64}
    common = ["--model", str(model), "--data", str(root / manifest["data_file"]),
        "--commissions", str(root / manifest["commissions_file"]),
        "--context-soft-ids", str(root / "length-policy.json"), "--max-seq-length", "16384",
        "--batch-size", "1", "--steps", str(manifest["total_rows"]), "--epochs", "1", "--seed", "3407",
        "--learning-rate", "1e-4", "--checkpoint-every", "32", "--label-recipe", "final_only_v1",
        "--skip-merge"]
    runner = [sys.executable, str(ROOT / "sft-data-gen/formal_sft_runner.py")]
    return [runner + ["prelaunch", "--run-dir", str(output / "prelaunch")] + common,
            runner + ["launch", "--execute", "--run-dir", str(output / "sft")] + common]


def check_training(output: Path, total: int = 64) -> None:
    report = read(output / "sft/training_report.json")
    training = report.get("training") or {}
    if (report.get("status") != "PASS" or training.get("steps") != total
            or training.get("samples") != total or training.get("batch_size") != 1
            or (report.get("reload") or {}).get("status") != "PASS"
            or (report.get("eval") or {}).get("status") != "NOT_RUN"
            or (report.get("merge") or {}).get("status") != "SKIPPED"):
        raise ValueError("训练、独立重载、无评测或无merge门未通过")
    for name in ("step-000032", "adapter"):
        if not (output / "sft/checkpoints" / name / "adapter_model.safetensors").is_file():
            raise ValueError(f"训练产物缺失：{name}")
    if not ((training.get("peak_allocated_batch") or {}).get("memory") or {}).get("peak_allocated"):
        raise ValueError("缺少训练批峰值显存证据")


def write_terminal(output: Path, value: dict) -> None:
    temporary = output / "terminal.json.tmp"
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output / "terminal.json")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-root", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    manifest = verify(args.freeze_root)
    plan = commands(args.freeze_root, args.model, args.output, manifest)
    if not args.execute:
        print(json.dumps({"status": "DRY_RUN", "commands": plan, "model_loaded": False}, ensure_ascii=False, indent=2))
        return 0
    if args.output.exists():
        raise ValueError("拒绝复用已有云端输出；保留原run，恢复须单独判定")
    if not args.model.is_dir():
        raise ValueError("缓存模型不存在，不在线下载等待")
    args.output.mkdir(parents=True)
    terminal = {"status": "RUNNING", "stage": "prelaunch", "error": None,
                "started_at": datetime.now(timezone.utc).isoformat(), "model": str(args.model),
                "freeze_sha256": digest(args.freeze_root / "freeze.json"), "commands": plan}
    write_terminal(args.output, terminal)
    try:
        for index, command in enumerate(plan):
            terminal["stage"] = "prelaunch" if index == 0 else "training"
            write_terminal(args.output, terminal)
            with (args.output / f"{terminal['stage']}.log").open("w", encoding="utf-8") as log:
                subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
            if index == 0 and read(args.output / "prelaunch/dry_run.json")["status"] != "READY":
                raise ValueError("prelaunch未就绪，不加载训练模型")
        check_training(args.output, manifest["total_rows"])
        terminal.update(status="COMPLETED", stage="adapter_ready")
    except Exception as exc:
        terminal.update(status="FAILED", error=f"{type(exc).__name__}: {exc}")
    finally:
        terminal["finished_at"] = datetime.now(timezone.utc).isoformat()
        write_terminal(args.output, terminal)
    print(json.dumps(terminal, ensure_ascii=False))
    return 0 if terminal["status"] == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
