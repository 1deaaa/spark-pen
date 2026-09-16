"""构建 B10 的 112 条终止锚点候选冻结包。

B10 只改变监督数据分布：在既有 96 条冻结数据后追加 16 条此前隔离的
900/1200 字符短 Story Unit。脚本不改写正文、不复制样本、不读取 blind，也不
启动训练。确定性正文审计和 tokenizer 预检由既有入口在装配后重新执行。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PEN_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE_ROOT = PEN_ROOT / ".tmp" / "r2-380-production" / "final" / "combined-108-20260915"
DEFAULT_R2_ROOT = PEN_ROOT / ".tmp" / "r2-380-production" / "final"
DEFAULT_OUTPUT_ROOT = PEN_ROOT / ".tmp" / "b10-stop-anchor-112-20260916"
DEFAULT_TOKENIZER = Path(r"D:\unsloth-workspace\models\qwopus-v3")
DEFAULT_PYTHON = Path(r"D:\APP\conda\envs\unsloth\python.exe")

BASE_DATA = "r2_r3_b1_20260915_96.jsonl"
BASE_COMMISSIONS = "r2_r3_b1_20260915_96_commissions.jsonl"
BASE_SOURCE_MAP = "source_map.jsonl"
ANCHOR_DATA = "excluded_short_control_r2_16.jsonl"
R2_COMMISSIONS = "r2_380_20260915_commissions.jsonl"


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_no} 不是 JSON 对象")
        rows.append(value)
    return rows


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows),
        encoding="utf-8",
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _unique_ids(rows: list[dict[str, Any]], label: str) -> list[str]:
    ids = [str(row.get("id") or "") for row in rows]
    if not all(ids) or len(ids) != len(set(ids)):
        raise ValueError(f"{label} 的 ID 缺失或重复")
    return ids


def _assistant_content(row: dict[str, Any]) -> str:
    messages = row.get("messages") or []
    if not messages or messages[-1].get("role") != "assistant":
        raise ValueError(f"{row.get('id')}: 最后一条消息不是 assistant")
    content = messages[-1].get("content")
    if not isinstance(content, str) or not content.startswith("<conception>"):
        raise ValueError(f"{row.get('id')}: assistant 正文结构异常")
    return content


def _normalized_ngrams(text: str, width: int = 8) -> set[str]:
    compact = "".join(text.split()).casefold()
    if len(compact) < width:
        return {compact} if compact else set()
    return {compact[index : index + width] for index in range(len(compact) - width + 1)}


def dedup_report(rows: list[dict[str, Any]]) -> dict[str, Any]:
    contents = {str(row["id"]): _assistant_content(row) for row in rows}
    exact: dict[str, list[str]] = defaultdict(list)
    for sample_id, content in contents.items():
        normalized = "".join(content.split()).casefold()
        exact[hashlib.sha256(normalized.encode("utf-8")).hexdigest()].append(sample_id)
    exact_groups = [ids for ids in exact.values() if len(ids) > 1]

    near_pairs: list[dict[str, Any]] = []
    grams = {sample_id: _normalized_ngrams(content) for sample_id, content in contents.items()}
    ids = sorted(contents)
    for index, left_id in enumerate(ids):
        for right_id in ids[index + 1 :]:
            left, right = grams[left_id], grams[right_id]
            score = len(left & right) / max(1, len(left | right))
            if score >= 0.85:
                near_pairs.append({"left": left_id, "right": right_id, "eight_gram_jaccard": round(score, 6)})
    return {
        "schema_version": "sparkpen-b10-dedup-v1",
        "sample_count": len(rows),
        "exact_duplicate_groups": exact_groups,
        "near_duplicate_pairs": near_pairs,
        "near_duplicate_threshold": 0.85,
        "status": "PASS" if not exact_groups and not near_pairs else "FAIL",
    }


def build_bundle(source_root: Path, r2_root: Path) -> dict[str, Any]:
    base_data_path = source_root / BASE_DATA
    base_commissions_path = source_root / BASE_COMMISSIONS
    base_source_map_path = source_root / BASE_SOURCE_MAP
    anchor_data_path = source_root / ANCHOR_DATA
    r2_commissions_path = r2_root / R2_COMMISSIONS
    paths = {
        "base_data": base_data_path,
        "base_commissions": base_commissions_path,
        "base_source_map": base_source_map_path,
        "anchor_data": anchor_data_path,
        "r2_commissions": r2_commissions_path,
    }
    missing = [f"{name}={path}" for name, path in paths.items() if not path.is_file()]
    if missing:
        raise FileNotFoundError("B10 输入缺失：" + "; ".join(missing))

    base_rows = read_jsonl(base_data_path)
    anchor_rows = read_jsonl(anchor_data_path)
    base_commissions = read_jsonl(base_commissions_path)
    base_source_map = read_jsonl(base_source_map_path)
    r2_commissions = read_jsonl(r2_commissions_path)
    base_ids = _unique_ids(base_rows, "base data")
    anchor_ids = _unique_ids(anchor_rows, "anchor data")
    if len(base_rows) != 96 or len(anchor_rows) != 16:
        raise ValueError(f"B10 输入数量异常：base={len(base_rows)}, anchor={len(anchor_rows)}")
    if set(base_ids) & set(anchor_ids):
        raise ValueError("终止锚点与原 96 条发生 ID 重叠")
    if _unique_ids(base_commissions, "base commissions") != base_ids:
        raise ValueError("原 96 条 data/commission 顺序不闭合")
    if _unique_ids(base_source_map, "base source map") != base_ids:
        raise ValueError("原 96 条 data/source map 顺序不闭合")

    base_projects = {str(row.get("project_seed_id") or "") for row in base_rows}
    anchor_projects = {str(row.get("project_seed_id") or "") for row in anchor_rows}
    if not anchor_projects or not anchor_projects <= base_projects:
        raise ValueError("终止锚点引入了原 96 条之外的新项目，不能复用既有 split 隔离证明")

    for row in anchor_rows:
        sample_id = str(row["id"])
        target = int((row.get("length_spec") or {}).get("explicit_target_chars") or 0)
        if target not in {900, 1200}:
            raise ValueError(f"{sample_id}: 终止锚点目标不是 900/1200")
        if (row.get("story_scope") or {}).get("must_stop_after_current_unit") is not True:
            raise ValueError(f"{sample_id}: 缺少单 Story Unit 停止边界")
        validators = row.get("validators") or {}
        for key in ("format_pass", "single_story_unit_pass", "length_pass"):
            if validators.get(key) is not True:
                raise ValueError(f"{sample_id}: {key} 未通过")
        _assistant_content(row)

    r2_commission_by_id = {str(row.get("id") or ""): row for row in r2_commissions}
    anchor_commissions = []
    for sample_id in anchor_ids:
        commission = r2_commission_by_id.get(sample_id)
        if commission is None:
            raise ValueError(f"{sample_id}: R2 commission 缺失")
        anchor_commissions.append(commission)

    anchor_source_map = [
        {
            "id": str(row["id"]),
            "source_batch": "r2_stop_anchor",
            "target_chars": int((row.get("length_spec") or {})["explicit_target_chars"]),
            "project_seed_id": str(row["project_seed_id"]),
            "source_data": str(anchor_data_path.resolve()),
            "candidate_status": "candidate_not_accepted",
            "anchor_role": "natural_termination_and_story_unit_boundary",
        }
        for row in anchor_rows
    ]
    data = [*base_rows, *anchor_rows]
    commissions = [*base_commissions, *anchor_commissions]
    source_map = [*base_source_map, *anchor_source_map]
    data_ids = _unique_ids(data, "B10 data")
    if _unique_ids(commissions, "B10 commissions") != data_ids:
        raise ValueError("B10 data/commission 顺序不闭合")
    if _unique_ids(source_map, "B10 source map") != data_ids:
        raise ValueError("B10 data/source map 顺序不闭合")

    dedup = dedup_report(data)
    if dedup["status"] != "PASS":
        raise ValueError("B10 组合数据出现正文重复")
    target_counts = Counter(int((row.get("length_spec") or {}).get("explicit_target_chars") or 0) for row in data)
    mode_counts = Counter(str(row.get("workspace_mode") or "") for row in data)
    source_counts = Counter(str(row.get("source_batch") or "") for row in source_map)
    return {
        "data": data,
        "commissions": commissions,
        "source_map": source_map,
        "dedup": dedup,
        "summary": {
            "sample_count": len(data),
            "base_count": len(base_rows),
            "stop_anchor_count": len(anchor_rows),
            "project_count": len(base_projects),
            "project_set_unchanged": anchor_projects <= base_projects,
            "mode_counts": dict(mode_counts),
            "target_counts": {str(key): value for key, value in sorted(target_counts.items())},
            "source_counts": dict(source_counts),
        },
        "input_paths": paths,
        "input_hashes": {name: sha256_file(path) for name, path in paths.items()},
    }


def run_checked(command: list[str]) -> None:
    completed = subprocess.run(command, cwd=PEN_ROOT, text=True)
    if completed.returncode != 0:
        raise RuntimeError(f"命令失败（{completed.returncode}）：{command}")


def prepare(source_root: Path, r2_root: Path, output_root: Path, tokenizer: Path, python: Path) -> dict[str, Any]:
    if output_root.exists():
        raise FileExistsError(f"拒绝覆盖既有 B10 输出：{output_root}")
    if not tokenizer.is_dir():
        raise FileNotFoundError(f"tokenizer 目录不存在：{tokenizer}")
    if not python.is_file():
        raise FileNotFoundError(f"Python 不存在：{python}")

    bundle = build_bundle(source_root.resolve(), r2_root.resolve())
    output_root.mkdir(parents=True)
    data_path = output_root / "b10_stop_anchor_112.jsonl"
    commissions_path = output_root / "b10_stop_anchor_112_commissions.jsonl"
    source_map_path = output_root / "source_map.jsonl"
    dedup_path = output_root / "dedup.json"
    audit_path = output_root / "data_audit.jsonl"
    preflight_json = output_root / "context_preflight.json"
    preflight_md = output_root / "context_preflight.md"
    write_jsonl(data_path, bundle["data"])
    write_jsonl(commissions_path, bundle["commissions"])
    write_jsonl(source_map_path, bundle["source_map"])
    write_json(dedup_path, bundle["dedup"])

    run_checked([
        str(python), str(PEN_ROOT / "sft-data-gen" / "data_audit.py"), str(data_path),
        "--commissions", str(commissions_path), "--label-recipe", "final_only_v1", "-o", str(audit_path),
    ])
    run_checked([
        str(python), str(PEN_ROOT / "sft-data-gen" / "preflight_context_audit.py"),
        "--data", str(data_path), "--model", str(tokenizer), "--out-json", str(preflight_json),
        "--out-md", str(preflight_md), "--label-recipe", "final_only_v1",
    ])
    audits = read_jsonl(audit_path)
    preflight = json.loads(preflight_json.read_text(encoding="utf-8"))
    if len(audits) != 112 or any(row.get("verdict") != "PASS" for row in audits):
        raise RuntimeError("B10 data audit 未达到 112/112 PASS")
    summary = preflight.get("summary") or {}
    if preflight.get("status") != "PASS" or summary.get("total") != 112 or summary.get("over_16384") != 0:
        raise RuntimeError("B10 tokenizer/context preflight 未通过")

    artifacts = {
        "data": data_path,
        "commissions": commissions_path,
        "source_map": source_map_path,
        "dedup": dedup_path,
        "data_audit": audit_path,
        "context_preflight": preflight_json,
        "context_preflight_markdown": preflight_md,
    }
    manifest = {
        "schema_version": "sparkpen-b10-stop-anchor-112-freeze-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "candidate_frozen_not_trained",
        "training_authorization": False,
        "accepted_written": False,
        "blind_file_read": False,
        "hypothesis": (
            "在不改变训练内核的前提下，提高合规短单元自然终止样本的曝光密度，"
            "可保留 ARC 协议能力并改善自然 EOS、长度响应和 Story Unit 停止率。"
        ),
        "primary_changed_variable": "supervision_distribution_with_unique_stop_anchors",
        "comparison": "B9 96 条 / 1 epoch / lr=5e-5",
        "summary": bundle["summary"],
        "input_hashes": bundle["input_hashes"],
        "artifacts": {
            name: {"path": str(path.resolve()), "bytes": path.stat().st_size, "sha256": sha256_file(path)}
            for name, path in artifacts.items()
        },
        "preflight_summary": summary,
        "project_isolation_proof": {
            "project_set_unchanged": True,
            "reason": "16 条锚点所属项目全部已存在于原 96 条训练集；不读取 blind，复用原冻结项目隔离证明。",
        },
        "policy": {
            "agy_called": False,
            "cloud_started": False,
            "training_performed": False,
            "oversampling": False,
            "custom_loss": False,
            "cloud_baseline": False,
            "blind_read": False,
        },
    }
    manifest_path = output_root / "manifest.json"
    write_json(manifest_path, manifest)
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=DEFAULT_SOURCE_ROOT)
    parser.add_argument("--r2-root", type=Path, default=DEFAULT_R2_ROOT)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--tokenizer", type=Path, default=DEFAULT_TOKENIZER)
    parser.add_argument("--python", type=Path, default=DEFAULT_PYTHON)
    parser.add_argument("--plan", action="store_true", help="只验证输入和打印组合摘要，不写文件")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        if args.plan:
            bundle = build_bundle(args.source_root.resolve(), args.r2_root.resolve())
            print(json.dumps({"status": "READY", **bundle["summary"], "dedup": bundle["dedup"]}, ensure_ascii=False, indent=2))
            return 0
        result = prepare(args.source_root, args.r2_root, args.output_root, args.tokenizer, args.python)
    except Exception as exc:
        print(f"B10 冻结包构建 FAIL：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
