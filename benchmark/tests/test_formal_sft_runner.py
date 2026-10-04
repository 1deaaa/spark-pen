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


def test_evaluate_default_budget_matches_frozen_benchmark() -> None:
    args = RUNNER.parse_args([
        "evaluate",
        "--model", "model",
        "--eval-data", "dev.jsonl",
        "--run-dir", "run",
        "--run-role", "sft",
        "--execute",
    ])
    assert args.eval_max_seq_length == 65_536
    assert args.eval_max_new_tokens == 12_288
    assert args.eval_batch_size == 1


def test_evaluate_accepts_explicit_eval_batch_size() -> None:
    args = RUNNER.parse_args([
        "evaluate",
        "--model", "model",
        "--eval-data", "dev.jsonl",
        "--run-dir", "run",
        "--run-role", "sft",
        "--eval-batch-size", "3",
        "--execute",
    ])
    assert args.eval_batch_size == 3


def test_evaluate_rejects_non_positive_eval_batch_size() -> None:
    with pytest.raises(SystemExit):
        RUNNER.parse_args([
            "evaluate",
            "--model", "model",
            "--eval-data", "dev.jsonl",
            "--run-dir", "run",
            "--run-role", "sft",
            "--eval-batch-size", "0",
            "--execute",
        ])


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


def test_generate_eval_batches_with_left_padding_and_independent_eos(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import torch as real_torch

    prompt_ids = {
        "a": [1, 2],
        "bb": [3, 4, 5],
        "ccc": [6, 7, 8, 9],
    }
    monkeypatch.setattr(
        RUNNER.p3,
        "tokenizer_ids",
        lambda _tokenizer, messages, **_kwargs: prompt_ids[messages[-1]["content"]],
    )
    monkeypatch.setattr(
        RUNNER.p3,
        "cuda_memory",
        lambda _torch: {"peak_allocated": 123, "peak_reserved": 456},
    )

    class FakeCuda:
        @staticmethod
        def is_available() -> bool:
            return False

    fake_torch = SimpleNamespace(
        tensor=real_torch.tensor,
        manual_seed=real_torch.manual_seed,
        long=real_torch.long,
        inference_mode=real_torch.inference_mode,
        cuda=FakeCuda(),
    )

    class FakeTokenizer:
        eos_token_id = 99

        def apply_chat_template(self, messages, *, tokenize, add_generation_prompt):
            assert tokenize is False
            assert add_generation_prompt is True
            return f"<|im_start|>user\n{messages[-1]['content']}<|im_end|>\n<|im_start|>assistant\n<think>\n"

        def decode(self, token_ids, *, skip_special_tokens):
            assert skip_special_tokens is True
            return " ".join(str(token_id) for token_id in token_ids if token_id != 99)

    class FakeModel:
        generation_config = SimpleNamespace(eos_token_id=99)

        def eval(self):
            return self

        def parameters(self):
            yield real_torch.tensor(0)

        def generate(self, *, input_ids, attention_mask, max_new_tokens, **kwargs):
            assert input_ids.tolist() == [
                [99, 99, 1, 2],
                [99, 3, 4, 5],
                [6, 7, 8, 9],
            ]
            assert attention_mask.tolist() == [
                [0, 0, 1, 1],
                [0, 1, 1, 1],
                [1, 1, 1, 1],
            ]
            assert max_new_tokens == 4
            assert kwargs["pad_token_id"] == 99
            assert kwargs["do_sample"] is False
            assert "temperature" not in kwargs
            assert "top_p" not in kwargs
            completions = real_torch.tensor([
                [10, 99, 99, 99],
                [11, 12, 99, 99],
                [13, 14, 15, 16],
            ])
            return real_torch.cat((input_ids, completions), dim=1)

    rows = [
        {"task_id": task_id, "messages": [{"role": "user", "content": task_id}]}
        for task_id in ("a", "bb", "ccc")
    ]
    args = SimpleNamespace(
        eval_max_seq_length=8,
        eval_max_new_tokens=4,
        eval_batch_size=3,
    )
    report = RUNNER.generate_eval(
        FakeModel(),
        FakeTokenizer(),
        rows,
        args,
        tmp_path,
        fake_torch,
        output_name="batch.jsonl",
    )

    assert report["requested_inference_batch_size"] == 3
    assert report["effective_inference_batch_size"] == 3
    assert report["inference_concurrency"] == 3
    assert report["quality_comparison_authorized"] is False
    assert report["quality_equivalence_status"] == "unverified_for_batched_generation"
    assert report["padding_side"] == "left"
    assert report["generation_limit_hits"] == 1
    assert [item["completion_tokens"] for item in report["results"]] == [2, 3, 4]
    assert [item["eos_token_found"] for item in report["results"]] == [True, True, False]
    assert report["batches"][0]["task_ids"] == ["a", "bb", "ccc"]
    assert report["batches"][0]["memory"]["peak_reserved"] == 456


@pytest.mark.parametrize("case_names", [("sample", "other"), ("other", "sample"), ("sample",)])
def test_generate_eval_transmits_explicit_sampling_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    case_names: tuple[str, ...],
) -> None:
    import torch as real_torch

    seeds = []
    monkeypatch.setattr(RUNNER, "set_seed", lambda seed, _torch: seeds.append(seed))

    monkeypatch.setattr(RUNNER.p3, "tokenizer_ids", lambda *_args, **_kwargs: [1, 2])
    monkeypatch.setattr(
        RUNNER.p3,
        "cuda_memory",
        lambda _torch: {"peak_allocated": 123, "peak_reserved": 456},
    )

    class FakeCuda:
        @staticmethod
        def is_available() -> bool:
            return False

    fake_torch = SimpleNamespace(
        tensor=real_torch.tensor,
        manual_seed=real_torch.manual_seed,
        long=real_torch.long,
        inference_mode=real_torch.inference_mode,
        cuda=FakeCuda(),
    )

    class FakeTokenizer:
        eos_token_id = 99

        def apply_chat_template(self, messages, *, tokenize, add_generation_prompt):
            assert tokenize is False
            assert add_generation_prompt is True
            return "<|im_start|>assistant\n<think>\n"

        def decode(self, token_ids, *, skip_special_tokens):
            assert skip_special_tokens is True
            return "完成"

    class FakeModel:
        generation_config = SimpleNamespace(eos_token_id=99)

        def __init__(self):
            self.generate_kwargs = None

        def eval(self):
            return self

        def parameters(self):
            yield real_torch.tensor(0)

        def generate(self, **kwargs):
            self.generate_kwargs = kwargs
            assert kwargs["do_sample"] is True
            assert kwargs["temperature"] == 0.6
            assert kwargs["top_p"] == 0.95
            assert kwargs["top_k"] == 40
            assert kwargs["min_p"] == 0.05
            assert kwargs["repetition_penalty"] == 1.0
            completion = real_torch.tensor([[99]])
            return real_torch.cat((kwargs["input_ids"], completion), dim=1)

    model = FakeModel()
    report = RUNNER.generate_eval(
        model,
        FakeTokenizer(),
        [{"task_id": name, "messages": [{"role": "user", "content": "请求"}]} for name in case_names],
        SimpleNamespace(
            eval_max_seq_length=8,
            eval_max_new_tokens=4,
            eval_batch_size=1,
            temperature=0.6,
            top_p=0.95,
        ),
        tmp_path,
        fake_torch,
        output_name="sampling.jsonl",
    )
    assert seeds == [RUNNER.derive_seed({"task_id": name}, 3407) for name in case_names]

    assert model.generate_kwargs is not None
    assert report["sampling"] == {
        "temperature": 0.6,
        "top_p": 0.95,
        "do_sample": True,
        "mode": "sampling",
    }
