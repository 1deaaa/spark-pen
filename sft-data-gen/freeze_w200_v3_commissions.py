"""从冻结的真实 SparkArc 大纲投影 v3 委任与机器事实 Oracle。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
PEN_ROOT = SCRIPT_DIR.parent
SPARKARC_ROOT = PEN_ROOT.parent
SERVER_DIR = SPARKARC_ROOT / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from agents.project_context import resolve_outline_scene_contract  # noqa: E402
from story.outline_parser import parse_outline_markup  # noqa: E402
from seed_parser_gate import validate_seed  # noqa: E402


# 研究决策为四个项目分别指定控制目标；不能按 workspace_mode 推导第四档。
# 前三档是所有项目共用的主档，第四档按项目 ID 显式冻结，避免新项目静默继承错误配额。
W200_V3_PROJECT_TARGETS: dict[str, dict[str, Any]] = {
    "w200_v3_daily_rel_001": {
        "workspace_mode": "novel",
        "target_chars": (1800, 2600, 3600, 600),
    },
    "w200_v3_fantasy_002": {
        "workspace_mode": "novel",
        "target_chars": (1800, 2600, 3600, 800),
    },
    "w200_v3_comedy_003": {
        "workspace_mode": "script",
        "target_chars": (1800, 2600, 3600, 1200),
    },
    "w200_v3_profession_004": {
        "workspace_mode": "script",
        "target_chars": (1800, 2600, 3600, 1600),
    },
}

W200_V3_WORKSPACE_MODES = tuple(
    sorted({str(config["workspace_mode"]) for config in W200_V3_PROJECT_TARGETS.values()})
)


def _normalize_project_config(project_config: Mapping[str, Any]) -> dict[str, Any]:
    """校验显式项目配置，拒绝目标缺失、推导和隐式默认值。"""

    if not isinstance(project_config, Mapping):
        raise ValueError("project_config 必须是对象")
    project_seed_id = str(project_config.get("project_seed_id") or "").strip()
    workspace_mode = str(project_config.get("workspace_mode") or "").strip()
    if not project_seed_id:
        raise ValueError("project_config 缺少 project_seed_id")
    if workspace_mode not in {"novel", "script"}:
        raise ValueError(f"project_config.workspace_mode 非法：{workspace_mode!r}")
    raw_targets = project_config.get("target_chars")
    if not isinstance(raw_targets, Sequence) or isinstance(raw_targets, (str, bytes)):
        raise ValueError("project_config 必须显式提供 target_chars 数组")
    if len(raw_targets) != 4:
        raise ValueError("project_config.target_chars 必须按 4 个 story_unit 显式提供")
    targets: list[int] = []
    for index, value in enumerate(raw_targets):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"project_config.target_chars[{index}] 必须是正整数")
        targets.append(int(value))
    return {
        "project_seed_id": project_seed_id,
        "workspace_mode": workspace_mode,
        "target_chars": tuple(targets),
    }


def _load_project_config(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"项目配置无法解析：{path}: {exc}") from exc
    return _normalize_project_config(value)


def _assert_seed_parser_gate(
    *,
    seed_dir: Path,
    project_seed_id: str,
    workspace_mode: str,
) -> None:
    """显式项目配置必须基于真实 SparkArc 种子解析通过后才能冻结。"""

    report = validate_seed(seed_dir.resolve(), project_seed_id, workspace_mode)
    if report.get("passed") is True:
        return
    codes = [str(item.get("code") or "unknown") for item in report.get("errors") or []]
    raise ValueError(
        "项目种子未通过 seed_parser_gate，拒绝冻结："
        f"{project_seed_id}; errors={codes}"
    )


def _targets_for_project(
    project_seed_id: str,
    workspace_mode: str,
    *,
    project_config: Mapping[str, Any] | None = None,
) -> tuple[int, ...]:
    """返回项目冻结目标；未知项目或模式不匹配时必须显式失败。"""
    config = (
        _normalize_project_config(project_config)
        if project_config is not None
        else W200_V3_PROJECT_TARGETS.get(str(project_seed_id))
    )
    if config is None:
        raise ValueError(f"未注册 W200 v3 项目目标：{project_seed_id}")
    configured_id = str(config.get("project_seed_id", project_seed_id))
    if configured_id != str(project_seed_id):
        raise ValueError(
            f"project_config.project_seed_id 不匹配：{configured_id} != {project_seed_id}"
        )
    expected_mode = str(config["workspace_mode"])
    if str(workspace_mode) != expected_mode:
        raise ValueError(
            f"W200 v3 项目模式不匹配：{project_seed_id} 需要 {expected_mode}，收到 {workspace_mode}"
        )
    targets = tuple(int(value) for value in config["target_chars"])
    if len(targets) != 4:
        raise ValueError(f"W200 v3 项目目标必须包含 4 档：{project_seed_id}")
    return targets


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON 顶层必须是对象：{path}")
    return value


def _project_character_names(seed_dir: Path) -> list[str]:
    """读取 SparkArc 角色仓库，返回 ARC 模型可见的项目角色正式名。"""
    characters = _read_json(seed_dir / "chr" / "characters.json")
    names: list[str] = []
    for record in characters.values():
        if not isinstance(record, dict):
            continue
        name = str(record.get("name") or "").strip()
        if name and name not in {"旁白", "?"} and name not in names:
            names.append(name)
    return names


def _split_facts(value: str) -> list[str]:
    text = str(value or "").strip()
    if not text:
        return []
    parts = [item.strip() for item in text.replace("；", "\n").replace(";", "\n").splitlines()]
    return [item for item in parts if item and item not in {"无", "暂无"}]


def _build_rows(
    *,
    project_seed_id: str,
    workspace_mode: str,
    outline_path: Path,
    project_config: Mapping[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    targets = _targets_for_project(
        project_seed_id,
        workspace_mode,
        project_config=project_config,
    )
    if project_config is not None:
        _assert_seed_parser_gate(
            seed_dir=outline_path.resolve().parent,
            project_seed_id=project_seed_id,
            workspace_mode=workspace_mode,
        )

    raw = outline_path.read_text(encoding="utf-8")
    project_speakers = _project_character_names(outline_path.resolve().parent)
    outline = parse_outline_markup(raw)
    nodes = outline.get("nodes") or []
    scenes: list[tuple[int, int, dict[str, Any], dict[str, Any]]] = []
    for chapter_index, chapter in enumerate(nodes):
        if not isinstance(chapter, dict):
            continue
        for scene_index, scene in enumerate(chapter.get("children") or []):
            if isinstance(scene, dict):
                scenes.append((chapter_index, scene_index, chapter, scene))
    if len(scenes) < 4:
        raise ValueError(f"冻结大纲可解析 story_unit 少于 4 个：{len(scenes)}")

    commissions: list[dict[str, Any]] = []
    oracles: list[dict[str, Any]] = []
    outline_sha256 = _sha256_file(outline_path)
    for ordinal, (chapter_index, scene_index, chapter, scene) in enumerate(scenes[:4]):
        contract = resolve_outline_scene_contract(
            outline,
            chapter_index=chapter_index,
            scene_index=scene_index,
        )
        if not contract:
            raise ValueError(f"无法解析当前大纲场景契约：{chapter_index}/{scene_index}")
        scene_name = str(contract.get("scene_title") or scene.get("name") or "").strip()
        chapter_name = str(contract.get("chapter_title") or chapter.get("name") or "").strip()
        if not scene_name or not chapter_name:
            raise ValueError(f"大纲单元缺少标题：{chapter_index}/{scene_index}")
        unit_id = f"unit_{chapter_index + 1:02d}_{scene_index + 1:02d}"
        sample_id = f"{project_seed_id}_u{ordinal + 1:02d}"
        # 控制档由显式目标决定；新批次可以把第四档设为 4800 等中长目标，
        # 不能仅按单元序号把它误标为 concise。
        tier = "concise" if targets[ordinal] < 1800 else "expanded"
        commission = {
            "id": sample_id,
            "project_seed_id": project_seed_id,
            "family": "specialized_story_unit_write",
            "mode": workspace_mode,
            "story_group_id": f"group_{chapter_index + 1:02d}",
            "story_unit": unit_id,
            "chapter_name": chapter_name,
            "scene_name": scene_name,
            "oracle_id": sample_id,
            "target_chars": targets[ordinal],
            "length_kind": "chars",
            "length_tier": tier,
            "variant": "v3",
            "must_stop_after_current_unit": True,
            "control_target": targets[ordinal] < 1800,
            "seed_outline_sha256": outline_sha256,
        }
        characters = [str(item).strip() for item in contract.get("characters") or [] if str(item).strip()]
        preserve = [
            f"当前单元为《{scene_name}》，属于《{chapter_name}>。".replace(">", "》"),
            f"当前单元目标：{contract.get('objective')}",
            f"当前单元转折：{contract.get('turn')}",
            f"当前单元后置状态：{contract.get('post_state')}",
        ]
        preserve = [item for item in preserve if not item.endswith("：") and str(item).strip()]
        forbidden = _split_facts(str(contract.get("forbidden_setup") or ""))
        knowledge_before = str(contract.get("knowledge_before") or "").strip()
        knowledge_after = str(contract.get("knowledge_after") or "").strip()
        boundary = {
            character: [
                f"单元开始时仅以大纲记录为准：{knowledge_before}" if knowledge_before else "单元开始时只使用输入中可观察事实",
                f"单元结束时允许到达：{knowledge_after}" if knowledge_after else "单元结束时只确认正文中可观察到的变化",
            ]
            for character in characters
        }
        oracle = {
            "id": sample_id,
            "source_oracle_id": project_seed_id,
            "source_kind": "deterministic_outline_projection",
            "source_outline_sha256": outline_sha256,
            "frozen_before_author": True,
            "must_preserve": preserve,
            "must_not_assert": forbidden,
            # ARC 说话人合法性取完整项目角色表；当前场景登场人物另作语义契约。
            "allowed_speakers": project_speakers if workspace_mode == "script" else [],
            "expected_scene_characters": characters,
            "expected_state_transitions": [
                {
                    "from": str(contract.get("pre_state") or "").strip(),
                    "to": str(contract.get("post_state") or "").strip(),
                }
            ],
            "knowledge_boundary": boundary,
            "story_unit_start_boundary": str(contract.get("pre_state") or "").strip(),
            "story_unit_end_boundary": str(contract.get("post_state") or "").strip(),
            "outline_scene_contract": contract,
        }
        commissions.append(commission)
        oracles.append(oracle)
    return commissions, oracles


def main() -> None:
    parser = argparse.ArgumentParser(description="从 v3 冻结种子生成委任和 Oracle")
    parser.add_argument("--seed-dir", type=Path, required=True)
    parser.add_argument("--project-seed-id", required=True)
    parser.add_argument("--workspace-mode", choices=W200_V3_WORKSPACE_MODES, required=True)
    parser.add_argument(
        "--project-config",
        type=Path,
        default=None,
        help="显式项目配置 JSON；提供后必须包含 project_seed_id、workspace_mode 和 4 个 target_chars，且会执行真实 seed_parser_gate。",
    )
    parser.add_argument("--commissions-output", type=Path, required=True)
    parser.add_argument("--oracle-output", type=Path, required=True)
    args = parser.parse_args()

    seed_dir = args.seed_dir.resolve()
    if not seed_dir.is_dir():
        raise FileNotFoundError(f"种子目录不存在：{seed_dir}")
    outline_path = seed_dir / "大纲.txt"
    if not outline_path.is_file():
        raise FileNotFoundError(f"缺少冻结大纲：{outline_path}")
    project_config = _load_project_config(args.project_config) if args.project_config else None
    if project_config is not None:
        if project_config["project_seed_id"] != args.project_seed_id:
            raise ValueError(
                "--project-seed-id 必须与 project_config.project_seed_id 一致"
            )
        if project_config["workspace_mode"] != args.workspace_mode:
            raise ValueError(
                "--workspace-mode 必须与 project_config.workspace_mode 一致"
            )
    commissions, oracles = _build_rows(
        project_seed_id=args.project_seed_id,
        workspace_mode=args.workspace_mode,
        outline_path=outline_path,
        project_config=project_config,
    )
    for path in (args.commissions_output, args.oracle_output):
        path = path.resolve()
        if path.exists():
            raise FileExistsError(f"输出必须全新且唯一：{path}")
        path.parent.mkdir(parents=True, exist_ok=True)
    args.commissions_output.resolve().write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in commissions) + "\n",
        encoding="utf-8",
    )
    args.oracle_output.resolve().write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in oracles) + "\n",
        encoding="utf-8",
    )
    print(f"已从真实大纲冻结委任：{args.commissions_output}；数量={len(commissions)}")
    print(f"已从真实大纲冻结 Oracle：{args.oracle_output}；数量={len(oracles)}")


if __name__ == "__main__":
    main()
