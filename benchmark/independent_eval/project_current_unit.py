"""从冻结公开题派生当前 Story Unit 的上下文投影，不修改原题。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[1]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from sparkbench.prompts import build_messages


TASK_ID = "dev_real_07_l3600"
EXPECTED_DEV_SHA256 = "0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9"
DEFAULT_SOURCE = BENCH_ROOT / "tasks" / "independent_eval_v1" / "dev.jsonl"
FORBIDDEN_IN_PROJECTED_CONTEXT = ("林恩", "柯尔", "苏黎", "瓦西里", "笑脸实体", "Level 1", "Level 2", "Level 37")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def section(text: str, start: str, end: str | None = None) -> str:
    if text.count(start) != 1:
        raise ValueError(f"投影起点缺失或不唯一：{start}")
    tail = text[text.index(start):]
    if end is not None:
        if end not in tail:
            raise ValueError(f"投影终点缺失：{end}")
        tail = tail[:tail.index(end)]
    return tail.strip()


def line(text: str, prefix: str) -> str:
    matches = [item for item in text.splitlines() if item.startswith(prefix)]
    if len(matches) != 1:
        raise ValueError(f"投影行缺失或不唯一：{prefix}")
    return matches[0]


def project_task(source: dict) -> tuple[dict, dict]:
    if source.get("task_id") != TASK_ID:
        raise ValueError("仅允许冻结的公开高容量题")
    if source.get("workspace_mode") != "novel":
        raise ValueError("公开题模式漂移")
    if sha256_bytes(canonical_json(source["messages"])) != source.get("frozen_message_sha256"):
        raise ValueError("原题消息哈希漂移")
    if build_messages(source) != source["messages"]:
        raise ValueError("原题无法由当前 SparkArc prompt 镜像重建")

    task = json.loads(json.dumps(source, ensure_ascii=False))
    seed = task["seed"]
    original_seed = source["seed"]
    world = original_seed["worldview"]
    seed["worldview"] = "\n\n".join((
        section(world, "# 《", "### Level 1："),
        section(world, "### 认知污染度与理智维系", "## 荒诞实体与避险因果"),
        "\n".join((
            line(world, "## 资源、遗留物与特殊道具"),
            line(world, "### 关键生存物资"),
            line(world, "- 杏仁水："),
            line(world, "- 老式发条机械表："),
        )),
    ))
    seed["roles"] = section(original_seed["roles"], "--- 角色: 你 ---", "【作者确认关系】")
    seed["chr_map"] = {key: value for key, value in original_seed["chr_map"].items() if value in {"?", "旁白", "你"}}
    outline = original_seed["full_outline"]
    seed["full_outline"] = "\n\n".join((
        line(outline, "@title "),
        line(outline, "## Chapter 1:"),
        section(outline, "### 场景 1-1：", "### 场景 1-2："),
    ))
    memory = original_seed["narrative_memory"]
    seed["narrative_memory"] = "\n".join((
        line(memory, "【情感节拍表】"),
        section(memory, "  Beat 1 [", "  Beat 2 ["),
    ))
    context = original_seed["context"]
    seed["context"] = "\n".join((
        line(context, "=== 当前场景事实包"),
        line(context, "【场景契约】"),
        line(context, "- 当前章节："),
        line(context, "- 当前场景："),
        line(context, "- 场景描述："),
        section(context, "【登场角色动态状态】"),
    ))
    guidance = source["guidance"]
    task["guidance"] = "\n".join((
        guidance[:guidance.index("【当前大纲场景契约】")].rstrip(),
        "【当前大纲场景契约】",
        section(guidance, "- 场景："),
    ))
    # 只删除未来事实；软目标、单元边界、采样任务和当前场景契约均保持原值。
    projected_context = "\n".join(str(seed[key]) for key in (
        "worldview", "roles", "full_outline", "narrative_memory", "context"
    )) + "\n" + task["guidance"]
    leaked = [name for name in FORBIDDEN_IN_PROJECTED_CONTEXT if name in projected_context]
    if leaked:
        raise ValueError(f"投影仍含未来角色或实体：{leaked}")
    for anchor in ("第二人称", "Level 0", "机械表", "笔记本", "杏仁水", "60Hz", "离场状态", "禁止提前发生"):
        if anchor not in projected_context:
            raise ValueError(f"投影丢失当前单元锚点：{anchor}")
    for key in ("story_scope", "length_spec", "story_tags", "evaluation_contract"):
        if task[key] != source[key]:
            raise ValueError(f"非上下文字段漂移：{key}")
    task["messages"] = build_messages(task)
    task["frozen_message_sha256"] = sha256_bytes(canonical_json(task["messages"]))
    if task["messages"][0] != source["messages"][0]:
        raise ValueError("系统协议发生变化")
    changed = {}
    for key in ("worldview", "roles", "chr_map", "full_outline", "narrative_memory", "context"):
        changed[f"seed.{key}"] = {
            "source_sha256": sha256_bytes(canonical_json(original_seed[key])),
            "projected_sha256": sha256_bytes(canonical_json(seed[key])),
            "source_chars": len(str(original_seed[key])),
            "projected_chars": len(str(seed[key])),
        }
    changed["guidance"] = {
        "source_sha256": sha256_bytes(source["guidance"].encode("utf-8")),
        "projected_sha256": sha256_bytes(task["guidance"].encode("utf-8")),
        "source_chars": len(source["guidance"]),
        "projected_chars": len(task["guidance"]),
    }
    manifest = {
        "schema_version": "sparkpen-current-unit-projection-v1",
        "task_id": TASK_ID,
        "source_message_sha256": source["frozen_message_sha256"],
        "projected_message_sha256": task["frozen_message_sha256"],
        "changed_fields": changed,
        "unchanged_fields": ["story_scope", "length_spec", "story_tags", "evaluation_contract", "messages[0]"],
        "selection": "仅抽取原字段中的当前场景、Beat 1、主视角角色、Level 0 与当前资源事实；不创造新事实。",
        "interpretation_limit": "上下文长度和未来信息显著性同时变化，只检验产品投影效果，不识别唯一机制。",
    }
    return task, manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    source_bytes = args.source.read_bytes()
    actual_sha = sha256_bytes(source_bytes)
    if actual_sha != EXPECTED_DEV_SHA256:
        raise SystemExit(f"公开 dev 哈希漂移：{actual_sha}")
    rows = [json.loads(value) for value in source_bytes.decode("utf-8").splitlines() if value.strip()]
    matches = [row for row in rows if row.get("task_id") == TASK_ID]
    if len(matches) != 1:
        raise SystemExit("冻结公开题缺失或重复")
    task, manifest = project_task(matches[0])
    manifest["source_file_sha256"] = actual_sha
    if args.output_dir.exists():
        raise SystemExit(f"拒绝覆盖输出目录：{args.output_dir}")
    args.output_dir.mkdir(parents=True)
    task_path = args.output_dir / "projected-task.jsonl"
    task_path.write_text(json.dumps(task, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest["projected_task_file_sha256"] = sha256_bytes(task_path.read_bytes())
    (args.output_dir / "projection-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
