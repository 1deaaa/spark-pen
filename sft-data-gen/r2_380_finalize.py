"""R2-380 候选批次的可追溯装配与资格审计。

本脚本只处理已经生成的候选和运行证据。它不会修改候选正文、不会写入
``accepted``，也不会把硬门通过解释为文学验收。装配正文仍复用
``assemble_w200_v2.py``，确定性审计和 tokenizer 预检仍调用项目现有入口。
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import random
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SFT_ROOT = Path(__file__).resolve().parent
PEN_ROOT = SFT_ROOT.parent
BENCH_ROOT = PEN_ROOT / "benchmark"
sys.path.insert(0, str(BENCH_ROOT))
BATCH_ID = "r2_380_20260915"
PLAN_PATH = SFT_ROOT / "workspace" / "manifests" / f"{BATCH_ID}.json"
CANDIDATE_ROOT = SFT_ROOT / "workspace" / "candidates" / BATCH_ID
AGGREGATE_ROOT = CANDIDATE_ROOT / "aggregate"
PRODUCTION_ROOT = PEN_ROOT / ".tmp" / "r2-380-production"
FINAL_ROOT = PRODUCTION_ROOT / "final"
RUN_ROOT = PEN_ROOT / ".tmp" / "antigravity"
HARNESS_ROOT = PEN_ROOT.parent / ".tmp" / "posttraining-resume-20260909"
TOKENIZER_DEFAULT = Path(r"D:\unsloth-workspace\models\qwopus-v3")
UNSLOTH_PYTHON_DEFAULT = Path(r"D:\APP\conda\envs\unsloth\python.exe")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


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


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(PEN_ROOT.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in rows) + "\n",
        encoding="utf-8",
    )


def expected_rows(plan: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    projects: dict[str, dict[str, Any]] = {}
    for project in plan["projects"]:
        project_id = str(project["project_seed_id"])
        commission_path = SFT_ROOT / str(project["commissions"])
        commission_rows = read_jsonl(commission_path)
        if len(commission_rows) != 4:
            raise ValueError(f"项目委任数量不是 4：{project_id}")
        projects[project_id] = project
        rows.extend(commission_rows)
    ids = [str(row.get("id") or "") for row in rows]
    if len(ids) != 64 or len(set(ids)) != 64:
        raise ValueError(f"委任 ID 数量/唯一性异常：{len(ids)}/{len(set(ids))}")
    return rows, projects


def discover_run_manifests(expected_ids: set[str]) -> list[tuple[Path, dict[str, Any]]]:
    found: list[tuple[Path, dict[str, Any]]] = []
    if not RUN_ROOT.is_dir():
        raise FileNotFoundError(RUN_ROOT)
    for run_dir in sorted(RUN_ROOT.glob("20260915-*")):
        manifest_path = run_dir / "run-manifest.json"
        if not manifest_path.is_file():
            continue
        try:
            manifest = read_json(manifest_path)
        except Exception:
            continue
        sample_id = str(manifest.get("commission_filter_id") or "")
        if sample_id in expected_ids:
            found.append((manifest_path, manifest))
    return found


def select_successful_runs(
    expected: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    expected_by_id = {str(row["id"]): row for row in expected}
    expected_ids = set(expected_by_id)
    manifests = discover_run_manifests(expected_ids)
    successes: dict[str, list[tuple[Path, dict[str, Any]]]] = defaultdict(list)
    failures: list[dict[str, Any]] = []
    for path, manifest in manifests:
        sample_id = str(manifest.get("commission_filter_id") or "")
        if str(manifest.get("decision") or "") == "hard_gate_pass":
            successes[sample_id].append((path, manifest))
        else:
            failures.append(
                {
                    "id": sample_id,
                    "run_id": manifest.get("run_id"),
                    "decision": manifest.get("decision"),
                    "error": manifest.get("error") or None,
                    "candidate_directory": manifest.get("candidate_directory"),
                    "run_manifest": rel(path),
                }
            )
    selected: dict[str, dict[str, Any]] = {}
    for sample_id, candidates in successes.items():
        # run_id 以毫秒时间戳开头；排序保留重试后的最终成功尝试。
        path, manifest = sorted(candidates, key=lambda item: str(item[1].get("run_id") or item[0].parent.name))[-1]
        selected[sample_id] = {
            "id": sample_id,
            "project_seed_id": expected_by_id[sample_id]["project_seed_id"],
            "mode": expected_by_id[sample_id]["mode"],
            "target_chars": expected_by_id[sample_id]["target_chars"],
            "candidate_directory": str(manifest.get("candidate_directory") or ""),
            "run_id": manifest.get("run_id"),
            "run_manifest": rel(path),
            "scriptwriter_inputs_source": str(manifest.get("scriptwriter_inputs_source") or ""),
            "audit_reports": [str(value) for value in (manifest.get("audit_reports") or [])],
            "successful_attempt_count": len(candidates),
        }
    missing = sorted(expected_ids - set(selected))
    if missing:
        raise RuntimeError("缺少 hard_gate_pass 运行证据：" + ", ".join(missing))
    if len(selected) != len(expected):
        raise RuntimeError(f"成功候选数量不符：{len(selected)} != {len(expected)}")
    return selected, failures


def candidate_filename(row: dict[str, Any]) -> str:
    suffix = ".md" if str(row.get("mode")) == "novel" else ".arc"
    return f"{row['id']}{suffix}"


def aggregate_candidates(
    expected: list[dict[str, Any]],
    selected: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    AGGREGATE_ROOT.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    for commission in expected:
        sample_id = str(commission["id"])
        choice = selected[sample_id]
        source_dir = Path(choice["candidate_directory"])
        source = source_dir / candidate_filename(commission)
        if not source.is_file() or source.stat().st_size <= 0:
            raise FileNotFoundError(f"候选源缺失或为空：{source}")
        destination = AGGREGATE_ROOT / str(commission["project_seed_id"]) / candidate_filename(commission)
        destination.parent.mkdir(parents=True, exist_ok=True)
        source_hash = sha256_file(source)
        if destination.exists():
            if destination.stat().st_size <= 0 or sha256_file(destination) != source_hash:
                raise RuntimeError(f"拒绝覆盖且发现聚合源不一致：{destination}")
            copy_status = "already_present_verified"
        else:
            shutil.copy2(source, destination)
            copy_status = "copied_once"
        rows.append(
            {
                "id": sample_id,
                "project_seed_id": commission["project_seed_id"],
                "mode": commission["mode"],
                "target_chars": commission["target_chars"],
                "source_candidate": str(source.resolve()),
                "aggregate_candidate": str(destination.resolve()),
                "source_sha256": source_hash,
                "aggregate_sha256": sha256_file(destination),
                "copy_status": copy_status,
                "run_id": choice["run_id"],
                "run_manifest": choice["run_manifest"],
                "audit_reports": choice["audit_reports"],
                "successful_attempt_count": choice["successful_attempt_count"],
            }
        )
    if len(rows) != 64:
        raise RuntimeError(f"聚合数量不符：{len(rows)}")
    return rows


def prepare_inputs(
    plan: dict[str, Any],
    projects: dict[str, dict[str, Any]],
    expected: list[dict[str, Any]],
    selected: dict[str, dict[str, Any]],
) -> tuple[Path, Path, Path]:
    FINAL_ROOT.mkdir(parents=True, exist_ok=True)
    combined_commissions = FINAL_ROOT / f"{BATCH_ID}_commissions.jsonl"
    combined_inputs = FINAL_ROOT / f"{BATCH_ID}_scriptwriter_inputs.jsonl"
    batch_manifest = FINAL_ROOT / f"{BATCH_ID}_assemble_batch.json"
    write_jsonl(combined_commissions, expected)

    input_rows: dict[str, dict[str, Any]] = {}
    input_sources: dict[str, str] = {}
    for commission in expected:
        sample_id = str(commission["id"])
        source = Path(selected[sample_id]["scriptwriter_inputs_source"])
        if not source.is_file():
            raise FileNotFoundError(f"冻结 Scriptwriter 输入缺失：{source}")
        matches = [row for row in read_jsonl(source) if str(row.get("commission_id") or "") == sample_id]
        if len(matches) != 1:
            raise RuntimeError(f"Scriptwriter 输入行不唯一：{sample_id} / {source} / {len(matches)}")
        input_rows[sample_id] = matches[0]
        input_sources[sample_id] = rel(source)
    write_jsonl(combined_inputs, [input_rows[str(row["id"])] for row in expected])

    batch_projects = []
    for project in plan["projects"]:
        project_id = str(project["project_seed_id"])
        batch_projects.append(
            {
                "project_seed_id": project_id,
                "category": project["category"],
                "mode": project["workspace_mode"],
                "commission_manifest": project["commissions"],
                "oracle_manifest": project["oracle"],
                "candidate_dir": f"workspace/candidates/{BATCH_ID}/aggregate/{project_id}",
                "targets": [row["target_chars"] for row in expected if row["project_seed_id"] == project_id],
            }
        )
    batch = {
        "batch_id": BATCH_ID,
        "schema_version": "sparkpen-r2-380-assemble-batch-v1",
        "generation_policy": {
            "candidate_count": 64,
            "literary_author_entry": "sparkpen-literary-author-v3",
            "label_recipe": "final_only_v1",
        },
        "candidate_status": "candidate_not_accepted",
        "projects": batch_projects,
        "combined_commissions": rel(combined_commissions),
        "combined_scriptwriter_inputs": rel(combined_inputs),
        "input_sources": input_sources,
    }
    write_json(batch_manifest, batch)
    return batch_manifest, combined_inputs, combined_commissions


def run_command(command: list[str], *, output_path: Path) -> dict[str, Any]:
    result = subprocess.run(
        command,
        cwd=str(PEN_ROOT),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )
    output_path.write_text(
        json.dumps(
            {
                "command": command,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return {"returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}


def run_assembly(batch_manifest: Path, inputs: Path, commissions: Path) -> dict[str, Any]:
    data = FINAL_ROOT / f"{BATCH_ID}.jsonl"
    manifest = FINAL_ROOT / f"{BATCH_ID}_assembly_manifest.json"
    command = [
        sys.executable,
        str(SFT_ROOT / "assemble_w200_v2.py"),
        "--author-entry",
        "v3",
        "--label-recipe",
        "final_only_v1",
        "--batch-manifest",
        str(batch_manifest),
        "--output",
        str(data),
        "--manifest-output",
        str(manifest),
        "--scriptwriter-inputs",
        str(inputs),
        "--commission-output",
        str(commissions),
        "--model",
        "gemini-3.8-flash-high",
    ]
    if data.exists() or manifest.exists():
        raise RuntimeError(f"装配目标已存在，拒绝覆盖：{data} / {manifest}")
    result = run_command(command, output_path=FINAL_ROOT / "assemble.command.json")
    if result["returncode"] != 0:
        raise RuntimeError("assemble_w200_v2.py 失败；详见 assemble.command.json")
    return {"data": data, "manifest": manifest, "commissions": commissions}


def run_audits(paths: dict[str, Path], tokenizer: Path) -> dict[str, Any]:
    data = paths["data"]
    commissions = paths["commissions"]
    audit_path = FINAL_ROOT / f"{BATCH_ID}_data_audit.jsonl"
    audit_cmd = [
        sys.executable,
        str(SFT_ROOT / "data_audit.py"),
        str(data),
        "--commissions",
        str(commissions),
        "--label-recipe",
        "final_only_v1",
        "-o",
        str(audit_path),
    ]
    audit_result = run_command(audit_cmd, output_path=FINAL_ROOT / "data_audit.command.json")
    preflight_json = FINAL_ROOT / f"{BATCH_ID}_context_preflight.json"
    preflight_md = FINAL_ROOT / f"{BATCH_ID}_context_preflight.md"
    preflight_result: dict[str, Any]
    if tokenizer.is_dir() and (tokenizer / "tokenizer.json").is_file():
        python_path = UNSLOTH_PYTHON_DEFAULT if UNSLOTH_PYTHON_DEFAULT.is_file() else Path(sys.executable)
        preflight_cmd = [
            str(python_path),
            str(SFT_ROOT / "preflight_context_audit.py"),
            "--data",
            str(data),
            "--model",
            str(tokenizer),
            "--out-json",
            str(preflight_json),
            "--out-md",
            str(preflight_md),
            "--label-recipe",
            "final_only_v1",
        ]
        preflight_result = run_command(preflight_cmd, output_path=FINAL_ROOT / "context_preflight.command.json")
    else:
        preflight_result = {
            "returncode": None,
            "stdout": "",
            "stderr": f"tokenizer 不存在或缺少 tokenizer.json：{tokenizer}",
        }
        write_json(FINAL_ROOT / "context_preflight.command.json", preflight_result)
    return {
        "audit": audit_path,
        "audit_command": FINAL_ROOT / "data_audit.command.json",
        "audit_returncode": audit_result["returncode"],
        "preflight": preflight_json if preflight_json.is_file() else None,
        "preflight_md": preflight_md if preflight_md.is_file() else None,
        "preflight_command": FINAL_ROOT / "context_preflight.command.json",
        "preflight_returncode": preflight_result["returncode"],
    }


def final_assistant_content(row: dict[str, Any]) -> str:
    for message in reversed(row.get("messages") or []):
        if isinstance(message, dict) and message.get("role") == "assistant":
            return str(message.get("content") or "")
    return ""


def normalized_body(text: str) -> str:
    text = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", "", text)
    return text


def ngram_jaccard(left: str, right: str, size: int = 5) -> float:
    if len(left) < size or len(right) < size:
        return 1.0 if left == right else 0.0
    a = {left[index : index + size] for index in range(len(left) - size + 1)}
    b = {right[index : index + size] for index in range(len(right) - size + 1)}
    return len(a & b) / max(1, len(a | b))


def dedup_report(rows: list[dict[str, Any]]) -> dict[str, Any]:
    normalized = {str(row["id"]): normalized_body(final_assistant_content(row)) for row in rows}
    exact_groups: dict[str, list[str]] = defaultdict(list)
    for sample_id, text in normalized.items():
        exact_groups[hashlib.sha256(text.encode("utf-8")).hexdigest()].append(sample_id)
    exact_duplicates = [group for group in exact_groups.values() if len(group) > 1]
    near_pairs: list[dict[str, Any]] = []
    ids = sorted(normalized)
    for index, left_id in enumerate(ids):
        for right_id in ids[index + 1 :]:
            left = normalized[left_id]
            right = normalized[right_id]
            jaccard = ngram_jaccard(left, right)
            if jaccard >= 0.85:
                ratio = difflib.SequenceMatcher(None, left, right, autojunk=False).ratio()
                if ratio >= 0.90:
                    near_pairs.append(
                        {
                            "left": left_id,
                            "right": right_id,
                            "ngram_jaccard": round(jaccard, 4),
                            "sequence_ratio": round(ratio, 4),
                        }
                    )
    return {
        "schema_version": "sparkpen-r2-380-dedup-v1",
        "sample_count": len(rows),
        "exact_duplicate_groups": exact_duplicates,
        "near_duplicate_pairs_threshold": {"ngram_jaccard": 0.85, "sequence_ratio": 0.90},
        "near_duplicate_pairs": near_pairs,
        "status": "PASS" if not exact_duplicates and not near_pairs else "REVIEW",
        "method": "assistant final content; whitespace/think normalized; 5-gram Jaccard followed by SequenceMatcher",
    }


def leakage_report(rows: list[dict[str, Any]]) -> dict[str, Any]:
    train_projects = sorted({str(row.get("project_seed_id") or "") for row in rows})
    checks: list[dict[str, Any]] = []
    for split in ("dev", "blind"):
        path = PEN_ROOT / "benchmark" / "tasks" / "independent_eval_v1" / f"{split}.jsonl"
        eval_projects = sorted({str(row.get("project_id") or "") for row in read_jsonl(path)}) if path.is_file() else []
        overlap = sorted(set(train_projects) & set(eval_projects))
        checks.append(
            {
                "split": split,
                "path": str(path),
                "exists": path.is_file(),
                "eval_project_count": len(eval_projects),
                "eval_projects": eval_projects,
                "overlap": overlap,
                "status": "PASS" if not overlap else "FAIL",
            }
        )
    return {
        "schema_version": "sparkpen-r2-380-project-leakage-v1",
        "train_project_count": len(train_projects),
        "train_projects": train_projects,
        "checks": checks,
        "status": "PASS" if all(item["status"] == "PASS" for item in checks) else "FAIL",
        "note": "仅检查项目 ID；不替代文本近重复、世界观事实或人工盲评检查。",
    }


def stats_report(rows: list[dict[str, Any]], plan: dict[str, Any]) -> dict[str, Any]:
    categories = {str(item["project_seed_id"]): str(item["category"]) for item in plan["projects"]}
    by_mode: dict[str, dict[str, Any]] = {}
    by_project: dict[str, dict[str, Any]] = {}
    target_counts = Counter()
    for row in rows:
        project = str(row.get("project_seed_id") or "")
        mode = str(row.get("workspace_mode") or "")
        length = row.get("length_spec") or {}
        target = int(length.get("explicit_target_chars") or 0)
        actual = int(length.get("actual") or 0)
        target_counts[str(target)] += 1
        by_mode.setdefault(mode, {"count": 0, "targets": Counter(), "actual_chars": []})
        by_mode[mode]["count"] += 1
        by_mode[mode]["targets"][str(target)] += 1
        by_mode[mode]["actual_chars"].append(actual)
        by_project.setdefault(
            project,
            {"project_seed_id": project, "category": categories.get(project), "mode": mode, "count": 0, "targets": [], "actual_chars": []},
        )
        by_project[project]["count"] += 1
        by_project[project]["targets"].append(target)
        by_project[project]["actual_chars"].append(actual)
    for payload in by_mode.values():
        payload["targets"] = dict(payload["targets"])
        values = payload.pop("actual_chars")
        payload["actual_char_min"] = min(values)
        payload["actual_char_max"] = max(values)
        payload["actual_char_mean"] = round(sum(values) / len(values), 2)
    return {
        "schema_version": "sparkpen-r2-380-stats-v1",
        "sample_count": len(rows),
        "project_count": len(by_project),
        "mode_counts": dict(Counter(str(row.get("workspace_mode") or "") for row in rows)),
        "target_counts": dict(target_counts),
        "by_mode": by_mode,
        "by_project": by_project,
    }


def sampling_package(rows: list[dict[str, Any]], aggregate_rows: list[dict[str, Any]]) -> dict[str, Any]:
    randomizer = random.Random(380)
    grouped: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        length = row.get("length_spec") or {}
        grouped[(str(row.get("workspace_mode") or ""), int(length.get("explicit_target_chars") or 0))].append(row)
    selected: list[dict[str, Any]] = []
    aggregate_by_id = {str(item["id"]): item for item in aggregate_rows}
    for key in sorted(grouped):
        pool = sorted(grouped[key], key=lambda item: str(item["id"]))
        selected_row = randomizer.choice(pool)
        sample_id = str(selected_row["id"])
        source = Path(aggregate_by_id[sample_id]["aggregate_candidate"])
        destination = FINAL_ROOT / "sampling" / source.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and sha256_file(destination) != sha256_file(source):
            raise RuntimeError(f"抽样文件已存在但内容不一致：{destination}")
        if not destination.exists():
            shutil.copy2(source, destination)
        selected.append(
            {
                "id": sample_id,
                "mode": key[0],
                "target_chars": key[1],
                "project_seed_id": selected_row.get("project_seed_id"),
                "candidate": rel(destination),
                "source_sha256": sha256_file(source),
                "review_status": "candidate_diagnostic_only",
            }
        )
    result = {
        "schema_version": "sparkpen-r2-380-stratified-sample-v1",
        "seed": 380,
        "sample_count": len(selected),
        "population_count": len(rows),
        "sampling_fraction": round(len(selected) / max(1, len(rows)), 4),
        "strata": "workspace_mode x explicit_target_chars",
        "selected": selected,
        "literary_acceptance": False,
        "status": "READY_FOR_LITERARY_REVIEW",
    }
    write_json(FINAL_ROOT / f"{BATCH_ID}_sampling.json", result)
    return result


def audit_harness_traces() -> dict[str, Any]:
    from sparkbench.real_audit import audit_runtime_capture

    capture_paths = sorted(
        list((HARNESS_ROOT / "captures").glob("*.json"))
        + list((HARNESS_ROOT / "captures-clean2").glob("*.json"))
        + list((HARNESS_ROOT / "captures-recheck").glob("*.json"))
    )
    audit_rows: list[dict[str, Any]] = []
    records: dict[str, dict[str, Any]] = {}
    for path in capture_paths:
        record = read_json(path)
        result = audit_runtime_capture(path)
        result["capture_sha256"] = sha256_file(path)
        result["relative_capture_path"] = str(path.relative_to(HARNESS_ROOT).as_posix())
        audit_rows.append(result)
        records[str(record.get("capture_id") or path.stem)] = record
    audit_path = FINAL_ROOT / f"{BATCH_ID}_real_capture_audit.json"
    write_json(audit_path, {"capture_count": len(audit_rows), "captures": audit_rows})

    # 一个 capture 可以拆出多个可定位的工具序列片段；这些不是伪造的新运行，
    # 每条都保留原 capture、调用序号、turn 和原始 call_id。
    segment_ranges = {
        "5149dd7e5fb2411ca2b3bb1fa3def00e": [(1, 3), (4, 5), (6, 8), (9, 12)],
        "c56606897e834bd6afa13357b4f5f2aa": [(1, 2), (3, 3)],
        "2d0b31bbbed54f348cbbac2306e43c2e": [(1, 3)],
        "59569c226cd24d819c6d4cc3dc658eca": [(1, 3), (4, 4)],
        "c2150d12ca1046019c8bae903d42877b": [(1, 2), (3, 4), (5, 6)],
        "f59774461e0246b5b4001f1794d48e90": [(1, 2)],
        "c7f14be531ac407ebdf86cf8ff315571": [(1, 2)],
    }
    audit_by_id = {str(item.get("capture_id")): item for item in audit_rows}
    trace_rows: list[dict[str, Any]] = []
    trace_index = 0
    for capture_id, ranges in segment_ranges.items():
        record = records.get(capture_id)
        if record is None:
            raise RuntimeError(f"轨迹来源 capture 缺失：{capture_id}")
        all_calls: list[dict[str, Any]] = []
        result_by_call_id: dict[str, dict[str, Any]] = {}
        for turn_index, turn in enumerate(record.get("turns") or []):
            for call_index, call in enumerate(turn.get("tool_calls") or []):
                item = dict(call)
                item["turn_index"] = turn_index
                item["call_index"] = call_index
                all_calls.append(item)
            for result in turn.get("tool_results") or []:
                call_id = str(result.get("call_id") or "")
                if call_id:
                    result_by_call_id[call_id] = result
        capture_audit = audit_by_id.get(capture_id) or {}
        for start, end in ranges:
            trace_index += 1
            calls = all_calls[start - 1 : end]
            if len(calls) != end - start + 1:
                raise RuntimeError(f"轨迹调用范围越界：{capture_id} {start}-{end}")
            call_summaries = []
            for call in calls:
                call_id = str(call.get("call_id") or "")
                result = result_by_call_id.get(call_id) or {}
                raw_result = result.get("result")
                result_status = None
                if isinstance(raw_result, dict):
                    result_status = raw_result.get("status")
                else:
                    try:
                        parsed = json.loads(str(raw_result or ""))
                        if isinstance(parsed, dict):
                            result_status = parsed.get("status")
                    except Exception:
                        result_status = None
                call_summaries.append(
                    {
                        "ordinal": all_calls.index(call) + 1,
                        "turn_index": call["turn_index"],
                        "call_index": call["call_index"],
                        "call_id": call_id,
                        "name": call.get("name"),
                        "result_status": result_status,
                        "result_present": bool(result),
                    }
                )
            trace_rows.append(
                {
                    "trace_id": f"{BATCH_ID}_harness_{trace_index:03d}",
                    "trace_kind": "source_capture_segment",
                    "source": {
                        "capture_id": capture_id,
                        "capture_path": str((HARNESS_ROOT / str(capture_audit.get("relative_capture_path") or "")).resolve()),
                        "capture_kind": record.get("metadata", {}).get("capture_kind"),
                        "capture_status": record.get("status"),
                        "capture_audit_verdict": capture_audit.get("verdict"),
                        "capture_audit_reasons": capture_audit.get("reasons") or [],
                        "call_ordinals": [item["ordinal"] for item in call_summaries],
                        "turn_indices": sorted({item["turn_index"] for item in call_summaries}),
                    },
                    "tool_sequence": [item["name"] for item in call_summaries],
                    "calls": call_summaries,
                    "trace_verdict": "pass_evidence" if capture_audit.get("verdict") == "PASS" else "reject_diagnostic",
                    "accepted_for_training": False,
                }
            )
    if not 12 <= len(trace_rows) <= 16:
        raise RuntimeError(f"真实 harness 轨迹数量不在 12–16：{len(trace_rows)}")
    trace_path = FINAL_ROOT / f"{BATCH_ID}_harness_traces.jsonl"
    write_jsonl(trace_path, trace_rows)
    summary = {
        "schema_version": "sparkpen-r2-380-harness-traces-v1",
        "capture_count": len(audit_rows),
        "trace_count": len(trace_rows),
        "capture_audit_counts": dict(Counter(str(item.get("verdict")) for item in audit_rows)),
        "trace_verdict_counts": dict(Counter(str(item.get("trace_verdict")) for item in trace_rows)),
        "audit": rel(audit_path),
        "traces": rel(trace_path),
        "source_policy": "只拆分真实 RuntimeCapture 的原始 tool_calls；不生成新的模型轨迹，不把专有候选换壳。",
        "training_acceptance": False,
    }
    write_json(FINAL_ROOT / f"{BATCH_ID}_harness_trace_summary.json", summary)
    return summary


def build_manifest(
    plan: dict[str, Any],
    expected: list[dict[str, Any]],
    selected: dict[str, dict[str, Any]],
    aggregate_rows: list[dict[str, Any]],
    paths: dict[str, Path],
    reports: dict[str, Any],
    stats: dict[str, Any],
    dedup: dict[str, Any],
    leakage: dict[str, Any],
    sampling: dict[str, Any],
    harness: dict[str, Any],
    failed_runs: list[dict[str, Any]],
) -> dict[str, Any]:
    files: dict[str, Any] = {}
    for label, path in sorted(paths.items()):
        if path and path.is_file():
            files[label] = {"path": str(path.resolve()), "bytes": path.stat().st_size, "sha256": sha256_file(path)}
    for item in aggregate_rows:
        files[f"candidate:{item['id']}"] = {
            "path": item["aggregate_candidate"],
            "bytes": Path(item["aggregate_candidate"]).stat().st_size,
            "sha256": item["aggregate_sha256"],
        }
    return {
        "schema_version": "sparkpen-r2-380-candidate-manifest-v1",
        "batch_id": BATCH_ID,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": "gemini-3.8-flash-high",
        "effort": "high",
        "candidate_count": len(expected),
        "project_count": len(plan["projects"]),
        "candidate_status": "candidate_not_accepted",
        "accepted_written": False,
        "literary_review_completed": False,
        "training_authorization": False,
        "source_policy": "hard_gate_pass 的最终成功 run；重试失败和旧空目录只进入隔离证据，不进入聚合样本。",
        "stable_input_notes": {
            "stable_block": "冻结 commissions/oracles、真实 Scriptwriter context projection、final_only_v1 label recipe",
            "dynamic_block": "每个 AGY run 的 isolated input-view 与单 commission user input",
            "cache_breakpoints": ["model/effort", "prompt snapshot", "tool/context renderer", "label recipe"],
            "quality_boundary": "本批仅证明候选来源、格式协议和训练前装配资格，不证明文学 accepted 或训练收益。",
        },
        "files": files,
        "selection": {
            "selection_file": str((FINAL_ROOT / f"{BATCH_ID}_selection.jsonl").resolve()),
            "selected_ids": sorted(selected),
            "successful_run_manifest_count": sum(int(item["successful_attempt_count"]) for item in selected.values()),
        },
        "failure_isolation": {
            "failed_run_count": len(failed_runs),
            "failed_runs": failed_runs,
            "old_status_logs_preserved": True,
            "accepted_excluded": True,
        },
        "reports": {
            "stats": rel(FINAL_ROOT / f"{BATCH_ID}_stats.json"),
            "dedup": rel(FINAL_ROOT / f"{BATCH_ID}_dedup.json"),
            "project_leakage": rel(FINAL_ROOT / f"{BATCH_ID}_project_leakage.json"),
            "sampling": rel(FINAL_ROOT / f"{BATCH_ID}_sampling.json"),
            "harness": harness,
            "data_audit_returncode": reports["audit_returncode"],
            "context_preflight_returncode": reports["preflight_returncode"],
        },
        "stats": stats,
        "dedup": dedup,
        "project_leakage": leakage,
        "sampling": sampling,
        "harness": harness,
        "created_from_plan": rel(PLAN_PATH),
        "note": "候选全部保持 candidate；任何硬门/预检 PASS 都不自动升级为 accepted。",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="装配并审计 R2-380 candidate 批次")
    parser.add_argument("--tokenizer", type=Path, default=TOKENIZER_DEFAULT)
    args = parser.parse_args()

    plan = read_json(PLAN_PATH)
    expected, projects = expected_rows(plan)
    selected, failed_runs = select_successful_runs(expected)
    aggregate_rows = aggregate_candidates(expected, selected)
    write_jsonl(FINAL_ROOT / f"{BATCH_ID}_selection.jsonl", aggregate_rows)
    batch_manifest, combined_inputs, combined_commissions = prepare_inputs(
        plan, projects, expected, selected
    )
    assembly_paths = run_assembly(batch_manifest, combined_inputs, combined_commissions)
    audit_paths = run_audits(assembly_paths, args.tokenizer)
    rows = read_jsonl(assembly_paths["data"])
    if len(rows) != 64 or len({str(row.get("id")) for row in rows}) != 64:
        raise RuntimeError(f"装配 JSONL 数量/ID 不符：{len(rows)}")
    stats = stats_report(rows, plan)
    dedup = dedup_report(rows)
    leakage = leakage_report(rows)
    sampling = sampling_package(rows, aggregate_rows)
    harness = audit_harness_traces()
    write_json(FINAL_ROOT / f"{BATCH_ID}_stats.json", stats)
    write_json(FINAL_ROOT / f"{BATCH_ID}_dedup.json", dedup)
    write_json(FINAL_ROOT / f"{BATCH_ID}_project_leakage.json", leakage)
    paths = {
        "plan": PLAN_PATH,
        "batch_manifest": batch_manifest,
        "combined_inputs": combined_inputs,
        "combined_commissions": combined_commissions,
        "data": assembly_paths["data"],
        "assembly_manifest": assembly_paths["manifest"],
        "audit": audit_paths["audit"],
        "preflight": audit_paths["preflight"],
        "selection": FINAL_ROOT / f"{BATCH_ID}_selection.jsonl",
        "harness_audit": FINAL_ROOT / f"{BATCH_ID}_real_capture_audit.json",
        "harness_traces": FINAL_ROOT / f"{BATCH_ID}_harness_traces.jsonl",
    }
    manifest = build_manifest(
        plan,
        expected,
        selected,
        aggregate_rows,
        paths,
        audit_paths,
        stats,
        dedup,
        leakage,
        sampling,
        harness,
        failed_runs,
    )
    manifest_path = FINAL_ROOT / f"{BATCH_ID}_candidate_manifest.json"
    write_json(manifest_path, manifest)
    report = {
        "schema_version": "sparkpen-r2-380-final-report-v1",
        "batch_id": BATCH_ID,
        "candidate_count": len(rows),
        "project_count": len(plan["projects"]),
        "candidate_status": "candidate_not_accepted",
        "accepted_written": False,
        "data_audit": {
            "returncode": audit_paths["audit_returncode"],
            "path": rel(audit_paths["audit"]),
        },
        "context_preflight": {
            "returncode": audit_paths["preflight_returncode"],
            "path": rel(audit_paths["preflight"]) if audit_paths["preflight"] else None,
        },
        "dedup": dedup,
        "project_leakage": leakage,
        "sampling": sampling,
        "harness": harness,
        "selection": {"successful_unique_ids": len(selected), "failed_run_evidence": len(failed_runs)},
        "manifest": rel(manifest_path),
    }
    write_json(FINAL_ROOT / f"{BATCH_ID}_final_report.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
