"""P3 资格报告的纯函数回归测试，不加载模型也不使用 CUDA。"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace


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
