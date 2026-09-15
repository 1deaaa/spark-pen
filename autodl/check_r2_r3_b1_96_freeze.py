"""校验 96 条中期 SFT 的不可变输入和本地训练前门。

这个检查器只读取冻结候选、其审计产物和组合清单，不读取 dev/blind，也不读取
RuntimeCapture 原文件。它不加载模型、不创建 accepted 数据、不启动训练。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "sparkpen-autodl-r2-r3-b1-96-freeze-gate-v1"
MANIFEST_SCHEMA = "sparkpen-r2-r3-b1-real-capture-108-candidate-v1"
LABEL_RECIPE = "final_only_v1"
MAX_SEQ_LENGTH = 16_384

# 这些摘要是本轮开机包的冻结指纹；修改输入必须先产生新的研究决定和新 runner。
EXPECTED_HASHES = {
    "manifest": "ee43056b12ab146b446658c3f6b6215ca1ce918ce658de7b921bbbee5225551e",
    "data": "e4f8e4f48cc6c0d9c1f0b07b27b635118fca75af6c585716a92612b756bbaea8",
    "commissions": "f012073194813fa7631e612659ba5dcc7f80c66e4281db0935d91576bf810ce6",
    "data_audit": "c38f78d031caa2f086f1219672b98ed4b49d236c34773f505a5c467317cbaf28",
    "context_preflight": "443340f51fb703a6f531412eff0d6696c68743b28599a800775770c81f591526",
    "source_map": "123a7553088599905db547a35e900654a4dc5a7b7b62121b62aaa6bf43436ed0",
    "cross_batch_dedup": "c5e356dddb8eecf3fc849e0e9c792c33f492e05e8d2402a5df993c6d137ce919",
    "project_leakage": "87d5600b1eb90799420156acbc4b4c26975bd20bba139bd4843ec8131ede71c9",
}

EXPECTED_SOURCE_COUNTS = {"r2": 48, "r3": 16, "b1": 32}
EXPECTED_TARGET_COUNTS = {1200: 4, 1800: 28, 2600: 30, 3600: 30, 4800: 4}
EXPECTED_COUNTS = {
    "specialized_population": 80,
    "selected_medium_long": 64,
    "selected_medium_long_r2": 48,
    "selected_medium_long_r3": 16,
    "excluded_short_control": 16,
    "b1_count": 32,
    "real_capture_count": 12,
    "sft_record_count": 96,
}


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


def _ids(rows: list[dict[str, Any]], field: str = "id") -> list[str]:
    values = [str(row.get(field) or "") for row in rows]
    if not all(values) or len(values) != len(set(values)):
        raise ValueError(f"{field} 缺失或重复")
    return values


def _artifact_hash(manifest: dict[str, Any], name: str) -> str | None:
    artifact = (manifest.get("artifacts") or {}).get(name) or {}
    return str(artifact.get("sha256") or "") or None


def _check_status(value: Any, expected: str, label: str) -> None:
    if value != expected:
        raise ValueError(f"{label} 状态异常：{value!r} != {expected!r}")


def validate(freeze_root: Path, *, max_seq_length: int = MAX_SEQ_LENGTH) -> dict[str, Any]:
    """读取并验证冻结包，返回可落盘的门禁报告。"""

    root = freeze_root.expanduser().resolve()
    paths = {
        "manifest": root / "r2_r3_b1_real_capture_108_candidate_manifest.json",
        "data": root / "r2_r3_b1_20260915_96.jsonl",
        "commissions": root / "r2_r3_b1_20260915_96_commissions.jsonl",
        "data_audit": root / "r2_r3_b1_20260915_96_data_audit.jsonl",
        "context_preflight": root / "r2_r3_b1_20260915_96_context_preflight.json",
        "source_map": root / "source_map.jsonl",
        "cross_batch_dedup": root / "cross_batch_dedup.json",
        "project_leakage": root / "cross_batch_project_leakage.json",
    }
    missing = [f"{name}={path}" for name, path in paths.items() if not path.is_file()]
    if missing:
        raise FileNotFoundError("冻结输入缺失：" + "; ".join(missing))
    if max_seq_length != MAX_SEQ_LENGTH:
        raise ValueError(f"本 runner 只允许 {MAX_SEQ_LENGTH} token 窗口，实际 {max_seq_length}")

    actual_hashes = {name: sha256_file(path) for name, path in paths.items()}
    hash_drift = {
        name: {"actual": actual_hashes[name], "expected": expected}
        for name, expected in EXPECTED_HASHES.items()
        if actual_hashes[name] != expected
    }
    if hash_drift:
        raise ValueError(f"96 条冻结输入 hash 漂移：{hash_drift}")

    manifest = load_json(paths["manifest"])
    if manifest.get("schema_version") != MANIFEST_SCHEMA:
        raise ValueError("96 条 manifest schema_version 漂移")
    if manifest.get("candidate_status") != "candidate_not_accepted":
        raise ValueError("96 条候选必须保持 candidate_not_accepted")
    if manifest.get("accepted_written") is not False:
        raise ValueError("96 条候选不得写入 accepted")
    if manifest.get("literary_review_completed") is not False:
        raise ValueError("文学验收边界异常")
    if manifest.get("training_authorization") is not False:
        raise ValueError("manifest 不得伪装为训练授权")
    if manifest.get("label_recipe") != LABEL_RECIPE:
        raise ValueError("96 条 label_recipe 不是 final_only_v1")

    counts = manifest.get("counts") or {}
    if counts != EXPECTED_COUNTS:
        raise ValueError(f"manifest 数量漂移：{counts}")
    target_counts = manifest.get("target_counts") or {}
    normalized_targets = {int(key): int(value) for key, value in target_counts.items()}
    if normalized_targets != EXPECTED_TARGET_COUNTS:
        raise ValueError(f"manifest target_counts 漂移：{normalized_targets}")

    artifact_names = {
        "data": "final_sft_jsonl",
        "commissions": "final_commissions",
        "data_audit": "final_data_audit",
        "context_preflight": "context_preflight_json",
        "source_map": "source_map",
        "cross_batch_dedup": "cross_batch_dedup",
        "project_leakage": "project_leakage",
    }
    artifact_drift = {
        file_key: {
            "manifest": _artifact_hash(manifest, artifact_key),
            "actual": actual_hashes[file_key],
        }
        for file_key, artifact_key in artifact_names.items()
        if _artifact_hash(manifest, artifact_key) != actual_hashes[file_key]
    }
    if artifact_drift:
        raise ValueError(f"manifest artifact hash 不一致：{artifact_drift}")

    data = load_jsonl(paths["data"])
    commissions = load_jsonl(paths["commissions"])
    audits = load_jsonl(paths["data_audit"])
    source_map = load_jsonl(paths["source_map"])
    data_ids = _ids(data)
    if len(data) != 96 or len(commissions) != 96 or len(audits) != 96 or len(source_map) != 96:
        raise ValueError(
            f"96 条输入行数异常：data={len(data)}, commissions={len(commissions)}, "
            f"audit={len(audits)}, source_map={len(source_map)}"
        )
    if _ids(commissions) != data_ids or _ids(audits) != data_ids or _ids(source_map) != data_ids:
        raise ValueError("data/commissions/audit/source_map 的 ID 或顺序不一致")
    commission_by_id = {str(row["id"]): row for row in commissions}
    for row in data:
        sample_id = str(row["id"])
        declared_target = (row.get("length_spec") or {}).get("explicit_target_chars")
        commissioned_target = commission_by_id[sample_id].get("target_chars")
        if declared_target is not None and int(declared_target) != int(commissioned_target):
            raise ValueError(f"{sample_id}: length target 与 commission 不一致")

    short_ids = set((manifest.get("audit_boundaries") or {}).get("excluded_short_control_ids") or [])
    if len(short_ids) != EXPECTED_COUNTS["excluded_short_control"]:
        raise ValueError("隔离短控制 ID 数量异常")
    if short_ids & set(data_ids):
        raise ValueError("最终 96 条混入了 R2 短控制")

    for row in data:
        sample_id = str(row.get("id"))
        if row.get("split") != "train":
            raise ValueError(f"{sample_id}: split 必须为 train")
        if row.get("schema_version") != "sparkpen-sft-2":
            raise ValueError(f"{sample_id}: schema_version 异常")
        if row.get("label_recipe") != LABEL_RECIPE:
            raise ValueError(f"{sample_id}: label_recipe 异常")
        if row.get("tools"):
            raise ValueError(f"{sample_id}: final_only_v1 不得带工具消息")
        messages = row.get("messages")
        roles = [item.get("role") for item in messages] if isinstance(messages, list) else []
        if roles != ["system", "user", "assistant"]:
            raise ValueError(f"{sample_id}: 消息角色不是 system/user/assistant")
        assistant = messages[-1].get("content")
        if not isinstance(assistant, str) or not assistant.startswith("<conception>"):
            raise ValueError(f"{sample_id}: assistant 缺少 conception 起始块")
        if "<think>" in assistant or "</think>" in assistant:
            raise ValueError(f"{sample_id}: assistant 含 think 标签")
        if (row.get("assembly") or {}).get("status") != "candidate_not_accepted":
            raise ValueError(f"{sample_id}: assembly 状态越界")

    target_counts_actual = Counter(int(row.get("target_chars")) for row in commissions)
    if dict(target_counts_actual) != EXPECTED_TARGET_COUNTS:
        raise ValueError(f"commission target 分布异常：{dict(target_counts_actual)}")
    source_counts = Counter(str(row.get("source_batch")) for row in source_map)
    if dict(source_counts) != EXPECTED_SOURCE_COUNTS:
        raise ValueError(f"source_map 来源分布异常：{dict(source_counts)}")
    allowed_source_statuses = {
        "r2": "candidate_not_accepted",
        "r3": "candidate_not_accepted",
        "b1": "candidate_frozen_not_accepted",
    }
    for row in source_map:
        source_batch = str(row.get("source_batch") or "")
        if row.get("candidate_status") != allowed_source_statuses.get(source_batch):
            raise ValueError(f"source_map 状态异常：{row.get('id')} / {row.get('candidate_status')}")
    project_count = len({str(row.get("project_seed_id") or "") for row in source_map})
    if project_count != 29:
        raise ValueError(f"最终输入项目数异常：{project_count}")

    if any(row.get("verdict") != "PASS" for row in audits):
        raise ValueError("96 条 data audit 存在非 PASS")
    audit_ids = _ids(audits)
    if audit_ids != data_ids:
        raise ValueError("data audit ID 顺序异常")

    preflight = load_json(paths["context_preflight"])
    _check_status(preflight.get("status"), "PASS", "context preflight")
    summary = preflight.get("summary") or {}
    for key, expected in {
        "total": 96,
        "deterministic_pass": 96,
        "structure_pass": 96,
        "over_16384": 0,
    }.items():
        if summary.get(key) != expected:
            raise ValueError(f"context preflight {key} 异常：{summary.get(key)!r} != {expected!r}")
    if int(summary.get("max_full_tokens") or 0) >= max_seq_length:
        raise ValueError("context preflight 超出 16,384 token 训练窗口")
    preflight_samples = preflight.get("samples") or []
    if len(preflight_samples) != 96 or _ids(preflight_samples) != data_ids:
        raise ValueError("context preflight 样本 ID 不闭合")
    for sample in preflight_samples:
        template = sample.get("template") or {}
        if (
            template.get("status") != "PASS"
            or template.get("prompt_all_ignored") is not True
            or template.get("assistant_target_nonempty") is not True
            or template.get("eos_in_assistant_target") is not True
            or template.get("truncation") != "none_by_parser"
        ):
            raise ValueError(f"context preflight 样本门失败：{sample.get('id')}")

    dedup = load_json(paths["cross_batch_dedup"])
    _check_status(dedup.get("status"), "PASS", "跨批次去重")
    if dedup.get("exact_duplicate_groups") or dedup.get("near_duplicate_pairs"):
        raise ValueError("跨批次去重报告仍有重复组或近重复对")
    leakage = load_json(paths["project_leakage"])
    _check_status(leakage.get("status"), "PASS", "项目泄漏")
    checks = leakage.get("checks") or []
    if len(checks) != 2 or any(item.get("status") != "PASS" or item.get("overlap") for item in checks):
        raise ValueError("train/dev/blind 项目泄漏门失败")

    real_capture = manifest.get("real_capture_evidence") or {}
    if real_capture.get("audit_status") != "PASS":
        raise ValueError("真实 capture 审计不是 PASS")
    if (
        real_capture.get("population_count") != 25
        or real_capture.get("selected_count") != 12
        or real_capture.get("accepted_for_training") is not False
        or real_capture.get("sft_rows") != 0
    ):
        raise ValueError("真实 capture 不应进入 96 条 SFT")
    selected_capture_ids = set(real_capture.get("selected_capture_ids") or [])
    if selected_capture_ids & set(data_ids):
        raise ValueError("真实 capture ID 混入 96 条 SFT")

    return {
        "schema_version": SCHEMA_VERSION,
        "status": "PASS",
        "candidate_status": manifest["candidate_status"],
        "accepted_written": False,
        "training_authorization": False,
        "blind_file_read": False,
        "label_recipe": LABEL_RECIPE,
        "max_seq_length": max_seq_length,
        "counts": EXPECTED_COUNTS,
        "source_counts": EXPECTED_SOURCE_COUNTS,
        "target_counts": {str(key): value for key, value in EXPECTED_TARGET_COUNTS.items()},
        "real_capture": {"population": 25, "pass": 14, "reject": 11, "selected": 12, "sft_rows": 0},
        "excluded_short_control": {"count": 16, "included_in_sft": False},
        "context_preflight": {
            "status": "PASS",
            "deterministic_pass": summary["deterministic_pass"],
            "structure_pass": summary["structure_pass"],
            "max_full_tokens": summary["max_full_tokens"],
        },
        "inputs": {
            name: {"path": str(path), "sha256": actual_hashes[name]}
            for name, path in paths.items()
        },
        "training_recipe": {
            "epochs": 2,
            "optimizer_steps": 192,
            "batch_size": 1,
            "gradient_accumulation_steps": 1,
            "learning_rate": 1e-4,
            "max_seq_length": 16_384,
            "load_in_8bit": True,
            "compute_dtype": "bfloat16",
            "gradient_checkpointing": "standard",
            "cpu_offload": False,
            "checkpoint_steps": [96, 192],
            "label_recipe": LABEL_RECIPE,
        },
        "policy": {
            "cloud_baseline": False,
            "cloud_dev_eval": False,
            "cloud_blind_read": False,
            "merge_q8_in_this_runner": False,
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
        print(f"96 条冻结门禁 FAIL：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
