"""正式 SFT runner 的无 GPU 回归测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "sft-data-gen" / "formal_sft_runner.py"
SPEC = importlib.util.spec_from_file_location("sparkpen_formal_sft_runner", SCRIPT)
assert SPEC and SPEC.loader
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


def _row(sample_id: str, project: str = "project-a") -> dict:
    return {
        "id": sample_id,
        "split": "train",
        "project_seed_id": project,
        "messages": [
            {"role": "system", "content": "系统"},
            {"role": "user", "content": "用户"},
            {"role": "assistant", "content": "<conception>设计</conception>正文"},
        ],
        "length_spec": {"explicit_target_chars": 10},
    }


def _commission(sample_id: str) -> dict:
    return {"id": sample_id, "target_chars": 10}


def test_validate_train_rows_requires_exact_commission_ids() -> None:
    summary = RUNNER.validate_train_rows([_row("a")], [_commission("a")])
    assert summary["row_count"] == 1
    with pytest.raises(ValueError, match="ID 集合不一致"):
        RUNNER.validate_train_rows([_row("a")], [_commission("b")])


def test_validate_eval_rows_rejects_project_overlap() -> None:
    eval_row = {"task_id": "eval-a", "project_seed_id": "project-a", "messages": [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]}
    with pytest.raises(ValueError, match="项目级重叠"):
        RUNNER.validate_eval_rows([eval_row], [_row("a")])


def test_tokenize_examples_calls_shared_mask_once_per_row(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def fake_assistant_labels(_tokenizer, messages, *, label_recipe):
        assert label_recipe == "final_only_v1"
        calls.append(messages[-1]["content"])
        return [1, 2, 3], [-100, 2, 3], 1

    monkeypatch.setattr(RUNNER.p3, "assistant_labels", fake_assistant_labels)
    examples, manifest = RUNNER.tokenize_examples(SimpleNamespace(eos_token_id=3), [_row("a"), _row("b")], 8)
    assert len(examples) == 2
    assert manifest["tokenization_calls"] == 2
    assert len(calls) == 2
    assert manifest["status"] == "PASS"


def test_launch_without_execute_stays_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake_prelaunch(args):
        seen.append(args.command)
        return 0

    def forbidden_execute(_args):
        raise AssertionError("dry-run 不得进入真实执行")

    monkeypatch.setattr(RUNNER, "run_prelaunch", fake_prelaunch)
    monkeypatch.setattr(RUNNER, "run_execute", forbidden_execute)
    assert RUNNER.main([
        "launch",
        "--data", "data.jsonl",
        "--commissions", "commissions.jsonl",
        "--model", "model",
        "--run-dir", "run",
        "--max-seq-length", "16384",
    ]) == 0
    assert seen == ["launch"]


def test_evaluate_requires_explicit_execute() -> None:
    with pytest.raises(SystemExit):
        RUNNER.parse_args([
            "evaluate",
            "--model", "model",
            "--eval-data", "dev.jsonl",
            "--run-dir", "run",
            "--run-role", "baseline",
        ])


def test_evaluate_routes_to_independent_evaluator(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake_evaluate(args):
        seen.append(args.run_role)
        return 0

    def forbidden_training(_args):
        raise AssertionError("独立评测不得进入训练")

    monkeypatch.setattr(RUNNER, "run_evaluate", fake_evaluate)
    monkeypatch.setattr(RUNNER, "run_execute", forbidden_training)
    assert RUNNER.main([
        "evaluate",
        "--model", "model",
        "--eval-data", "dev.jsonl",
        "--run-dir", "run",
        "--run-role", "baseline",
        "--execute",
    ]) == 0
    assert seen == ["baseline"]


def test_evaluate_accepts_explicit_eval_attention_backend() -> None:
    args = RUNNER.parse_args([
        "evaluate",
        "--model", "model",
        "--eval-data", "dev.jsonl",
        "--run-dir", "run",
        "--run-role", "baseline",
        "--eval-attention-backend", "efficient-expanded-gqa",
        "--execute",
    ])
    assert args.eval_attention_backend == "efficient-expanded-gqa"


def test_assistant_generation_prefix_restores_qwopus_think_opening() -> None:
    class FakeTokenizer:
        def apply_chat_template(self, messages, *, tokenize, add_generation_prompt):
            assert messages == [{"role": "user", "content": "测试"}]
            assert tokenize is False
            assert add_generation_prompt is True
            return "<|im_start|>user\n测试<|im_end|>\n<|im_start|>assistant\n<think>\n"

    prefix = RUNNER.assistant_generation_prefix(
        FakeTokenizer(),
        [{"role": "user", "content": "测试"}],
    )
    assert prefix == "<think>\n"
    assert prefix + "推理\n</think>\n\n<conception>设计</conception>正文" == (
        "<think>\n推理\n</think>\n\n<conception>设计</conception>正文"
    )


def test_assistant_generation_prefix_rejects_unknown_template() -> None:
    class FakeTokenizer:
        def apply_chat_template(self, messages, *, tokenize, add_generation_prompt):
            return "[INST]测试[/INST]"

    with pytest.raises(RuntimeError, match="缺少 assistant 起始标记"):
        RUNNER.assistant_generation_prefix(FakeTokenizer(), [])


def test_skip_merge_is_explicit_and_recorded() -> None:
    args = RUNNER.parse_args([
        "prelaunch",
        "--data", "data.jsonl",
        "--commissions", "commissions.jsonl",
        "--model", "model",
        "--run-dir", "run",
        "--max-seq-length", "16384",
        "--skip-merge",
    ])
    assert args.skip_merge is True
    assert RUNNER.build_config(args)["merge_after_training"] is False


def test_prelaunch_does_not_import_runtime_or_load_model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = tmp_path / "data.jsonl"
    commissions = tmp_path / "commissions.jsonl"
    data.write_text(json.dumps(_row("a"), ensure_ascii=False) + "\n", encoding="utf-8")
    commissions.write_text(json.dumps(_commission("a"), ensure_ascii=False) + "\n", encoding="utf-8")
    monkeypatch.setattr(RUNNER.p3, "run_data_audit", lambda *args, **kwargs: {"status": "PASS"})
    monkeypatch.setattr(RUNNER.p3, "import_runtime", lambda: (_ for _ in ()).throw(AssertionError("不得导入 CUDA")))
    args = RUNNER.parse_args([
        "prelaunch",
        "--data", str(data),
        "--commissions", str(commissions),
        "--model", str(tmp_path / "missing-model"),
        "--run-dir", str(tmp_path / "run"),
        "--max-seq-length", "16384",
    ])
    assert RUNNER.run_prelaunch(args) == 0
    plan = json.loads((tmp_path / "run" / "dry_run.json").read_text(encoding="utf-8"))
    assert plan["dry_run"] is True
    assert plan["model_load_performed"] is False
    assert plan["status"] == "NOT_READY"


def test_configure_offline_environment_only_creates_cache_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "UNSLOTH_COMPILE_LOCATION",
        "HF_HOME",
        "HF_HUB_CACHE",
        "TORCH_HOME",
        "TRITON_CACHE_DIR",
        "HF_HUB_OFFLINE",
        "TRANSFORMERS_OFFLINE",
        "UNSLOTH_COMPILE_DISABLE",
    ):
        monkeypatch.delenv(key, raising=False)
    values = RUNNER.configure_offline_environment(tmp_path / "run")
    assert values["HF_HUB_OFFLINE"] == "1"
    assert (tmp_path / "cache" / "huggingface" / "hub").is_dir()
    assert not (tmp_path / "1").exists()
