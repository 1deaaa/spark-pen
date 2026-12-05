"""验证 agent-models.json 单一真相源以及 Python/PowerShell 读取一致性。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

PEN_ROOT = Path(__file__).resolve().parents[2]
SFT_ROOT = PEN_ROOT / "sft-data-gen"
if str(SFT_ROOT) not in sys.path:
    sys.path.insert(0, str(SFT_ROOT))

import agent_models  # noqa: E402
import produce_context_sft  # noqa: E402


def test_agent_models_single_source_of_truth() -> None:
    cfg = agent_models.load_agent_models()
    assert cfg["schema_version"] == "sparkpen-agent-models-v1"

    main_role = agent_models.get_role_model("main_agent")
    sub_role = agent_models.get_role_model("subagent")
    lit_role = agent_models.get_role_model("literary_agent")

    assert main_role["model_name"] == "Gemini 4 Neon"
    assert main_role["effort"] == "high"

    assert sub_role["model_name"] == "Gemini 4 Hydrogen"
    assert sub_role["effort"] == "xhigh"

    assert lit_role["model_name"] == "Gemini 4 Hydrogen"
    assert lit_role["effort"] == "xhigh"

    slug, effort = agent_models.get_literary_model_config()
    assert (slug, effort) == (lit_role["cli_slug"], lit_role["effort"])
    assert (produce_context_sft.TEACHER, produce_context_sft.TEACHER_EFFORT) == (slug, effort)

    allowed = agent_models.get_allowed_cli_slugs()
    assert lit_role["cli_slug"] in allowed
    assert "gemini-3.8-flash-high" in allowed
    assert "gemini-3.7-flash-high" in allowed


def test_agent_models_powershell_helper_matches_python() -> None:
    ps_helper = SFT_ROOT / "agent-models.ps1"
    cmd = [
        "powershell.exe",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        f". '{ps_helper}'; Resolve-SparkPenLiteraryModel | ConvertTo-Json -Compress",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=True)
    resolved = json.loads(proc.stdout.strip())
    slug, effort = agent_models.get_literary_model_config()
    assert resolved["Model"] == slug
    assert resolved["Effort"] == effort
    assert Path(resolved["ConfigPath"]).resolve() == agent_models.AGENT_MODELS_PATH.resolve()


def test_agent_models_powershell_rejects_unregistered_model_and_effort() -> None:
    ps_helper = SFT_ROOT / "agent-models.ps1"
    bad_model = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            f". '{ps_helper}'; Resolve-SparkPenLiteraryModel -Model 'unregistered-model'",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert bad_model.returncode != 0

    bad_effort = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            f". '{ps_helper}'; Resolve-SparkPenLiteraryModel -Effort 'ultra-invalid'",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert bad_effort.returncode != 0


def test_agent_models_validation_rejects_invalid_config(tmp_path: Path) -> None:
    bad_cfg = tmp_path / "agent-models.json"
    bad_cfg.write_text(
        json.dumps(
            {
                "allowed_efforts": ["high"],
                "roles": {
                    "main_agent": {"model_name": "M", "effort": "xhigh", "cli_slug": "m"},
                    "subagent": {"model_name": "S", "effort": "high", "cli_slug": "s"},
                    "literary_agent": {"model_name": "L", "effort": "high", "cli_slug": "l"},
                },
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="allowed_efforts"):
        agent_models.load_agent_models(bad_cfg)
