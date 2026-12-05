"""核验有界生产与主Agent抽样，原样组合回放并执行现有全量门。"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from b1_pipeline import read_json, read_jsonl, sha256_file, utc_now, write_json_atomic
from prepare_context_sft import B1_DATA_SHA, B1_COMMISSIONS_SHA, PROJECTS
from produce_context_sft import ROOT, SFT, check_plan, has_source_safety_failure, jsonl_bytes, save_once, verify_recorded_files


def check_records(new_rows: list[dict], replay: list[dict], reserved: set[str], *, allow_budget_omission=False) -> None:
    expected = {f"{pid}_u{i:02d}": mode for pid, mode, _ in PROJECTS for i in range(1, 5)}
    if allow_budget_omission:
        selected = {r["project_seed_id"] for r in new_rows}
        if any(sum(pid in selected and mode == m for pid, mode, _ in PROJECTS) < 3 for m in ("novel", "script")):
            raise ValueError("方向批至少保留小说/剧本各三个完整新项目")
        expected = {f"{pid}_u{i:02d}": mode for pid, mode, _ in PROJECTS if pid in selected for i in range(1, 5)}
    if len(new_rows) != len(expected) or {r["id"] for r in new_rows} != set(expected):
        raise ValueError("必须恰好32个批准的新单元ID，不得缺失、重复或补无关项目")
    if len(replay) != 32 or len({r["id"] for r in replay}) != 32:
        raise ValueError("必须恰好32条唯一B1回放")
    if set(expected) & {r["id"] for r in replay}:
        raise ValueError("新稿与回放ID重叠")
    for row in new_rows + replay:
        if row.get("split") != "train" or row["project_seed_id"] in reserved:
            raise ValueError("训练划分错误或项目与评测重叠")
    for row in new_rows:
        if row["workspace_mode"] != expected[row["id"]]:
            raise ValueError("新稿模式与冻结配额不同")
        shape = row["assembly"]["training_shape"]
        if (not shape["fits_window"] or shape["full_tokens"] > 16384
                or not shape["eos_supervised"] or shape["target_truncated"]):
            raise ValueError("新稿完整序列、EOS或未截断资格失败")


def check_review(review: dict, rows: list[dict], *, allow_budget_omission=False) -> None:
    expected = {f"{pid}_u02" for pid, _, _ in PROJECTS}
    samples = review.get("samples", [])
    if (review.get("reviewer_role") != "main_agent" or review.get("batch_decision") != "APPROVE"
            or len(samples) != 8 or {s["id"] for s in samples} != expected):
        raise ValueError("需要主Agent对固定八份u02的真实抽样记录与批次放行")
    by_id = {r["id"]: r for r in rows}
    for sample in samples:
        if sample["id"] not in by_id:
            path = Path(sample.get("source_path", ""))
            if (not allow_budget_omission or sample.get("excluded_from_training") is not True
                    or not path.is_file() or sha256_file(path) != sample.get("source_file_sha256")
                    or not sample.get("notes")):
                raise ValueError("缺席固定样本必须绑定保留原稿，且明确排除训练")
            continue
        target = by_id[sample["id"]]["messages"][-1]["content"]
        if sample.get("target_sha256") != hashlib.sha256(target.encode("utf-8")).hexdigest():
            raise ValueError("抽样审阅与当前原稿不符")
        if not sample.get("notes"):
            raise ValueError("抽样缺少原文依据，不能仅写通过")


def collect(plan_dir: Path, production_dirs: list[Path], *, allow_budget_omission=False,
            allow_source_safety_omission=False) -> tuple[list[dict], list[dict]]:
    seen, rows, commissions = set(), [], []
    plan_sha = sha256_file(plan_dir / "plan.json")
    for output in production_dirs:
        state = read_json(output / "state.json")
        if state["plan_sha256"] != plan_sha or state["status"] not in {
            "SELECTED_PROJECTS_ASSEMBLED", "AWAITING_MAIN_SAMPLE_REVIEW", "PARTIAL_REJECTED_PROJECTS"
        }:
            raise ValueError(f"生产计划或终态未就绪：{output}")
        for pid, project in state["projects"].items():
            if pid in seen:
                raise ValueError(f"项目重复：{pid}")
            seen.add(pid)
            verify_recorded_files(project)
            if allow_source_safety_omission and project.get("status") == "QUARANTINED_SOURCE_SAFETY":
                log = Path(project["source_safety_log"])
                if not has_source_safety_failure(log.read_text(encoding="utf-8", errors="replace")):
                    raise ValueError("来源隔离必须有上游真实ERROR终态，不凭自然语言判版权")
                for unit in project["units"].values():
                    verify_recorded_files(unit)
                continue
            if allow_budget_omission and project.get("status") == "REJECTED":
                failures = [read_json(p) for p in (output / pid).glob("*-training-shape.json")]
                if (not str(project.get("error", "")).startswith("完整序列超过16K资格")
                        or not any(not f["fits_window"] and f["full_tokens"] > 16384 for f in failures)):
                    raise ValueError("只允许有实测16K失败证据的完整项目预算剔除")
                for unit in project["units"].values():
                    verify_recorded_files(unit)
                continue
            if project.get("status") != "ASSEMBLED_NOT_REVIEWED" or len(project["units"]) != 4:
                raise ValueError(f"项目四单元尚未装配：{pid}")
            for unit in project["units"].values():
                verify_recorded_files(unit)
            rows.extend(read_jsonl(output / pid / "assembled.jsonl"))
            commissions.extend(read_jsonl(output / pid / "commissions.jsonl"))
    if seen != {pid for pid, _, _ in PROJECTS}:
        raise ValueError("生产结果不是批准的八个项目")
    if len(commissions) != len(rows) or {c["id"] for c in commissions} != {r["id"] for r in rows}:
        raise ValueError("新委任与正文未逐ID闭合")
    return sorted(rows, key=lambda r: r["id"]), sorted(commissions, key=lambda r: r["id"])


def freeze(plan_dir: Path, production_dirs: list[Path], review_path: Path, output: Path,
           model: Path, *, allow_budget_omission=False, allow_source_safety_omission=False) -> dict:
    plan_dir, output = plan_dir.resolve(), output.resolve()
    if not output.is_relative_to(ROOT / "artifacts"):
        raise ValueError("冻结输出必须位于artifacts内")
    destination = output / "freeze.json"
    if destination.exists():
        raise ValueError("冻结manifest已存在，不覆盖既有审计与冻结物")
    plan = check_plan(plan_dir)
    new_rows, commissions = collect(plan_dir, production_dirs, allow_budget_omission=allow_budget_omission,
                                   allow_source_safety_omission=allow_source_safety_omission)
    replay = read_jsonl(plan_dir / "b1-replay-32.jsonl")
    allow_omission = allow_budget_omission or allow_source_safety_omission
    check_records(new_rows, replay, set(plan["reserved_eval_projects"]), allow_budget_omission=allow_omission)
    check_review(read_json(review_path), new_rows, allow_budget_omission=allow_omission)
    output.mkdir(parents=True, exist_ok=True)
    total = len(new_rows) + 32
    data, combined_commissions = output / f"train-{total}.jsonl", output / f"commissions-{total}.jsonl"
    replay_raw = (plan_dir / "b1-replay-32.jsonl").read_bytes()
    replay_commissions = (plan_dir / "b1-replay-32-commissions.jsonl").read_bytes()
    save_once(data, jsonl_bytes(new_rows) + replay_raw)
    save_once(combined_commissions, jsonl_bytes(commissions) + replay_commissions)
    policy, review_copy = output / "length-policy.json", output / "main-review.json"
    original_policy = plan_dir / "length-policy.json"
    if total == 64:
        save_once(policy, original_policy.read_bytes())
    else:
        selected_policy = {**read_json(original_policy), "context_soft_ids": [r["id"] for r in new_rows],
            "status": "BUDGET_SUBSET_OF_FROZEN_PREGENERATION_POLICY", "source_sha256": sha256_file(original_policy)}
        save_once(policy, (json.dumps(selected_policy, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    save_once(review_copy, review_path.read_bytes())
    audit, preflight = output / "data-audit.jsonl", output / "context-preflight.json"
    commands = [
        [sys.executable, str(SFT / "data_audit.py"), str(data), "--commissions", str(combined_commissions),
         "--label-recipe", "final_only_v1", "--context-soft-ids", str(policy), "-o", str(audit)],
        [sys.executable, str(SFT / "preflight_context_audit.py"), "--data", str(data), "--model", str(model),
         "--label-recipe", "final_only_v1", "--context-soft-ids", str(policy),
         "--out-json", str(preflight), "--out-md", str(output / "context-preflight.md")],
    ]
    for index, command in enumerate(commands):
        with (output / f"gate-{index}.log").open("w", encoding="utf-8") as log:
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
    verdicts, token_report = read_jsonl(audit), read_json(preflight)
    if (len(verdicts) != total or any(v["verdict"] != "PASS" for v in verdicts)
            or token_report["status"] != "PASS" or token_report["summary"]["total"] != total
            or token_report["summary"]["over_16384"] != 0):
        raise ValueError("完整方向批的审计与16K预算未通过")
    manifest = {"schema_version": "sparkpen-context-sft-freeze-v1",
        "status": "CANDIDATE_FROZEN_NOT_ACCEPTED", "frozen_at": utc_now(),
        "new_rows": len(new_rows), "replay_rows": 32, "total_rows": total, "accepted_written": False,
        "data_file": data.name, "commissions_file": combined_commissions.name,
        "omitted_projects": sorted({pid for pid, _, _ in PROJECTS} - {r["project_seed_id"] for r in new_rows}),
        "omission_policy": ("whole_project_16k_budget_or_upstream_source_safety_only" if allow_source_safety_omission
                            else "whole_project_16k_budget_only" if allow_budget_omission else "none"),
        "source_length_policy_sha256": sha256_file(original_policy),
        "plan": str(plan_dir / "plan.json"), "plan_sha256": sha256_file(plan_dir / "plan.json"),
        "production_dirs": [str(p.resolve()) for p in production_dirs],
        "production_states": {str(p.resolve() / "state.json"): sha256_file(p / "state.json") for p in production_dirs},
        "replay_data_sha256": B1_DATA_SHA, "replay_commissions_sha256": B1_COMMISSIONS_SHA,
        "replay_bytes_preserved": True, "label_recipe": "final_only_v1", "recipe": {**plan["recipe"], "steps": total},
        "files": {p.name: sha256_file(p) for p in (data, combined_commissions, policy, review_copy, audit, preflight)},
        "token_summary": token_report["summary"], "blind_read": False, "training_started": False}
    write_json_atomic(destination, manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan-dir", type=Path, required=True)
    parser.add_argument("--production", type=Path, action="append", required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--omit-budget-rejected-projects", action="store_true",
                        help="主Agent允许只剔除有实测16K失败证据的完整项目，至少保留小说/剧本各三个项目")
    parser.add_argument("--omit-source-safety-rejected-projects", action="store_true",
                        help="主Agent允许整组隔离有上游版权相似性ERROR终态的项目，不规避过滤或复用其前缀")
    args = parser.parse_args()
    result = freeze(args.plan_dir, args.production, args.review, args.output, args.model,
                    allow_budget_omission=args.omit_budget_rejected_projects,
                    allow_source_safety_omission=args.omit_source_safety_rejected_projects)
    print(result["status"])
