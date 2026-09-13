"""把已冻结的 dev/blind 任务合并为一次不可变评测输入。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve()
BENCH_ROOT = HERE.parents[1]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from independent_eval.freeze_eval import load_jsonl, validate_frozen_files  # noqa: E402


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def _write_immutable(path: Path, payload: bytes) -> str:
    if path.exists():
        existing = path.read_bytes()
        if existing != payload:
            raise RuntimeError(f"不可变评测输入已存在且内容漂移：{path}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


def merge(tasks_root: Path, output: Path, manifest_output: Path) -> dict[str, Any]:
    tasks_root = tasks_root.resolve()
    output = output.resolve()
    manifest_output = manifest_output.resolve()
    source_manifest_path = tasks_root / "manifest.json"
    if not source_manifest_path.is_file():
        raise FileNotFoundError(f"独立评测 manifest 不存在：{source_manifest_path}")
    validation = validate_frozen_files(tasks_root, source_manifest_path)
    if validation["status"] != "PASS":
        raise RuntimeError(f"独立评测冻结校验失败：{validation['failures']}")
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    expected_files = source_manifest.get("generated_files") or {}
    rows: list[dict[str, Any]] = []
    split_files: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    for split in ("dev", "blind"):
        path = tasks_root / f"{split}.jsonl"
        actual_hash = sha256_file(path)
        expected_hash = (expected_files.get(split) or {}).get("sha256")
        if expected_hash and expected_hash != actual_hash:
            raise RuntimeError(f"{split} 冻结任务 hash 漂移：{actual_hash} != {expected_hash}")
        split_rows = load_jsonl(path)
        for row in split_rows:
            task_id = str(row.get("task_id") or "")
            if not task_id or task_id in seen:
                raise RuntimeError(f"合并评测 task_id 缺失或重复：{task_id!r}")
            if row.get("split") != f"independent_eval_v1_{split}":
                raise RuntimeError(f"任务 split 漂移：{task_id} -> {row.get('split')!r}")
            seen.add(task_id)
        rows.extend(split_rows)
        split_files[split] = {
            "path": str(path),
            "sha256": actual_hash,
            "task_count": len(split_rows),
        }

    payload = b"".join(_json_bytes(row) for row in rows)
    tasks_sha256 = _write_immutable(output, payload)
    manifest = {
        "schema_version": "sparkpen-independent-eval-input-v1",
        "status": "FROZEN",
        "immutable": True,
        "source_root": str(tasks_root),
        "source_manifest": str(source_manifest_path),
        "source_manifest_sha256": sha256_file(source_manifest_path),
        "source_manifest_version": source_manifest.get("manifest_version"),
        "split_files": split_files,
        "tasks_path": str(output),
        "tasks_sha256": tasks_sha256,
        "task_count": len(rows),
        "split_counts": {
            split: sum(row.get("split") == f"independent_eval_v1_{split}" for row in rows)
            for split in ("dev", "blind")
        },
        "preserves_split_field": True,
        "contains_literary_answers": False,
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _write_immutable(manifest_output, manifest_bytes)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="合并冻结 dev/blind 任务为不可变 eval 输入")
    parser.add_argument("--tasks-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest-output", type=Path, required=True)
    args = parser.parse_args()
    result = merge(args.tasks_root, args.output, args.manifest_output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
