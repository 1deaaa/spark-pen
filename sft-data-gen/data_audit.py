"""SparkPen 数据闸机：对装配后的 SFT JSONL 记录做零信任确定性审计。

守护对象：
- 一切以实测为准：正文字数由 count_story_body_chars（SparkArc 真相源）重算，
  与记录自报的 length_spec.actual / 回执 written_chars 不一致即判 metadata_fabricated。
- 正文/协议门禁复用 benchmark sparkbench v0.2 validators（含括号铁律）。
- 不过闸的记录不得进入文学评审与 accepted。

用法：
    python data_audit.py <records.jsonl> [--window 0.30] [-o verdicts.jsonl]
    python data_audit.py <records.jsonl> --min-chars 3000 --allow-over-target

退出码：全部通过 0；存在拒收 1（供管线 CI 使用）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_BENCH = Path(__file__).resolve().parent.parent / "benchmark"
sys.path.insert(0, str(_BENCH))

from sparkbench.contract import import_sparkarc_story_modules  # noqa: E402
from sparkbench.validators import (  # noqa: E402
    count_narrative_units,
    find_parenthetical_actions,
    find_markup_violations,
    strip_think,
)

import re  # noqa: E402

SFT_ROOT = Path(__file__).resolve().parent
if str(SFT_ROOT) not in sys.path:
    sys.path.insert(0, str(SFT_ROOT))

from final_only_labels import (  # noqa: E402
    FinalOnlyLabelError,
    validate_final_only_conception,
)
from length_policy import CONTEXT_SOFT, FROZEN_WINDOW, audit_length, load_context_soft_ids, validate_length_policy

_CONCEPTION_RE = re.compile(r"<conception>([\s\S]*?)</conception>")
_SCENE_TITLE_RE = re.compile(r"^#\s+.+$", re.MULTILINE)
_SPEAKER_RE = re.compile(r"^\[([^\]\r\n]+)\]\s*$", re.MULTILINE)
_ENGLISH_RATIO = re.compile(r"[A-Za-z]")
_CONTROL_TOKEN_RE = re.compile(
    r"<\|(?:im_start|im_end|endoftext|assistant|user|system|tool|"
    r"start_header_id|end_header_id|eot_id)\|>"
)
LABEL_RECIPES = ("legacy", "final_only_v1")


def _canonical_project_speakers(record: dict) -> set[str]:
    """从真实 Scriptwriter 上下文追踪中读取项目角色正式名。"""
    trace = ((record.get("assembly") or {}).get("context_trace") or {})
    chr_map = trace.get("canonical_chr_map")
    if isinstance(chr_map, dict):
        names = {
            str(value.get("name") if isinstance(value, dict) else value).strip()
            for value in chr_map.values()
        }
        return {name for name in names if name}
    # 旧记录没有上下文追踪时保留兼容；该字段在旧配方中代表可用说话人。
    return {
        str(name).strip()
        for name in ((record.get("oracle") or {}).get("allowed_speakers") or [])
        if str(name).strip()
    }


def validate_label_recipe(label_recipe: str) -> str:
    """只接受调用方显式选择的配方，不使用记录内的自报字段分流。"""
    normalized = str(label_recipe or "").strip()
    if normalized not in LABEL_RECIPES:
        raise ValueError(f"未知 label_recipe：{label_recipe!r}；可选值：{LABEL_RECIPES}")
    return normalized


def _validate_final_only_messages(record: dict, failures: list[str]) -> str:
    """校验 final_only_v1 的无工具三消息协议并返回最终 assistant 内容。"""
    messages = record.get("messages")
    if not isinstance(messages, list) or len(messages) != 3:
        failures.append("final_only_message_layout")
        return ""
    if record.get("tools"):
        failures.append("final_only_tools")
    roles = [message.get("role") if isinstance(message, dict) else None for message in messages]
    if roles != ["system", "user", "assistant"]:
        failures.append("final_only_message_roles")
    contents: list[str] = []
    for index, message in enumerate(messages):
        if not isinstance(message, dict):
            failures.append(f"final_only_message_{index}_invalid")
            continue
        extra = set(message) - {"role", "content"}
        if extra:
            failures.append(f"final_only_message_{index}_extra_fields")
        content = message.get("content")
        if not isinstance(content, str):
            failures.append(f"final_only_message_{index}_content_invalid")
            continue
        contents.append(content)
    if len(contents) != 3 or roles != ["system", "user", "assistant"]:
        return ""
    assistant = contents[2]
    if "<think>" in assistant or "</think>" in assistant:
        failures.append("think_forbidden")
    if _CONTROL_TOKEN_RE.search(assistant):
        failures.append("control_token_in_assistant")
    return assistant


def _iter_tool_calls(record: dict):
    for m in record.get("messages", []):
        if m.get("role") != "assistant":
            continue
        for c in m.get("tool_calls") or []:
            f = c.get("function", c) or {}
            raw = f.get("arguments")
            try:
                args = json.loads(raw) if isinstance(raw, str) else (raw or {})
            except Exception:
                args = {"_unparsed": str(raw)[:80]}
            yield f.get("name") or "?", args if isinstance(args, dict) else {}


def _iter_tool_call_records(record: dict):
    """保留 call_id、消息位置和参数，供严格工具状态机审计。"""
    ordinal = 0
    for message_index, message in enumerate(record.get("messages", [])):
        if message.get("role") != "assistant":
            continue
        for call_index, call in enumerate(message.get("tool_calls") or []):
            function = call.get("function", call) or {}
            raw = function.get("arguments")
            try:
                arguments = json.loads(raw) if isinstance(raw, str) else (raw or {})
            except Exception:
                arguments = {"_unparsed": str(raw)[:160]}
            ordinal += 1
            yield {
                "ordinal": ordinal,
                "message_index": message_index,
                "call_index": call_index,
                "call_id": str(call.get("id") or function.get("id") or "").strip(),
                "name": str(function.get("name") or "?").strip(),
                "arguments": arguments if isinstance(arguments, dict) else {},
            }


def _tool_results_by_id(record: dict) -> dict[str, list[str]]:
    results: dict[str, list[str]] = {}
    for message in record.get("messages", []):
        if message.get("role") != "tool":
            continue
        call_id = str(message.get("tool_call_id") or message.get("id") or "").strip()
        if not call_id:
            continue
        results.setdefault(call_id, []).append(str(message.get("content") or ""))
    return results


def _parse_json_object(text: str) -> dict | None:
    """保存回执必须是完整 JSON 对象，不接受只含 saved 的自然语言。"""
    try:
        value = json.loads(str(text or "").strip())
    except Exception:
        return None
    return value if isinstance(value, dict) else None


def _valid_target_name(value: object) -> bool:
    if not isinstance(value, str):
        return False
    normalized = value.strip().casefold()
    return bool(normalized) and normalized not in {"null", "none", "undefined", "nil"}


def _audit_tool_trajectory(
    record: dict,
    *,
    measured: int,
    mode: str,
) -> list[str]:
    """审计 Scriptwriter 正文工具的真实闭环，不把模型文字当作保存事实。"""
    family = str(record.get("task_family_primary") or "")
    modality = str(record.get("modality") or "").lower()
    calls = list(_iter_tool_call_records(record))
    names = [item["name"] for item in calls]
    writing_names = {"prepare_script_creation", "create_chapter", "create_or_rewrite_script"}
    is_strict = family == "harness_tool_trajectory" or (
        modality in {"pipeline", "chat"} and bool(writing_names & set(names))
    )
    if not is_strict:
        return []

    failures: list[str] = []
    result_map = _tool_results_by_id(record)
    for call in calls:
        if not call["call_id"]:
            failures.append(f"tool_call_id_missing:{call['name']}")
        elif call["call_id"] not in result_map:
            failures.append(f"tool_result_missing:{call['name']}")

    # 局部 patch 是另一条合法分支：不能伪装成完整正文创作。
    if "patch_script" in names and "create_or_rewrite_script" not in names:
        if "prepare_script_creation" in names:
            failures.append("patch_with_prewrite")
        return failures

    required = ["prepare_script_creation", "create_chapter", "create_or_rewrite_script"]
    positions: list[int] = []
    for required_name in required:
        matched = [index for index, name in enumerate(names) if name == required_name]
        if not matched:
            failures.append(f"trajectory_missing:{required_name}")
            positions.append(-1)
        else:
            positions.append(matched[0])
            if len(matched) > 1:
                failures.append(f"trajectory_duplicate:{required_name}")
    if all(position >= 0 for position in positions) and positions != sorted(positions):
        failures.append("trajectory_order")

    by_name = {name: next((call for call in calls if call["name"] == name), None) for name in required}
    pre = by_name["prepare_script_creation"]
    group = by_name["create_chapter"]
    save = by_name["create_or_rewrite_script"]
    if pre:
        pre_args = pre["arguments"]
        if not _valid_target_name(pre_args.get("chapter_name")):
            failures.append("prewrite_chapter_name_invalid")
        if not _valid_target_name(pre_args.get("scene_name")):
            failures.append("prewrite_scene_name_invalid")
    if group and pre:
        if group["arguments"].get("chapter_name") != pre["arguments"].get("chapter_name"):
            failures.append("chapter_name_mismatch")
    if save and pre:
        save_args = save["arguments"]
        if save_args.get("chapter_name") != pre["arguments"].get("chapter_name"):
            failures.append("chapter_name_mismatch")
        if save_args.get("work_name") != pre["arguments"].get("scene_name"):
            failures.append("scene_work_name_mismatch")
        if not _valid_target_name(save_args.get("chapter_name")):
            failures.append("save_chapter_name_invalid")
        if not _valid_target_name(save_args.get("work_name")):
            failures.append("save_work_name_invalid")

    if save and save["call_id"]:
        receipt_texts = result_map.get(save["call_id"], [])
        if not receipt_texts:
            failures.append("no_save_receipt")
        else:
            receipt = _parse_json_object(receipt_texts[-1])
            if receipt is None:
                failures.append("save_receipt_not_json")
            else:
                if receipt.get("status") != "saved":
                    failures.append("save_status_not_saved")
                if not isinstance(receipt.get("path"), str) or not receipt.get("path", "").strip():
                    failures.append("save_path_missing")
                expected_format = "novel" if mode == "novel" else "arc"
                if receipt.get("format") != expected_format:
                    failures.append(f"save_format_mismatch:{receipt.get('format')}")
                if not isinstance(receipt.get("written_chars"), int):
                    failures.append("save_written_chars_missing")
                elif receipt["written_chars"] != measured:
                    failures.append(
                        f"save_written_chars_mismatch:receipt={receipt['written_chars']},measured={measured}"
                    )

    # silent_continue 的完成标记只能是整个工具批次的最后一步。
    if record.get("completion_mode") == "silent_continue":
        completion_positions = [index for index, name in enumerate(names) if name == "complete_pipeline_step"]
        if not completion_positions:
            failures.append("pipeline_completion_missing")
        elif completion_positions[-1] != len(names) - 1:
            failures.append("pipeline_completion_not_last")
    return failures


def _extract_body(record: dict) -> tuple[str, str]:
    """返回 (body_source, body_text)。不同主类的正文藏在不同位置。"""
    family = record.get("task_family_primary", "")
    calls = list(_iter_tool_calls(record))
    if family == "local_patch_or_continue":
        for name, args in calls:
            if name == "patch_script":
                return "patch.replace_text", str(args.get("replace_text") or "")
    for name, args in calls:
        if name == "create_or_rewrite_script":
            return "overwrite_content", str(args.get("overwrite_content") or "")
    assistants = [m for m in record.get("messages", []) if m.get("role") == "assistant" and m.get("content")]
    return "final_assistant", assistants[-1]["content"] if assistants else ""


def _assistant_content_duplicates_tool_body(record: dict, body: str) -> bool:
    """工具已承载正文时，assistant content 不得再复制完整正文。"""
    compact_body = re.sub(r"\s+", "", str(body or ""))
    if len(compact_body) < 80:
        return False
    for message in record.get("messages", []):
        if message.get("role") != "assistant":
            continue
        content = re.sub(r"\s+", "", str(message.get("content") or ""))
        if compact_body in content:
            return True
    return False


def audit_record(
    record: dict,
    window: float,
    min_chars: int | None = None,
    allow_over_target: bool = False,
    label_recipe: str = "legacy",
    length_policy: str = FROZEN_WINDOW,
) -> dict:
    label_recipe = validate_label_recipe(label_recipe)
    length_policy = validate_length_policy(length_policy)
    arc, novel, metrics = import_sparkarc_story_modules()
    rid = record.get("id", "?")
    mode = record.get("workspace_mode", "script")
    family = record.get("task_family_primary", "")
    fails: list[str] = []
    if record.get("length_policy", FROZEN_WINDOW) != length_policy:
        fails.append("length_policy_mismatch")
    if length_policy == CONTEXT_SOFT and family != "specialized_story_unit_write":
        fails.append("context_soft_wrong_task_family")

    declared_recipe = record.get("label_recipe")
    if declared_recipe is not None and str(declared_recipe) != label_recipe:
        fails.append(
            f"label_recipe_mismatch:external={label_recipe},record={declared_recipe}"
        )

    if label_recipe == "final_only_v1":
        source, raw = "final_assistant", _validate_final_only_messages(record, fails)
    else:
        source, raw = _extract_body(record)
    fmt = "novel" if mode == "novel" else "arc"
    # think 属于承载它的 assistant 消息；工具参数里的正文（overwrite_content/
    # replace_text）在真实运行时不含 think，think 门禁查 assistant 消息而非正文。
    assistant_texts = [str(m.get("content") or "") for m in record.get("messages", []) if m.get("role") == "assistant"]
    if label_recipe == "final_only_v1":
        all_think = ""
        had_think = False
        body_think, submission = "", raw
    else:
        all_think = "\n".join(t for t, _s, _h in (strip_think(t) for t in assistant_texts) if t)
        had_think = bool(all_think)
        body_think, submission, _ = strip_think(raw)
        if body_think and source != "final_assistant":
            fails.append("think_inside_tool_body")
    if source in {"overwrite_content", "patch.replace_text"} and _assistant_content_duplicates_tool_body(record, raw):
        fails.append("assistant_content_duplicates_tool_body")

    # ── 创作类正文门禁（chat/conflict 无正文要求则跳过）──
    body_required = family not in ("chat_collaboration", "conflict_or_blocked")
    measured = metrics.count_story_body_chars(submission, fmt) if submission else 0

    if body_required:
        if label_recipe == "legacy" and not had_think:
            fails.append("no_think")
        if label_recipe == "final_only_v1":
            if submission:
                try:
                    validate_final_only_conception(submission)
                except FinalOnlyLabelError as exc:
                    fails.append(exc.code)
        else:
            conc = submission.count("<conception>")
            if conc != 1:
                fails.append(f"conception_count_{conc}")
        for violation in find_markup_violations(submission, mode):
            if violation not in fails:
                fails.append(violation)
        if measured <= 0:
            fails.append("body_empty")
        think_flat = len(re.sub(r"\s+", "", all_think))
        if measured and think_flat and think_flat / max(measured, 1) > 0.8:
            fails.append("think_overweight")
        if mode == "script" and measured:
            if find_parenthetical_actions(submission):
                fails.append("parenthetical_action")
            titles = _SCENE_TITLE_RE.findall(submission)
            if len(titles) != 1:
                fails.append(f"scene_titles_{len(titles)}")
            # ARC 创作层使用角色正式名；合法性以完整项目 chr_map 为准。
            # 大纲 scene.characters 是当前单元的语义指导，不是运行时语法白名单。
            allowed = {"旁白", "?"} | _canonical_project_speakers(record)
            for marker in _SPEAKER_RE.findall(submission):
                if marker not in allowed:
                    fails.append(f"illegal_speaker:{marker}")
                    break
            try:
                if not arc.parse_arc(submission):
                    fails.append("arc_parse_empty")
            except Exception as e:
                fails.append(f"arc_parse_error:{type(e).__name__}")

    # ── 元数据零信任：实测 vs 自报 ──
    ls = record.get("length_spec") or {}
    declared = ls.get("actual")
    if body_required and isinstance(declared, int) and measured > 0:
        if abs(declared - measured) / measured > 0.02:
            fails.append(f"metadata_fabricated:declared={declared},measured={measured}")

    # ── 长度策略 ──
    target = ls.get("explicit_target_chars")
    if target is None and isinstance(ls.get("acceptable_min"), int):
        target = (ls["acceptable_min"] + ls.get("acceptable_max", ls["acceptable_min"])) // 2
    rel_err = None
    minimum, over_allowed = min_chars, False
    if body_required:
        rel_err = abs(measured - target) / target if target and measured else None
        length_reasons, minimum, over_allowed = audit_length(
            measured, target, window=window, min_chars=min_chars,
            allow_over_target=allow_over_target, label_recipe=label_recipe, policy=length_policy,
        )
        fails.extend(length_reasons)

    # ── 工具轨迹协议 ──
    tool_call_records = list(_iter_tool_call_records(record))
    names = [item["name"] for item in tool_call_records]
    fails.extend(_audit_tool_trajectory(record, measured=measured, mode=mode))

    # ── 输入侧保真：system 必须是真相源全量渲染，禁止手写摘要 ──
    system_msg = next((str(m.get("content") or "") for m in record.get("messages", []) if m.get("role") == "system"), "")
    has_tool_calls = bool(names) if (names := [n for n, _ in _iter_tool_calls(record)]) else False
    if has_tool_calls or family in ("harness_tool_trajectory", "chat_collaboration", "length_control"):
        if len(system_msg) < 1200:
            fails.append(f"system_summary_not_rendered:len={len(system_msg)}")
        # 标记集按模态区分：pipeline 系看导演受众声明，chat 系看搭档人设声明
        if family == "chat_collaboration":
            markers = ("写作搭档", "当你决定调用工具", "工具补充规则")
        else:
            markers = ("受众是导演", "当你决定调用工具", "工具补充规则")
        for marker in markers:
            if marker not in system_msg:
                fails.append(f"system_missing:{marker}")
    # tools 字段必须是合法 OpenAI function schema，并且在 v1 中与 registry 真相源同集合。
    tool_specs = record.get("tools") or []
    schema_names: list[str] = []
    for t in tool_specs:
        fn = (t or {}).get("function") if isinstance(t, dict) else {}
        parameters = fn.get("parameters") if isinstance(fn, dict) else None
        if not isinstance(t, dict) or t.get("type") != "function" \
                or not isinstance(fn, dict) or not fn.get("name") \
                or not isinstance(parameters, dict) \
                or parameters.get("type") != "object" \
                or not isinstance(parameters.get("properties"), dict) \
                or not isinstance(parameters.get("required", []), list):
            fails.append(f"tool_schema_invalid:{str((fn or {}).get('name'))[:30]}")
            break
        schema_names.append(str(fn["name"]))
        required_fields = set(parameters.get("required") or [])
        property_fields = set(parameters.get("properties") or {})
        if not required_fields.issubset(property_fields):
            fails.append(f"tool_schema_required_unknown:{str(fn['name'])[:30]}")
            break

    modality = str(record.get("modality") or "").strip().lower()
    if modality in {"pipeline", "chat"} and (
        record.get("render_meta") is not None
        or family in {"harness_tool_trajectory", "chat_collaboration", "length_control"}
        or bool(names)
    ):
        try:
            from sparkbench.runtime import RUNTIME_RENDERER_VERSION, source_tool_names

            expected_names = list(source_tool_names(modality == "pipeline"))
            if (record.get("render_meta") or {}).get("renderer_version") != RUNTIME_RENDERER_VERSION:
                fails.append("render_meta_version_missing_or_stale")
            if schema_names != expected_names:
                fails.append("tool_schema_names_mismatch")
        except Exception as exc:  # noqa: BLE001 - 审计必须显式暴露渲染器不可用
            fails.append(f"runtime_source_unavailable:{type(exc).__name__}")

    # ── 评审证据 ──
    q = record.get("quality") or {}
    if q.get("human_reviewed") and not (q.get("judge_votes") or []):
        fails.append("review_evidence_missing")

    return {
        "id": rid,
        "family": family,
        "body_source": source,
        "measured_chars": measured,
        "declared_chars": declared,
        "target": target,
        "rel_err": round(rel_err, 3) if rel_err is not None else None,
        "length_direction": (
            "over" if target and measured > target
            else "under" if target and measured < target
            else "exact" if target and measured == target
            else None
        ),
        "minimum_chars": minimum,
        "over_target_allowed": over_allowed,
        "length_policy": length_policy,
        "think_chars": len(re.sub(r"\s+", "", all_think)),
        "label_recipe": label_recipe,
        "verdict": "PASS" if not fails else "REJECT",
        "reasons": fails,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--window", type=float, default=0.30)
    ap.add_argument(
        "--min-chars",
        type=int,
        default=None,
        help="创作类正文的绝对最低可见字符数；不改变委任目标，仅额外执行下限门禁。",
    )
    ap.add_argument(
        "--allow-over-target",
        action="store_true",
        help="超过委任目标时只记录偏差，不因超过长度窗口拒收；低于目标仍按 --window 检查。",
    )
    ap.add_argument("--label-recipe", choices=LABEL_RECIPES, default="legacy")
    ap.add_argument("--context-soft-ids", type=Path, default=None,
                    help="执行者冻结的软篇幅ID清单；未列入的历史回放仍执行原窗口。")
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument(
        "--commissions", default=None,
        help="委任清单 JSONL（阶段 0 先于生成写就：每行 {id, target_chars, family, mode}）。"
        "提供后逐条核对 target 与委任一致；不提供则警告 target 真实性未验证。",
    )
    args = ap.parse_args()
    if args.min_chars is not None and args.min_chars <= 0:
        ap.error("--min-chars 必须为正整数")
    if args.context_soft_ids and not args.commissions:
        ap.error("--context-soft-ids 必须配合先于生成冻结的 --commissions")

    commissions: dict[str, dict] = {}
    if args.commissions:
        for line in Path(args.commissions).read_text(encoding="utf-8").splitlines():
            if line.strip():
                c = json.loads(line)
                commissions[c["id"]] = c
    else:
        print("⚠ 未提供 --commissions：length_spec.target 的真实性无法验证（回填目标将无法检出）\n")

    records = [json.loads(line) for path in args.paths
               for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    if len({r.get("id") for r in records}) != len(records):
        raise ValueError("审计输入包含重复样本ID")
    soft_ids = load_context_soft_ids(args.context_soft_ids, {r.get("id") for r in records})
    verdicts = []
    for record in records:
        v = audit_record(
            record,
            args.window,
            min_chars=args.min_chars,
            allow_over_target=args.allow_over_target,
            label_recipe=args.label_recipe,
            length_policy=CONTEXT_SOFT if record.get("id") in soft_ids else FROZEN_WINDOW,
        )
        if args.commissions:
            c = commissions.get(v["id"])
            if c is None:
                v["reasons"].append("commission_missing")
            else:
                ls = record.get("length_spec") or {}
                if ls.get("explicit_target_chars") != c.get("target_chars"):
                    v["reasons"].append(
                        f"target_deviation:commission={c.get('target_chars')},"
                        f"declared={ls.get('explicit_target_chars')}"
                    )
            v["verdict"] = "PASS" if not v["reasons"] else "REJECT"
        verdicts.append(v)

    for v in verdicts:
        mark = "PASS" if v["verdict"] == "PASS" else "REJECT"
        print(f"[{mark}] {v['id']} measured={v['measured_chars']} declared={v['declared_chars']} "
              f"target={v['target']} err={v['rel_err']} {'; '.join(v['reasons'])}")

    n_pass = sum(1 for v in verdicts if v["verdict"] == "PASS")
    policy = f"窗口 ±{args.window:.0%}"
    if soft_ids:
        policy += f"；新条件创作软目标 {len(soft_ids)} 条，其余历史策略不变"
    if args.min_chars is not None:
        policy += f"，最低 {args.min_chars} 字符"
    if args.allow_over_target:
        policy += "，超目标仅记录"
    print(f"\n审计汇总：{n_pass}/{len(verdicts)} 通过（{policy}）")
    if args.out:
        Path(args.out).write_text(
            "\n".join(json.dumps(v, ensure_ascii=False) for v in verdicts), encoding="utf-8"
        )
    sys.exit(0 if n_pass == len(verdicts) else 1)


if __name__ == "__main__":
    main()
