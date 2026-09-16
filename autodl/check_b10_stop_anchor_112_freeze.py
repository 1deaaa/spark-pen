"""校验 B10 终止锚点 112 条冻结包与训练配方。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "sparkpen-autodl-b10-stop-anchor-112-freeze-gate-v1"
MANIFEST_SCHEMA = "sparkpen-b10-stop-anchor-112-freeze-v1"
LABEL_RECIPE = "final_only_v1"
MAX_SEQ_LENGTH = 16_384
EXPECTED_HASHES = {
    "manifest": "4bf492555e06202b612fa97968e4dfb8648c7e4434768b10c6bb9d4e451c6e2d",
    "data": "97c61e07b57041e955fd2b5669f2bb9e57c3737ddcf9f79dabe501a07b926ea2",
    "commissions": "2b4247ae3171f546593eeee11ae9c89a42036417424a9abe8ea8a93987a08b3b",
    "source_map": "9af3e355e9faf580544591cdc43a00eca046bc3c21e777e16e54332c019334df",
    "dedup": "aee3d423c721511bd53ad4c12114407157e3564f22c3a4e0d594b834267a283f",
    "data_audit": "fffd41486548e432cbbd0e60be3b87fd2c134d649252a93b832e9919dd93e16b",
    "context_preflight": "f6bc883f86444e153ad5b75a9a1682debcf51787b5beca1206f9d34f4a2ca455",
}
EXPECTED_TARGET_COUNTS = {900: 8, 1200: 12, 1800: 28, 2600: 30, 3600: 30, 4800: 4}
EXPECTED_MODE_COUNTS = {"novel": 60, "script": 52}
EXPECTED_SOURCE_COUNTS = {"r2": 48, "r3": 16, "b1": 32, "r2_stop_anchor": 16}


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
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_no} 不是 JSON 对象")
        rows.append(value)
    return rows


def unique_ids(rows: list[dict[str, Any]], label: str) -> list[str]:
    ids = [str(row.get("id") or "") for row in rows]
    if not all(ids) or len(ids) != len(set(ids)):
        raise ValueError(f"{label} 的 ID 缺失或重复")
    return ids


def validate(freeze_root: Path, *, max_seq_length: int = MAX_SEQ_LENGTH) -> dict[str, Any]:
    root = freeze_root.expanduser().resolve()
    paths = {
        "manifest": root / "manifest.json",
        "data": root / "b10_stop_anchor_112.jsonl",
        "commissions": root / "b10_stop_anchor_112_commissions.jsonl",
        "source_map": root / "source_map.jsonl",
        "dedup": root / "dedup.json",
        "data_audit": root / "data_audit.jsonl",
        "context_preflight": root / "context_preflight.json",
    }
    missing = [f"{name}={path}" for name, path in paths.items() if not path.is_file()]
    if missing:
        raise FileNotFoundError("B10 冻结输入缺失：" + "; ".join(missing))
    if max_seq_length != MAX_SEQ_LENGTH:
        raise ValueError(f"B10 runner 只允许 {MAX_SEQ_LENGTH} token 窗口，实际 {max_seq_length}")

    actual_hashes = {name: sha256_file(path) for name, path in paths.items()}
    drift = {
        name: {"actual": actual_hashes[name], "expected": expected}
        for name, expected in EXPECTED_HASHES.items()
        if actual_hashes[name] != expected
    }
    if drift:
        raise ValueError(f"B10 冻结输入 hash 漂移：{drift}")

    manifest = load_json(paths["manifest"])
    if manifest.get("schema_version") != MANIFEST_SCHEMA:
        raise ValueError("B10 manifest schema_version 漂移")
    expected_manifest_state = {
        "status": "candidate_frozen_not_trained",
        "training_authorization": False,
        "accepted_written": False,
        "blind_file_read": False,
        "primary_changed_variable": "supervision_distribution_with_unique_stop_anchors",
    }
    for key, expected in expected_manifest_state.items():
        if manifest.get(key) != expected:
            raise ValueError(f"B10 manifest {key} 漂移：{manifest.get(key)!r} != {expected!r}")
    policy = manifest.get("policy") or {}
    for key in ("agy_called", "cloud_started", "training_performed", "oversampling", "custom_loss", "cloud_baseline", "blind_read"):
        if policy.get(key) is not False:
            raise ValueError(f"B10 manifest policy.{key} 必须为 false")

    summary = manifest.get("summary") or {}
    if (
        summary.get("sample_count") != 112
        or summary.get("base_count") != 96
        or summary.get("stop_anchor_count") != 16
        or summary.get("project_count") != 29
        or summary.get("project_set_unchanged") is not True
    ):
        raise ValueError(f"B10 manifest 数量或项目边界异常：{summary}")
    if {int(key): int(value) for key, value in (summary.get("target_counts") or {}).items()} != EXPECTED_TARGET_COUNTS:
        raise ValueError("B10 manifest 目标分布漂移")
    if summary.get("mode_counts") != EXPECTED_MODE_COUNTS or summary.get("source_counts") != EXPECTED_SOURCE_COUNTS:
        raise ValueError("B10 manifest 模式或来源分布漂移")

    artifact_names = {
        "data": "data",
        "commissions": "commissions",
        "source_map": "source_map",
        "dedup": "dedup",
        "data_audit": "data_audit",
        "context_preflight": "context_preflight",
    }
    artifacts = manifest.get("artifacts") or {}
    for file_key, artifact_key in artifact_names.items():
        if (artifacts.get(artifact_key) or {}).get("sha256") != actual_hashes[file_key]:
            raise ValueError(f"B10 manifest artifact hash 不一致：{artifact_key}")

    data = load_jsonl(paths["data"])
    commissions = load_jsonl(paths["commissions"])
    source_map = load_jsonl(paths["source_map"])
    audits = load_jsonl(paths["data_audit"])
    ids = unique_ids(data, "B10 data")
    if not all(len(rows) == 112 for rows in (data, commissions, source_map, audits)):
        raise ValueError(
            f"B10 行数异常：data={len(data)}, commissions={len(commissions)}, "
            f"source_map={len(source_map)}, audit={len(audits)}"
        )
    if unique_ids(commissions, "B10 commissions") != ids or unique_ids(source_map, "B10 source map") != ids or unique_ids(audits, "B10 audit") != ids:
        raise ValueError("B10 data/commissions/source_map/audit 的 ID 或顺序不闭合")

    commission_by_id = {str(row["id"]): row for row in commissions}
    for row in data:
        sample_id = str(row["id"])
        if row.get("split") != "train" or row.get("schema_version") != "sparkpen-sft-2":
            raise ValueError(f"{sample_id}: split/schema 异常")
        if row.get("label_recipe") != LABEL_RECIPE or row.get("tools"):
            raise ValueError(f"{sample_id}: final_only_v1 或 tools 异常")
        messages = row.get("messages") or []
        if [message.get("role") for message in messages] != ["system", "user", "assistant"]:
            raise ValueError(f"{sample_id}: 消息角色异常")
        assistant = messages[-1].get("content")
        if not isinstance(assistant, str) or not assistant.startswith("<conception>") or "<think>" in assistant:
            raise ValueError(f"{sample_id}: assistant 结构异常")
        target = int((row.get("length_spec") or {}).get("explicit_target_chars") or 0)
        if int(commission_by_id[sample_id].get("target_chars") or 0) != target:
            raise ValueError(f"{sample_id}: data/commission target 不一致")
    target_counts = Counter(int((row.get("length_spec") or {}).get("explicit_target_chars") or 0) for row in data)
    mode_counts = Counter(str(row.get("workspace_mode") or "") for row in data)
    source_counts = Counter(str(row.get("source_batch") or "") for row in source_map)
    if dict(target_counts) != EXPECTED_TARGET_COUNTS or dict(mode_counts) != EXPECTED_MODE_COUNTS or dict(source_counts) != EXPECTED_SOURCE_COUNTS:
        raise ValueError("B10 实际目标、模式或来源分布漂移")

    anchors = [row for row in source_map if row.get("source_batch") == "r2_stop_anchor"]
    anchor_ids = {str(row["id"]) for row in anchors}
    if len(anchor_ids) != 16 or anchor_ids != set(ids[-16:]):
        raise ValueError("B10 终止锚点必须是唯一的末尾 16 条")
    data_by_id = {str(row["id"]): row for row in data}
    for sample_id in anchor_ids:
        row = data_by_id[sample_id]
        if int((row.get("length_spec") or {}).get("explicit_target_chars") or 0) not in {900, 1200}:
            raise ValueError(f"{sample_id}: 锚点长度异常")
        if (row.get("story_scope") or {}).get("must_stop_after_current_unit") is not True:
            raise ValueError(f"{sample_id}: 锚点缺少 Story Unit 停止边界")
        validators = row.get("validators") or {}
        if not all(validators.get(key) is True for key in ("format_pass", "single_story_unit_pass", "length_pass")):
            raise ValueError(f"{sample_id}: 锚点硬门未通过")

    if any(row.get("verdict") != "PASS" for row in audits):
        raise ValueError("B10 data audit 存在非 PASS")
    dedup = load_json(paths["dedup"])
    if dedup.get("status") != "PASS" or dedup.get("exact_duplicate_groups") or dedup.get("near_duplicate_pairs"):
        raise ValueError("B10 去重门失败")
    preflight = load_json(paths["context_preflight"])
    preflight_summary = preflight.get("summary") or {}
    for key, expected in {"total": 112, "deterministic_pass": 112, "structure_pass": 112, "over_16384": 0}.items():
        if preflight_summary.get(key) != expected:
            raise ValueError(f"B10 context preflight {key} 异常")
    if preflight.get("status") != "PASS" or int(preflight_summary.get("max_full_tokens") or 0) >= max_seq_length:
        raise ValueError("B10 context preflight 状态或最大长度异常")
    samples = preflight.get("samples") or []
    if len(samples) != 112 or unique_ids(samples, "B10 preflight") != ids:
        raise ValueError("B10 preflight 样本不闭合")
    for sample in samples:
        template = sample.get("template") or {}
        if (
            template.get("status") != "PASS"
            or template.get("prompt_all_ignored") is not True
            or template.get("assistant_target_nonempty") is not True
            or template.get("eos_in_assistant_target") is not True
            or template.get("truncation") != "none_by_parser"
        ):
            raise ValueError(f"{sample.get('id')}: context preflight 样本门失败")

    return {
        "schema_version": SCHEMA_VERSION,
        "status": "PASS",
        "candidate_status": "candidate_frozen_not_trained",
        "training_authorization": True,
        "blind_file_read": False,
        "label_recipe": LABEL_RECIPE,
        "max_seq_length": max_seq_length,
        "sample_count": 112,
        "base_count": 96,
        "stop_anchor_count": 16,
        "project_count": 29,
        "target_counts": {str(key): value for key, value in EXPECTED_TARGET_COUNTS.items()},
        "mode_counts": EXPECTED_MODE_COUNTS,
        "source_counts": EXPECTED_SOURCE_COUNTS,
        "context_preflight": {
            "status": "PASS",
            "max_full_tokens": preflight_summary["max_full_tokens"],
            "deterministic_pass": 112,
            "structure_pass": 112,
        },
        "inputs": {name: {"path": str(path), "sha256": actual_hashes[name]} for name, path in paths.items()},
        "experiment": {
            "id": "B10",
            "hypothesis": manifest["hypothesis"],
            "primary_changed_variable": "supervision_distribution_with_unique_stop_anchors",
            "comparison": "B9 96 条 / 1 epoch / lr=5e-5",
            "interpretation_limit": (
                "16 条锚点均为既有项目 u04；可直接检验自然 EOS/短输出切换，"
                "对任意中间 Story Unit 边界只提供间接证据。"
            ),
        },
        "training_recipe": {
            "requested_epochs": 1,
            "optimizer_steps": 112,
            "effective_epochs": 1.0,
            "batch_size": 1,
            "gradient_accumulation_steps": 1,
            "learning_rate": 5e-5,
            "max_seq_length": MAX_SEQ_LENGTH,
            "load_in_8bit": True,
            "compute_dtype": "bfloat16",
            "gradient_checkpointing": "standard",
            "cpu_offload": False,
            "checkpoint_steps": [56, 112],
            "label_recipe": LABEL_RECIPE,
            "oversampling": False,
            "custom_loss": False,
        },
        "policy": {
            "agy_called": False,
            "cloud_baseline": False,
            "cloud_dev_eval_in_training_runner": False,
            "cloud_blind_read": False,
            "merge_q8_in_training_runner": False,
            "shutdown": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-root", type=Path, required=True)
    parser.add_argument("--max-seq-length", type=int, default=MAX_SEQ_LENGTH)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = validate(args.freeze_root, max_seq_length=args.max_seq_length)
    except Exception as exc:
        print(f"B10 冻结门 FAIL：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
