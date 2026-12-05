"""执行已冻结的C-SFT64生产队列，不改文学正文、不训练或调用云端。"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import subprocess
import sys
from pathlib import Path

from b1_pipeline import (
    find_runner_manifest, find_seed_manifest, read_json, read_jsonl,
    sha256_file, utc_now, write_json_atomic,
)
from agent_models import get_literary_model_config
from assemble_w200_v2 import assemble_record
from length_policy import CONTEXT_SOFT, load_context_soft_ids
from prepare_context_sft import B1_DATA_SHA, B1_COMMISSIONS_SHA, PROJECTS
from seed_parser_gate import validate_seed
from sparkarc_scriptwriter_context import load_frozen_inputs
from context_training_budget import HISTORY_PROFILE, previous_window, training_shape

ROOT = Path(__file__).resolve().parent.parent
SFT = ROOT / "sft-data-gen"
TEACHER, TEACHER_EFFORT = get_literary_model_config()
PYTHON = Path(r"D:\APP\conda\envs\llm\python.exe")
TOKENIZER_PATH = Path(r"D:\unsloth-workspace\models\qwopus-v3")
_TOKENIZER = None


def tokenizer():
    global _TOKENIZER
    if _TOKENIZER is None:
        from transformers import AutoTokenizer
        _TOKENIZER = AutoTokenizer.from_pretrained(str(TOKENIZER_PATH), local_files_only=True)
    return _TOKENIZER


class ProductionError(RuntimeError):
    """保存运行证据后交回主Agent的可定位生产故障。"""


class SampleRejected(ProductionError):
    """确定性资格失败，隔离当前项目后继续独立项目。"""


class SourceSafetyRejected(SampleRejected):
    """上游拒绝版权相似性内容；不绕过过滤，不把文件存在当生成成功。"""

    def __init__(self, log: Path):
        self.log = log
        super().__init__(f"上游版权相似性过滤，整项目隔离：{log}")


def has_source_safety_failure(text: str) -> bool:
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(event, dict):
            continue
        result = event.get("result") or {}
        if not isinstance(result, dict):
            continue
        if (event.get("event") == "result" and result.get("status") == "ERROR"
                and "content safety filters" in str(result.get("error", ""))
                and "copyrighted works" in str(result.get("error", ""))):
            return True
    return False


def save_once(path: Path, raw: bytes) -> None:
    if path.exists():
        if path.read_bytes() != raw:
            raise ProductionError(f"拒绝覆盖内容不同的产物：{path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def jsonl_bytes(rows: list[dict]) -> bytes:
    return ("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n").encode("utf-8")


def check_plan(directory: Path) -> dict:
    plan = read_json(directory / "plan.json")
    expected = {(pid, mode, category) for pid, mode, category in PROJECTS}
    actual = {(p["project_seed_id"], p["workspace_mode"], p["category"]) for p in plan["project_configs"]}
    if actual != expected or len(plan["project_configs"]) != 8:
        raise ProductionError("方向批不是已批准的八个项目")
    for cfg in plan["project_configs"]:
        if read_json(directory / f"{cfg['project_seed_id']}.config.json") != cfg:
            raise ProductionError("项目配置与冻结计划不符")
        if cfg.get("history_selection") != HISTORY_PROFILE:
            raise ProductionError("生产需显式冻结真实前文末窗策略，不能隐式沿用旧计划")
    if sha256_file(directory / "b1-replay-32.jsonl") != B1_DATA_SHA:
        raise ProductionError("B1正文回放身份不符")
    if sha256_file(directory / "b1-replay-32-commissions.jsonl") != B1_COMMISSIONS_SHA:
        raise ProductionError("B1委任回放身份不符")
    ids = {f"{pid}_u{i:02d}" for pid, _, _ in PROJECTS for i in range(1, 5)}
    if load_context_soft_ids(directory / "length-policy.json", ids) != ids:
        raise ProductionError("32个新创作ID与预先冻结的策略不一致")
    return plan


def verify_seed_manifest(path: Path, seed: Path) -> None:
    manifest = read_json(path)
    expected = {row["relative_path"]: row["sha256"] for row in manifest["files"]}
    actual = {p.relative_to(seed).as_posix(): sha256_file(p) for p in seed.rglob("*") if p.is_file()}
    if not expected or expected != actual or manifest["model"] != TEACHER:
        raise ProductionError("种子与实际生成终态不符，不能复用")


def run_command(argv: list[str], log: Path) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w", encoding="utf-8") as output:
        result = subprocess.run(argv, cwd=SFT, stdout=output, stderr=subprocess.STDOUT)
    if result.returncode:
        text = log.read_text(encoding="utf-8", errors="replace")
        if has_source_safety_failure(text):
            raise SourceSafetyRejected(log)
        if "达到最大自动修订轮数" in text and "AGY_ERROR" not in text:
            raise SampleRejected(f"单元结构审计在一次修订后仍拒绝：{log}")
        raise ProductionError(f"外部命令失败（{result.returncode}）：{log}")


def ps(script: str, *arguments: str) -> list[str]:
    return ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SFT / script), *arguments]


def verify_recorded_files(entry: dict) -> None:
    for filename, digest in entry.get("files", {}).items():
        path = Path(filename)
        if not path.is_file() or sha256_file(path) != digest:
            raise ProductionError(f"已成功的生产产物发生变化：{path}")


def generate_candidate(cid: str, directory: Path, argv: list[str], log: Path) -> tuple[Path, Path]:
    """仅对尚未写稿的已知上游schema错误换唯一目录重试一次。"""
    for attempt in range(2):
        actual = directory if attempt == 0 else directory.with_name(directory.name + "-upstream-retry-1")
        attempt_log = log if attempt == 0 else log.with_name(log.stem + "-upstream-retry-1.log")
        if actual.exists():
            try:
                return actual, find_runner_manifest(cid, actual)
            except RuntimeError as exc:
                failure = ProductionError(f"已有候选目录缺少成功终态，不覆盖：{actual}")
                failure.__cause__ = exc
        else:
            command = list(argv)
            command[command.index("-CandidateDir") + 1] = actual.relative_to(SFT).as_posix()
            try:
                run_command(command, attempt_log)
                return actual, find_runner_manifest(cid, actual)
            except SampleRejected:
                raise
            except ProductionError as exc:
                failure = exc
        text = attempt_log.read_text(encoding="utf-8", errors="replace") if attempt_log.exists() else ""
        if has_source_safety_failure(text):
            raise SourceSafetyRejected(attempt_log)
        empty = actual.is_dir() and not any(p.is_file() for p in actual.rglob("*"))
        known_schema = "INVALID_ARGUMENT" in text and "enum[3]: cannot be empty" in text
        if attempt or not empty or not known_schema:
            raise failure
        print(f"UPSTREAM_SCHEMA_RETRY_ONCE {cid}", flush=True)
    raise ProductionError("上游恢复次数已耗尽")


def ensure_seed(cfg: dict, project_dir: Path) -> tuple[Path, Path]:
    pid, mode = cfg["project_seed_id"], cfg["workspace_mode"]
    project_dir.mkdir(parents=True, exist_ok=True)
    seed = SFT / "workspace/seeds" / pid
    try:
        seed_manifest = find_seed_manifest(pid, seed)
    except RuntimeError:
        if seed.exists() and any(seed.iterdir()):
            raise ProductionError(f"种子已有内容但缺少成功终态，不覆盖：{seed}")
        run_command(ps("run-agy-seed-gen.ps1", "-ProjectSeedId", pid, "-WorkspaceMode", mode,
                       "-Category", cfg["category"], "-PromptFile", cfg["seed_prompt"],
                       "-AllowExistingEmptySeed", "-Model", TEACHER, "-Effort", TEACHER_EFFORT, "-TimeoutMinutes", "15",
                       "-PythonExe", str(PYTHON)), project_dir / "seed.log")
        seed_manifest = find_seed_manifest(pid, seed)
    verify_seed_manifest(seed_manifest, seed)
    gate = validate_seed(seed, pid, mode)
    if not gate["passed"]:
        raise ProductionError(f"种子解析不通过：{gate['errors']}")
    return seed, seed_manifest


def prepare_seeds(plan_dir: Path, output: Path, workers: int = 3) -> dict:
    plan_dir, output = plan_dir.resolve(), output.resolve()
    if not output.is_relative_to(ROOT / "artifacts") or workers not in (1, 2, 3):
        raise ProductionError("种子并发或输出目录不在批准范围")
    plan = check_plan(plan_dir)
    output.mkdir(parents=True, exist_ok=True)
    result = {"status": "RUNNING", "completed_new_units": 0, "error": None, "seeds": {}}
    write_json_atomic(output / "seeds-terminal.json", result)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(ensure_seed, cfg, output / cfg["project_seed_id"]): cfg for cfg in plan["project_configs"]}
        try:
            for future in as_completed(pending):
                cfg = pending[future]
                seed, manifest = future.result()
                result["seeds"][cfg["project_seed_id"]] = {"directory": str(seed), "manifest": str(manifest),
                                                           "sha256": sha256_file(manifest)}
                print(f"SEED_PASS {cfg['project_seed_id']}", flush=True)
                write_json_atomic(output / "seeds-terminal.json", result)
        except Exception as exc:
            for future in pending:
                future.cancel()
            result.update(status="BLOCKED", error=f"{type(exc).__name__}: {exc}")
    if result["status"] != "BLOCKED":
        result["status"] = "SEEDS_READY"
    result["seed_count"] = len(result["seeds"])
    write_json_atomic(output / "seeds-terminal.json", result)
    return result


def produce_project(cfg: dict, plan_dir: Path, output: Path, state: dict) -> list[dict]:
    pid, mode = cfg["project_seed_id"], cfg["workspace_mode"]
    entry = state["projects"].setdefault(pid, {"units": {}})
    verify_recorded_files(entry)
    project_dir = output / pid
    seed, seed_manifest = ensure_seed(cfg, project_dir)
    commission_path, oracle_path = project_dir / "commissions.jsonl", project_dir / "oracles.jsonl"
    if not commission_path.exists() and not oracle_path.exists():
        run_command([str(PYTHON), str(SFT / "freeze_w200_v3_commissions.py"),
                     "--seed-dir", str(seed), "--project-seed-id", pid, "--workspace-mode", mode,
                     "--project-config", str(plan_dir / f"{pid}.config.json"),
                     "--commissions-output", str(commission_path), "--oracle-output", str(oracle_path)],
                    project_dir / "freeze.log")
    commissions = read_jsonl(commission_path)
    oracles = {row["id"]: row for row in read_jsonl(oracle_path)}
    expected_ids = [f"{pid}_u{i:02d}" for i in range(1, 5)]
    if [c["id"] for c in commissions] != expected_ids or set(oracles) != set(expected_ids):
        raise ProductionError("四个委任与Oracle没有逐ID闭合")
    if any(c["seed_outline_sha256"] != sha256_file(seed / "大纲.txt") for c in commissions):
        raise ProductionError("冻结委任与种子大纲不符")
    records, previous = [], None
    for commission in commissions:
        cid = commission["id"]
        unit = entry["units"].get(cid)
        if unit:
            verify_recorded_files(unit)
            runner_path, candidate_dir = Path(unit["runner_manifest"]), Path(unit["candidate_directory"])
        else:
            candidate_dir = SFT / "workspace/candidates" / output.name / cid
            argv = ps("run-agy-data-gen.ps1", "-PromptFile", str(SFT / cfg["data_prompt"]),
                          "-AuthorEntry", "v3", "-CandidateDir", candidate_dir.relative_to(SFT).as_posix(),
                          "-Commissions", str(commission_path), "-CommissionId", cid,
                          "-SpecializedInputProjection", "-CaptureSpecializedMessages",
                          "-LabelRecipe", "final_only_v1", "-LengthPolicy", CONTEXT_SOFT,
                          "-Model", TEACHER, "-Effort", TEACHER_EFFORT, "-TimeoutMinutes", "15", "-MaxRepairRounds", "1",
                          "-PythonExe", str(PYTHON), "-ContextPythonExe", str(PYTHON))
            if previous is not None:
                argv.extend(["-RequestContextFile", str(previous)])
            print(f"GENERATING {cid}", flush=True)
            candidate_dir, runner_path = generate_candidate(cid, candidate_dir, argv, project_dir / f"{cid}.log")
        runner = read_json(runner_path)
        if runner["model"] != TEACHER or runner["length_policy"] != CONTEXT_SOFT:
            raise ProductionError("文学教师或篇幅策略不符")
        frozen_path = Path(runner["scriptwriter_inputs_source"])
        frozen = load_frozen_inputs(frozen_path)
        candidate = candidate_dir / f"{cid}.{'md' if mode == 'novel' else 'arc'}"
        observed = {r["relative_path"]: r["sha256"] for r in runner["candidate_files"]}
        if observed.get(candidate.name) != sha256_file(candidate):
            raise ProductionError(f"候选与成功终态哈希不符：{cid}")
        rec, _ = assemble_record({**cfg, "candidate_dir": str(candidate_dir)}, commission, oracles[cid],
                                 created_at=state["started_at"], scriptwriter_inputs=frozen,
                                 author_entry="v3", label_recipe="final_only_v1", model=TEACHER,
                                 effort=TEACHER_EFFORT, length_policy=CONTEXT_SOFT)
        rec["provenance"]["generator_config"]["session_id"] = runner["turns"][0]["conversation_id"]
        rec["provenance"]["execution_manifest"] = str(runner_path)
        rec["provenance"]["execution_manifest_sha256"] = sha256_file(runner_path)
        shape = training_shape(rec, tokenizer())
        write_json_atomic(project_dir / f"{cid}-training-shape.json", shape)
        if not shape["fits_window"]:
            raise SampleRejected(f"完整序列超过16K资格，原稿保留但不进入训练：{cid} / {shape['full_tokens']}")
        rec["assembly"]["training_shape"] = shape
        records.append(rec)
        previous = project_dir / f"previous-after-{cid}.txt"
        text, history = previous_window(candidate, tokenizer(), mode)
        save_once(previous, text.encode("utf-8"))
        history_path = project_dir / f"{cid}-history-selection.json"
        write_json_atomic(history_path, history)
        entry["units"][cid] = {"runner_manifest": str(runner_path), "candidate_directory": str(candidate_dir),
                               "files": {str(p): sha256_file(p) for p in (runner_path, frozen_path, candidate, previous, history_path)}}
        state["completed_new_units"] = sum(len(p["units"]) for p in state["projects"].values())
        write_json_atomic(output / "state.json", state)
    save_once(project_dir / "assembled.jsonl", jsonl_bytes(records))
    entry["status"] = "ASSEMBLED_NOT_REVIEWED"
    entry["files"] = {str(p): sha256_file(p) for p in (seed_manifest, commission_path, oracle_path, project_dir / "assembled.jsonl")}
    return records


def execute(plan_dir: Path, output: Path, project_ids: list[str] | None = None, reuse_first_from: Path | None = None) -> dict:
    plan_dir, output = plan_dir.resolve(), output.resolve()
    if not output.is_relative_to(ROOT / "artifacts"):
        raise ProductionError("运行产物必须位于SparkPen artifacts内")
    plan = check_plan(plan_dir)
    configs = [c for c in plan["project_configs"] if not project_ids or c["project_seed_id"] in project_ids]
    if project_ids and {c["project_seed_id"] for c in configs} != set(project_ids):
        raise ProductionError("存在未批准项目ID")
    output.mkdir(parents=True, exist_ok=True)
    state_path = output / "state.json"
    state = read_json(state_path) if state_path.exists() else {
        "schema_version": "sparkpen-context-production-v1", "plan_sha256": sha256_file(plan_dir / "plan.json"),
        "started_at": utc_now(), "projects": {}, "completed_new_units": 0,
        "review_sample_ids": [f"{c['project_seed_id']}_u02" for c in plan["project_configs"]],
    }
    if state["plan_sha256"] != sha256_file(plan_dir / "plan.json"):
        raise ProductionError("不能在同一状态下更换冻结计划")
    if reuse_first_from is not None and not state["projects"]:
        prior = read_json(reuse_first_from.resolve() / "state.json")
        for cfg in configs:
            pid = cfg["project_seed_id"]
            cid = f"{pid}_u01"
            unit = prior.get("projects", {}).get(pid, {}).get("units", {}).get(cid)
            if unit is None:
                continue
            verify_recorded_files(unit)
            runner = read_json(Path(unit["runner_manifest"]))
            frozen = load_frozen_inputs(Path(runner["scriptwriter_inputs_source"]))[cid]
            if frozen["builder_trace"]["request_context_chars"] != 0:
                raise ProductionError("只能复用没有历史上下文的首单元，不能跨输入策略复用后续稿")
            state["projects"][pid] = {"units": {cid: unit}, "reused_from": str(reuse_first_from)}
        state["completed_new_units"] = sum(len(p["units"]) for p in state["projects"].values())
    state.update(status="RUNNING", error=None)
    write_json_atomic(state_path, state)
    write_json_atomic(output / "terminal.json", {k: state[k] for k in ("status", "completed_new_units", "error")})
    try:
        rejected = []
        for cfg in configs:
            print(f"PROJECT {cfg['project_seed_id']}", flush=True)
            try:
                produce_project(cfg, plan_dir, output, state)
            except SampleRejected as exc:
                rejected.append(cfg["project_seed_id"])
                entry = state["projects"][cfg["project_seed_id"]]
                entry.update(status="QUARANTINED_SOURCE_SAFETY" if isinstance(exc, SourceSafetyRejected)
                             else "REJECTED", error=str(exc))
                if isinstance(exc, SourceSafetyRejected):
                    entry["source_safety_log"] = str(exc.log)
            write_json_atomic(state_path, state)
        state["rejected_projects"] = rejected
        state["status"] = ("PARTIAL_REJECTED_PROJECTS" if rejected else
                           "SELECTED_PROJECTS_ASSEMBLED" if len(configs) < 8 else "AWAITING_MAIN_SAMPLE_REVIEW")
    except Exception as exc:
        state.update(status="BLOCKED", error=f"{type(exc).__name__}: {exc}")
    finally:
        state["updated_at"] = utc_now()
        write_json_atomic(state_path, state)
        write_json_atomic(output / "terminal.json", {k: state[k] for k in ("status", "completed_new_units", "error")})
    return state


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--project", action="append")
    parser.add_argument("--reuse-first-from", type=Path, default=None)
    parser.add_argument("--seeds-only", action="store_true")
    parser.add_argument("--seed-workers", type=int, choices=(1, 2, 3), default=3)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        checked = check_plan(args.plan_dir.resolve())
        print(json.dumps({"status": "PLAN_ONLY", "projects": len(checked["project_configs"]), "model_called": False}))
    else:
        result = (prepare_seeds(args.plan_dir, args.output, args.seed_workers) if args.seeds_only
                  else execute(args.plan_dir, args.output, args.project, args.reuse_first_from))
        print(json.dumps({k: result[k] for k in ("status", "completed_new_units", "error")}, ensure_ascii=False))
        raise SystemExit(1 if result["status"] == "BLOCKED" else 0)
