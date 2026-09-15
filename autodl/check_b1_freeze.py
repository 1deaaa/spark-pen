"""校验 B1 训练冻结包和公开 dev；绝不读取 blind 文件。"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


EXPECTED_HASH_KEYS = {
    "plan",
    "combined",
    "commissions",
    "new_assembly",
    "new_assembly_manifest",
    "new_commissions",
    "replay_source_map",
    "data_audit",
    "context_preflight",
}
# 24 条新样本为 2/6/8/8，协议 replay 为每档、每模态各 1 条。
EXPECTED_TARGETS = {1200: 4, 1800: 8, 2600: 10, 3600: 10}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON 顶层不是对象：{path}")
    return value


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_no} 不是 JSON 对象")
            rows.append(value)
    return rows


def _ids(rows: list[dict[str, Any]]) -> list[str]:
    values = [str(row.get("id") or "") for row in rows]
    if not all(values) or len(values) != len(set(values)):
        raise ValueError("样本 ID 缺失或重复")
    return values


def validate(args: argparse.Namespace) -> dict[str, Any]:
    files = {
        "plan": args.plan,
        "combined": args.data,
        "commissions": args.commissions,
        "new_assembly": args.new_assembly,
        "new_assembly_manifest": args.new_assembly_manifest,
        "new_commissions": args.new_commissions,
        "replay_source_map": args.replay_source_map,
        "data_audit": args.data_audit,
        "context_preflight": args.context_preflight,
    }
    required = [args.manifest, args.dev_manifest, args.dev, *files.values()]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"B1 冻结文件缺失：{missing}")

    manifest = load_json(args.manifest)
    if manifest.get("schema_version") != "sparkpen-b1-freeze-v1":
        raise ValueError("B1 manifest schema_version 漂移")
    if manifest.get("status") != "candidate_frozen_not_accepted" or manifest.get("immutable") is not True:
        raise ValueError("B1 manifest 不是不可变候选冻结状态")
    if manifest.get("label_recipe") != "final_only_v1":
        raise ValueError("B1 label_recipe 不是 final_only_v1")
    if manifest.get("accepted_written") is not False:
        raise ValueError("B1 不得伪装为 accepted 数据")
    if (manifest.get("new_candidate_count"), manifest.get("replay_count"), manifest.get("record_count")) != (24, 8, 32):
        raise ValueError("B1 manifest 数量不是 24 new + 8 replay = 32")

    expected_hashes = manifest.get("hashes") or {}
    if set(expected_hashes) != EXPECTED_HASH_KEYS:
        raise ValueError(f"B1 manifest hash 键漂移：{sorted(expected_hashes)}")
    actual_hashes = {key: sha256_file(path) for key, path in files.items()}
    drift = {
        key: {"actual": actual_hashes[key], "expected": expected_hashes.get(key)}
        for key in EXPECTED_HASH_KEYS
        if actual_hashes[key] != expected_hashes.get(key)
    }
    if drift:
        raise ValueError(f"B1 冻结文件 hash 漂移：{drift}")

    data = load_jsonl(args.data)
    commissions = load_jsonl(args.commissions)
    audits = load_jsonl(args.data_audit)
    new_rows = load_jsonl(args.new_assembly)
    new_commissions = load_jsonl(args.new_commissions)
    replay_map = load_json(args.replay_source_map)
    preflight = load_json(args.context_preflight)
    assembly_manifest = load_json(args.new_assembly_manifest)

    data_ids = _ids(data)
    if len(data) != 32 or len(commissions) != 32 or len(audits) != 32:
        raise ValueError("B1 data/commissions/audit 必须均为 32 条")
    if _ids(commissions) != data_ids or _ids(audits) != data_ids:
        raise ValueError("B1 data/commissions/audit 的 ID 或顺序不一致")
    if any(row.get("verdict") != "PASS" for row in audits):
        raise ValueError("B1 data audit 存在非 PASS")
    if len(new_rows) != 24 or len(new_commissions) != 24:
        raise ValueError("B1 新样本及委任必须均为 24 条")
    if _ids(new_rows) != data_ids[:24] or _ids(new_commissions) != data_ids[:24]:
        raise ValueError("B1 combined 前 24 条没有逐项对应 new assembly")
    if assembly_manifest.get("record_count") != 24 or assembly_manifest.get("accepted_written") is not False:
        raise ValueError("B1 new assembly manifest 数量或 accepted_written 异常")

    replay_rows = replay_map.get("rows") or []
    replay_ids = [str(row.get("id") or "") for row in replay_rows]
    if len(replay_rows) != 8 or replay_ids != data_ids[24:]:
        raise ValueError("B1 replay map 没有逐项对应 combined 尾部 8 条")
    if replay_map.get("source_rows_preserved_verbatim") is not True:
        raise ValueError("B1 replay map 未声明源行逐字节保留")

    target_counts = Counter(int(row.get("target_chars")) for row in commissions)
    mode_counts = Counter(str(row.get("workspace_mode")) for row in data)
    if dict(target_counts) != EXPECTED_TARGETS:
        raise ValueError(f"B1 四档目标分布漂移：{dict(target_counts)}")
    if mode_counts != Counter({"novel": 16, "script": 16}):
        raise ValueError(f"B1 模态分布漂移：{dict(mode_counts)}")

    samples = preflight.get("samples") or []
    summary = preflight.get("summary") or {}
    if preflight.get("status") != "PASS" or len(samples) != 32 or summary.get("total") != 32:
        raise ValueError("B1 tokenizer/context preflight 状态或数量异常")
    if summary.get("max_full_tokens", 10**9) >= args.max_seq_length or summary.get("over_16384") != 0:
        raise ValueError("B1 preflight 超出 16,384 token 训练窗口")
    for sample in samples:
        template = sample.get("template") or {}
        if (
            template.get("status") != "PASS"
            or template.get("prompt_all_ignored") is not True
            or template.get("assistant_target_nonempty") is not True
            or template.get("eos_in_assistant_target") is not True
            or template.get("truncation") != "none_by_parser"
        ):
            raise ValueError(f"B1 preflight 样本门失败：{sample.get('id')}")

    dev_manifest = load_json(args.dev_manifest)
    expected_dev_hash = ((dev_manifest.get("generated_files") or {}).get("dev") or {}).get("sha256")
    actual_dev_hash = sha256_file(args.dev)
    if dev_manifest.get("status") != "frozen_task_definitions_only" or expected_dev_hash != actual_dev_hash:
        raise ValueError("冻结 dev manifest 状态或 hash 漂移")
    dev = load_jsonl(args.dev)
    dev_ids = [str(row.get("task_id") or "") for row in dev]
    if len(dev) != 8 or not all(dev_ids) or len(set(dev_ids)) != 8:
        raise ValueError("冻结 dev 必须为 8 条唯一任务")
    if any(row.get("split") != "independent_eval_v1_dev" for row in dev):
        raise ValueError("dev 文件混入非 dev 任务")
    if Counter(str(row.get("workspace_mode")) for row in dev) != Counter({"novel": 4, "script": 4}):
        raise ValueError("dev 模态分布异常")
    if {int((row.get("length_spec") or {}).get("validator_target")) for row in dev} != set(EXPECTED_TARGETS):
        raise ValueError("dev 未覆盖四档目标")
    train_projects = {str(row.get("project_seed_id") or row.get("project_id") or "") for row in data}
    dev_projects = {str(row.get("project_seed_id") or row.get("project_id") or "") for row in dev}
    train_projects.discard("")
    dev_projects.discard("")
    overlap = sorted(train_projects & dev_projects)
    if overlap:
        raise ValueError(f"B1 train/dev 项目重叠：{overlap}")

    return {
        "schema_version": "sparkpen-b1-launch-gate-v1",
        "status": "PASS",
        "blind_file_read": False,
        "manifest_sha256": sha256_file(args.manifest),
        "hashes": actual_hashes,
        "train": {
            "rows": len(data),
            "new_rows": len(new_rows),
            "replay_rows": len(replay_rows),
            "modes": dict(sorted(mode_counts.items())),
            "targets": {str(key): value for key, value in sorted(target_counts.items())},
            "min_full_tokens": summary.get("min_full_tokens"),
            "max_full_tokens": summary.get("max_full_tokens"),
        },
        "dev": {"rows": len(dev), "sha256": actual_dev_hash, "project_overlap": overlap},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--commissions", type=Path, required=True)
    parser.add_argument("--new-assembly", type=Path, required=True)
    parser.add_argument("--new-assembly-manifest", type=Path, required=True)
    parser.add_argument("--new-commissions", type=Path, required=True)
    parser.add_argument("--replay-source-map", type=Path, required=True)
    parser.add_argument("--data-audit", type=Path, required=True)
    parser.add_argument("--context-preflight", type=Path, required=True)
    parser.add_argument("--dev-manifest", type=Path, required=True)
    parser.add_argument("--dev", type=Path, required=True)
    parser.add_argument("--max-seq-length", type=int, default=16384)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = validate(args)
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
