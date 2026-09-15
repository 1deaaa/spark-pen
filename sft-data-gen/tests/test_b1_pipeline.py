"""验证 B1 编排入口的批次约束、replay 保真和执行边界。"""

from __future__ import annotations

import importlib.util
import json
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SFT_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_PATH = SFT_ROOT / "b1_pipeline.py"


def _load_pipeline():
    spec = importlib.util.spec_from_file_location("sparkpen_b1_pipeline", PIPELINE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 B1 编排模块：{PIPELINE_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


PIPELINE = _load_pipeline()


class B1PipelineTests(unittest.TestCase):
    """只验证编排边界，不调用外部文学 Agent。"""

    def setUp(self) -> None:
        self.batch_path = SFT_ROOT / "b1" / "b1_batch.json"
        self.batch = PIPELINE.read_json(self.batch_path)

    def test_batch_has_six_projects_and_target_distribution(self) -> None:
        batch, projects = PIPELINE.load_batch(self.batch_path)

        self.assertEqual(batch["batch_id"], "sparkpen_b1_20260914")
        self.assertEqual(len(projects), 6)
        self.assertEqual(
            {project["workspace_mode"] for project in projects},
            {"novel", "script"},
        )
        self.assertEqual(
            sum(project["workspace_mode"] == "novel" for project in projects),
            3,
        )
        self.assertEqual(
            sum(project["workspace_mode"] == "script" for project in projects),
            3,
        )
        targets = [target for project in projects for target in project["target_chars"]]
        self.assertEqual(
            {target: targets.count(target) for target in sorted(set(targets))},
            {1200: 2, 1800: 6, 2600: 8, 3600: 8},
        )

    def test_replay_is_eight_rows_and_preserves_source_lines(self) -> None:
        replay, manifest = PIPELINE.select_replay(self.batch)
        source = PIPELINE.resolve_from_pen(self.batch["replay_source"]["candidate_jsonl"])
        source_lines = source.read_bytes().splitlines(keepends=True)

        self.assertEqual(len(replay), 8)
        self.assertEqual(
            {item.row["workspace_mode"] for item in replay},
            {"novel", "script"},
        )
        self.assertEqual(
            {(item.row["workspace_mode"], item.row["length_spec"]["explicit_target_chars"]) for item in replay},
            {
                (mode, target)
                for mode in ("novel", "script")
                for target in (1200, 1800, 2600, 3600)
            },
        )
        for item in replay:
            source_line = source_lines[item.line_number - 1].rstrip(b"\r\n")
            self.assertEqual(item.raw_line, source_line.decode("utf-8"))
            self.assertEqual(item.raw_line_sha256, PIPELINE.sha256_bytes(source_line))
        self.assertEqual(len(manifest["rows"]), 8)
        self.assertTrue(all(row["preserved_verbatim"] for row in manifest["rows"]))

    def test_single_expected_path_is_checked_as_one_path(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sparkpen-b1-expected-") as temp:
            root = Path(temp)
            expected = root / "seed" / "seed_index.json"
            expected.parent.mkdir(parents=True)
            expected.write_text("{}", encoding="utf-8")
            plan = {
                "commands": [
                    {
                        "stage": "P1_seed",
                        "project_seed_id": "test-project",
                        "expected": str(expected),
                    }
                ]
            }
            with patch.object(PIPELINE, "run_command") as run_command:
                result = PIPELINE.execute_seed_and_freeze(plan, root / "output", Path("python"))

            run_command.assert_called_once()
            self.assertEqual(len(result), 1)

    def test_aggregate_reuses_runner_created_runs_root(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sparkpen-b1-aggregate-") as temp:
            temp_root = Path(temp)
            fake_sft_root = temp_root / "sft-data-gen"
            batch_root = fake_sft_root / "workspace" / "candidates" / "test-batch"
            (batch_root / "runs").mkdir(parents=True)
            source = temp_root / "candidate.md"
            source.write_text("正文", encoding="utf-8")
            command = {
                "project_seed_id": "test-project",
                "commission_id": "test-project_u01",
                "expected": str(source),
            }
            with patch.object(PIPELINE, "SFT_ROOT", fake_sft_root):
                aggregate = PIPELINE.aggregate_candidates({"batch_id": "test-batch"}, [command])

            destination = batch_root / "test-project" / "candidate.md"
            self.assertEqual(aggregate["test-project_u01"], destination)
            self.assertEqual(destination.read_text(encoding="utf-8"), "正文")

    def test_default_cli_only_prepares_and_never_runs_external_commands(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sparkpen-b1-cli-") as temp:
            output_root = Path(temp) / "prepared"
            argv = [
                "b1_pipeline.py",
                "--batch",
                str(self.batch_path),
                "--output-root",
                str(output_root),
            ]
            with patch.object(sys, "argv", argv), patch.object(
                PIPELINE, "run_command", side_effect=AssertionError("默认模式不应执行命令")
            ):
                exit_code = PIPELINE.main()

            self.assertEqual(exit_code, 0)
            plan = json.loads((output_root / "plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["batch_id"], self.batch["batch_id"])
            self.assertEqual(len(plan["commands"]), 36)
            self.assertEqual(
                {stage: sum(command["stage"] == stage for command in plan["commands"]) for stage in {"P1_seed", "P2_freeze", "P3_data"}},
                {"P1_seed": 6, "P2_freeze": 6, "P3_data": 24},
            )

    def _minimal_generation_plan(self, root: Path) -> dict:
        commands = []
        for project_id in ("project_a", "project_b"):
            seed = root / "workspace" / "seeds" / project_id
            commissions = root / "frozen" / f"{project_id}.commissions.jsonl"
            oracle = root / "frozen" / f"{project_id}.oracles.jsonl"
            candidate = root / "workspace" / "candidates" / project_id / f"{project_id}_u01.md"
            commands.extend(
                [
                    {
                        "stage": "P1_seed",
                        "project_seed_id": project_id,
                        "argv": ["seed", project_id],
                        "expected": str(seed),
                    },
                    {
                        "stage": "P2_freeze",
                        "project_seed_id": project_id,
                        "argv": ["freeze", "--seed-dir", str(seed), "--commissions-output", str(commissions), "--oracle-output", str(oracle)],
                        "expected": [str(commissions), str(oracle)],
                    },
                    {
                        "stage": "P3_data",
                        "project_seed_id": project_id,
                        "commission_id": f"{project_id}_u01",
                        "target_chars": 1200,
                        "argv": ["data", "-CandidateDir", str(candidate.parent), "-Commissions", str(commissions)],
                        "expected": str(candidate),
                    },
                ]
            )
        return {"schema_version": "test-plan", "batch_id": "test-batch", "commands": commands}

    def test_generation_continues_other_projects_and_resume_retries_only_failed_item(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sparkpen-b1-resume-") as temp:
            root = Path(temp)
            fake_sft = root / "sft-data-gen"
            output = root / "output"
            plan = self._minimal_generation_plan(fake_sft)
            output.mkdir()
            (output / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            state = PIPELINE.new_stage_state(output, plan)
            calls: list[dict] = []
            failed_once = {"project_a_u01"}
            manifest = root / "runner-manifest.json"
            manifest.write_text("{}", encoding="utf-8")

            def fake_run(command, output_root, index):
                calls.append(command)
                if command.get("commission_id") in failed_once:
                    failed_once.remove(command["commission_id"])
                    return subprocess.CompletedProcess(command["argv"], 1, "", "simulated AGY failure")
                for expected in PIPELINE.artifact_paths(command):
                    if expected.suffix:
                        expected.parent.mkdir(parents=True, exist_ok=True)
                        expected.write_text("artifact", encoding="utf-8")
                    else:
                        expected.mkdir(parents=True, exist_ok=True)
                        (expected / "seed_index.json").write_text("{}", encoding="utf-8")
                return subprocess.CompletedProcess(command["argv"], 0, "", "")

            with patch.object(PIPELINE, "SFT_ROOT", fake_sft), patch.object(
                PIPELINE, "PEN_ROOT", root
            ), patch.object(PIPELINE, "run_command", side_effect=fake_run), patch.object(
                PIPELINE, "find_seed_manifest", return_value=manifest
            ), patch.object(PIPELINE, "find_runner_manifest", return_value=manifest):
                first_data, first_manifests, first_failures = PIPELINE.execute_generation_stages(
                    plan, output, state, resume=False, retry_root=None
                )
                self.assertTrue(any(item["commission_id"] == "project_a_u01" for item in first_failures))
                self.assertEqual({item["project_seed_id"] for item in first_data}, {"project_b"})
                first_call_count = len(calls)
                retry_root = output / "retries" / "attempt-001"
                retry_root.mkdir(parents=True)
                resumed_data, resumed_manifests, resumed_failures = PIPELINE.execute_generation_stages(
                    plan, output, state, resume=True, retry_root=retry_root
                )

            self.assertEqual(resumed_failures, [])
            self.assertEqual({item["project_seed_id"] for item in resumed_data}, {"project_a", "project_b"})
            self.assertEqual(set(resumed_manifests), {"project_a_u01", "project_b_u01"})
            # 首次成功的 project_b 不应重新调用；续跑只增加 project_a 的失败项。
            self.assertEqual(len(calls), first_call_count + 1)
            failed_record = state["commands"]["P3_data:project_a_u01"]
            self.assertEqual(failed_record["state"], "PASS")
            self.assertGreaterEqual(len(failed_record["attempts"]), 3)
            self.assertIn("retries", failed_record["command"]["argv"][2])

    def test_resume_rejects_tampered_pass_artifact(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sparkpen-b1-tamper-") as temp:
            root = Path(temp)
            output = root / "output"
            output.mkdir()
            plan = {"batch_id": "test-batch"}
            (output / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            state = PIPELINE.new_stage_state(output, plan)
            artifact = root / "artifact.txt"
            command = {
                "stage": "P3_data",
                "project_seed_id": "project_a",
                "commission_id": "project_a_u01",
                "argv": ["fake"],
                "expected": str(artifact),
            }

            def create_artifact(command, output_root, index):
                artifact.write_text("original", encoding="utf-8")
                return subprocess.CompletedProcess(command["argv"], 0, "", "")

            with patch.object(PIPELINE, "run_command", side_effect=create_artifact):
                ok, _active, _manifest, _error = PIPELINE.execute_command(
                    command,
                    output,
                    state,
                    batch_id="test-batch",
                    resume=False,
                    log_index=1,
                )
            self.assertTrue(ok)
            artifact.write_text("tampered", encoding="utf-8")
            with patch.object(PIPELINE, "run_command", side_effect=AssertionError("不应重跑 PASS")):
                with self.assertRaises(PIPELINE.PipelineError):
                    PIPELINE.execute_command(
                        command,
                        output,
                        state,
                        batch_id="test-batch",
                        resume=True,
                        log_index=2,
                    )

    def test_resume_rejects_tampered_scriptwriter_input(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sparkpen-b1-input-tamper-") as temp:
            root = Path(temp)
            output = root / "output"
            output.mkdir()
            plan = {"batch_id": "test-batch"}
            (output / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            state = PIPELINE.new_stage_state(output, plan)
            artifact = root / "candidate.md"
            scriptwriter_input = root / "scriptwriter-input.jsonl"
            scriptwriter_input.write_text("{}\n", encoding="utf-8")
            runner_manifest = root / "runner-manifest.json"
            runner_manifest.write_text(
                json.dumps({"scriptwriter_inputs_source": str(scriptwriter_input)}),
                encoding="utf-8",
            )
            command = {
                "stage": "P3_data",
                "project_seed_id": "project_a",
                "commission_id": "project_a_u01",
                "argv": ["fake"],
                "expected": str(artifact),
            }

            def create_artifact(command, output_root, index):
                artifact.write_text("original", encoding="utf-8")
                return subprocess.CompletedProcess(command["argv"], 0, "", "")

            with patch.object(PIPELINE, "run_command", side_effect=create_artifact):
                ok, _active, _manifest, _error = PIPELINE.execute_command(
                    command,
                    output,
                    state,
                    batch_id="test-batch",
                    resume=False,
                    log_index=1,
                    runner_manifest_resolver=lambda _command: runner_manifest,
                )
            self.assertTrue(ok)
            scriptwriter_input.write_text('{"tampered":true}\n', encoding="utf-8")
            with self.assertRaises(PIPELINE.PipelineError):
                PIPELINE.execute_command(
                    command,
                    output,
                    state,
                    batch_id="test-batch",
                    resume=True,
                    log_index=2,
                )

    def test_assemble_batch_uses_actual_retry_freeze_paths(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sparkpen-b1-retry-freeze-") as temp:
            root = Path(temp)
            output = root / "output"
            candidate_root = root / "aggregate"
            commissions = root / "retries" / "attempt-001" / "frozen" / "project_a.commissions.jsonl"
            oracle = commissions.with_name("project_a.oracles.jsonl")
            commissions.parent.mkdir(parents=True)
            commissions.write_text("{}\n", encoding="utf-8")
            oracle.write_text("{}\n", encoding="utf-8")
            plan = {
                "batch_id": "test-batch",
                "projects": [
                    {
                        "project_seed_id": "project_a",
                        "category": "日常",
                        "workspace_mode": "novel",
                        "target_chars": [1200, 1800, 2600, 3600],
                    }
                ],
            }
            data_commands = [
                {
                    "project_seed_id": "project_a",
                    "argv": ["data", "-Commissions", str(commissions)],
                }
            ]

            batch_path, _ = PIPELINE.make_assemble_batch(
                plan,
                output,
                candidate_root,
                data_commands,
            )
            payload = json.loads(batch_path.read_text(encoding="utf-8"))
            project = payload["projects"][0]
            self.assertEqual(Path(project["commission_manifest"]), commissions.resolve())
            self.assertEqual(Path(project["oracle_manifest"]), oracle.resolve())

    def test_non_resume_rejects_existing_stage_state(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sparkpen-b1-default-reject-") as temp:
            output = Path(temp) / "output"
            output.mkdir()
            plan = {"batch_id": "test-batch"}
            (output / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            state = PIPELINE.new_stage_state(output, plan)
            PIPELINE.save_stage_state(output, state)
            with self.assertRaises(PIPELINE.PipelineError):
                PIPELINE.load_stage_state(output, plan, resume=False)

    def test_combined_replay_tail_preserves_source_bytes(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sparkpen-b1-replay-bytes-") as temp:
            root = Path(temp)
            batch = self.batch
            replay, _manifest = PIPELINE.select_replay(batch)
            new_data = root / "new.jsonl"
            new_commissions = root / "new-commissions.jsonl"
            new_data.write_text(
                "".join(json.dumps({"id": f"new-{index}"}, ensure_ascii=False) + "\n" for index in range(24)),
                encoding="utf-8",
            )
            new_commissions.write_text(
                "".join(json.dumps({"id": f"new-{index}"}, ensure_ascii=False) + "\n" for index in range(24)),
                encoding="utf-8",
            )
            combined, _commissions, _source_map = PIPELINE.make_combined_dataset(
                new_data, new_commissions, replay, root
            )
            source = PIPELINE.resolve_from_pen(batch["replay_source"]["candidate_jsonl"])
            source_lines = source.read_bytes().splitlines(keepends=True)
            actual_tail = combined.read_bytes().splitlines(keepends=True)[-8:]
            expected_tail = [source_lines[item.line_number - 1] for item in replay]
            self.assertEqual(actual_tail, expected_tail)

    def test_post_stages_write_auditable_state_and_resume_without_rebuild(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sparkpen-b1-post-resume-") as temp:
            root = Path(temp)
            fake_sft = root / "sft-data-gen"
            output = root / "output"
            output.mkdir()
            plan = {
                "batch_id": "test-batch",
                "commands": [],
                "projects": [
                    {
                        "project_seed_id": "project_a",
                        "category": "日常",
                        "workspace_mode": "novel",
                        "target_chars": [1200, 1800, 2600, 3600],
                    }
                ],
            }
            (output / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            state = PIPELINE.new_stage_state(output, plan)
            source_candidate = (
                fake_sft / "workspace" / "candidates" / "test-batch" / "runs" / "project_a" / "project_a_u01"
            )
            source_candidate.mkdir(parents=True)
            candidate_file = source_candidate / "project_a_u01.md"
            candidate_file.write_text("候选", encoding="utf-8")
            scriptwriter_input = root / "scriptwriter-input.jsonl"
            scriptwriter_input.write_text("{}\n", encoding="utf-8")
            runner_manifest = root / "runner-manifest.json"
            runner_manifest.write_text("{}", encoding="utf-8")
            data_command = {
                "stage": "P3_data",
                "project_seed_id": "project_a",
                "commission_id": "project_a_u01",
                "target_chars": 1200,
                "argv": [],
                "expected": str(candidate_file),
            }
            commissions = output / "frozen" / "project_a.commissions.jsonl"
            oracle = output / "frozen" / "project_a.oracles.jsonl"
            commissions.parent.mkdir(parents=True)
            commissions.write_text("{}\n", encoding="utf-8")
            oracle.write_text("{}\n", encoding="utf-8")
            data_command["argv"] = ["data", "-Commissions", str(commissions)]
            replay, replay_manifest = PIPELINE.select_replay(self.batch)
            calls: list[str] = []

            def fake_run(command, output_root, index):
                calls.append(command["stage"])
                for expected in PIPELINE.artifact_paths(command):
                    expected.parent.mkdir(parents=True, exist_ok=True)
                    if expected.name == "new-24.jsonl":
                        expected.write_text(
                            "".join(json.dumps({"id": f"new-{i}"}) + "\n" for i in range(24)),
                            encoding="utf-8",
                        )
                    elif expected.name == "new-24-commissions.jsonl":
                        expected.write_text(
                            "".join(json.dumps({"id": f"new-{i}"}) + "\n" for i in range(24)),
                            encoding="utf-8",
                        )
                    elif expected.name == "new-24-assembly-manifest.json":
                        expected.write_text("{}", encoding="utf-8")
                    elif expected.name == "b1-data-audit.jsonl":
                        expected.write_text(
                            "".join(json.dumps({"verdict": "PASS"}) + "\n" for _ in range(32)),
                            encoding="utf-8",
                        )
                    elif expected.name == "b1-context-preflight.json":
                        expected.write_text(json.dumps({"status": "PASS"}), encoding="utf-8")
                    elif expected.name == "b1-context-preflight.md":
                        expected.write_text("PASS", encoding="utf-8")
                    else:
                        expected.write_text("{}", encoding="utf-8")
                return subprocess.CompletedProcess(command["argv"], 0, "", "")

            with patch.object(PIPELINE, "SFT_ROOT", fake_sft), patch.object(
                PIPELINE, "PEN_ROOT", root
            ), patch.object(PIPELINE, "collect_scriptwriter_inputs", return_value=[scriptwriter_input]), patch.object(
                PIPELINE, "run_command", side_effect=fake_run
            ):
                manifest, failures = PIPELINE.execute_post_generation(
                    plan,
                    output,
                    state,
                    replay,
                    replay_manifest,
                    [data_command],
                    {"project_a_u01": runner_manifest},
                    resume=False,
                    retry_root=None,
                    python_exe=Path("python"),
                    model=Path("model"),
                )
                self.assertEqual(failures, [])
                self.assertIsNotNone(manifest)
                call_count = len(calls)
                retry_root = output / "retries" / "attempt-001"
                manifest_again, failures_again = PIPELINE.execute_post_generation(
                    plan,
                    output,
                    state,
                    replay,
                    replay_manifest,
                    [data_command],
                    {"project_a_u01": runner_manifest},
                    resume=True,
                    retry_root=retry_root,
                    python_exe=Path("python"),
                    model=Path("model"),
                )

            self.assertEqual(failures_again, [])
            self.assertEqual(manifest_again, manifest)
            self.assertEqual(len(calls), call_count)
            self.assertEqual(state["commands"]["P6_freeze:P6_freeze"]["state"], "PASS")

    def test_failed_p5_revalidation_invalidates_only_rejected_new_p3_and_downstream(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "output"
            retry = output / "retries" / "attempt-002"
            retry.mkdir(parents=True)
            combined = root / "combined.jsonl"
            combined.write_text(
                json.dumps({"id": "new_bad"}) + "\n" + json.dumps({"id": "new_good"}) + "\n",
                encoding="utf-8",
            )
            state = {
                "commands": {
                    "P3_data:new_bad": {"state": "PASS"},
                    "P3_data:new_good": {"state": "PASS"},
                    "P4_aggregate:P4_aggregate": {"state": "PASS"},
                    "P4_assemble_new:P4_assemble_new": {"state": "PASS"},
                    "P4_combine:P4_combine": {
                        "state": "PASS",
                        "expected": [str(combined)],
                    },
                    "P5_data_audit:P5_data_audit": {"state": "FAILED"},
                }
            }
            plan = {
                "commands": [
                    {"stage": "P3_data", "commission_id": "new_bad"},
                    {"stage": "P3_data", "commission_id": "new_good"},
                ],
                "replay_selection": {"rows": [{"id": "replay_1"}]},
            }

            rejected = PIPELINE.revalidate_failed_data_audit(
                plan,
                output,
                state,
                retry,
                audit_record_fn=lambda row, **_kwargs: {
                    "id": row["id"],
                    "verdict": "REJECT" if row["id"] == "new_bad" else "PASS",
                },
            )

            self.assertEqual(rejected, ["new_bad"])
            self.assertEqual(state["commands"]["P3_data:new_bad"]["state"], "INVALIDATED")
            self.assertEqual(state["commands"]["P3_data:new_good"]["state"], "PASS")
            self.assertEqual(state["commands"]["P4_combine:P4_combine"]["state"], "INVALIDATED")
            self.assertTrue((retry / "p5-current-rules-revalidation.jsonl").is_file())

    def test_failed_p5_revalidation_never_maps_replay_to_p3(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "output"
            retry = output / "retries" / "attempt-002"
            retry.mkdir(parents=True)
            combined = root / "combined.jsonl"
            combined.write_text(json.dumps({"id": "replay_1"}) + "\n", encoding="utf-8")
            state = {
                "commands": {
                    "P4_combine:P4_combine": {
                        "state": "PASS",
                        "expected": [str(combined)],
                    },
                    "P5_data_audit:P5_data_audit": {"state": "FAILED"},
                }
            }
            plan = {
                "commands": [],
                "replay_selection": {"rows": [{"id": "replay_1"}]},
            }

            with self.assertRaisesRegex(PIPELINE.PipelineError, "replay 失败"):
                PIPELINE.revalidate_failed_data_audit(
                    plan,
                    output,
                    state,
                    retry,
                    audit_record_fn=lambda row, **_kwargs: {
                        "id": row["id"],
                        "verdict": "REJECT",
                    },
                )

    def test_literary_review_invalidates_only_rejected_p3_and_downstream(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "output"
            output.mkdir()
            decision_path = root / "literary-review.json"
            decision_path.write_text(
                json.dumps(
                    {
                        "schema_version": PIPELINE.LITERARY_REVIEW_SCHEMA,
                        "batch_id": "batch",
                        "reviewer": "Astra",
                        "rejections": [
                            {
                                "sample_id": "new_bad",
                                "reason": "正文越过当前 story_unit 边界",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            state = {
                "commands": {
                    "P3_data:new_bad": {"state": "PASS"},
                    "P3_data:new_good": {"state": "PASS"},
                    "P4_aggregate:P4_aggregate": {"state": "PASS"},
                    "P4_assemble_new:P4_assemble_new": {"state": "PASS"},
                    "P4_combine:P4_combine": {"state": "PASS"},
                    "P5_data_audit:P5_data_audit": {"state": "PASS"},
                    "P5_context_preflight:P5_context_preflight": {"state": "PASS"},
                    "P6_freeze:P6_freeze": {"state": "PASS"},
                }
            }
            plan = {
                "batch_id": "batch",
                "commands": [
                    {"stage": "P3_data", "commission_id": "new_bad"},
                    {"stage": "P3_data", "commission_id": "new_good"},
                ],
            }

            rejected = PIPELINE.apply_literary_review_decision(
                plan,
                output,
                state,
                decision_path,
            )

            self.assertEqual(rejected, ["new_bad"])
            self.assertEqual(state["commands"]["P3_data:new_bad"]["state"], "INVALIDATED")
            self.assertEqual(state["commands"]["P3_data:new_good"]["state"], "PASS")
            self.assertEqual(state["commands"]["P6_freeze:P6_freeze"]["state"], "INVALIDATED")
            self.assertEqual(
                state["literary_review_decisions"][0]["sha256"],
                PIPELINE.sha256_file(decision_path),
            )
            self.assertEqual(
                PIPELINE.apply_literary_review_decision(plan, output, state, decision_path),
                [],
            )

    def test_freeze_manifest_reads_plan_from_batch_root_when_output_is_in_retry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "batch"
            retry = output / "retries" / "attempt-002"
            retry.mkdir(parents=True)
            plan_path = output / "plan.json"
            plan_path.write_text("{}\n", encoding="utf-8")

            files = {}
            for name in (
                "source-map.json",
                "new.jsonl",
                "new-manifest.json",
                "new-commissions.jsonl",
                "combined-commissions.jsonl",
                "audit.jsonl",
                "preflight.json",
            ):
                path = root / name
                path.write_text("{}\n", encoding="utf-8")
                files[name] = path
            combined = root / "combined.jsonl"
            combined.write_text(
                "".join(json.dumps({"id": f"row-{index}"}) + "\n" for index in range(32)),
                encoding="utf-8",
            )
            target = retry / "freeze.json"

            result = PIPELINE.freeze_manifest(
                {"batch_id": "batch", "commands": []},
                output,
                {"rows": []},
                files["source-map.json"],
                files["new.jsonl"],
                files["new-manifest.json"],
                files["new-commissions.jsonl"],
                combined,
                files["combined-commissions.jsonl"],
                files["audit.jsonl"],
                files["preflight.json"],
                output_path=target,
            )

            self.assertEqual(result, target)
            payload = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(payload["hashes"]["plan"], PIPELINE.sha256_file(plan_path))


if __name__ == "__main__":
    unittest.main()
