"""SparkArc Scriptwriter 上下文的只读适配器。

本模块只负责把 SparkPen 种子投影成临时的 SparkArc 项目，并调用真实的
Scriptwriter 公共上下文构建器。它不复制上下文拼装逻辑，也不把 oracle、Muse
或 Critic 内容放入作者输入。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


MODULE_DIR = Path(__file__).resolve().parent
PEN_ROOT = MODULE_DIR.parent
DEFAULT_TEMP_ROOT = PEN_ROOT / ".tmp" / "sparkarc-context-adapter"
SCRIPTWRITER_INPUT_SCHEMA = "sparkarc-scriptwriter-input-v1"


def find_sparkarc_root(explicit: Path | None = None) -> Path:
    """通过真相源文件存在性定位 SparkArc 根目录。"""
    candidates = []
    if explicit is not None:
        candidates.append(Path(explicit).resolve())
    candidates.extend([PEN_ROOT.resolve(), *PEN_ROOT.resolve().parents])
    for candidate in candidates:
        if (
            (candidate / "server" / "agents" / "project_context.py").is_file()
            and (candidate / "server" / "agents" / "routes" / "production.py").is_file()
            and (candidate / "server" / "core" / "utils.py").is_file()
        ):
            return candidate
    raise FileNotFoundError("无法定位 SPARKARC_ROOT：缺少真实上下文构建器真相源")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _sha256_text(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _author_input_digest(value: dict[str, Any]) -> str:
    # JSON落盘会把数字角色key变成字符串；先归一化后再计算可读回的身份。
    return _sha256_text(json.loads(json.dumps(value, ensure_ascii=False)))


def capture_specialized_messages(author_input: dict[str, Any]) -> dict[str, Any]:
    """运行真实写作入口到invoke边界，用本地替身捕获消息，不创建真实LLM。"""
    from agents.agent_scriptwriter import ScriptwriterAgent
    from agents.project_context import build_story_tags_hint
    from core.request_context import get_current_project_name

    if get_current_project_name():
        raise ValueError("离线消息捕获不能继承生产项目请求上下文")

    class Captured(RuntimeError):
        pass

    class CaptureClient:
        model_name = "Qwopus3.5-9B-v3"
        max_context_tokens = 65536
        max_output_tokens = 12288

        def __init__(self):
            self.messages = []

        def invoke(self, messages):
            self.messages = messages
            raise Captured("消息已捕获，禁止发出模型请求")

    client = CaptureClient()
    agent = object.__new__(ScriptwriterAgent)
    agent.agent_id = "agent_scriptwriter"
    agent.user_id = "sparkpen_context"
    agent.llm = client
    try:
        agent.write_script(
            **{key: str(author_input.get(key) or "") for key in
               ("context", "worldview", "roles", "full_outline", "narrative_memory", "guidance")},
            segment_count=None, style_profile=None, feedback="",
            chr_map=_jsonable_chr_map(author_input.get("chr_map")),
            export_format="novel" if author_input["workspace_mode"] == "novel" else "arc",
            story_tags=build_story_tags_hint(author_input["story_tags"]),
        )
    except RuntimeError as exc:
        if not isinstance(exc.__cause__ or exc.__context__, Captured):
            raise
    if not client.messages:
        raise ValueError("真实写作入口未抵达捕获边界")
    role_map = {"system": "system", "human": "user"}
    messages = [{"role": role_map[m.type], "content": m.content} for m in client.messages]
    if [m["role"] for m in messages] != ["system", "user"]:
        raise ValueError("真实专有入口不是两消息布局")
    # 任何预算裁剪都必须显式暴露，不能把裁掉的事实交给文学教师猜补。
    for field in ("worldview", "roles", "full_outline", "narrative_memory", "context", "guidance"):
        text = str(author_input.get(field) or "")
        expected = agent._clean_model_visible_arc_text(text) if field not in {"worldview", "roles"} else text
        if expected.strip() and expected.strip() not in messages[1]["content"]:
            raise ValueError(f"真实输入预算或清洗未完整保留字段：{field}")
    producer_path = find_sparkarc_root() / "server/agents/agent_scriptwriter.py"
    return {"profile": "sparkarc-specialized-capture-v1", "messages": messages,
            "messages_sha256": _sha256_text(messages), "author_input_sha256": _author_input_digest(author_input),
            "producer": "ScriptwriterAgent.write_script -> _build_write_messages -> local invoke capture",
            "producer_source": str(producer_path),
            "producer_source_sha256": hashlib.sha256(producer_path.read_bytes()).hexdigest(),
            "context_window": 65536, "output_reserve": 12288, "model_called": False,
            "agent_constructor_called": False, "visual_profile": "default_disabled", "input_truncated": False}


def frozen_specialized_messages(task: dict[str, Any], frozen_row: dict[str, Any]) -> list[dict[str, Any]]:
    """新批次复用捕获消息；未携带新字段的历史输入保持旧渲染路径。"""
    captured = frozen_row.get("model_input")
    if captured is None:
        from sparkbench.prompts import build_messages
        return build_messages(task)
    if (captured.get("profile") != "sparkarc-specialized-capture-v1"
            or captured.get("author_input_sha256") != _author_input_digest(frozen_row["author_input"])
            or captured.get("messages_sha256") != _sha256_text(captured.get("messages"))
            or captured.get("input_truncated") is not False
            or captured.get("model_called") is not False):
        raise ValueError("冻结的真实专有消息身份不符，禁止回退旧镜像")
    messages = captured["messages"]
    if [m.get("role") for m in messages] != ["system", "user"]:
        raise ValueError("冻结专有消息角色不符")
    return [dict(message) for message in messages]


def _safe_project_name(seed_dir: Path) -> str:
    """项目名只用于临时目录，优先使用种子元数据，禁止路径字符。"""
    seed_context_path = seed_dir / "seed_context.json"
    if seed_context_path.is_file():
        raw = read_json(seed_context_path)
        candidate = str(raw.get("project_name") or "").strip()
    else:
        candidate = ""
    if not candidate:
        candidate = seed_dir.name
    if not candidate or candidate in {".", ".."} or any(char in candidate for char in "/\\\x00"):
        raise ValueError(f"种子项目名非法：{candidate!r}")
    return candidate


def _canonicalize_character_records(
    raw: Any,
    *,
    source: Path,
) -> tuple[dict[int, dict[str, str]], dict[int, str]]:
    """把角色记录转换成数字 ID，并返回记录和 ID 到姓名的映射。"""
    if not isinstance(raw, dict):
        raise ValueError(f"角色文件顶层必须是 JSON 对象：{source}")

    records: dict[int, dict[str, str]] = {}
    name_to_id: dict[str, int] = {}
    pending: list[tuple[str, dict[str, str]]] = []
    for raw_key, raw_record in raw.items():
        if not isinstance(raw_record, dict):
            raise ValueError(f"角色记录必须是 JSON 对象：{raw_key}")
        name = str(raw_record.get("name") or "").strip()
        if not name:
            raise ValueError(f"角色缺少姓名：{raw_key}")
        record = {"name": name, "content": str(raw_record.get("content") or "")}
        try:
            character_id = int(str(raw_key).strip())
        except (TypeError, ValueError):
            pending.append((name, record))
            continue
        if character_id in records:
            raise ValueError(f"角色 ID 重复：{character_id}")
        records[character_id] = record
        if name in name_to_id:
            raise ValueError(f"角色姓名重复，无法建立唯一 canonical ID：{name}")
        name_to_id.setdefault(name, character_id)

    next_id = max((value for value in records if value >= 0), default=-1) + 1
    for name, record in pending:
        if name in name_to_id:
            raise ValueError(f"角色姓名重复，无法建立唯一 canonical ID：{name}")
        while next_id in records:
            next_id += 1
        records[next_id] = record
        name_to_id[name] = next_id
        next_id += 1

    return records, {
        character_id: str(record.get("name") or "")
        for character_id, record in sorted(records.items())
    }


def _canonicalize_character_store(project_root: Path) -> dict[int, str]:
    """将旧的姓名 key 角色文件转换为真实角色仓库的数字 ID key。"""
    path = project_root / "chr" / "characters.json"
    records, chr_map = _canonicalize_character_records(read_json(path), source=path)

    ordered = {str(character_id): records[character_id] for character_id in sorted(records)}
    _write_json(path, ordered)
    return chr_map


def write_canonical_character_projection(source: Path, destination: Path) -> dict[int, str]:
    """把种子角色仓库投影为真实角色仓库使用的数字 ID JSON。"""
    records, chr_map = _canonicalize_character_records(read_json(Path(source)), source=Path(source))

    normalized = {str(character_id): records[character_id] for character_id in sorted(records)}
    _write_json(destination, normalized)
    return chr_map


def write_canonical_relations_projection(
    source: Path,
    destination: Path,
    chr_map: dict[int, str],
) -> None:
    """把关系文件中的姓名引用投影为 canonical 角色 ID。"""
    if not Path(source).is_file():
        _write_json(destination, [])
        return
    raw = read_json(Path(source))
    if not isinstance(raw, list):
        raise ValueError(f"角色关系文件必须是 JSON 数组：{source}")
    name_to_id = {name: str(character_id) for character_id, name in chr_map.items() if name}
    canonical: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        next_item = dict(item)
        for field in ("source", "target"):
            value = str(next_item.get(field) or "").strip()
            next_item[field] = value if value.lstrip("-").isdigit() else name_to_id.get(value, value)
        canonical.append(next_item)
    _write_json(destination, canonical)


def _canonicalize_relations(project_root: Path, chr_map: dict[int, str]) -> None:
    """将关系文件中的姓名引用转换成角色仓库 ID，保留真实关系文本。"""
    path = project_root / "character_relations.json"
    write_canonical_relations_projection(path, path, chr_map)


def copy_seed_to_isolated_project(
    seed_dir: Path,
    isolated_root: Path,
    *,
    user_id: str,
    project_name: str | None = None,
) -> tuple[Path, dict[int, str]]:
    """把种子复制到隔离 userdata 根，并完成角色 canonical 化。"""
    seed_dir = Path(seed_dir).resolve()
    isolated_root = Path(isolated_root).resolve()
    if not seed_dir.is_dir():
        raise FileNotFoundError(f"找不到项目种子目录：{seed_dir}")
    project_name = project_name or _safe_project_name(seed_dir)
    project_root = isolated_root / f"uid_sparkpen_context" / "projects" / project_name
    if project_root.exists():
        raise FileExistsError(f"临时项目目录已存在：{project_root}")
    project_root.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(seed_dir, project_root)
    chr_map = _canonicalize_character_store(project_root)
    _canonicalize_relations(project_root, chr_map)
    (project_root / "stories").mkdir(exist_ok=True)
    return project_root, chr_map


@contextmanager
def isolated_userdata_root(
    sparkarc_root: Path,
    seed_dir: Path,
    temp_root: Path,
    *,
    project_name: str | None = None,
) -> Iterator[dict[str, Any]]:
    """在临时项目上切换真实 USERDATA_ROOT，并无条件恢复全局值。"""
    server_dir = str(Path(sparkarc_root).resolve() / "server")
    if server_dir not in sys.path:
        sys.path.insert(0, server_dir)

    from core import utils as core_utils

    previous_root = core_utils.USERDATA_ROOT
    temp_root = Path(temp_root).resolve()
    temp_root.mkdir(parents=True, exist_ok=True)
    isolated_userdata = Path(tempfile.mkdtemp(prefix="userdata-", dir=temp_root))
    try:
        project_root, chr_map = copy_seed_to_isolated_project(
            seed_dir,
            isolated_userdata,
            user_id="sparkpen_context",
            project_name=project_name,
        )
        core_utils.USERDATA_ROOT = str(isolated_userdata)
        yield {
            "userdata_root": isolated_userdata,
            "project_root": project_root,
            "user_id": "sparkpen_context",
            "project_name": project_root.name,
            "chr_map_from_seed": chr_map,
        }
    finally:
        core_utils.USERDATA_ROOT = previous_root
        shutil.rmtree(isolated_userdata, ignore_errors=True)


def _story_unit_indices(commission: dict[str, Any]) -> tuple[int, int]:
    raw = str(commission.get("story_unit") or commission.get("id") or "")
    match = re.search(r"(?:unit|scene)[_-](\d+)[_-](\d+)", raw, flags=re.IGNORECASE)
    if match:
        return max(0, int(match.group(1)) - 1), max(0, int(match.group(2)) - 1)
    try:
        chapter_index = int(commission.get("chapter_index"))
    except (TypeError, ValueError):
        chapter_index = 0
    try:
        scene_index = int(commission.get("scene_index"))
    except (TypeError, ValueError):
        scene_index = 0
    return max(0, chapter_index), max(0, scene_index)


def build_task_guidance(commission: dict[str, Any]) -> str:
    """只构造当前任务的协议指导，不携带 oracle 或文学评审意见。"""
    target = commission.get("target_chars")
    return "\n".join(
        [
            "本轮只完成一个 story_unit，正文自然收束后停止，不写后续单元。",
            f"当前 story_unit：{commission.get('id', '')}；分组：{commission.get('chapter_name', '')}；"
            f"单元：{commission.get('scene_name', '')}。",
            f"目标约 {target} 个可见正文字符，这是软目标，不得注水或机械截断。",
        ]
    )


def _jsonable_chr_map(value: Any) -> dict[int, str]:
    if not isinstance(value, dict):
        return {}
    result: dict[int, str] = {}
    for raw_id, name in value.items():
        try:
            result[int(raw_id)] = str(name or "")
        except (TypeError, ValueError):
            continue
    return result


def _project_story_tags(get_project_story_tags: Any, user_id: str, project_name: str, commission: dict[str, Any]) -> dict[str, Any]:
    tags = dict(get_project_story_tags(user_id, project_name) or {})
    mode = str(commission.get("mode") or "script").strip().lower()
    if tags.get("workspace_mode") != mode:
        raise ValueError(
            f"项目模式与委任不一致：settings={tags.get('workspace_mode')!r} commission={mode!r}"
        )
    tags["scene_target_chars"] = int(commission["target_chars"])
    if commission.get("length_tier"):
        tags["scene_length_hint"] = str(commission["length_tier"])
    return tags


def build_scriptwriter_input(
    seed_dir: Path,
    commission: dict[str, Any],
    *,
    sparkarc_root: Path | None = None,
    temp_root: Path = DEFAULT_TEMP_ROOT,
    request_context: str = "",
) -> dict[str, Any]:
    """调用真实两个公共构建器，返回冻结的作者输入投影。"""
    sparkarc_root = find_sparkarc_root(sparkarc_root)
    seed_dir = Path(seed_dir).resolve()
    project_name = _safe_project_name(seed_dir)
    chapter_index, scene_index = _story_unit_indices(commission)
    task_guidance = build_task_guidance(commission)

    server_dir = str(sparkarc_root / "server")
    if server_dir not in sys.path:
        sys.path.insert(0, server_dir)
    from agents.agent_style.utils import format_style_profile_for_prompt
    from agents.project_context import build_scriptwriter_context
    from agents.routes.production import build_scriptwriter_context_pack
    from core.project_settings import get_project_story_tags

    with isolated_userdata_root(
        sparkarc_root,
        seed_dir,
        temp_root,
        project_name=project_name,
    ) as isolated:
        user_id = isolated["user_id"]
        real_project_name = isolated["project_name"]
        common_context = build_scriptwriter_context(
            user_id,
            real_project_name,
            current_chapter_index=chapter_index,
            current_scene_index=scene_index,
            scene_guidance=task_guidance,
        )
        context_pack = build_scriptwriter_context_pack(
            user_id=user_id,
            project_name=real_project_name,
            operation="continue",
            scene_name=str(commission.get("scene_name") or ""),
            guidance=task_guidance,
            context=request_context,
        )
        story_tags = _project_story_tags(
            get_project_story_tags,
            user_id,
            real_project_name,
            commission,
        )
        chr_map = _jsonable_chr_map(context_pack.get("chr_map") or common_context.get("chr_map"))
        author_input = {
            "schema_version": SCRIPTWRITER_INPUT_SCHEMA,
            "project_seed_id": str(commission.get("project_seed_id") or seed_dir.name),
            "commission_id": str(commission.get("id") or ""),
            "project_name": project_name,
            "workspace_mode": str(commission.get("mode") or "script"),
            "story_tags": story_tags,
            "worldview": str(context_pack.get("worldview") or common_context.get("worldview") or ""),
            "roles": str(context_pack.get("roles") or common_context.get("roles") or ""),
            "chr_map": chr_map,
            "full_outline": str(context_pack.get("full_outline") or common_context.get("full_outline") or ""),
            "narrative_memory": str(
                context_pack.get("narrative_memory")
                or common_context.get("narrative_memory")
                or ""
            ),
            # 手动生产入口的动态上下文以真实 pack 为准；无 stories 时保留其原样结果。
            "context": str(context_pack.get("context") or ""),
            "guidance": str(context_pack.get("guidance") or task_guidance),
            "outline_scene_contract": context_pack.get("outline_scene_contract") or {},
            "style_profile": format_style_profile_for_prompt(None),
            "feedback": None,
            "active_inspiration_id": None,
        }
        trace = {
            "real_calls": [
                "agents.project_context.build_scriptwriter_context",
                "agents.routes.production.build_scriptwriter_context_pack",
                "agents.agent_style.utils.format_style_profile_for_prompt(None)",
            ],
            "indices": {
                "current_chapter_index": chapter_index,
                "current_scene_index": scene_index,
            },
            "common_context_keys": sorted(common_context.keys()),
            "context_pack_keys": sorted(context_pack.keys()),
            "author_fields": sorted(author_input.keys()),
            "field_sha256": {
                field: _sha256_text(author_input.get(field))
                for field in (
                    "worldview",
                    "roles",
                    "chr_map",
                    "full_outline",
                    "narrative_memory",
                    "context",
                    "guidance",
                    "outline_scene_contract",
                    "style_profile",
                    "story_tags",
                )
            },
            "lengths": {
                field: len(str(author_input.get(field) or ""))
                for field in (
                    "worldview",
                    "roles",
                    "full_outline",
                    "narrative_memory",
                    "context",
                    "guidance",
                    "style_profile",
                )
            },
            "context_builder_context_sha256": _sha256_text(common_context.get("context")),
            "context_pack_context_sha256": _sha256_text(context_pack.get("context")),
            "request_context_sha256": _sha256_text(request_context),
            "request_context_chars": len(request_context),
            "context_builder_context_equals_pack": common_context.get("context") == context_pack.get("context"),
            "canonical_chr_map": {str(key): value for key, value in sorted(chr_map.items())},
            "limitations": [
                "仅记录临时 USERDATA_ROOT 切换与输入投影，不构成操作系统级读取隔离。",
                "种子没有 stories 时，context 完全保留真实公共构建器返回值。",
                "feedback、Muse/inspiration 保持空态，oracle 不进入 author_input。",
            ],
        }
        return {
            "schema_version": SCRIPTWRITER_INPUT_SCHEMA,
            "project_seed_id": author_input["project_seed_id"],
            "commission_id": author_input["commission_id"],
            "author_input": author_input,
            "builder_trace": trace,
        }


def build_frozen_inputs(
    seed_dir: Path,
    commissions_path: Path,
    output_path: Path,
    *,
    sparkarc_root: Path | None = None,
    temp_root: Path = DEFAULT_TEMP_ROOT,
    capture_specialized: bool = False,
    request_context: str = "",
) -> list[dict[str, Any]]:
    """为一份委任清单生成独立命名的冻结作者输入 JSONL。"""
    commissions = read_jsonl(Path(commissions_path))
    if not commissions:
        raise ValueError("委任清单为空")
    if request_context and len(commissions) != 1:
        raise ValueError("显式现场前文只能绑定一条委任")
    project_ids = {str(row.get("project_seed_id") or "") for row in commissions}
    if len(project_ids) != 1 or "" in project_ids:
        raise ValueError("委任清单必须属于一个非空 project_seed_id")

    rows = [
        build_scriptwriter_input(
            seed_dir,
            commission,
            sparkarc_root=sparkarc_root,
            temp_root=temp_root,
            request_context=request_context,
        )
        for commission in commissions
    ]
    if capture_specialized:
        for row in rows:
            row["model_input"] = capture_specialized_messages(row["author_input"])
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )
    return rows


def load_frozen_inputs(path: Path) -> dict[str, dict[str, Any]]:
    """读取冻结输入，并按 commission_id 建立索引。"""
    rows = read_jsonl(Path(path))
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        commission_id = str(row.get("commission_id") or "")
        if not commission_id or commission_id in result:
            raise ValueError(f"冻结作者输入存在重复或空 commission_id：{commission_id!r}")
        if row.get("schema_version") != SCRIPTWRITER_INPUT_SCHEMA:
            raise ValueError(f"冻结作者输入版本不符：{path}")
        result[commission_id] = row
    return result


def _main() -> None:
    parser = argparse.ArgumentParser(description="调用真实 SparkArc 构建器生成冻结 Scriptwriter 输入")
    parser.add_argument("--seed-dir", type=Path, required=True)
    parser.add_argument("--commissions", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sparkarc-root", type=Path)
    parser.add_argument("--temp-root", type=Path, default=DEFAULT_TEMP_ROOT)
    parser.add_argument("--capture-specialized", action="store_true",
                        help="捕获真实写作入口消息；不构造或调用模型，历史默认不变")
    parser.add_argument("--request-context-file", type=Path,
                        help="本条委任实际已发生的现场前文文件；不从未来大纲伪造")
    parser.add_argument(
        "--canonical-characters-output",
        type=Path,
        help="可选：额外输出供只读输入视图使用的数字 ID 角色仓库",
    )
    parser.add_argument(
        "--canonical-relations-output",
        type=Path,
        help="可选：额外输出供只读输入视图使用的 canonical 关系文件",
    )
    args = parser.parse_args()
    rows = build_frozen_inputs(
        args.seed_dir,
        args.commissions,
        args.output,
        sparkarc_root=args.sparkarc_root,
        temp_root=args.temp_root,
        capture_specialized=args.capture_specialized,
        request_context=args.request_context_file.read_text(encoding="utf-8-sig") if args.request_context_file else "",
    )
    if args.canonical_characters_output:
        chr_map = write_canonical_character_projection(
            Path(args.seed_dir) / "chr" / "characters.json",
            args.canonical_characters_output,
        )
        if args.canonical_relations_output:
            write_canonical_relations_projection(
                Path(args.seed_dir) / "character_relations.json",
                args.canonical_relations_output,
                chr_map,
            )
    elif args.canonical_relations_output:
        raise ValueError("--canonical-relations-output 必须与 --canonical-characters-output 一起使用")
    print(f"真实 Scriptwriter 输入已生成：{args.output}")
    print(f"记录数量：{len(rows)}；schema={SCRIPTWRITER_INPUT_SCHEMA}")


if __name__ == "__main__":
    _main()
