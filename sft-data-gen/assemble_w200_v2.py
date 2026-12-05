"""装配 W200 v2 的专有模式候选为 sparkpen-sft-2 JSONL。

文学 Agent 只负责生成原稿；本脚本负责读取真实项目文件、复用 SparkArc
prompt/message 渲染器、实测正文长度并写入训练记录。脚本不会写入 accepted/。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
PEN_ROOT = SCRIPT_DIR.parent
BENCH_ROOT = PEN_ROOT / "benchmark"
sys.path.insert(0, str(BENCH_ROOT))

from sparkbench.contract import import_sparkarc_story_modules  # noqa: E402
from sparkbench.prompts import build_messages  # noqa: E402
from raw_candidate_audit import (  # noqa: E402
    LABEL_RECIPES,
    audit_candidate,
    load_commissions,
    validate_label_recipe,
)
from sparkarc_scriptwriter_context import (  # noqa: E402
    SCRIPTWRITER_INPUT_SCHEMA,
    build_scriptwriter_input,
    load_frozen_inputs,
    frozen_specialized_messages,
)
from length_policy import CONTEXT_MIN_CHARS, CONTEXT_SOFT, FROZEN_WINDOW, LENGTH_POLICIES, validate_length_policy


PROJECT_SESSIONS = {
    "w200_v2_daily_rel_001": "bf7ceede-64be-46ec-baa0-875abe51d26a",
    "w200_v2_fantasy_002": "3e64fe2b-2f9f-4be6-95f9-dab07e33b708",
    "w200_v2_comedy_003": "de2c5fc1-18b0-46da-b128-3c9b989e7e22",
    "w200_v2_profession_004": "bdc37b90-fee1-4fd3-b468-dce3c3bc1220",
    "w200_v3_daily_rel_001": "d312e52f-1497-4b12-93db-87aa46707f9a",
    "w200_v3_fantasy_002": "e2fad5b6-9d1a-4118-8178-4d4b32141286",
    "w200_v3_comedy_003": "4361a796-7dda-4406-9878-afc3439de55d",
    "w200_v3_profession_004": "3e18df2a-5ecf-4c82-a14d-0216b9c2d7bf",
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative_path(path: Path) -> str:
    try:
        return path.relative_to(PEN_ROOT).as_posix()
    except ValueError:
        return str(path)


def load_project_task(
    project: dict,
    commission: dict,
    scriptwriter_inputs: dict[str, dict] | None = None,
) -> dict:
    """把冻结的真实 Scriptwriter 输入投影成 benchmark 的任务结构。

    未传入冻结索引时只为兼容直接调用该函数的回归测试，临时调用同一适配器；
    正式装配入口必须显式传入 ``--scriptwriter-inputs`` 生成的索引。
    """
    seed_dir = SCRIPT_DIR / "workspace" / "seeds" / project["project_seed_id"]
    if scriptwriter_inputs is None and not seed_dir.is_dir():
        raise FileNotFoundError(f"项目种子目录不存在：{relative_path(seed_dir)}")

    commission_id = str(commission.get("id") or "")
    if scriptwriter_inputs is None:
        frozen_row = build_scriptwriter_input(seed_dir, commission)
    else:
        frozen_row = scriptwriter_inputs.get(commission_id)
        if frozen_row is None:
            raise ValueError(f"冻结 Scriptwriter 输入缺少委任：{commission_id}")

    if frozen_row.get("schema_version") != SCRIPTWRITER_INPUT_SCHEMA:
        raise ValueError(f"冻结 Scriptwriter 输入版本不符：{commission_id}")
    if str(frozen_row.get("commission_id") or "") != commission_id:
        raise ValueError(f"冻结 Scriptwriter 输入 ID 不一致：{commission_id}")
    author_input = frozen_row.get("author_input") or {}
    if str(author_input.get("project_seed_id") or "") != str(project["project_seed_id"]):
        raise ValueError(f"冻结输入项目不一致：{commission_id}")
    if str(author_input.get("workspace_mode") or "") != str(commission.get("mode") or ""):
        raise ValueError(f"冻结输入模式不一致：{commission_id}")

    import_sparkarc_story_modules()
    from agents.project_context import build_story_tags_hint

    story_tags = deepcopy(author_input.get("story_tags") or {})
    story_tags["scene_target_chars"] = int(commission["target_chars"])
    if commission.get("length_tier"):
        story_tags["scene_length_hint"] = str(commission["length_tier"])
    seed = {
        field: author_input.get(field) or ""
        for field in (
            "worldview",
            "roles",
            "full_outline",
            "narrative_memory",
            "context",
            "guidance",
            "style_profile",
        )
    }
    seed.update(
        {
            "feedback": author_input.get("feedback"),
            "active_inspiration_id": author_input.get("active_inspiration_id"),
            "chr_map": author_input.get("chr_map") or {},
        }
    )
    return {
        "workspace_mode": author_input["workspace_mode"],
        "seed": seed,
        "story_tags": story_tags,
        "story_tags_text": build_story_tags_hint(story_tags),
        "guidance": str(author_input.get("guidance") or ""),
        "context_source": (
            "SparkArc agents.project_context.build_scriptwriter_context + "
            "agents.routes.production.build_scriptwriter_context_pack"
        ),
        "scriptwriter_input_trace": frozen_row.get("builder_trace") or {},
    }


def candidate_path(project: dict, commission: dict) -> Path:
    suffix = ".md" if commission.get("mode") == "novel" else ".arc"
    return SCRIPT_DIR / project["candidate_dir"] / f"{commission['id']}{suffix}"


def assemble_record(
    project: dict,
    commission: dict,
    oracle: dict,
    *,
    created_at: str,
    scriptwriter_inputs: dict[str, dict] | None = None,
    author_entry: str = "v2",
    label_recipe: str = "legacy",
    model: str = "gemini-3.7-flash-high",
    effort: str = "high",
    length_policy: str = FROZEN_WINDOW,
) -> tuple[dict, dict]:
    label_recipe = validate_label_recipe(label_recipe)
    length_policy = validate_length_policy(length_policy)
    path = candidate_path(project, commission)
    if not path.is_file():
        raise FileNotFoundError(f"候选缺失：{relative_path(path)}")
    raw = path.read_text(encoding="utf-8")
    raw_audit = audit_candidate(
        path,
        commission,
        min_chars=1,
        window=0.30,
        allow_over_target=True,
        max_think_chars=800,
        label_recipe=label_recipe,
        length_policy=length_policy,
    )
    if raw_audit["verdict"] != "PASS":
        raise ValueError(f"候选未通过原稿硬审计：{raw_audit}")

    arc_parser, novel_parser, metrics = import_sparkarc_story_modules()
    del arc_parser, novel_parser
    fmt = "novel" if commission["mode"] == "novel" else "arc"
    # 与 raw_candidate_audit 一致：去掉 think 后由 SparkArc 真相源计数。
    from sparkbench.validators import strip_think

    _, submission, _ = strip_think(raw)
    measured = metrics.count_story_body_chars(submission, fmt)
    task = load_project_task(project, commission, scriptwriter_inputs)
    frozen_row = (scriptwriter_inputs or {}).get(commission["id"], {})
    messages = frozen_specialized_messages(task, frozen_row)
    messages.append({"role": "assistant", "content": raw})

    target = int(commission["target_chars"])
    min_chars = max(1, int(target * 0.70))
    max_chars = int(target * 1.30 + 0.9999)
    session_id = PROJECT_SESSIONS.get(project["project_seed_id"])
    record = {
        "id": commission["id"],
        "schema_version": "sparkpen-sft-2",
        "split": "train",
        "task_family_primary": "specialized_story_unit_write",
        "capability_tags": [
            "project_context_injection",
            "story_unit_boundary",
            "length_soft_target",
            "format_native_output",
        ],
        "workspace_mode": commission["mode"],
        "modality": "specialized",
        "difficulty": "medium",
        "project_seed_id": commission["project_seed_id"],
        "story_scope": {
            "output_granularity": "story_unit",
            "project_length_hint": (task["story_tags"].get("length_hint") or ""),
            "story_group_id": commission.get("story_group_id"),
            "story_unit_id": commission.get("story_unit"),
            "story_unit_role": commission.get("scene_name"),
            "must_stop_after_current_unit": bool(commission.get("must_stop_after_current_unit")),
        },
        "prompt_contract": {
            "prompt_version": "scriptwriter-v4",
            "message_renderer": (frozen_row.get("model_input") or {}).get("producer")
            or "benchmark.sparkbench.prompts.build_messages",
            "context_builder": task["context_source"],
            "context_projection": "frozen_scriptwriter_input",
            "context_schema": SCRIPTWRITER_INPUT_SCHEMA,
        },
        "length_spec": {
            "scope": "current_story_unit",
            "kind": "chars",
            "tier": commission.get("length_tier"),
            "explicit_target_chars": target,
            "acceptable_min": min_chars,
            "acceptable_max": max_chars,
            "actual": measured,
        },
        "oracle": oracle,
        "tools": [],
        "messages": messages,
        "thinking_spec": {
            "present": label_recipe == "legacy",
            "language": "zh",
            "style": "narrative_planning",
            "char_budget": "≤正文60%",
        },
        "validators": {
            "format_pass": True,
            "tool_protocol_pass": True,
            "continuity_pass": None,
            "single_story_unit_pass": True,
            "length_pass": True,
            "dedup_pass": None,
        },
        "quality": {
            "overall": None,
            "dimension_grades": {},
            "judge_votes": [],
            "human_reviewed": False,
            "revision_count": 0,
        },
        "provenance": {
            "source_kind": "synthetic_harness_native",
            "generator": f"AGY:sparkpen-literary-author-{author_entry}",
            "generator_config": {
                "model": model,
                "effort": effort,
                "entry": f"sparkpen-literary-author-{author_entry}",
                "session_id": session_id,
            },
            "source_license": "synthetic",
            "source_id": f"synthetic:{commission['id']}",
            "source_content_sha256": sha256_file(path),
            "transformation": "generated",
            "created_at": created_at,
            "teacher_request": "unknown",
            "teacher_response": "unknown",
            "teacher_capture_note": "AGY 适配器未暴露可核验的原始 teacher envelope；只保留候选文件哈希。",
            "candidate_path": relative_path(path),
        },
        "assembly": {
            "status": "candidate_not_accepted",
            "accepted_written": False,
            "raw_candidate_audit": raw_audit,
            "assembler": "assemble_w200_v2.py",
            "context_source": task["context_source"],
            "context_trace": task["scriptwriter_input_trace"],
        },
    }
    if label_recipe != "legacy":
        record["label_recipe"] = label_recipe
    if length_policy == CONTEXT_SOFT:
        record["length_policy"] = length_policy
        record["length_spec"]["acceptable_min"] = CONTEXT_MIN_CHARS
        del record["length_spec"]["acceptable_max"]
    return record, raw_audit


def main() -> None:
    parser = argparse.ArgumentParser(description="装配 W200 专有模式候选")
    parser.add_argument(
        "--author-entry",
        choices=("v2", "v3"),
        default="v2",
        help="候选使用的 AGY 作者入口；默认 v2 以保持旧批次兼容。",
    )
    parser.add_argument(
        "--model",
        default="gemini-3.7-flash-high",
        help="教师模型标识；默认保留历史批次的 3.7 provenance。",
    )
    parser.add_argument(
        "--effort",
        default="high",
        help="教师模型 reasoning effort；默认保留历史批次的 high。",
    )
    parser.add_argument(
        "--label-recipe",
        choices=LABEL_RECIPES,
        default="legacy",
        help="训练标注与对应硬审计配方；默认 legacy 保持历史行为。",
    )
    parser.add_argument(
        "--batch-manifest",
        type=Path,
        default=SCRIPT_DIR / "workspace" / "manifests" / "w200_v2_20260911.json",
    )
    parser.add_argument("--length-policy", choices=LENGTH_POLICIES, default=FROZEN_WINDOW)
    parser.add_argument(
        "--output",
        type=Path,
        default=SCRIPT_DIR
        / "workspace"
        / "assembled"
        / "w200_v2_20260911_protocol_alignment_p3_sparkpen_sft2.jsonl",
    )
    parser.add_argument(
        "--manifest-output",
        type=Path,
        default=SCRIPT_DIR
        / "workspace"
        / "assembled"
        / "w200_v2_20260911_protocol_alignment_p3_assembly_manifest.json",
    )
    parser.add_argument(
        "--scriptwriter-inputs",
        type=Path,
        action="append",
        required=True,
        help="真实上下文适配器生成的冻结输入 JSONL；可重复传入以合并多个项目。",
    )
    parser.add_argument(
        "--commission-output",
        type=Path,
        default=None,
        help="委任副本输出路径；默认随 JSONL 输出 stem 派生。",
    )
    args = parser.parse_args()
    args.batch_manifest = args.batch_manifest.resolve()
    args.output = args.output.resolve()
    args.manifest_output = args.manifest_output.resolve()
    args.scriptwriter_inputs = [path.resolve() for path in args.scriptwriter_inputs]
    args.commission_output = (
        args.commission_output.resolve()
        if args.commission_output
        else args.output.with_name(f"{args.output.stem}_commissions.jsonl")
    )

    batch = read_json(args.batch_manifest)
    expected_entry = f"sparkpen-literary-author-{args.author_entry}"
    declared_entry = str(batch.get("generation_policy", {}).get("literary_author_entry") or "")
    if declared_entry and declared_entry != expected_entry:
        raise ValueError(f"批次声明的作者入口与命令不一致：{declared_entry} != {expected_entry}")
    created_at = datetime.now(timezone.utc).isoformat()
    records: list[dict] = []
    raw_verdicts: list[dict] = []
    all_commissions: list[dict] = []
    seen_ids: set[str] = set()
    project_rows: list[tuple[dict, list[dict], dict[str, dict]]] = []

    for project in batch["projects"]:
        commissions = load_commissions(SCRIPT_DIR / project["commission_manifest"])
        all_commissions.extend(commissions)
        oracle_rows = {
            row["id"]: row
            for row in read_jsonl(SCRIPT_DIR / project["oracle_manifest"])
        }
        project_rows.append((project, commissions, oracle_rows))
        for commission in commissions:
            if commission["id"] in seen_ids:
                raise ValueError(f"重复样本 ID：{commission['id']}")
            seen_ids.add(commission["id"])

    scriptwriter_inputs: dict[str, dict] = {}
    for input_path in args.scriptwriter_inputs:
        for commission_id, row in load_frozen_inputs(input_path).items():
            if commission_id in scriptwriter_inputs:
                raise ValueError(f"冻结 Scriptwriter 输入重复：{commission_id}")
            scriptwriter_inputs[commission_id] = row
    missing_inputs = sorted(seen_ids - set(scriptwriter_inputs))
    if missing_inputs:
        raise ValueError(f"冻结 Scriptwriter 输入缺少委任：{', '.join(missing_inputs)}")

    for project, commissions, oracle_rows in project_rows:
        for commission in commissions:
            oracle = oracle_rows.get(commission["id"])
            if oracle is None:
                raise ValueError(f"缺少 oracle：{commission['id']}")
            record, verdict = assemble_record(
                project,
                commission,
                oracle,
                created_at=created_at,
                scriptwriter_inputs=scriptwriter_inputs,
                author_entry=args.author_entry,
                label_recipe=args.label_recipe,
                model=args.model,
                effort=args.effort,
                length_policy=args.length_policy,
            )
            records.append(record)
            raw_verdicts.append(verdict)

    if len(records) != int(batch["generation_policy"]["candidate_count"]):
        raise ValueError(f"候选数量不符：实际 {len(records)}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records) + "\n",
        encoding="utf-8",
    )
    commission_output = args.commission_output
    commission_output.parent.mkdir(parents=True, exist_ok=True)
    commission_output.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in all_commissions) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "batch_id": batch["batch_id"],
        "schema_version": "sparkpen-sft-2",
        "assembled_at": created_at,
        "record_count": len(records),
        "candidate_count": len(records),
        "accepted_written": False,
        "literary_review_completed": False,
        "teacher_request_response_provenance": "unknown",
        "output": relative_path(args.output),
        "commission_manifest": relative_path(commission_output),
        "scriptwriter_inputs": [relative_path(path) for path in args.scriptwriter_inputs],
        "scriptwriter_input_schema": SCRIPTWRITER_INPUT_SCHEMA,
        "raw_audit_pass": len(raw_verdicts),
        "raw_audit_total": len(raw_verdicts),
        "source_projects": sorted({record["project_seed_id"] for record in records}),
        "source_sha256": {
            record["id"]: record["provenance"]["source_content_sha256"]
            for record in records
        },
    }
    if args.label_recipe != "legacy":
        manifest["label_recipe"] = args.label_recipe
        manifest["label_recipe_scope"] = "offline_training_labels_only"
    manifest["length_policy"] = args.length_policy
    args.manifest_output.parent.mkdir(parents=True, exist_ok=True)
    args.manifest_output.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"装配完成：{relative_path(args.output)}")
    print(f"记录数量：{len(records)}；原稿硬审计：{len(raw_verdicts)}/{len(records)}")
    print("accepted 写入：False；文学评审：未完成")


if __name__ == "__main__":
    main()
