"""P3 资格报告的纯函数回归测试，不加载模型也不使用 CUDA。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = ROOT / "sft-data-gen" / "p3_training_smoke.py"
SPEC = importlib.util.spec_from_file_location("sparkpen_p3_training_smoke", SCRIPT_PATH)
assert SPEC and SPEC.loader
P3 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P3)


def _base_report(status: str) -> dict:
    return {
        "status": status,
        "qualification_id": "p2_script_001",
        "full_tokens": 6638,
        "max_seq_length": 16384,
        "gradient_checkpointing": {
            "effective_mode": "standard",
            "smart_gradient_offload_active": False,
        },
        "config": {
            "full_lifecycle": True,
            "truncation": "forbidden",
        },
        "template_audit": {
            "truncation": "none",
            "fits_max_seq_length": True,
            "full_sample_lengths_are_not_silently_truncated": True,
        },
        "adapter_save": {"status": "PASS"},
        "reload": {"status": "PASS"},
        "merge": {"status": "PASS"},
    }


def test_oom_qualification_is_not_rendered_as_pass(tmp_path: Path) -> None:
    report = _base_report("OOM")
    report["qualification_id"] = "p2_novel_008"
    report["full_tokens"] = 14710
    report["error"] = {
        "type": "CUDAOutOfMemoryError",
        "message": "CUDA out of memory",
    }

    P3.write_qualification_decision(tmp_path, report)
    text = (tmp_path / "qualification_report.md").read_text(encoding="utf-8")

    assert "状态：**OOM**" in text
    assert "状态：**PASS**" not in text
    assert "资源边界" in text
    assert "静默截断" in text
    assert "截断：是" not in text
    assert text.count("checkpoint：**standard**") == 1


def test_full_lifecycle_report_keeps_all_gate_fields(tmp_path: Path) -> None:
    report = _base_report("PASS")

    P3.write_qualification_decision(tmp_path, report)
    text = (tmp_path / "qualification_report.md").read_text(encoding="utf-8")

    assert "状态：**PASS**" in text
    assert "保存：**PASS**；重载：**PASS**；合并：**PASS**" in text
    assert "checkpoint：**standard**；smart gradient offload：**False**" in text
    assert text.count("checkpoint：**standard**") == 1


def test_data_audit_subprocess_receives_explicit_label_recipe(tmp_path: Path, monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(P3.subprocess, "run", fake_run)
    result = P3.run_data_audit(
        tmp_path / "data.jsonl",
        tmp_path / "commissions.jsonl",
        tmp_path / "run",
        label_recipe="final_only_v1",
    )

    assert result["status"] == "PASS"
    assert result["label_recipe"] == "final_only_v1"
    assert "--label-recipe" in captured["command"]
    assert captured["command"][captured["command"].index("--label-recipe") + 1] == "final_only_v1"


def test_reload_merge_child_commands_preserve_label_recipe(tmp_path: Path, monkeypatch) -> None:
    captured: list[list[str]] = []

    def fake_run(command, **kwargs):
        captured.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(P3.subprocess, "run", fake_run)
    P3.run_child(
        "--reload-only",
        tmp_path / "model",
        tmp_path / "adapter",
        tmp_path / "run",
        2048,
        label_recipe="final_only_v1",
    )

    assert len(captured) == 1
    command = captured[0]
    assert command[command.index("--label-recipe") + 1] == "final_only_v1"


def _sample_row(sample_id: str) -> dict:
    return {
        "id": sample_id,
        "workspace_mode": "novel",
        "messages": [
            {"role": "system", "content": "只输出成品。"},
            {"role": "user", "content": "写一个短片段。"},
            {"role": "assistant", "content": "成品正文。"},
        ],
        "length_spec": {"tier": "standard", "actual": 5},
        "provenance": {"source_kind": "test"},
    }


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")


def test_explicit_sample_id_requires_unique_data_and_commission_matches(tmp_path: Path) -> None:
    data = tmp_path / "data.jsonl"
    commissions = tmp_path / "commissions.jsonl"
    _write_jsonl(data, [_sample_row("custom_001")])
    _write_jsonl(
        commissions,
        [{"id": "custom_001", "target_chars": 5, "mode": "novel", "length_tier": "standard"}],
    )

    isolated_path, rows, manifest = P3.isolate_samples(
        data,
        tmp_path / "run",
        commissions_path=commissions,
        sample_id="custom_001",
    )

    assert isolated_path.is_file()
    assert [row["id"] for row in rows] == ["custom_001"]
    assert manifest["selection_policy"].startswith("explicit_single_sample_id")
    assert manifest["selected_ids"] == ["custom_001"]
    assert manifest["commission"]["id"] == "custom_001"


@pytest.mark.parametrize("duplicate_source", ["data", "commission"])
def test_explicit_sample_id_rejects_duplicate_rows(tmp_path: Path, duplicate_source: str) -> None:
    data = tmp_path / "data.jsonl"
    commissions = tmp_path / "commissions.jsonl"
    data_rows = [_sample_row("custom_001")]
    commission_rows = [{"id": "custom_001", "target_chars": 5}]
    if duplicate_source == "data":
        data_rows.append(_sample_row("custom_001"))
    else:
        commission_rows.append({"id": "custom_001", "target_chars": 5})
    _write_jsonl(data, data_rows)
    _write_jsonl(commissions, commission_rows)

    with pytest.raises(ValueError, match="必须唯一匹配"):
        P3.isolate_samples(
            data,
            tmp_path / "run",
            commissions_path=commissions,
            sample_id="custom_001",
        )


def test_explicit_sample_id_rejects_missing_commission(tmp_path: Path) -> None:
    data = tmp_path / "data.jsonl"
    commissions = tmp_path / "commissions.jsonl"
    _write_jsonl(data, [_sample_row("custom_001")])
    _write_jsonl(commissions, [])

    with pytest.raises(ValueError, match="commission"):
        P3.isolate_samples(
            data,
            tmp_path / "run",
            commissions_path=commissions,
            sample_id="custom_001",
        )


def test_default_sample_selection_keeps_fixed_eight_ids(tmp_path: Path) -> None:
    data = tmp_path / "data.jsonl"
    rows = [_sample_row(sample_id) for sample_id in P3.SMOKE_IDS]
    _write_jsonl(data, rows)

    _, selected, manifest = P3.isolate_samples(data, tmp_path / "run")

    assert [row["id"] for row in selected] == P3.SMOKE_IDS
    assert manifest["selection_policy"].startswith("fixed_balanced_8")
    assert manifest["commission_source"] is None


def test_qualification_only_requires_explicit_sample_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        P3.sys,
        "argv",
        ["p3_training_smoke.py", "--qualification-only", "--run-dir", "run"],
    )

    with pytest.raises(SystemExit) as exc_info:
        P3.parse_args()

    assert exc_info.value.code == 2


def test_sample_id_alias_is_normalized_and_conflicts_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        P3.sys,
        "argv",
        ["p3_training_smoke.py", "--qualification-only", "--run-dir", "run", "--qualification-id", "custom_001"],
    )
    args = P3.parse_args()
    assert args.sample_id == "custom_001"
    assert args.qualification_id == "custom_001"

    monkeypatch.setattr(
        P3.sys,
        "argv",
        [
            "p3_training_smoke.py",
            "--sample-id",
            "custom_001",
            "--qualification-id",
            "custom_002",
        ],
    )
    with pytest.raises(SystemExit) as exc_info:
        P3.parse_args()
    assert exc_info.value.code == 2


def _main_args(run_dir: Path) -> SimpleNamespace:
    return SimpleNamespace(
        run_dir=run_dir,
        label_recipe="legacy",
        model=Path("model"),
        data=Path("data.jsonl"),
        commissions=Path("commissions.jsonl"),
        sample_id=None,
        max_seq_length=2048,
    )


def _stub_main_prerequisites(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(P3, "import_runtime", lambda: {"cuda": {"available": True}})
    monkeypatch.setattr(
        P3,
        "checkpoint_manifest",
        lambda _path: {"required_missing": [], "model_type": "qwen3_5"},
    )
    monkeypatch.setattr(
        P3,
        "isolate_samples",
        lambda _data, run_dir, **_kwargs: (
            run_dir / "data" / "selected.jsonl",
            [_sample_row("p2_novel_001")],
            {"selected_ids": ["p2_novel_001"]},
        ),
    )


def test_main_data_audit_failure_is_fail_closed_and_writes_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_main_prerequisites(monkeypatch)
    monkeypatch.setattr(
        P3,
        "run_data_audit",
        lambda *_args, **_kwargs: {"status": "FAIL", "returncode": 1},
    )
    monkeypatch.setattr(P3, "load_model", lambda *_args, **_kwargs: pytest.fail("审计失败时不得加载模型"))
    monkeypatch.setattr(P3, "run_probe_step", lambda *_args, **_kwargs: pytest.fail("审计失败时不得执行 probe"))

    run_dir = tmp_path / "audit-fail"
    assert P3.main(_main_args(run_dir)) == 1
    artifacts = json.loads((run_dir / "artifacts.json").read_text(encoding="utf-8"))
    assert artifacts["gates"]["3 数据 schema 与确定性审计"] == "FAIL"
    assert artifacts["gates"]["4 chat template、mask 与 token budget"] == "NOT_RUN"
    assert (run_dir / "config.json").is_file()
    assert (run_dir / "decision.md").is_file()
    assert (run_dir / "lifecycle_report.md").is_file()


def test_main_template_failure_is_fail_closed_before_model_or_probe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    transformers = pytest.importorskip("transformers")
    _stub_main_prerequisites(monkeypatch)
    monkeypatch.setattr(
        P3,
        "run_data_audit",
        lambda *_args, **_kwargs: {"status": "PASS", "returncode": 0},
    )
    monkeypatch.setattr(
        transformers.AutoProcessor,
        "from_pretrained",
        lambda *_args, **_kwargs: SimpleNamespace(tokenizer=object()),
    )
    monkeypatch.setattr(
        P3,
        "template_audit",
        lambda *_args, **_kwargs: {"status": "FAIL", "failures": ["synthetic failure"]},
    )
    monkeypatch.setattr(P3, "load_model", lambda *_args, **_kwargs: pytest.fail("模板失败时不得加载模型"))
    monkeypatch.setattr(P3, "run_probe_step", lambda *_args, **_kwargs: pytest.fail("模板失败时不得执行 probe"))

    run_dir = tmp_path / "template-fail"
    assert P3.main(_main_args(run_dir)) == 1
    artifacts = json.loads((run_dir / "artifacts.json").read_text(encoding="utf-8"))
    assert artifacts["gates"]["3 数据 schema 与确定性审计"] == "PASS"
    assert artifacts["gates"]["4 chat template、mask 与 token budget"] == "FAIL"
    assert artifacts["gates"]["5 模型加载与设备映射"] == "NOT_RUN"
    assert artifacts["gates"]["7 forward、loss、backward 与 optimizer step"] == "NOT_RUN"
    assert artifacts["template_audit"]["failures"] == ["synthetic failure"]
    assert (run_dir / "length_feasibility.json").is_file()
    assert (run_dir / "decision.md").is_file()
