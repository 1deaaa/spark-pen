"""从冻结公开题派生时间锚点反事实题。

本脚本只改变当前 Story Unit 在 guidance 中重复出现的一条关键对白，
改为等价的语义事件描述；世界观、角色、完整大纲、StoryMemory、任务目标、
解析协议和评测契约均保持不变。它用于低成本归因探针，不生成训练数据。
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys


BENCH_ROOT = Path(__file__).resolve().parents[1]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from sparkbench.prompts import build_messages  # noqa: E402


TASK_ID = "dev_real_07_l3600"
COUNTERFACTUAL_ID = "local_cf_dev_real_07_l3600_anchor"
DEFAULT_SOURCE = BENCH_ROOT / "tasks" / "independent_eval_v1" / "dev.jsonl"
EXPECTED_SOURCE_SHA256 = "0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9"
ORIGINAL_ANCHOR = "  - “秒针每隔一秒跳动一次。只要机械齿轮还在咬合，现实的物理尺度就没有彻底将你抛弃。”"
COUNTERFACTUAL_ANCHOR = (
    "    - 机械表保持稳定走时，帮助你建立可复核的时间参照，并把观察结果转化为笔记中的初始环境参数。"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def load_source(path: Path) -> tuple[dict, str]:
    raw = path.read_bytes()
    actual = sha256_bytes(raw)
    if actual != EXPECTED_SOURCE_SHA256:
        raise ValueError(f"冻结公开 dev 哈希漂移：{actual} != {EXPECTED_SOURCE_SHA256}")
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    matches = [row for row in rows if row.get("task_id") == TASK_ID]
    if len(matches) != 1:
        raise ValueError(f"源题 {TASK_ID} 缺失或不唯一")
    source = matches[0]
    if build_messages(source) != source["messages"]:
        raise ValueError("源题无法由当前 SparkArc prompt 镜像重建")
    return source, actual


def build_counterfactual(source: dict) -> tuple[dict, dict]:
    guidance = str(source.get("guidance") or "")
    if guidance.count(ORIGINAL_ANCHOR) != 1:
        raise ValueError("当前 guidance 中的原始关键对白缺失或重复")
    task = copy.deepcopy(source)
    task["task_id"] = COUNTERFACTUAL_ID
    task["split"] = "local_counterfactual_v1"
    task["run_role"] = "baseline_q8_counterfactual"
    task["guidance"] = guidance.replace(ORIGINAL_ANCHOR, COUNTERFACTUAL_ANCHOR, 1)
    task["counterfactual"] = {
        "schema_version": "sparkpen-anchor-counterfactual-v1",
        "source_task_id": TASK_ID,
        "changed_field": "guidance",
        "change": "移除当前单元重复出现的逐秒关键对白，保留机械表作为时间参照和环境记录事件",
        "original_anchor": ORIGINAL_ANCHOR.strip(),
        "replacement": COUNTERFACTUAL_ANCHOR.strip(),
        "unchanged_fields": [
            "seed.worldview",
            "seed.roles",
            "seed.full_outline",
            "seed.narrative_memory",
            "seed.context",
            "story_scope",
            "length_spec",
            "story_tags",
            "evaluation_contract",
            "messages[0]",
        ],
        "interpretation_limit": "只检验重复对白/锚点显著性变化；若行为改变，不能单独归因于上下文长度或模型内部机制。",
    }
    task["messages"] = build_messages(task)
    task["frozen_message_sha256"] = sha256_bytes(canonical_json(task["messages"]))
    if task["messages"][0] != source["messages"][0]:
        raise ValueError("反事实修改意外改变 system prompt")
    if task["seed"] != source["seed"]:
        raise ValueError("反事实修改意外改变 seed")
    if task["length_spec"] != source["length_spec"] or task["evaluation_contract"] != source["evaluation_contract"]:
        raise ValueError("反事实修改意外改变评测契约")
    if ORIGINAL_ANCHOR in task["guidance"] or COUNTERFACTUAL_ANCHOR not in task["guidance"]:
        raise ValueError("反事实 guidance 替换未生效")
    manifest = {
        "schema_version": "sparkpen-anchor-counterfactual-manifest-v1",
        "source_task_id": TASK_ID,
        "counterfactual_task_id": COUNTERFACTUAL_ID,
        "source_message_sha256": source["frozen_message_sha256"],
        "counterfactual_message_sha256": task["frozen_message_sha256"],
        "changed_fields": ["guidance"],
        "unchanged_fields": task["counterfactual"]["unchanged_fields"],
        "purpose": "在本地 Q8 基座上检验重复计时对白是否与 B10 长端循环同型触发。",
        "interpretation_limit": task["counterfactual"]["interpretation_limit"],
    }
    return task, manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    source, source_sha = load_source(args.source.resolve())
    task, manifest = build_counterfactual(source)
    output_dir = args.output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"拒绝覆盖已有输出目录：{output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    task_path = output_dir / "counterfactual-task.jsonl"
    task_path.write_text(json.dumps(task, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest.update(
        {
            "source_file_sha256": source_sha,
            "task_file_sha256": sha256_bytes(task_path.read_bytes()),
            "task_file": str(task_path),
        }
    )
    (output_dir / "counterfactual-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
