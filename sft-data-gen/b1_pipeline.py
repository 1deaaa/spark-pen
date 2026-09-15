"""B1 第二轮小 SFT 的确定性编排入口。

默认只生成计划和 replay 选择，不启动 AGY、不生成种子、不训练。
只有显式 ``--execute`` 才会调用已有 PowerShell runner；执行默认拒绝复用旧状态，
显式 ``--resume --execute`` 才会核验并续跑未通过项。本脚本不重建
SparkArc 上下文、作者提示、候选审计或 tokenizer 监督逻辑。
"""

from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


SFT_ROOT = Path(__file__).resolve().parent
PEN_ROOT = SFT_ROOT.parent
DEFAULT_BATCH = SFT_ROOT / "b1" / "b1_batch.json"
DEFAULT_OUTPUT = PEN_ROOT / ".tmp" / "b1-20260914"
DEFAULT_MODEL = Path(r"D:\unsloth-workspace\models\qwopus-v3")
DEFAULT_PYTHON = Path(r"D:\APP\conda\envs\llm\python.exe")
DEFAULT_AGY = Path(r"C:\Users\AIDEA\AppData\Local\agy\bin\agy.exe")
DEFAULT_POWERSHELL = "powershell.exe"
STATE_SCHEMA = "sparkpen-b1-stage-state-v1"
LITERARY_REVIEW_SCHEMA = "sparkpen-b1-literary-review-v1"


class PipelineError(RuntimeError):
    """表示 B1 不能安全继续或不能冻结。"""


@dataclass(frozen=True)
class ReplaySelection:
    """首轮 JSONL 中一行的不可变外部引用。"""

    row: dict[str, Any]
    raw_line: str
    raw_line_bytes: bytes
    line_ending: bytes
    line_number: int
    raw_line_sha256: str
    content_sha256: str


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def command_key(command: dict[str, Any]) -> str:
    stage = str(command.get("stage") or "unknown")
    logical_id = (
        command.get("commission_id")
        or command.get("project_seed_id")
        or stage
    )
    return f"{stage}:{logical_id}"


def expected_paths(command: dict[str, Any]) -> list[Path]:
    value = command.get("expected")
    values = value if isinstance(value, list) else [value]
    return [Path(str(item)) for item in values if item]


def artifact_paths(command: dict[str, Any]) -> list[Path]:
    paths = expected_paths(command)
    extras = command.get("extra_artifacts") or []
    return paths + [Path(str(item)) for item in extras if item]


def command_identity(command: dict[str, Any], batch_id: str) -> dict[str, Any]:
    """返回不包含重试物理路径的逻辑身份。"""

    return {
        "batch_id": batch_id,
        "key": command_key(command),
        "stage": command.get("stage"),
        "project_seed_id": command.get("project_seed_id"),
        "commission_id": command.get("commission_id"),
        "target_chars": command.get("target_chars"),
    }


def file_tree_snapshot(path: Path) -> dict[str, Any]:
    """计算文件或目录的可复核指纹，不把目录 mtime 当作内容证据。"""

    path = path.resolve()
    if path.is_file():
        digest = sha256_file(path)
        return {
            "path": str(path),
            "kind": "file",
            "bytes": path.stat().st_size,
            "sha256": digest,
            "tree_sha256": digest,
        }
    if not path.is_dir():
        raise PipelineError(f"预期产物不存在：{path}")
    entries: list[dict[str, Any]] = []
    for child in sorted(path.rglob("*")):
        if not child.is_file():
            continue
        relative = child.relative_to(path).as_posix()
        entries.append(
            {
                "relative_path": relative,
                "bytes": child.stat().st_size,
                "sha256": sha256_file(child),
            }
        )
    tree_hash = sha256_bytes(canonical_json_bytes(entries))
    return {
        "path": str(path),
        "kind": "directory",
        "bytes": sum(int(entry["bytes"]) for entry in entries),
        "sha256": None,
        "tree_sha256": tree_hash,
        "entries": entries,
    }


def runner_manifest_snapshot(path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    snapshot: dict[str, Any] = {
        "path": str(path.resolve()),
        "sha256": sha256_file(path),
    }
    manifest = read_json(path)
    input_source = manifest.get("scriptwriter_inputs_source") if isinstance(manifest, dict) else None
    if input_source:
        source_path = require_file(Path(str(input_source)), "runner manifest 引用的 Scriptwriter 输入")
        snapshot["scriptwriter_inputs_source"] = file_tree_snapshot(source_path)
    return snapshot


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_json_atomic(path: Path, payload: Any) -> None:
    """状态文件先写临时文件再替换，避免中断留下半个 JSON。"""

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:  # noqa: BLE001 - 入口需要暴露实际文件错误
        raise PipelineError(f"JSON 无法解析：{path}: {exc}") from exc


def plan_sha256(plan_path: Path) -> str:
    return sha256_file(plan_path)


def new_stage_state(output_root: Path, plan: dict[str, Any]) -> dict[str, Any]:
    plan_path = output_root / "plan.json"
    return {
        "schema_version": STATE_SCHEMA,
        "batch_id": plan["batch_id"],
        "plan_sha256": plan_sha256(plan_path),
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "resume_count": 0,
        "commands": {},
        "last_failures": [],
    }


def load_stage_state(output_root: Path, plan: dict[str, Any], *, resume: bool) -> dict[str, Any]:
    state_path = output_root / "stage-state.json"
    if not resume:
        if state_path.exists():
            raise PipelineError(f"已有 stage state，默认模式拒绝复用：{state_path}")
        return new_stage_state(output_root, plan)
    if not state_path.is_file():
        raise PipelineError(f"--resume 要求已有 stage state：{state_path}")
    state = read_json(state_path)
    if not isinstance(state, dict) or state.get("schema_version") != STATE_SCHEMA:
        raise PipelineError(f"stage state schema 不符：{state_path}")
    if state.get("batch_id") != plan["batch_id"]:
        raise PipelineError("stage state 与当前批次不一致")
    if state.get("plan_sha256") != plan_sha256(output_root / "plan.json"):
        raise PipelineError("plan.json 已被修改，拒绝 resume")
    if not isinstance(state.get("commands"), dict):
        raise PipelineError("stage state 缺少 commands 对象")
    state["resume_count"] = int(state.get("resume_count") or 0) + 1
    state["updated_at"] = utc_now()
    write_json_atomic(state_path, state)
    return state


def save_stage_state(output_root: Path, state: dict[str, Any]) -> None:
    state["updated_at"] = utc_now()
    write_json_atomic(output_root / "stage-state.json", state)


def state_record(state: dict[str, Any], key: str) -> dict[str, Any] | None:
    value = state.get("commands", {}).get(key)
    return value if isinstance(value, dict) else None


def _invalidate_state_record(
    state: dict[str, Any],
    key: str,
    *,
    reason: str,
    evidence: str,
) -> bool:
    """保留历史尝试与产物，只让指定逻辑步骤失去 PASS 复用资格。"""
    record = state_record(state, key)
    if record is None:
        return False
    record.setdefault("invalidations", []).append(
        {
            "invalidated_at": utc_now(),
            "previous_state": record.get("state"),
            "reason": reason,
            "evidence": evidence,
        }
    )
    record["state"] = "INVALIDATED"
    record["error"] = reason
    return True


def revalidate_failed_data_audit(
    plan: dict[str, Any],
    output_root: Path,
    state: dict[str, Any],
    retry_root: Path,
    *,
    audit_record_fn: Any = None,
) -> list[str]:
    """把 P5 新样本失败回映到 P3；replay 失败则阻塞而不误重生成。"""
    audit_state = state_record(state, "P5_data_audit:P5_data_audit")
    if audit_state is None or audit_state.get("state") != "FAILED":
        return []
    combine_state = state_record(state, "P4_combine:P4_combine")
    if combine_state is None or not combine_state.get("expected"):
        raise PipelineError("P5 失败但找不到 P4 组合数据，无法回映失败样本")
    combined = require_file(Path(str(combine_state["expected"][0])), "P5 回映组合数据")
    if audit_record_fn is None:
        from data_audit import audit_record as audit_record_fn

    verdicts = [
        audit_record_fn(row, window=0.30, label_recipe="final_only_v1")
        for row in read_jsonl(combined)
    ]
    report = retry_root / "p5-current-rules-revalidation.jsonl"
    report.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in verdicts),
        encoding="utf-8",
    )
    rejected_ids = [str(row.get("id") or "") for row in verdicts if row.get("verdict") != "PASS"]
    if any(not sample_id for sample_id in rejected_ids):
        raise PipelineError(f"P5 回映报告存在空样本 ID：{report}")

    replay_ids = {
        str(row.get("id") or "")
        for row in ((plan.get("replay_selection") or {}).get("rows") or [])
    }
    rejected_replay = sorted(set(rejected_ids) & replay_ids)
    if rejected_replay:
        raise PipelineError(
            "P5 发现 replay 失败，不能映射为新样本 P3："
            f"{rejected_replay}；证据={report}"
        )
    new_ids = {
        str(command.get("commission_id") or "")
        for command in plan.get("commands") or []
        if command.get("stage") == "P3_data"
    }
    unknown = sorted(set(rejected_ids) - new_ids)
    if unknown:
        raise PipelineError(f"P5 失败样本既非 replay 也非当前 P3：{unknown}；证据={report}")

    reason = "当前 data_audit 规则确认下游硬门失败，需重新生成对应 P3 样本"
    for sample_id in rejected_ids:
        key = f"P3_data:{sample_id}"
        if not _invalidate_state_record(state, key, reason=reason, evidence=str(report)):
            raise PipelineError(f"P5 失败样本缺少 P3 状态：{sample_id}")

    # 即使当前规则已不再拒收旧报告中的样本，P5 仍需用新物理路径重跑。
    downstream_keys = [
        "P5_data_audit:P5_data_audit",
        "P5_context_preflight:P5_context_preflight",
        "P6_freeze:P6_freeze",
    ]
    if rejected_ids:
        downstream_keys[:0] = [
            "P4_aggregate:P4_aggregate",
            "P4_assemble_new:P4_assemble_new",
            "P4_combine:P4_combine",
        ]
    for key in downstream_keys:
        _invalidate_state_record(
            state,
            key,
            reason="P5 当前规则重验触发下游失效",
            evidence=str(report),
        )
    state.setdefault("p5_revalidations", []).append(
        {
            "created_at": utc_now(),
            "combined": str(combined),
            "report": str(report),
            "rejected_ids": rejected_ids,
        }
    )
    save_stage_state(output_root, state)
    return rejected_ids


def apply_literary_review_decision(
    plan: dict[str, Any],
    output_root: Path,
    state: dict[str, Any],
    decision_path: Path,
) -> list[str]:
    """按已签署的文学复核决定定向失效 P3，保留全部历史证据。"""

    decision_path = require_file(decision_path, "文学复核决定")
    decision = read_json(decision_path)
    if not isinstance(decision, dict) or decision.get("schema_version") != LITERARY_REVIEW_SCHEMA:
        raise PipelineError(f"文学复核决定 schema 不符：{decision_path}")
    if decision.get("batch_id") != plan.get("batch_id"):
        raise PipelineError("文学复核决定与当前批次不一致")

    decision_sha256 = sha256_file(decision_path)
    previous_decisions = state.setdefault("literary_review_decisions", [])
    if any(item.get("sha256") == decision_sha256 for item in previous_decisions if isinstance(item, dict)):
        return []

    rejections = decision.get("rejections")
    if not isinstance(rejections, list) or not rejections:
        raise PipelineError("文学复核决定必须包含非空 rejections")
    p3_ids = {
        str(command.get("commission_id") or "")
        for command in plan.get("commands") or []
        if command.get("stage") == "P3_data"
    }
    rejected_ids: list[str] = []
    rejection_reasons: dict[str, str] = {}
    for rejection in rejections:
        if not isinstance(rejection, dict):
            raise PipelineError("文学复核 rejection 必须是对象")
        sample_id = str(rejection.get("sample_id") or "").strip()
        reason = str(rejection.get("reason") or "").strip()
        if not sample_id or sample_id not in p3_ids:
            raise PipelineError(f"文学复核样本不属于当前 P3：{sample_id or '<empty>'}")
        if not reason:
            raise PipelineError(f"文学复核样本缺少拒收理由：{sample_id}")
        if sample_id in rejection_reasons:
            raise PipelineError(f"文学复核决定存在重复样本：{sample_id}")
        record = state_record(state, f"P3_data:{sample_id}")
        if record is None or record.get("state") != "PASS":
            raise PipelineError(f"文学复核只能退回当前 PASS 的 P3 样本：{sample_id}")
        rejected_ids.append(sample_id)
        rejection_reasons[sample_id] = reason

    evidence = f"{decision_path.resolve()}#sha256={decision_sha256}"
    for sample_id in rejected_ids:
        _invalidate_state_record(
            state,
            f"P3_data:{sample_id}",
            reason=f"文学复核拒收：{rejection_reasons[sample_id]}",
            evidence=evidence,
        )

    for key in (
        "P4_aggregate:P4_aggregate",
        "P4_assemble_new:P4_assemble_new",
        "P4_combine:P4_combine",
        "P5_data_audit:P5_data_audit",
        "P5_context_preflight:P5_context_preflight",
        "P6_freeze:P6_freeze",
    ):
        _invalidate_state_record(
            state,
            key,
            reason="文学复核退回 P3，既有下游产物不再代表当前候选",
            evidence=evidence,
        )

    previous_decisions.append(
        {
            "applied_at": utc_now(),
            "path": str(decision_path.resolve()),
            "sha256": decision_sha256,
            "reviewer": decision.get("reviewer"),
            "rejected_ids": rejected_ids,
        }
    )
    save_stage_state(output_root, state)
    return rejected_ids


def validate_pass_record(
    record: dict[str, Any],
    base_command: dict[str, Any],
    batch_id: str,
) -> dict[str, Any]:
    if record.get("state") != "PASS":
        raise PipelineError(f"状态不是 PASS：{record.get('key')}")
    if record.get("identity") != command_identity(base_command, batch_id):
        raise PipelineError(f"PASS 命令身份不匹配：{record.get('key')}")
    stored_command = record.get("command")
    if not isinstance(stored_command, dict) or not isinstance(stored_command.get("argv"), list):
        raise PipelineError(f"PASS 命令缺少 argv：{record.get('key')}")
    if record.get("argv") != stored_command.get("argv"):
        raise PipelineError(f"PASS 命令 argv 被篡改：{record.get('key')}")
    stored_expected = [str(path) for path in expected_paths(stored_command)]
    if record.get("expected") != stored_expected:
        raise PipelineError(f"PASS 命令 expected 被篡改：{record.get('key')}")
    stored_artifact_paths = [str(path) for path in artifact_paths(stored_command)]
    if record.get("artifact_paths") != stored_artifact_paths:
        raise PipelineError(f"PASS 命令 artifact_paths 被篡改：{record.get('key')}")
    artifacts = record.get("artifacts")
    if not isinstance(artifacts, list) or len(artifacts) != len(stored_artifact_paths):
        raise PipelineError(f"PASS 命令产物清单不完整：{record.get('key')}")
    for expected, saved in zip(stored_artifact_paths, artifacts, strict=True):
        current = file_tree_snapshot(Path(expected))
        if current.get("kind") != saved.get("kind"):
            raise PipelineError(f"PASS 产物类型变化：{expected}")
        if current.get("kind") == "file":
            matches = current.get("sha256") == saved.get("sha256")
        else:
            matches = current.get("tree_sha256") == saved.get("tree_sha256")
        if not matches:
            raise PipelineError(f"PASS 产物哈希变化，拒绝复用：{expected}")
    saved_manifest = record.get("runner_manifest")
    if saved_manifest:
        manifest_path = Path(str(saved_manifest.get("path") or ""))
        if not manifest_path.is_file() or sha256_file(manifest_path) != saved_manifest.get("sha256"):
            raise PipelineError(f"runner manifest 哈希变化，拒绝复用：{manifest_path}")
        saved_input = saved_manifest.get("scriptwriter_inputs_source")
        if saved_input:
            source_path = Path(str(saved_input.get("path") or ""))
            current_input = file_tree_snapshot(source_path)
            if current_input.get("sha256") != saved_input.get("sha256"):
                raise PipelineError(f"Scriptwriter 输入哈希变化，拒绝复用：{source_path}")
    return deepcopy(stored_command)


def replace_argv_option(argv: list[str], option: str, value: str, *, required: bool = True) -> list[str]:
    result = list(argv)
    try:
        index = result.index(option)
    except ValueError:
        if required:
            raise PipelineError(f"命令缺少参数：{option}")
        return result
    if index + 1 >= len(result):
        raise PipelineError(f"命令参数缺少值：{option}")
    result[index + 1] = value
    return result


def add_argv_option(argv: list[str], option: str, value: str) -> list[str]:
    result = list(argv)
    if option in result:
        return replace_argv_option(result, option, value)
    result.extend([option, value])
    return result


def argv_option(argv: list[str], option: str) -> str:
    """读取已冻结命令中的单值参数。"""

    try:
        index = argv.index(option)
    except ValueError as exc:
        raise PipelineError(f"命令缺少参数：{option}") from exc
    if index + 1 >= len(argv):
        raise PipelineError(f"命令参数缺少值：{option}")
    return str(argv[index + 1])


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise PipelineError(f"JSONL 第 {line_number} 行不是对象：{path}")
        rows.append(value)
    return rows


def resolve_from_pen(value: str | Path) -> Path:
    path = Path(value)
    return path.resolve() if path.is_absolute() else (PEN_ROOT / path).resolve()


def require_file(path: Path, label: str) -> Path:
    if not path.is_file():
        raise PipelineError(f"{label}不存在：{path}")
    return path


def load_batch(batch_path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    batch = read_json(batch_path)
    if not isinstance(batch, dict) or batch.get("schema_version") != "sparkpen-b1-batch-v1":
        raise PipelineError(f"B1 批次 schema 不符：{batch_path}")
    config_paths = batch.get("project_configs")
    if not isinstance(config_paths, list) or len(config_paths) != 6:
        raise PipelineError("B1 必须显式提供 6 个项目 config")
    projects: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for relative in config_paths:
        config_path = (SFT_ROOT / str(relative)).resolve()
        config = read_json(require_file(config_path, "项目 config"))
        if config.get("schema_version") != "sparkpen-b1-project-config-v1":
            raise PipelineError(f"项目 config schema 不符：{config_path}")
        project_id = str(config.get("project_seed_id") or "")
        mode = str(config.get("workspace_mode") or "")
        category = str(config.get("category") or "")
        targets = config.get("target_chars")
        if not project_id or project_id in seen_ids:
            raise PipelineError(f"项目 ID 为空或重复：{project_id!r}")
        if mode not in {"novel", "script"}:
            raise PipelineError(f"项目模式非法：{project_id}={mode}")
        if not category:
            raise PipelineError(f"项目缺少 category：{project_id}")
        if config.get("batch_id") != batch.get("batch_id"):
            raise PipelineError(f"项目 batch_id 不一致：{project_id}")
        if config.get("story_unit_count") != 4 or not isinstance(targets, list) or len(targets) != 4:
            raise PipelineError(f"项目必须有 4 个显式 target_chars：{project_id}")
        if any(isinstance(value, bool) or not isinstance(value, int) or value <= 0 for value in targets):
            raise PipelineError(f"项目 target_chars 含非法值：{project_id}")
        if config.get("label_recipe") != "final_only_v1" or config.get("author_entry") != "v3":
            raise PipelineError(f"项目必须锁定 v3/final_only_v1：{project_id}")
        config = dict(config)
        config["config_path"] = str(config_path)
        projects.append(config)
        seen_ids.add(project_id)

    if Counter(project["workspace_mode"] for project in projects) != Counter({"novel": 3, "script": 3}):
        raise PipelineError("B1 项目模式必须是 novel 3 个、script 3 个")
    target_counts = Counter(
        int(target)
        for project in projects
        for target in project["target_chars"]
    )
    expected = {int(key): int(value) for key, value in batch["expected_target_distribution"].items()}
    if target_counts != Counter(expected):
        raise PipelineError(f"B1 新样本目标分布不符：{dict(target_counts)} != {expected}")
    if sum(target_counts.values()) != int(batch.get("new_candidate_count", -1)):
        raise PipelineError("B1 新样本数量与 target 分布不符")
    if int(batch.get("replay_count", -1)) != 8 or int(batch.get("total_count", -1)) != 32:
        raise PipelineError("B1 replay/total 数量不符")
    return batch, projects


def _raw_jsonl_lines(path: Path) -> Iterable[tuple[int, bytes, bytes]]:
    for line_number, raw in enumerate(path.read_bytes().splitlines(keepends=True), 1):
        content = raw.rstrip(b"\r\n")
        ending = raw[len(content):]
        if content.strip():
            yield line_number, content, ending


def select_replay(batch: dict[str, Any]) -> tuple[list[ReplaySelection], dict[str, Any]]:
    source = resolve_from_pen(batch["replay_source"]["candidate_jsonl"])
    decisions_path = resolve_from_pen(batch["replay_source"]["decision_jsonl"])
    require_file(source, "首轮 v2 candidate JSONL")
    require_file(decisions_path, "首轮 v2 decisions JSONL")

    decisions = {str(row.get("id")): row for row in read_jsonl(decisions_path)}
    candidates: list[ReplaySelection] = []
    for line_number, raw, ending in _raw_jsonl_lines(source):
        try:
            row = json.loads(raw.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise PipelineError(f"首轮 v2 candidate 第 {line_number} 行无法解析：{exc}") from exc
        if not isinstance(row, dict):
            raise PipelineError(f"首轮 v2 candidate 第 {line_number} 行不是对象")
        sample_id = str(row.get("id") or "")
        decision = decisions.get(sample_id)
        if decision is None:
            raise PipelineError(f"candidate 行没有对应 decision：{sample_id}")
        flags = decision.get("flags") or []
        if decision.get("decision") != "include" or flags:
            continue
        mode = str(row.get("workspace_mode") or "")
        target = (row.get("length_spec") or {}).get("explicit_target_chars")
        if mode not in {"novel", "script"} or not isinstance(target, int):
            raise PipelineError(f"无旗标 replay 行缺少模式或目标：{sample_id}")
        candidates.append(
            ReplaySelection(
                row=row,
                raw_line=raw.decode("utf-8"),
                raw_line_bytes=raw,
                line_ending=ending,
                line_number=line_number,
                raw_line_sha256=sha256_bytes(raw),
                content_sha256=str((row.get("provenance") or {}).get("source_content_sha256") or sha256_bytes(raw)),
            )
        )

    selected: list[ReplaySelection] = []
    target_buckets = [1200, 1800, 2600, 3600]
    for mode in ("novel", "script"):
        for target in target_buckets:
            matches = [item for item in candidates if item.row.get("workspace_mode") == mode and (item.row.get("length_spec") or {}).get("explicit_target_chars") == target]
            if not matches:
                raise PipelineError(f"无旗标 replay 不足：mode={mode}, target={target}")
            selected.append(matches[0])
    if len(selected) != int(batch["replay_count"]):
        raise PipelineError(f"replay 选择数量不符：{len(selected)}")
    selection_manifest = {
        "policy": batch["replay_source"]["selection_policy"],
        "source": str(source),
        "source_sha256": sha256_file(source),
        "decisions": str(decisions_path),
        "decisions_sha256": sha256_file(decisions_path),
        "rows": [
            {
                "id": item.row["id"],
                "line_number": item.line_number,
                "mode": item.row["workspace_mode"],
                "target_chars": item.row["length_spec"]["explicit_target_chars"],
                "raw_line_sha256": item.raw_line_sha256,
                "content_sha256": item.content_sha256,
                "preserved_verbatim": True,
            }
            for item in selected
        ],
    }
    return selected, selection_manifest


def ps_command(powershell: str, script: Path, parameters: list[str]) -> list[str]:
    return [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), *parameters]


def python_command(python_exe: Path, script: Path, parameters: list[str]) -> list[str]:
    return [str(python_exe), str(script), *parameters]


def build_plan(
    batch: dict[str, Any],
    projects: list[dict[str, Any]],
    replay_manifest: dict[str, Any],
    output_root: Path,
    *,
    python_exe: Path,
    context_python_exe: Path,
    agy_exe: Path,
    powershell_exe: str,
    model: Path,
    timeout_minutes: int,
) -> dict[str, Any]:
    commands: list[dict[str, Any]] = []
    seed_script = SFT_ROOT / "run-agy-seed-gen.ps1"
    freeze_script = SFT_ROOT / "freeze_w200_v3_commissions.py"
    data_script = SFT_ROOT / "run-agy-data-gen.ps1"
    data_prompt = (SFT_ROOT / str(batch["data_prompt"])).resolve()
    seed_prompt = (SFT_ROOT / str(batch["seed_prompt"])).resolve()
    frozen_root = output_root / "frozen"
    run_root = SFT_ROOT / "workspace" / "candidates" / str(batch["batch_id"]) / "runs"
    for project in projects:
        project_id = project["project_seed_id"]
        seed_args = [
            "-ProjectSeedId", project_id,
            "-WorkspaceMode", project["workspace_mode"],
            "-Category", project["category"],
            "-PromptFile", str(seed_prompt),
            "-PythonExe", str(context_python_exe),
            "-AgyExe", str(agy_exe),
        ]
        commands.append(
            {
                "stage": "P1_seed",
                "project_seed_id": project_id,
                "external_agi": True,
                "argv": ps_command(powershell_exe, seed_script, seed_args),
                "cwd": str(PEN_ROOT),
                "expected": str(SFT_ROOT / "workspace" / "seeds" / project_id),
            }
        )
        commission_path = frozen_root / f"{project_id}.commissions.jsonl"
        oracle_path = frozen_root / f"{project_id}.oracles.jsonl"
        freeze_args = [
            "--seed-dir", str(SFT_ROOT / "workspace" / "seeds" / project_id),
            "--project-seed-id", project_id,
            "--workspace-mode", project["workspace_mode"],
            "--project-config", str((SFT_ROOT / project["config_path"]).resolve()) if not Path(project["config_path"]).is_absolute() else project["config_path"],
            "--commissions-output", str(commission_path),
            "--oracle-output", str(oracle_path),
        ]
        commands.append(
            {
                "stage": "P2_freeze",
                "project_seed_id": project_id,
                "external_agi": False,
                "argv": python_command(python_exe, freeze_script, freeze_args),
                "cwd": str(PEN_ROOT),
                "expected": [str(commission_path), str(oracle_path)],
            }
        )
        for ordinal, target in enumerate(project["target_chars"], 1):
            sample_id = f"{project_id}_u{ordinal:02d}"
            run_candidate_dir = run_root / project_id / sample_id
            relative_candidate_dir = run_candidate_dir.relative_to(SFT_ROOT).as_posix()
            data_args = [
                "-PromptFile", str(data_prompt),
                "-AuthorEntry", str(project["author_entry"]),
                "-CandidateDir", relative_candidate_dir,
                "-Commissions", str(commission_path),
                "-CommissionId", sample_id,
                "-AgyExe", str(agy_exe),
                "-PythonExe", str(python_exe),
                "-ContextPythonExe", str(context_python_exe),
                "-TimeoutMinutes", str(timeout_minutes),
                "-MaxRepairRounds", "1",
                "-SpecializedInputProjection",
                "-LabelRecipe", str(project["label_recipe"]),
            ]
            commands.append(
                {
                    "stage": "P3_data",
                    "project_seed_id": project_id,
                    "commission_id": sample_id,
                    "target_chars": target,
                    "external_agi": True,
                    "argv": ps_command(powershell_exe, data_script, data_args),
                    "cwd": str(PEN_ROOT),
                    "expected": str(run_candidate_dir / f"{sample_id}.{ 'md' if project['workspace_mode'] == 'novel' else 'arc'}"),
                }
            )
    return {
        "schema_version": "sparkpen-b1-plan-v1",
        "batch_id": batch["batch_id"],
        "created_at": utc_now(),
        "execute_required_for_external_calls": True,
        "output_root": str(output_root),
        "model": str(model),
        "python_executable": str(python_exe),
        "context_python_executable": str(context_python_exe),
        "projects": projects,
        "replay_selection": replay_manifest,
        "commands": commands,
        "later_commands": [
            {
                "stage": "P4_assemble_and_combine",
                "external_agi": False,
                "description": "调用 assemble_w200_v2.py，逐行保留 8 条 replay，再生成组合 32 条 JSONL。",
            },
            {
                "stage": "P5_audit_and_preflight",
                "external_agi": False,
                "description": "调用 data_audit.py 与 preflight_context_audit.py。",
            },
            {
                "stage": "P6_freeze",
                "external_agi": False,
                "description": "仅在 32/32 audit 与 context preflight PASS 后写入 candidate_frozen_not_accepted manifest。",
            },
        ],
    }


def write_command_logs(output_root: Path, index: int, completed: subprocess.CompletedProcess[str]) -> tuple[Path, Path]:
    log_root = output_root / "command-logs"
    log_root.mkdir(parents=True, exist_ok=True)
    stdout_path = log_root / f"{index:03d}.stdout.log"
    stderr_path = log_root / f"{index:03d}.stderr.log"
    stdout_path.write_text(completed.stdout or "", encoding="utf-8")
    stderr_path.write_text(completed.stderr or "", encoding="utf-8")
    return stdout_path, stderr_path


def run_command(command: dict[str, Any], output_root: Path, index: int) -> subprocess.CompletedProcess[str]:
    argv = [str(value) for value in command["argv"]]
    completed = subprocess.run(
        argv,
        cwd=command.get("cwd") or str(PEN_ROOT),
        text=True,
        capture_output=True,
        check=False,
    )
    write_command_logs(output_root, index, completed)
    return completed


def _state_attempt_record(
    state: dict[str, Any],
    command: dict[str, Any],
    batch_id: str,
    *,
    status: str,
    attempt: int,
    returncode: int | None = None,
    error: str | None = None,
    runner_manifest: Path | None = None,
) -> dict[str, Any]:
    key = command_key(command)
    previous = state_record(state, key) or {
        "key": key,
        "identity": command_identity(command, batch_id),
        "attempts": [],
    }
    expected = [str(path) for path in expected_paths(command)]
    all_artifact_paths = [str(path) for path in artifact_paths(command)]
    entry: dict[str, Any] = {
        "attempt": attempt,
        "started_at": utc_now(),
        "finished_at": utc_now(),
        "state": status,
        "argv": [str(value) for value in command.get("argv", [])],
        "expected": expected,
        "artifact_paths": all_artifact_paths,
        "returncode": returncode,
        "error": error,
    }
    if status == "PASS":
        entry["artifacts"] = [file_tree_snapshot(path) for path in artifact_paths(command)]
        entry["runner_manifest"] = runner_manifest_snapshot(runner_manifest)
    previous["key"] = key
    previous["identity"] = command_identity(command, batch_id)
    previous["state"] = status
    previous["command"] = deepcopy(command)
    previous["argv"] = entry["argv"]
    previous["expected"] = expected
    previous["artifact_paths"] = all_artifact_paths
    previous["returncode"] = returncode
    previous["error"] = error
    if status == "PASS":
        previous["artifacts"] = entry["artifacts"]
        previous["runner_manifest"] = entry["runner_manifest"]
    previous.setdefault("attempts", []).append(entry)
    state.setdefault("commands", {})[key] = previous
    return previous


def execute_command(
    command: dict[str, Any],
    output_root: Path,
    state: dict[str, Any],
    *,
    batch_id: str,
    resume: bool,
    log_index: int,
    runner_manifest_resolver: Any = None,
    semantic_validator: Any = None,
) -> tuple[bool, dict[str, Any], Path | None, str | None]:
    """执行一个可恢复命令；PASS 产物异常时宁可阻塞，也不覆盖旧证据。"""

    key = command_key(command)
    previous = state_record(state, key)
    if resume and previous and previous.get("state") == "PASS":
        stored = validate_pass_record(previous, command, batch_id)
        manifest = previous.get("runner_manifest") or {}
        manifest_path = Path(str(manifest.get("path"))) if manifest.get("path") else None
        return True, stored, manifest_path, None

    attempt = len(previous.get("attempts", [])) + 1 if previous else 1
    started = _state_attempt_record(
        state,
        command,
        batch_id,
        status="RUNNING",
        attempt=attempt,
    )
    started["started_at"] = utc_now()
    save_stage_state(output_root, state)
    runner_manifest: Path | None = None
    try:
        completed = run_command(command, output_root, log_index)
        if completed.returncode != 0:
            stderr = (completed.stderr or "")[-2000:]
            raise PipelineError(
                f"阶段命令失败：stage={command['stage']} "
                f"id={command.get('commission_id') or command.get('project_seed_id')} "
                f"exit={completed.returncode}；stderr={stderr}"
            )
        for expected in artifact_paths(command):
            if not expected.exists() or (expected.is_file() and expected.stat().st_size == 0):
                raise PipelineError(f"阶段产物缺失或为空：{expected}")
        if runner_manifest_resolver is not None:
            runner_manifest = runner_manifest_resolver(command)
            if not runner_manifest.is_file():
                raise PipelineError(f"runner manifest 不存在：{runner_manifest}")
        if semantic_validator is not None:
            semantic_validator(command)
        _state_attempt_record(
            state,
            command,
            batch_id,
            status="PASS",
            attempt=attempt,
            returncode=completed.returncode,
            runner_manifest=runner_manifest,
        )
        save_stage_state(output_root, state)
        return True, command, runner_manifest, None
    except Exception as exc:  # noqa: BLE001 - 状态机必须记录任何单项失败后继续
        _state_attempt_record(
            state,
            command,
            batch_id,
            status="FAILED",
            attempt=attempt,
            error=str(exc),
            runner_manifest=runner_manifest,
        )
        save_stage_state(output_root, state)
        return False, command, None, str(exc)


def execute_internal(
    command: dict[str, Any],
    output_root: Path,
    state: dict[str, Any],
    operation: Any,
    *,
    batch_id: str,
    resume: bool,
) -> tuple[bool, dict[str, Any], str | None]:
    """对本地装配/聚合步骤使用同一份状态格式。"""

    key = command_key(command)
    previous = state_record(state, key)
    if resume and previous and previous.get("state") == "PASS":
        stored = validate_pass_record(previous, command, batch_id)
        return True, stored, None
    attempt = len(previous.get("attempts", [])) + 1 if previous else 1
    _state_attempt_record(state, command, batch_id, status="RUNNING", attempt=attempt)
    save_stage_state(output_root, state)
    try:
        for path in artifact_paths(command):
            if path.exists():
                raise PipelineError(f"内部步骤拒绝覆盖既有产物：{path}")
        operation()
        for path in artifact_paths(command):
            if not path.exists() or (path.is_file() and path.stat().st_size == 0):
                raise PipelineError(f"内部步骤产物缺失或为空：{path}")
        _state_attempt_record(state, command, batch_id, status="PASS", attempt=attempt, returncode=0)
        save_stage_state(output_root, state)
        return True, command, None
    except Exception as exc:  # noqa: BLE001 - 与外部命令保持相同的可审计失败语义
        _state_attempt_record(state, command, batch_id, status="FAILED", attempt=attempt, error=str(exc))
        save_stage_state(output_root, state)
        return False, command, str(exc)


def find_runner_manifest(commission_id: str, candidate_dir: Path) -> Path:
    artifact_root = PEN_ROOT / ".tmp" / "antigravity"
    matches: list[Path] = []
    if artifact_root.is_dir():
        for path in artifact_root.glob("*/run-manifest.json"):
            try:
                manifest = read_json(path)
            except Exception:
                continue
            if str(manifest.get("commission_filter_id") or "") != commission_id:
                continue
            if manifest.get("decision") != "hard_gate_pass":
                continue
            turns = manifest.get("turns") or []
            if not turns or turns[-1].get("exit_code") != 0 or turns[-1].get("result_status") != "SUCCESS":
                continue
            recorded = Path(str(manifest.get("candidate_directory") or "")).resolve()
            if recorded == candidate_dir.resolve():
                matches.append(path)
    if not matches:
        raise PipelineError(f"找不到成功 runner manifest：{commission_id} / {candidate_dir}")
    return max(matches, key=lambda item: item.stat().st_mtime_ns)


def find_seed_manifest(project_seed_id: str, seed_dir: Path) -> Path:
    artifact_root = PEN_ROOT / ".tmp" / "antigravity-v3-seeds"
    matches: list[Path] = []
    if artifact_root.is_dir():
        for path in artifact_root.glob("*/seed-manifest.json"):
            try:
                manifest = read_json(path)
            except Exception:
                continue
            if str(manifest.get("project_seed_id") or "") != project_seed_id:
                continue
            if manifest.get("decision") not in {"seed_hard_gate_pass", "revision_hard_gate_pass"}:
                continue
            if manifest.get("exit_code") != 0 or manifest.get("result_status") != "SUCCESS":
                continue
            recorded = Path(str(manifest.get("seed_directory") or "")).resolve()
            if recorded == seed_dir.resolve():
                matches.append(path)
    if not matches:
        raise PipelineError(f"找不到成功 seed manifest：{project_seed_id} / {seed_dir}")
    return max(matches, key=lambda item: item.stat().st_mtime_ns)


def retry_seed_path(plan: dict[str, Any], retry_root: Path, project_id: str) -> Path:
    return (
        SFT_ROOT
        / "workspace"
        / "seeds"
        / str(plan["batch_id"])
        / "retries"
        / retry_root.name
        / project_id
    )


def retry_candidate_path(plan: dict[str, Any], retry_root: Path, command: dict[str, Any]) -> Path:
    project_id = str(command["project_seed_id"])
    commission_id = str(command["commission_id"])
    extension = Path(str(command["expected"])).suffix
    return (
        SFT_ROOT
        / "workspace"
        / "candidates"
        / str(plan["batch_id"])
        / "retries"
        / retry_root.name
        / "runs"
        / project_id
        / commission_id
        / f"{commission_id}{extension}"
    )


def retry_frozen_paths(retry_root: Path, project_id: str) -> tuple[Path, Path]:
    frozen_root = retry_root / "frozen"
    return (
        frozen_root / f"{project_id}.commissions.jsonl",
        frozen_root / f"{project_id}.oracles.jsonl",
    )


def prepare_retry_command(
    command: dict[str, Any],
    plan: dict[str, Any],
    retry_root: Path,
    *,
    seed_path: Path | None = None,
    commissions_path: Path | None = None,
) -> dict[str, Any]:
    """为失败项生成全新的物理路径，保持逻辑 project/commission ID 不变。"""

    prepared = deepcopy(command)
    stage = str(prepared.get("stage") or "")
    if stage == "P1_seed":
        project_id = str(prepared["project_seed_id"])
        target = retry_seed_path(plan, retry_root, project_id)
        prepared["argv"] = add_argv_option(prepared["argv"], "-SeedDirectory", str(target))
        prepared["expected"] = str(target)
    elif stage == "P2_freeze":
        if seed_path is None:
            raise PipelineError(f"P2 缺少可用种子：{prepared.get('project_seed_id')}")
        project_id = str(prepared["project_seed_id"])
        commissions, oracle = retry_frozen_paths(retry_root, project_id)
        prepared["argv"] = replace_argv_option(prepared["argv"], "--seed-dir", str(seed_path))
        prepared["argv"] = replace_argv_option(prepared["argv"], "--commissions-output", str(commissions))
        prepared["argv"] = replace_argv_option(prepared["argv"], "--oracle-output", str(oracle))
        prepared["expected"] = [str(commissions), str(oracle)]
    elif stage == "P3_data":
        if seed_path is None or commissions_path is None:
            raise PipelineError(f"P3 缺少可用 P1/P2 产物：{prepared.get('commission_id')}")
        candidate = retry_candidate_path(plan, retry_root, prepared)
        candidate_dir = candidate.parent
        relative_candidate_dir = candidate_dir.relative_to(SFT_ROOT).as_posix()
        prepared["argv"] = replace_argv_option(prepared["argv"], "-CandidateDir", relative_candidate_dir)
        prepared["argv"] = replace_argv_option(prepared["argv"], "-Commissions", str(commissions_path))
        prepared["argv"] = add_argv_option(prepared["argv"], "-SeedDirectory", str(seed_path))
        prepared["expected"] = str(candidate)
    else:
        raise PipelineError(f"不支持的重试阶段：{stage}")
    return prepared


def select_generation_command(
    base_command: dict[str, Any],
    plan: dict[str, Any],
    state: dict[str, Any],
    *,
    resume: bool,
    retry_root: Path | None,
    seed_path: Path | None = None,
    commissions_path: Path | None = None,
) -> tuple[dict[str, Any], bool]:
    key = command_key(base_command)
    previous = state_record(state, key)
    if resume and previous and previous.get("state") == "PASS":
        stored = validate_pass_record(previous, base_command, str(plan["batch_id"]))
        return stored, True
    prepared = deepcopy(base_command)
    if resume:
        if retry_root is None:
            raise PipelineError("resume 缺少 retry root")
        prepared = prepare_retry_command(
            prepared,
            plan,
            retry_root,
            seed_path=seed_path,
            commissions_path=commissions_path,
        )
    return prepared, False


def ensure_new_execution_paths(batch: dict[str, Any], output_root: Path, *, resume: bool) -> None:
    if resume:
        if not output_root.is_dir():
            raise PipelineError(f"--resume 要求已有输出根：{output_root}")
        return
    if output_root.exists():
        leftovers = [path for path in output_root.iterdir() if path.name not in {"plan.json", "replay-selection.json"}]
        if leftovers:
            raise PipelineError(f"执行输出根不是全新目录，拒绝覆盖：{output_root}")
    run_root = SFT_ROOT / "workspace" / "candidates" / str(batch["batch_id"]) / "runs"
    if run_root.exists():
        raise PipelineError(f"B1 runner 候选根已存在，拒绝复用：{run_root}")
    final_root = SFT_ROOT / "workspace" / "candidates" / str(batch["batch_id"])
    if final_root.exists():
        raise PipelineError(f"B1 聚合候选根已存在，拒绝覆盖：{final_root}")


def execute_seed_and_freeze(plan: dict[str, Any], output_root: Path, python_exe: Path) -> list[dict[str, Any]]:
    """保留给旧定向测试的无状态兼容入口；正式执行使用 execute_generation_stages。"""

    commands = [command for command in plan["commands"] if command["stage"] in {"P1_seed", "P2_freeze"}]
    for index, command in enumerate(commands, 1):
        run_command(command, output_root, index)
        for expected in expected_paths(command):
            if not expected.exists():
                raise PipelineError(f"阶段产物缺失：{expected}")
    return commands


def execute_generation_stages(
    plan: dict[str, Any],
    output_root: Path,
    state: dict[str, Any],
    *,
    resume: bool,
    retry_root: Path | None,
) -> tuple[list[dict[str, Any]], dict[str, Path], list[dict[str, Any]]]:
    """按项目隔离执行 P1/P2/P3，并收集失败而不是首错退出。"""

    seed_commands = {
        str(command["project_seed_id"]): command
        for command in plan["commands"]
        if command["stage"] == "P1_seed"
    }
    freeze_commands = {
        str(command["project_seed_id"]): command
        for command in plan["commands"]
        if command["stage"] == "P2_freeze"
    }
    data_commands = [command for command in plan["commands"] if command["stage"] == "P3_data"]
    seed_paths: dict[str, Path] = {}
    commission_paths: dict[str, Path] = {}
    runner_manifests: dict[str, Path] = {}
    active_data_commands: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    project_seed_ok: dict[str, bool] = {}
    project_freeze_ok: dict[str, bool] = {}
    log_index = 1

    for project_id, base in seed_commands.items():
        active, _ = select_generation_command(
            base,
            plan,
            state,
            resume=resume,
            retry_root=retry_root,
        )
        ok, active, manifest, error = execute_command(
            active,
            output_root,
            state,
            batch_id=str(plan["batch_id"]),
            resume=resume,
            log_index=log_index,
            runner_manifest_resolver=lambda command, project_id=project_id: find_seed_manifest(
                project_id, Path(str(command["expected"]))
            ),
        )
        log_index += 1
        project_seed_ok[project_id] = ok
        if ok:
            seed_paths[project_id] = Path(str(active["expected"]))
        else:
            failures.append(
                {
                    "stage": "P1_seed",
                    "project_seed_id": project_id,
                    "error": error,
                }
            )

    for project_id, base in freeze_commands.items():
        if not project_seed_ok.get(project_id, False):
            project_freeze_ok[project_id] = False
            failures.append(
                {
                    "stage": "P2_freeze",
                    "project_seed_id": project_id,
                    "error": "依赖 P1_seed 失败，跳过，不消耗新的 AGY 请求",
                }
            )
            continue
        active, _ = select_generation_command(
            base,
            plan,
            state,
            resume=resume,
            retry_root=retry_root,
            seed_path=seed_paths[project_id],
        )
        ok, active, _manifest, error = execute_command(
            active,
            output_root,
            state,
            batch_id=str(plan["batch_id"]),
            resume=resume,
            log_index=log_index,
        )
        log_index += 1
        project_freeze_ok[project_id] = ok
        if ok:
            expected = expected_paths(active)
            if len(expected) != 2:
                raise PipelineError(f"P2 产物数量不符：{project_id}")
            commission_paths[project_id] = expected[0]
        else:
            failures.append(
                {
                    "stage": "P2_freeze",
                    "project_seed_id": project_id,
                    "error": error,
                }
            )

    for base in data_commands:
        project_id = str(base["project_seed_id"])
        commission_id = str(base["commission_id"])
        if not project_freeze_ok.get(project_id, False):
            failures.append(
                {
                    "stage": "P3_data",
                    "project_seed_id": project_id,
                    "commission_id": commission_id,
                    "error": "依赖 P2_freeze 失败，跳过，不消耗新的 AGY 请求",
                }
            )
            continue
        active, _ = select_generation_command(
            base,
            plan,
            state,
            resume=resume,
            retry_root=retry_root,
            seed_path=seed_paths[project_id],
            commissions_path=commission_paths[project_id],
        )
        ok, active, manifest, error = execute_command(
            active,
            output_root,
            state,
            batch_id=str(plan["batch_id"]),
            resume=resume,
            log_index=log_index,
            runner_manifest_resolver=lambda command, commission_id=commission_id: find_runner_manifest(
                commission_id, Path(str(command["expected"])).parent
            ),
        )
        log_index += 1
        if ok and manifest is not None:
            active_data_commands.append(active)
            runner_manifests[commission_id] = manifest
        else:
            failures.append(
                {
                    "stage": "P3_data",
                    "project_seed_id": project_id,
                    "commission_id": commission_id,
                    "error": error,
                }
            )
    state["last_failures"] = failures
    save_stage_state(output_root, state)
    return active_data_commands, runner_manifests, failures


def project_for_id(projects: list[dict[str, Any]], project_id: str) -> dict[str, Any]:
    for project in projects:
        if project["project_seed_id"] == project_id:
            return project
    raise PipelineError(f"找不到项目配置：{project_id}")


def aggregate_candidates(
    plan: dict[str, Any],
    data_commands: list[dict[str, Any]],
    aggregate_root: Path | None = None,
) -> dict[str, Path]:
    final_root = aggregate_root or (SFT_ROOT / "workspace" / "candidates" / str(plan["batch_id"]))
    # data runner 会先创建同一批次根及其 runs 子目录；这里只复用这个空的
    # 外壳，聚合器仍然只允许新建项目目录，避免覆盖任何旧聚合结果。
    if not final_root.is_dir():
        if final_root.exists():
            raise PipelineError(f"候选批次根不是目录：{final_root}")
        final_root.mkdir(parents=True, exist_ok=False)
    unexpected = [path for path in final_root.iterdir() if aggregate_root is None and path.name != "runs"]
    if unexpected:
        raise PipelineError(f"候选批次根含有未授权的既有内容：{unexpected[0]}")
    aggregate: dict[str, Path] = {}
    for command in data_commands:
        project_id = str(command["project_seed_id"])
        commission_id = str(command["commission_id"])
        source = Path(command["expected"])
        if not source.is_file() or source.stat().st_size == 0:
            raise PipelineError(f"候选源缺失或为空：{source}")
        destination_dir = final_root / project_id
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / source.name
        if destination.exists():
            raise PipelineError(f"聚合器拒绝覆盖既有候选：{destination}")
        shutil.copy2(source, destination)
        aggregate[commission_id] = destination
    return aggregate


def make_assemble_batch(
    plan: dict[str, Any],
    output_root: Path,
    candidate_root: Path,
    data_commands: list[dict[str, Any]],
) -> tuple[Path, list[Path]]:
    project_sources: dict[str, tuple[Path, Path]] = {}
    for command in data_commands:
        project_id = str(command.get("project_seed_id") or "")
        commissions = Path(argv_option([str(value) for value in command.get("argv", [])], "-Commissions"))
        oracle = commissions.with_name(f"{project_id}.oracles.jsonl")
        require_file(commissions, f"实际 commissions {project_id}")
        require_file(oracle, f"实际 oracle {project_id}")
        current = (commissions.resolve(), oracle.resolve())
        previous = project_sources.setdefault(project_id, current)
        if previous != current:
            raise PipelineError(f"同一项目的 P3 命令引用了不同冻结输入：{project_id}")
    expected_projects = {str(project["project_seed_id"]) for project in plan["projects"]}
    if set(project_sources) != expected_projects:
        missing = sorted(expected_projects - set(project_sources))
        extra = sorted(set(project_sources) - expected_projects)
        raise PipelineError(f"P4 冻结输入项目集合不符：missing={missing}, extra={extra}")
    assemble_batch = {
        "batch_id": plan["batch_id"],
        "schema_version": "sparkpen-b1-assemble-batch-v1",
        "generation_policy": {
            "candidate_count": 24,
            "literary_author_entry": "sparkpen-literary-author-v3",
        },
        "projects": [],
    }
    for project in plan["projects"]:
        project_id = project["project_seed_id"]
        commissions, oracle = project_sources[project_id]
        assemble_batch["projects"].append(
            {
                "project_seed_id": project_id,
                "category": project["category"],
                "mode": project["workspace_mode"],
                "commission_manifest": str(commissions),
                "oracle_manifest": str(oracle),
                "candidate_dir": str(candidate_root / project_id),
                "targets": project["target_chars"],
            }
        )
    batch_path = output_root / "assemble-batch.json"
    write_json(batch_path, assemble_batch)
    return batch_path, []


def collect_scriptwriter_inputs(runner_manifests: dict[str, Path]) -> list[Path]:
    paths: list[Path] = []
    for commission_id in sorted(runner_manifests):
        manifest = read_json(runner_manifests[commission_id])
        source = require_file(Path(str(manifest.get("scriptwriter_inputs_source") or "")), f"冻结 Scriptwriter 输入 {commission_id}")
        paths.append(source)
    return paths


def run_assembly(
    plan: dict[str, Any],
    output_root: Path,
    python_exe: Path,
    runner_manifests: dict[str, Path],
    data_commands: list[dict[str, Any]],
) -> tuple[Path, Path, Path]:
    candidate_root = SFT_ROOT / "workspace" / "candidates" / str(plan["batch_id"])
    batch_path, _ = make_assemble_batch(plan, output_root, candidate_root, data_commands)
    input_paths = collect_scriptwriter_inputs(runner_manifests)
    new_data = output_root / "new-24.jsonl"
    new_manifest = output_root / "new-24-assembly-manifest.json"
    new_commissions = output_root / "new-24-commissions.jsonl"
    args = [
        "--author-entry", "v3",
        "--label-recipe", "final_only_v1",
        "--batch-manifest", str(batch_path),
        "--output", str(new_data),
        "--manifest-output", str(new_manifest),
        "--commission-output", str(new_commissions),
    ]
    for input_path in input_paths:
        args.extend(["--scriptwriter-inputs", str(input_path)])
    command = {
        "stage": "P4_assemble_new",
        "external_agi": False,
        "argv": python_command(python_exe, SFT_ROOT / "assemble_w200_v2.py", args),
        "cwd": str(PEN_ROOT),
        "expected": [str(new_data), str(new_manifest), str(new_commissions)],
    }
    run_command(command, output_root, 1001)
    for path in (new_data, new_manifest, new_commissions):
        require_file(path, "新样本装配产物")
    return new_data, new_manifest, new_commissions


def make_combined_dataset(
    new_data: Path,
    new_commissions: Path,
    replay: list[ReplaySelection],
    output_root: Path,
) -> tuple[Path, Path, Path]:
    new_rows = read_jsonl(new_data)
    if len(new_rows) != 24:
        raise PipelineError(f"新样本装配数量不符：{len(new_rows)}")
    replay_ids = {str(item.row["id"]) for item in replay}
    new_ids = {str(row.get("id")) for row in new_rows}
    if new_ids & replay_ids or len(new_ids) != 24:
        raise PipelineError("新样本与 replay ID 重叠或新样本 ID 不唯一")
    combined = output_root / "b1-combined-32.jsonl"
    with combined.open("wb") as handle:
        for row in new_rows:
            handle.write(
                (json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
            )
        for item in replay:
            # replay 使用源行的原始 UTF-8 字节和原始换行，禁止重新序列化或改换行。
            handle.write(item.raw_line_bytes + item.line_ending)

    combined_commissions = output_root / "b1-combined-32-commissions.jsonl"
    new_commission_rows = read_jsonl(new_commissions)
    replay_commission_rows = []
    for item in replay:
        row = item.row
        replay_commission_rows.append(
            {
                "id": row["id"],
                "family": row.get("task_family_primary") or "specialized_story_unit_write",
                "mode": row.get("workspace_mode"),
                "target_chars": (row.get("length_spec") or {}).get("explicit_target_chars"),
                "project_seed_id": row.get("project_seed_id"),
                "replay_source": "首轮 v2 candidate JSONL 原始行",
            }
        )
    with combined_commissions.open("w", encoding="utf-8", newline="\n") as handle:
        for row in [*new_commission_rows, *replay_commission_rows]:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")

    source_map = output_root / "replay-source-map.json"
    write_json(
        source_map,
        {
            "schema_version": "sparkpen-b1-replay-source-map-v1",
            "source_rows_preserved_verbatim": True,
            "rows": [
                {
                    "id": item.row["id"],
                    "source_line": item.line_number,
                    "source_line_sha256": item.raw_line_sha256,
                    "source_content_sha256": item.content_sha256,
                    "mode": item.row["workspace_mode"],
                    "target_chars": item.row["length_spec"]["explicit_target_chars"],
                }
                for item in replay
            ],
        },
    )
    return combined, combined_commissions, source_map


def run_audit_and_preflight(
    combined: Path,
    commissions: Path,
    output_root: Path,
    python_exe: Path,
    model: Path,
) -> tuple[Path, Path]:
    audit_output = output_root / "b1-data-audit.jsonl"
    audit_command = {
        "stage": "P5_data_audit",
        "external_agi": False,
        "argv": python_command(
            python_exe,
            SFT_ROOT / "data_audit.py",
            [
                str(combined),
                "--commissions", str(commissions),
                "--label-recipe", "final_only_v1",
                "-o", str(audit_output),
            ],
        ),
        "cwd": str(PEN_ROOT),
        "expected": str(audit_output),
    }
    run_command(audit_command, output_root, 1002)
    audit_rows = read_jsonl(audit_output)
    if len(audit_rows) != 32 or any(row.get("verdict") != "PASS" for row in audit_rows):
        raise PipelineError("B1 data_audit 未达到 32/32 PASS")

    preflight_json = output_root / "b1-context-preflight.json"
    preflight_md = output_root / "b1-context-preflight.md"
    preflight_command = {
        "stage": "P5_context_preflight",
        "external_agi": False,
        "argv": python_command(
            python_exe,
            SFT_ROOT / "preflight_context_audit.py",
            [
                "--data", str(combined),
                "--model", str(model),
                "--out-json", str(preflight_json),
                "--out-md", str(preflight_md),
                "--label-recipe", "final_only_v1",
            ],
        ),
        "cwd": str(PEN_ROOT),
        "expected": [str(preflight_json), str(preflight_md)],
    }
    run_command(preflight_command, output_root, 1003)
    payload = read_json(preflight_json)
    if payload.get("status") != "PASS":
        raise PipelineError(f"B1 context preflight 未通过：{payload.get('failures')}")
    return audit_output, preflight_json


def freeze_manifest(
    plan: dict[str, Any],
    output_root: Path,
    replay_manifest: dict[str, Any],
    source_map: Path,
    new_data: Path,
    new_manifest: Path,
    new_commissions: Path,
    combined: Path,
    combined_commissions: Path,
    audit_output: Path,
    preflight_json: Path,
    output_path: Path | None = None,
) -> Path:
    output = output_path or (output_root / "sparkpen-b1-freeze-v1.json")
    if output.exists():
        raise PipelineError(f"冻结 manifest 已存在，拒绝覆盖：{output}")
    rows = read_jsonl(combined)
    if len(rows) != 32:
        raise PipelineError(f"冻结前组合数量不符：{len(rows)}")
    payload = {
        "schema_version": "sparkpen-b1-freeze-v1",
        "status": "candidate_frozen_not_accepted",
        "immutable": True,
        "frozen_at": utc_now(),
        "batch_id": plan["batch_id"],
        "purpose": "B1 长度/停止稳定性单错误桶小 SFT；不代表文学 accepted 或训练授权",
        "new_candidate_count": 24,
        "replay_count": 8,
        "record_count": 32,
        "label_recipe": "final_only_v1",
        "source_kind_policy": "synthetic_harness_native",
        "accepted_written": False,
        "literary_review_completed": False,
        "output": str(combined),
        "commissions": str(combined_commissions),
        "new_assembly": str(new_data),
        "new_assembly_manifest": str(new_manifest),
        "new_commissions": str(new_commissions),
        "replay_source_map": str(source_map),
        "data_audit": str(audit_output),
        "context_preflight": str(preflight_json),
        "hashes": {
            "plan": sha256_file(output_root / "plan.json"),
            "combined": sha256_file(combined),
            "commissions": sha256_file(combined_commissions),
            "new_assembly": sha256_file(new_data),
            "new_assembly_manifest": sha256_file(new_manifest),
            "new_commissions": sha256_file(new_commissions),
            "replay_source_map": sha256_file(source_map),
            "data_audit": sha256_file(audit_output),
            "context_preflight": sha256_file(preflight_json),
        },
        "replay_selection": replay_manifest,
        "command_count": len(plan["commands"]),
    }
    write_json(output, payload)
    return output


def select_post_command(
    base_command: dict[str, Any],
    plan: dict[str, Any],
    state: dict[str, Any],
    *,
    resume: bool,
    fresh_command: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    previous = state_record(state, command_key(base_command))
    if resume and previous and previous.get("state") == "PASS":
        return validate_pass_record(previous, base_command, str(plan["batch_id"])), True
    return deepcopy(fresh_command), False


def write_failures(output_root: Path, plan: dict[str, Any], failures: list[dict[str, Any]]) -> None:
    write_json(
        output_root / "failures.json",
        {
            "schema_version": "sparkpen-b1-failures-v1",
            "batch_id": plan["batch_id"],
            "created_at": utc_now(),
            "count": len(failures),
            "failures": failures,
        },
    )


def _post_stage_root(output_root: Path, retry_root: Path | None, resume: bool) -> Path:
    if resume:
        if retry_root is None:
            raise PipelineError("resume 缺少 post retry root")
        retry_root.mkdir(parents=True, exist_ok=True)
        return retry_root
    return output_root


def execute_post_generation(
    plan: dict[str, Any],
    output_root: Path,
    state: dict[str, Any],
    replay: list[ReplaySelection],
    replay_manifest: dict[str, Any],
    data_commands: list[dict[str, Any]],
    runner_manifests: dict[str, Path],
    *,
    resume: bool,
    retry_root: Path | None,
    python_exe: Path,
    model: Path,
) -> tuple[Path | None, list[dict[str, Any]]]:
    """P4/P5/P6 的每一步都有自己的状态和新路径，失败不覆盖旧证据。"""

    failures: list[dict[str, Any]] = []
    canonical_candidate_root = SFT_ROOT / "workspace" / "candidates" / str(plan["batch_id"])
    aggregate_key_command = {
        "stage": "P4_aggregate",
        "argv": ["<internal>", "aggregate_candidates", str(canonical_candidate_root)],
        "expected": [str(canonical_candidate_root / project["project_seed_id"]) for project in plan["projects"]],
    }
    aggregate_previous = state_record(state, command_key(aggregate_key_command))
    if resume and aggregate_previous and aggregate_previous.get("state") == "PASS":
        aggregate_command = validate_pass_record(aggregate_previous, aggregate_key_command, str(plan["batch_id"]))
        aggregate_root = Path(str(aggregate_command["argv"][-1]))
        aggregate_ok = True
    else:
        aggregate_root = (
            SFT_ROOT
            / "workspace"
            / "candidates"
            / str(plan["batch_id"])
            / "retries"
            / retry_root.name
            / "aggregate"
            if resume and retry_root is not None
            else canonical_candidate_root
        )
        aggregate_command = dict(aggregate_key_command)
        aggregate_command["argv"] = ["<internal>", "aggregate_candidates", str(aggregate_root)]
        aggregate_command["expected"] = [
            str(aggregate_root / project["project_seed_id"]) for project in plan["projects"]
        ]
        aggregate_ok, aggregate_command, error = execute_internal(
            aggregate_command,
            output_root,
            state,
            lambda: aggregate_candidates(plan, data_commands, aggregate_root),
            batch_id=str(plan["batch_id"]),
            resume=resume,
        )
        if not aggregate_ok:
            failures.append({"stage": "P4_aggregate", "error": error})
    if not aggregate_ok:
        state["last_failures"] = failures
        save_stage_state(output_root, state)
        return None, failures

    base_stage_root = output_root
    fresh_stage_root = _post_stage_root(output_root, retry_root, resume)
    base_batch_path = base_stage_root / "assemble-batch.json"
    fresh_batch_path = fresh_stage_root / "assemble-batch.json"
    p4_base_paths = [
        base_stage_root / "new-24.jsonl",
        base_stage_root / "new-24-assembly-manifest.json",
        base_stage_root / "new-24-commissions.jsonl",
    ]
    p4_fresh_paths = [
        fresh_stage_root / "new-24.jsonl",
        fresh_stage_root / "new-24-assembly-manifest.json",
        fresh_stage_root / "new-24-commissions.jsonl",
    ]
    input_paths = collect_scriptwriter_inputs(runner_manifests)
    p4_previous = state_record(state, "P4_assemble_new:P4_assemble_new")
    p4_has_pass = bool(resume and p4_previous and p4_previous.get("state") == "PASS")
    p4_base = base_batch_path
    if p4_has_pass:
        # PASS 时只验证历史命令和产物，绝不重新写 assemble-batch.json。
        p4_fresh = base_batch_path
    else:
        p4_fresh, _ = make_assemble_batch(plan, fresh_stage_root, aggregate_root, data_commands)
    p4_base_command = {
        "stage": "P4_assemble_new",
        "argv": python_command(
            python_exe,
            SFT_ROOT / "assemble_w200_v2.py",
            [
                "--author-entry", "v3",
                "--label-recipe", "final_only_v1",
                "--batch-manifest", str(p4_base),
                "--output", str(p4_base_paths[0]),
                "--manifest-output", str(p4_base_paths[1]),
                "--commission-output", str(p4_base_paths[2]),
                *sum((["--scriptwriter-inputs", str(path)] for path in input_paths), []),
            ],
        ),
        "cwd": str(PEN_ROOT),
        "expected": [str(path) for path in p4_base_paths],
        "extra_artifacts": [str(p4_base)],
    }
    p4_fresh_command = deepcopy(p4_base_command)
    p4_fresh_command["argv"] = replace_argv_option(p4_fresh_command["argv"], "--batch-manifest", str(p4_fresh))
    p4_fresh_command["argv"] = replace_argv_option(p4_fresh_command["argv"], "--output", str(p4_fresh_paths[0]))
    p4_fresh_command["argv"] = replace_argv_option(p4_fresh_command["argv"], "--manifest-output", str(p4_fresh_paths[1]))
    p4_fresh_command["argv"] = replace_argv_option(p4_fresh_command["argv"], "--commission-output", str(p4_fresh_paths[2]))
    p4_fresh_command["expected"] = [str(path) for path in p4_fresh_paths]
    p4_fresh_command["extra_artifacts"] = [str(p4_fresh)]
    p4_command, p4_skipped = select_post_command(
        p4_base_command,
        plan,
        state,
        resume=resume,
        fresh_command=p4_fresh_command,
    )
    p4_ok, p4_command, _manifest, error = execute_command(
        p4_command,
        output_root,
        state,
        batch_id=str(plan["batch_id"]),
        resume=resume,
        log_index=1001,
    )
    if not p4_ok:
        failures.append({"stage": "P4_assemble_new", "error": error})
    if not p4_ok:
        state["last_failures"] = failures
        save_stage_state(output_root, state)
        return None, failures

    p4_expected = expected_paths(p4_command)
    new_data, new_manifest, new_commissions = p4_expected
    p4_stage_root = Path(str(new_data)).parent
    combined_base = [
        p4_stage_root / "b1-combined-32.jsonl",
        p4_stage_root / "b1-combined-32-commissions.jsonl",
        p4_stage_root / "replay-source-map.json",
    ]
    combine_fresh_root = retry_root if resume and retry_root is not None else p4_stage_root
    combined_fresh = [
        combine_fresh_root / "b1-combined-32.jsonl",
        combine_fresh_root / "b1-combined-32-commissions.jsonl",
        combine_fresh_root / "replay-source-map.json",
    ]
    combine_base_command = {
        "stage": "P4_combine",
        "argv": ["<internal>", "make_combined_dataset", str(new_data)],
        "expected": [str(path) for path in combined_base],
    }
    combine_fresh_command = {
        "stage": "P4_combine",
        "argv": ["<internal>", "make_combined_dataset", str(new_data)],
        "expected": [str(path) for path in combined_fresh],
    }
    combine_command, _ = select_post_command(
        combine_base_command,
        plan,
        state,
        resume=resume,
        fresh_command=combine_fresh_command,
    )
    combine_expected = expected_paths(combine_command)
    combine_ok, combine_command, error = execute_internal(
        combine_command,
        output_root,
        state,
        lambda: make_combined_dataset(new_data, new_commissions, replay, Path(str(combine_expected[0])).parent),
        batch_id=str(plan["batch_id"]),
        resume=resume,
    )
    if not combine_ok:
        failures.append({"stage": "P4_combine", "error": error})
        state["last_failures"] = failures
        save_stage_state(output_root, state)
        return None, failures
    combined, combined_commissions, source_map = expected_paths(combine_command)

    fresh_post_root = retry_root if resume and retry_root is not None else p4_stage_root
    audit_base = output_root / "b1-data-audit.jsonl"
    audit_fresh = fresh_post_root / "b1-data-audit.jsonl"
    audit_base_command = {
        "stage": "P5_data_audit",
        "argv": python_command(
            python_exe,
            SFT_ROOT / "data_audit.py",
            [str(combined), "--commissions", str(combined_commissions), "--label-recipe", "final_only_v1", "-o", str(audit_base)],
        ),
        "expected": str(audit_base),
    }
    audit_fresh_command = deepcopy(audit_base_command)
    audit_fresh_command["argv"] = replace_argv_option(audit_fresh_command["argv"], "-o", str(audit_fresh))
    audit_fresh_command["expected"] = str(audit_fresh)
    audit_command, _ = select_post_command(
        audit_base_command,
        plan,
        state,
        resume=resume,
        fresh_command=audit_fresh_command,
    )

    def validate_audit(command: dict[str, Any]) -> None:
        rows = read_jsonl(Path(str(command["expected"])))
        if len(rows) != 32 or any(row.get("verdict") != "PASS" for row in rows):
            raise PipelineError("B1 data_audit 未达到 32/32 PASS")

    audit_ok, audit_command, _manifest, error = execute_command(
        audit_command,
        output_root,
        state,
        batch_id=str(plan["batch_id"]),
        resume=resume,
        log_index=1002,
        semantic_validator=validate_audit,
    )
    if not audit_ok:
        failures.append({"stage": "P5_data_audit", "error": error})
        state["last_failures"] = failures
        save_stage_state(output_root, state)
        return None, failures
    audit_output = expected_paths(audit_command)[0]

    preflight_base_json = output_root / "b1-context-preflight.json"
    preflight_base_md = output_root / "b1-context-preflight.md"
    preflight_fresh_json = fresh_post_root / "b1-context-preflight.json"
    preflight_fresh_md = fresh_post_root / "b1-context-preflight.md"
    preflight_base_command = {
        "stage": "P5_context_preflight",
        "argv": python_command(
            python_exe,
            SFT_ROOT / "preflight_context_audit.py",
            [
                "--data", str(combined),
                "--model", str(model),
                "--out-json", str(preflight_base_json),
                "--out-md", str(preflight_base_md),
                "--label-recipe", "final_only_v1",
            ],
        ),
        "expected": [str(preflight_base_json), str(preflight_base_md)],
    }
    preflight_fresh_command = deepcopy(preflight_base_command)
    preflight_fresh_command["argv"] = replace_argv_option(preflight_fresh_command["argv"], "--out-json", str(preflight_fresh_json))
    preflight_fresh_command["argv"] = replace_argv_option(preflight_fresh_command["argv"], "--out-md", str(preflight_fresh_md))
    preflight_fresh_command["expected"] = [str(preflight_fresh_json), str(preflight_fresh_md)]
    preflight_command, _ = select_post_command(
        preflight_base_command,
        plan,
        state,
        resume=resume,
        fresh_command=preflight_fresh_command,
    )

    def validate_preflight(command: dict[str, Any]) -> None:
        payload = read_json(Path(str(expected_paths(command)[0])))
        if payload.get("status") != "PASS":
            raise PipelineError(f"B1 context preflight 未通过：{payload.get('failures')}")

    preflight_ok, preflight_command, _manifest, error = execute_command(
        preflight_command,
        output_root,
        state,
        batch_id=str(plan["batch_id"]),
        resume=resume,
        log_index=1003,
        semantic_validator=validate_preflight,
    )
    if not preflight_ok:
        failures.append({"stage": "P5_context_preflight", "error": error})
        state["last_failures"] = failures
        save_stage_state(output_root, state)
        return None, failures
    preflight_json = expected_paths(preflight_command)[0]

    freeze_base = output_root / "sparkpen-b1-freeze-v1.json"
    freeze_fresh = fresh_post_root / "sparkpen-b1-freeze-v1.json"
    freeze_base_command = {
        "stage": "P6_freeze",
        "argv": ["<internal>", "freeze_manifest", str(freeze_base)],
        "expected": str(freeze_base),
    }
    freeze_fresh_command = {
        "stage": "P6_freeze",
        "argv": ["<internal>", "freeze_manifest", str(freeze_fresh)],
        "expected": str(freeze_fresh),
    }
    freeze_command, _ = select_post_command(
        freeze_base_command,
        plan,
        state,
        resume=resume,
        fresh_command=freeze_fresh_command,
    )
    freeze_output = expected_paths(freeze_command)[0]
    freeze_ok, freeze_command, error = execute_internal(
        freeze_command,
        output_root,
        state,
        lambda: freeze_manifest(
            plan,
            output_root,
            replay_manifest,
            source_map,
            new_data,
            new_manifest,
            new_commissions,
            combined,
            combined_commissions,
            audit_output,
            preflight_json,
            output_path=freeze_output,
        ),
        batch_id=str(plan["batch_id"]),
        resume=resume,
    )
    if not freeze_ok:
        failures.append({"stage": "P6_freeze", "error": error})
        state["last_failures"] = failures
        save_stage_state(output_root, state)
        return None, failures
    state["last_failures"] = []
    save_stage_state(output_root, state)
    return freeze_output, []


def execute_pipeline(
    batch: dict[str, Any],
    projects: list[dict[str, Any]],
    plan: dict[str, Any],
    replay: list[ReplaySelection],
    replay_manifest: dict[str, Any],
    output_root: Path,
    *,
    python_exe: Path,
    model: Path,
    resume: bool = False,
    literary_review_decision: Path | None = None,
) -> Path:
    ensure_new_execution_paths(batch, output_root, resume=resume)
    output_root.mkdir(parents=True, exist_ok=True)
    state = load_stage_state(output_root, plan, resume=resume)
    if literary_review_decision is not None:
        apply_literary_review_decision(
            plan,
            output_root,
            state,
            literary_review_decision,
        )
    retry_root: Path | None = None
    if resume:
        retry_root = output_root / "retries" / f"attempt-{int(state['resume_count']):03d}"
        if retry_root.exists():
            raise PipelineError(f"retry 目录已存在，拒绝覆盖：{retry_root}")
        retry_root.mkdir(parents=True, exist_ok=False)
        revalidate_failed_data_audit(plan, output_root, state, retry_root)
    data_commands, runner_manifests, failures = execute_generation_stages(
        plan,
        output_root,
        state,
        resume=resume,
        retry_root=retry_root,
    )
    if failures:
        write_failures(output_root, plan, failures)
        raise PipelineError(
            "P1/P2/P3 存在失败，已跳过 P4/P5/P6：\n"
            + "\n".join(
                f"- {item.get('stage')} {item.get('commission_id') or item.get('project_seed_id') or ''}: {item.get('error')}"
                for item in failures
            )
        )
    manifest, post_failures = execute_post_generation(
        plan,
        output_root,
        state,
        replay,
        replay_manifest,
        data_commands,
        runner_manifests,
        resume=resume,
        retry_root=retry_root,
        python_exe=python_exe,
        model=model,
    )
    if post_failures or manifest is None:
        write_failures(output_root, plan, post_failures)
        raise PipelineError(
            "P4/P5/P6 存在失败，未生成可接受冻结物：\n"
            + "\n".join(f"- {item.get('stage')}: {item.get('error')}" for item in post_failures)
        )
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SparkPen B1 prepare/execute pipeline")
    parser.add_argument("-Batch", "--batch", type=Path, default=DEFAULT_BATCH)
    parser.add_argument("-OutputRoot", "--output-root", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("-Execute", "--execute", action="store_true", help="显式允许 AGY/外部 runner")
    parser.add_argument("-Resume", "--resume", action="store_true", help="仅续跑已有 stage state 的未通过项")
    parser.add_argument("-Model", "--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("-PythonExe", "--python-exe", type=Path, default=DEFAULT_PYTHON)
    parser.add_argument("-ContextPythonExe", "--context-python-exe", type=Path, default=DEFAULT_PYTHON)
    parser.add_argument("-AgyExe", "--agy-exe", type=Path, default=DEFAULT_AGY)
    parser.add_argument("-PowerShellExe", "--powershell-exe", default=DEFAULT_POWERSHELL)
    parser.add_argument("-TimeoutMinutes", "--timeout-minutes", type=int, default=30)
    parser.add_argument(
        "-LiteraryReviewDecision",
        "--literary-review-decision",
        type=Path,
        help="仅在 resume 时应用已签署的文学拒收决定，并定向重跑对应 P3",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.resume and not args.execute:
        raise PipelineError("--resume 必须与 --execute 一起使用")
    if args.literary_review_decision is not None and not (args.resume and args.execute):
        raise PipelineError("--literary-review-decision 必须与 --resume --execute 一起使用")
    batch_path = resolve_from_pen(args.batch)
    output_root = resolve_from_pen(args.output_root)
    model = args.model.resolve() if args.model.is_absolute() else resolve_from_pen(args.model)
    python_exe = args.python_exe.resolve() if args.python_exe.is_absolute() else resolve_from_pen(args.python_exe)
    context_python_exe = args.context_python_exe.resolve() if args.context_python_exe.is_absolute() else resolve_from_pen(args.context_python_exe)
    agy_exe = args.agy_exe.resolve() if args.agy_exe.is_absolute() else resolve_from_pen(args.agy_exe)
    literary_review_decision = None
    if args.literary_review_decision is not None:
        literary_review_decision = (
            args.literary_review_decision.resolve()
            if args.literary_review_decision.is_absolute()
            else resolve_from_pen(args.literary_review_decision)
        )
    if args.timeout_minutes < 1:
        raise PipelineError("timeout_minutes 必须为正整数")
    batch, projects = load_batch(batch_path)
    replay, replay_manifest = select_replay(batch)
    plan_path = output_root / "plan.json"
    if args.resume:
        if not plan_path.is_file():
            raise PipelineError(f"--resume 找不到既有 plan：{plan_path}")
        plan = read_json(plan_path)
        if not isinstance(plan, dict) or plan.get("batch_id") != batch["batch_id"]:
            raise PipelineError("既有 plan 与当前批次不一致")
        if plan.get("output_root") != str(output_root):
            raise PipelineError("既有 plan 的 output_root 与当前参数不一致")
        if plan.get("replay_selection") != replay_manifest:
            raise PipelineError("replay 源或选择已变化，拒绝 resume")
    else:
        plan = build_plan(
            batch,
            projects,
            replay_manifest,
            output_root,
            python_exe=python_exe,
            context_python_exe=context_python_exe,
            agy_exe=agy_exe,
            powershell_exe=args.powershell_exe,
            model=model,
            timeout_minutes=args.timeout_minutes,
        )
    output_root.mkdir(parents=True, exist_ok=True)
    if not args.resume:
        write_json(output_root / "replay-selection.json", replay_manifest)
        write_json(output_root / "plan.json", plan)
    if not args.execute:
        print(json.dumps({"status": "prepared_only", "plan": str(output_root / "plan.json"), "replay_count": len(replay)}, ensure_ascii=False, indent=2))
        return 0
    if not agy_exe.is_file():
        raise PipelineError(f"--execute 找不到 AGY：{agy_exe}")
    manifest = execute_pipeline(
        batch,
        projects,
        plan,
        replay,
        replay_manifest,
        output_root,
        python_exe=python_exe,
        model=model,
        resume=args.resume,
        literary_review_decision=literary_review_decision,
    )
    print(json.dumps({"status": "candidate_frozen_not_accepted", "manifest": str(manifest)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PipelineError as exc:
        print(f"B1 阻塞：{exc}", file=sys.stderr)
        raise SystemExit(2) from exc
