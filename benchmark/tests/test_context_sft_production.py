"""有界生产编排的离线验证；不得调用真实AGY或改写文学稿。"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sft-data-gen"))
import produce_context_sft as pipeline


def test_immutable_output_reuses_identical_bytes_and_rejects_overwrite(tmp_path):
    path = tmp_path / "text.txt"
    pipeline.save_once(path, b"original")
    pipeline.save_once(path, b"original")
    with pytest.raises(pipeline.ProductionError, match="拒绝覆盖"):
        pipeline.save_once(path, b"changed")
    assert path.read_bytes() == b"original"


def test_seed_reuse_requires_real_terminal_hash_and_teacher(tmp_path):
    seed = tmp_path / "seed"
    seed.mkdir()
    text = seed / "world.txt"
    text.write_text("原始测试事实", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"model": pipeline.TEACHER, "files": [
        {"relative_path": "world.txt", "sha256": pipeline.sha256_file(text)}]}), encoding="utf-8")
    pipeline.verify_seed_manifest(manifest, seed)
    text.write_text("被修改的事实", encoding="utf-8")
    with pytest.raises(pipeline.ProductionError, match="终态不符"):
        pipeline.verify_seed_manifest(manifest, seed)


def test_recorded_success_is_not_reused_after_candidate_changes(tmp_path):
    path = tmp_path / "candidate.md"
    path.write_bytes(b"test")
    entry = {"files": {str(path): pipeline.sha256_file(path)}}
    pipeline.verify_recorded_files(entry)
    path.write_bytes(b"changed")
    with pytest.raises(pipeline.ProductionError, match="发生变化"):
        pipeline.verify_recorded_files(entry)


@pytest.mark.parametrize("reject", [False, True])
def test_queue_stays_within_selected_projects_and_keeps_terminal(tmp_path, monkeypatch, reject):
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    plan_dir = tmp_path / "plan"
    plan_dir.mkdir()
    (plan_dir / "plan.json").write_text("{}", encoding="utf-8")
    configs = [{"project_seed_id": "one"}, {"project_seed_id": "two"}]
    monkeypatch.setattr(pipeline, "check_plan", lambda _: {"project_configs": configs})
    called = []
    def fake_project(cfg, plan, output, state):
        pid = cfg["project_seed_id"]
        called.append(pid)
        state["projects"][pid] = {"units": {}}
        if reject and pid == "one":
            raise pipeline.SampleRejected("mock结构拒绝")
        state["completed_new_units"] += 4
    monkeypatch.setattr(pipeline, "produce_project", fake_project)
    output = tmp_path / "artifacts/run"
    result = pipeline.execute(plan_dir, output)
    assert called == ["one", "two"]
    assert result["status"] == ("PARTIAL_REJECTED_PROJECTS" if reject else "SELECTED_PROJECTS_ASSEMBLED")
    terminal = json.loads((output / "terminal.json").read_text(encoding="utf-8"))
    assert terminal["completed_new_units"] == (4 if reject else 8)
    with pytest.raises(pipeline.ProductionError, match="未批准"):
        pipeline.execute(plan_dir, output, ["outside"])


def test_unclassified_upstream_failure_returns_blocked_instead_of_spinning(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    (tmp_path / "plan.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(pipeline, "check_plan", lambda _: {"project_configs": [{"project_seed_id": "one"}]})
    def failure(*args):
        raise pipeline.ProductionError("mock上游不可用")
    monkeypatch.setattr(pipeline, "produce_project", failure)
    result = pipeline.execute(tmp_path, tmp_path / "artifacts/run")
    assert result["status"] == "BLOCKED"
    assert "mock上游不可用" in result["error"]


def test_seed_phase_uses_only_planned_isolated_roots(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    configs = [{"project_seed_id": f"project_{i}"} for i in range(8)]
    monkeypatch.setattr(pipeline, "check_plan", lambda _: {"project_configs": configs})
    def fake_seed(cfg, directory):
        directory.mkdir(parents=True)
        manifest = directory / "manifest.json"
        manifest.write_text("{}", encoding="utf-8")
        return directory, manifest
    monkeypatch.setattr(pipeline, "ensure_seed", fake_seed)
    output = tmp_path / "artifacts/seeds"
    result = pipeline.prepare_seeds(tmp_path, output, workers=3)
    assert result["status"] == "SEEDS_READY"
    assert result["seed_count"] == 8
    assert set(result["seeds"]) == {c["project_seed_id"] for c in configs}
    assert len({v["directory"] for v in result["seeds"].values()}) == 8
    with pytest.raises(pipeline.ProductionError):
        pipeline.prepare_seeds(tmp_path, output, workers=4)


@pytest.mark.parametrize("retry_succeeds", [False, True])
def test_known_empty_schema_failure_gets_only_one_isolated_retry(tmp_path, monkeypatch, retry_succeeds):
    monkeypatch.setattr(pipeline, "SFT", tmp_path)
    called = []
    def find(_cid, directory):
        if (directory / "done").exists():
            return directory / "done"
        raise RuntimeError("not successful")
    def run(argv, log):
        directory = tmp_path / argv[argv.index("-CandidateDir") + 1]
        directory.mkdir(parents=True)
        called.append(directory)
        if retry_succeeds and len(called) == 2:
            (directory / "done").write_text("success", encoding="utf-8")
            return
        log.write_text("INVALID_ARGUMENT enum[3]: cannot be empty", encoding="utf-8")
        raise pipeline.ProductionError("mock upstream")
    monkeypatch.setattr(pipeline, "find_runner_manifest", find)
    monkeypatch.setattr(pipeline, "run_command", run)
    directory, log = tmp_path / "candidates/unit", tmp_path / "unit.log"
    argv = ["runner", "-CandidateDir", "candidates/unit"]
    if retry_succeeds:
        actual, _ = pipeline.generate_candidate("unit", directory, argv, log)
        assert actual != directory
        pipeline.generate_candidate("unit", directory, argv, log)
    else:
        with pytest.raises(pipeline.ProductionError):
            pipeline.generate_candidate("unit", directory, argv, log)
        with pytest.raises(pipeline.ProductionError):
            pipeline.generate_candidate("unit", directory, argv, log)
    assert len(called) == 2 and len(set(called)) == 2


def test_source_safety_error_requires_actual_error_event_and_is_not_retried(tmp_path, monkeypatch):
    event = {"event": "result", "result": {"status": "ERROR", "error":
        "blocked by content safety filters: resembles existing copyrighted works"}}
    text = json.dumps(event)
    assert pipeline.has_source_safety_failure(text)
    assert not pipeline.has_source_safety_failure("copyrighted works in ordinary text")
    assert not pipeline.has_source_safety_failure('[]\n"copyrighted works"\n{"result":[]}')
    event["result"]["status"] = "SUCCESS"
    assert not pipeline.has_source_safety_failure(json.dumps(event))
    monkeypatch.setattr(pipeline, "SFT", tmp_path)
    directory = tmp_path / "candidate"
    directory.mkdir()
    (directory / "draft.md").write_text("保留但不训练", encoding="utf-8")
    log = tmp_path / "unit.log"
    log.write_text(text, encoding="utf-8")
    monkeypatch.setattr(pipeline, "find_runner_manifest", lambda *_: (_ for _ in ()).throw(RuntimeError("ERROR")))
    with pytest.raises(pipeline.SourceSafetyRejected):
        pipeline.generate_candidate("unit", directory, ["runner", "-CandidateDir", "candidate"], log)
    assert not (tmp_path / "candidate-upstream-retry-1").exists()
