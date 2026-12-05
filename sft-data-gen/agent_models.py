"""读取仓库根目录 agent-models.json 的唯一模型角色配置模块。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PEN_ROOT = Path(__file__).resolve().parent.parent
AGENT_MODELS_PATH = PEN_ROOT / "agent-models.json"
VALID_ROLES = ("main_agent", "subagent", "literary_agent")


def load_agent_models(path: Path | None = None) -> dict[str, Any]:
    """加载并校验根目录 agent-models.json。"""
    config_path = Path(path) if path is not None else AGENT_MODELS_PATH
    if not config_path.is_file():
        raise FileNotFoundError(f"找不到模型角色真相源配置文件：{config_path}")
    data = json.loads(config_path.read_text(encoding="utf-8"))
    roles = data.get("roles")
    if not isinstance(roles, dict):
        raise ValueError(f"模型角色配置缺少 roles 对象：{config_path}")
    allowed_efforts = data.get("allowed_efforts")
    if not isinstance(allowed_efforts, list) or not allowed_efforts:
        raise ValueError(f"模型角色配置缺少 allowed_efforts 列表：{config_path}")
    for role in VALID_ROLES:
        entry = roles.get(role)
        if not isinstance(entry, dict):
            raise ValueError(f"模型角色配置缺少必需角色：{role}")
        for field in ("model_name", "effort", "cli_slug"):
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"角色 {role} 缺少有效字段 {field}")
        if entry["effort"] not in allowed_efforts:
            raise ValueError(
                f"角色 {role} 的 effort={entry['effort']!r} 不在 allowed_efforts={allowed_efforts!r} 中"
            )
    return data


def get_role_model(role: str, path: Path | None = None) -> dict[str, Any]:
    """返回指定角色的完整配置字典（副本）。"""
    if role not in VALID_ROLES:
        raise ValueError(f"未知模型角色：{role!r}，允许值为 {VALID_ROLES}")
    data = load_agent_models(path)
    return dict(data["roles"][role])


def get_literary_model_config(path: Path | None = None) -> tuple[str, str]:
    """返回文学模型（数据合成 Agent）的 (cli_slug, effort)。"""
    entry = get_role_model("literary_agent", path)
    return str(entry["cli_slug"]), str(entry["effort"])


def get_allowed_cli_slugs(path: Path | None = None) -> tuple[str, ...]:
    """返回所有已登记的 CLI slug（现行角色 + 历史复现兼容列表）。"""
    data = load_agent_models(path)
    ordered: list[str] = []
    for role in VALID_ROLES:
        slug = str(data["roles"][role]["cli_slug"])
        if slug not in ordered:
            ordered.append(slug)
    for slug in data.get("legacy_repro_cli_slugs") or []:
        text = str(slug).strip()
        if text and text not in ordered:
            ordered.append(text)
    return tuple(ordered)


def get_allowed_efforts(path: Path | None = None) -> tuple[str, ...]:
    """返回允许的 CLI reasoning effort 列表。"""
    data = load_agent_models(path)
    return tuple(str(item) for item in data["allowed_efforts"])
