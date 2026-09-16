"""冻结与校验独立 dev/blind 评测任务。

本模块只从已有的 real-seed benchmark 任务重渲染 prompt 和任务元数据，
不生成文学正文、不读取 assistant 输出，也不把 W200 项目投影到评测集。
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BENCH_ROOT = Path(__file__).resolve().parents[1]
PEN_ROOT = BENCH_ROOT.parent
DEFAULT_SOURCE = BENCH_ROOT / "reports" / "real-seed-q8-20260823" / "tasks.jsonl"
DEFAULT_TRAIN_BATCH = PEN_ROOT / ".tmp" / "w200-v3-assembled" / "w200_train_20260912_batch.json"
DEFAULT_LENGTH_SMOKE = BENCH_ROOT / "tasks" / "length_smoke.jsonl"
DEFAULT_OUT_ROOT = BENCH_ROOT / "tasks" / "independent_eval_v1"

TARGETS = (1200, 1800, 2600, 3600)

# 每个项目只属于一个 split；同一项目内的两个目标用于长度反事实对照。
ASSIGNMENTS: dict[str, dict[str, tuple[int, ...]]] = {
    "dev": {
        "real_01": (1200, 2600),
        "real_02": (1800, 3600),
        "real_06": (1200, 2600),
        "real_07": (1800, 3600),
    },
    "blind": {
        "real_03": (1200, 2600),
        "real_05": (1800, 3600),
        "real_08": (1200, 2600),
        "real_10": (1800, 3600),
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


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


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows),
        encoding="utf-8",
    )


def _replace_target_text(guidance: str, target: int) -> str:
    """只替换已有任务中的数值目标，不改写故事、事实或文学指令。"""

    marker = "个可见正文字符"
    updated, count = re.subn(r"约\s*\d+\s*个可见正文字符", f"约 {target} 个可见正文字符", guidance, count=1)
    if count:
        return updated
    return guidance.rstrip() + (
        f"\n【独立评测目标】本轮当前 story_unit 的可见正文字符软目标为约 {target}；"
        "只完成当前单元并在自然收束处停止。"
    )


def _source_row_digest(row: dict[str, Any]) -> str:
    return sha256_bytes(canonical_json(row))


def _make_eval_task(source: dict[str, Any], split: str, target: int) -> dict[str, Any]:
    from sparkbench.prompts import build_messages

    task = copy.deepcopy(source)
    source_task_id = str(source["task_id"])
    source_project_id = str(source["project_id"])
    task_id = f"{split}_{source_task_id}_l{target}"
    task["schema_version"] = "sparkpen-independent-eval-v1"
    task["task_id"] = task_id
    task["split"] = f"independent_eval_v1_{split}"
    task["project_id"] = source_project_id
    task["modality"] = "specialized"
    task["length_spec"] = {
        **dict(task.get("length_spec") or {}),
        "kind": "explicit",
        "validator_target": target,
        "validator_unit": "chars",
        "explicit_chars": target,
        "tier": "independent_eval_override",
    }
    tags = dict(task.get("story_tags") or {})
    tags["scene_target_chars"] = target
    task["story_tags"] = tags
    task["guidance"] = _replace_target_text(str(source.get("guidance") or ""), target)
    task["evaluation_contract"] = {
        "contract_version": "independent-story-unit-v1",
        "reference_answer": None,
        "answer_policy": "no_unique_literary_answer",
        "machine_checks": {
            "format": [
                "existing_sparkbench_validate_output",
                "strict_mode_parser",
                "unique_conception",
                "unknown_markup_rejected",
            ],
            "length": {
                "unit": "chars",
                "target": target,
                "soft_tolerance": 0.30,
                "truncation_is_failure": True,
            },
            "context_facts": {
                "status": "human_evidence_required",
                "source_fields": [
                    "seed.worldview",
                    "seed.roles",
                    "seed.context",
                    "story_scope",
                    "guidance",
                ],
                "oracle_mode": "contract_only_no_unique_text",
            },
            "limited_pov": {
                "declared": tags.get("pov"),
                "status": "machine_declaration_plus_blind_review",
            },
            "stop_boundary": {
                "must_stop_after_current_unit": bool(
                    (task.get("story_scope") or {}).get("must_stop_after_current_unit")
                ),
                "machine_checks": ["single_story_unit", "no_infrastructure_censor"],
                "human_evidence_required": True,
            },
        },
        "blind_review": {
            "identity_hidden": True,
            "pair_key": task_id,
            "dimensions": ["literary", "context_facts", "limited_pov", "stop_boundary", "length_fit", "format"],
            "length_matched_pair_required": True,
            "reviewer_must_not_use_reference_answer": True,
        },
        "source_task_id": source_task_id,
        "source_task_sha256": _source_row_digest(source),
    }
    # 重新渲染，确保目标覆盖真实进入 user message，而不是只改 JSON 元数据。
    task["messages"] = build_messages(task)
    task["frozen_message_sha256"] = sha256_bytes(canonical_json(task["messages"]))
    return task


def _read_training_projects(path: Path) -> set[str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(item["project_seed_id"])
        for item in payload.get("projects") or []
        if isinstance(item, dict) and item.get("project_seed_id")
    }


def _validate_split_shape(tasks: list[dict[str, Any]], split: str) -> None:
    expected = ASSIGNMENTS[split]
    actual_projects = {str(task["project_id"]) for task in tasks}
    expected_source_ids = set(expected)
    actual_source_ids = {str(task["evaluation_contract"]["source_task_id"]) for task in tasks}
    if actual_source_ids != expected_source_ids:
        raise AssertionError(f"{split} 项目不匹配: {sorted(actual_source_ids)} != {sorted(expected_source_ids)}")
    if len(tasks) != 8 or len(actual_projects) != 4:
        raise AssertionError(f"{split} 应为 8 题/4 项目，实际 {len(tasks)} 题/{len(actual_projects)} 项目")
    if {int(task["length_spec"]["validator_target"]) for task in tasks} != set(TARGETS):
        raise AssertionError(f"{split} 未覆盖 {TARGETS}")
    for mode in ("novel", "script"):
        mode_tasks = [task for task in tasks if task["workspace_mode"] == mode]
        if len(mode_tasks) != 4:
            raise AssertionError(f"{split}/{mode} 应为 4 题，实际 {len(mode_tasks)}")
        if {int(task["length_spec"]["validator_target"]) for task in mode_tasks} != set(TARGETS):
            raise AssertionError(f"{split}/{mode} 未覆盖 {TARGETS}")


def build_frozen_tasks(source_path: Path, train_batch_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    source_rows = {str(row["task_id"]): row for row in load_jsonl(source_path)}
    missing = sorted({task_id for split in ASSIGNMENTS.values() for task_id in split} - set(source_rows))
    if missing:
        raise FileNotFoundError(f"独立 benchmark 源任务缺失: {missing}")

    train_projects = _read_training_projects(train_batch_path)
    selected_projects = {
        str(source_rows[task_id]["project_id"])
        for split in ASSIGNMENTS.values()
        for task_id in split
    }
    if selected_projects & train_projects:
        raise AssertionError(f"独立评测与 W200 项目重叠: {sorted(selected_projects & train_projects)}")

    split_tasks: dict[str, list[dict[str, Any]]] = {"dev": [], "blind": []}
    for split, assignment in ASSIGNMENTS.items():
        for source_task_id, targets in assignment.items():
            source = source_rows[source_task_id]
            for target in targets:
                split_tasks[split].append(_make_eval_task(source, split, target))
        _validate_split_shape(split_tasks[split], split)

    all_tasks = split_tasks["dev"] + split_tasks["blind"]
    task_ids = [str(task["task_id"]) for task in all_tasks]
    if len(task_ids) != len(set(task_ids)):
        raise AssertionError("独立评测 task_id 重复")
    dev_projects = {str(task["project_id"]) for task in split_tasks["dev"]}
    blind_projects = {str(task["project_id"]) for task in split_tasks["blind"]}
    if dev_projects & blind_projects:
        raise AssertionError(f"dev/blind 项目重叠: {sorted(dev_projects & blind_projects)}")

    manifest = {
        "manifest_version": "sparkpen-independent-eval-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "frozen_task_definitions_only",
        "purpose": "在不泄漏 W200 训练项目的前提下，冻结可归因的长度/格式/事实边界/限知/停止评测任务。",
        "source": {
            "tasks_jsonl": str(source_path),
            "sha256": sha256_file(source_path),
            "schema_versions": sorted({str(row.get("schema_version")) for row in source_rows.values()}),
            "task_ids": sorted(source_rows),
        },
        "training_exclusion": {
            "w200_batch": str(train_batch_path),
            "sha256": sha256_file(train_batch_path),
            "project_ids": sorted(train_projects),
            "overlap_with_eval": [],
        },
        "legacy_smoke_exclusion": {
            "length_smoke": str(DEFAULT_LENGTH_SMOKE),
            "sha256": sha256_file(DEFAULT_LENGTH_SMOKE),
            "project_ids": sorted({str(row["project_id"]) for row in load_jsonl(DEFAULT_LENGTH_SMOKE)}),
            "role": "protocol_smoke_only_not_dev_or_blind",
        },
        "splits": {
            split: {
                "task_count": len(split_tasks[split]),
                "project_count": len({str(task["project_id"]) for task in split_tasks[split]}),
                "project_ids": sorted({str(task["project_id"]) for task in split_tasks[split]}),
                "source_task_ids": sorted({str(task["evaluation_contract"]["source_task_id"]) for task in split_tasks[split]}),
                "targets_chars": list(TARGETS),
                "modes": {mode: 4 for mode in ("novel", "script")},
            }
            for split in ("dev", "blind")
        },
        "coverage": {
            "required_modes": ["novel", "script"],
            "required_targets_chars": list(TARGETS),
            "required_contracts": ["format", "length", "context_facts", "limited_pov", "stop_boundary"],
            "literary_answer_policy": "no_unique_reference_answer",
        },
        "blind_review_protocol": {
            "paired_after_baseline_and_sft": True,
            "model_identity_hidden_in_review": True,
            "same_task_and_decoding_budget": True,
            "required_dimensions": ["literary", "context_facts", "limited_pov", "stop_boundary", "length_fit", "format"],
            "human_review_is_required_for": ["literary", "context_facts", "limited_pov", "stop_boundary"],
        },
        "generated_files": {},
        "safety": {
            "contains_literary_answers": False,
            "contains_training_targets": False,
            "contains_secrets": False,
            "connects_cloud": False,
        },
    }
    return all_tasks, manifest


def validate_frozen_files(
    out_root: Path,
    manifest_path: Path,
    *,
    splits: tuple[str, ...] = ("dev", "blind"),
) -> dict[str, Any]:
    from sparkbench.prompts import build_messages

    unknown_splits = set(splits) - set(ASSIGNMENTS)
    if unknown_splits:
        raise ValueError(f"未知冻结 split：{sorted(unknown_splits)}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    failures: list[str] = []
    checked_rows = 0
    for split in splits:
        task_path = out_root / f"{split}.jsonl"
        if not task_path.is_file():
            failures.append(f"missing:{task_path}")
            continue
        rows = load_jsonl(task_path)
        try:
            _validate_split_shape(rows, split)
        except AssertionError as exc:
            failures.append(str(exc))
        for row in rows:
            checked_rows += 1
            text = json.dumps(row, ensure_ascii=False)
            if any(project in text for project in manifest["training_exclusion"]["project_ids"]):
                failures.append(f"training_project_leak:{row.get('task_id')}")
            if row.get("messages") != build_messages(row):
                failures.append(f"message_drift:{row.get('task_id')}")
            contract = row.get("evaluation_contract") or {}
            if contract.get("reference_answer") is not None:
                failures.append(f"reference_answer_present:{row.get('task_id')}")
            if not contract.get("blind_review", {}).get("identity_hidden"):
                failures.append(f"blind_identity_not_hidden:{row.get('task_id')}")
            if str(row.get("length_spec", {}).get("validator_unit")) != "chars":
                failures.append(f"length_unit:{row.get('task_id')}")
    if manifest.get("training_exclusion", {}).get("overlap_with_eval") != []:
        failures.append("manifest_training_overlap_not_empty")
    return {
        "status": "PASS" if not failures else "FAIL",
        "checked_rows": checked_rows,
        "failures": failures,
        "task_sha256": {
            split: sha256_file(out_root / f"{split}.jsonl") if (out_root / f"{split}.jsonl").is_file() else None
            for split in splits
        },
    }


def freeze(out_root: Path, source_path: Path, train_batch_path: Path) -> dict[str, Any]:
    # benchmark 包从脚本路径运行时不一定已经在 sys.path 中。
    if str(BENCH_ROOT) not in sys.path:
        sys.path.insert(0, str(BENCH_ROOT))
    all_tasks, manifest = build_frozen_tasks(source_path, train_batch_path)
    dev = [task for task in all_tasks if str(task["split"]).endswith("_dev")]
    blind = [task for task in all_tasks if str(task["split"]).endswith("_blind")]
    write_jsonl(out_root / "dev.jsonl", dev)
    write_jsonl(out_root / "blind.jsonl", blind)
    manifest["generated_files"] = {
        "dev": {"path": str(out_root / "dev.jsonl"), "sha256": sha256_file(out_root / "dev.jsonl")},
        "blind": {"path": str(out_root / "blind.jsonl"), "sha256": sha256_file(out_root / "blind.jsonl")},
    }
    manifest_path = out_root / "manifest.json"
    write_json(manifest_path, manifest)
    report = validate_frozen_files(out_root, manifest_path)
    write_json(out_root / "validator_dry_run.json", report)
    if report["status"] != "PASS":
        raise RuntimeError(f"独立评测冻结校验失败: {report['failures']}")
    return {"manifest": manifest, "validation": report}


def main() -> int:
    parser = argparse.ArgumentParser(description="冻结/校验 SparkPen 独立 dev/blind 评测任务")
    parser.add_argument("command", choices=("freeze", "validate"))
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--train-batch", type=Path, default=DEFAULT_TRAIN_BATCH)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    parser.add_argument(
        "--split",
        choices=("dev", "blind"),
        default=None,
        help="validate 时只读取指定 split；默认校验 dev 与 blind",
    )
    args = parser.parse_args()
    if str(BENCH_ROOT) not in sys.path:
        sys.path.insert(0, str(BENCH_ROOT))
    if args.command == "freeze":
        result = freeze(args.out_root, args.source, args.train_batch)
    else:
        splits = (args.split,) if args.split else ("dev", "blind")
        result = {"validation": validate_frozen_files(args.out_root, args.out_root / "manifest.json", splits=splits)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["validation"]["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
