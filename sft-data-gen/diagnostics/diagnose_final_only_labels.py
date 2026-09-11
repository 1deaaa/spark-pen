"""只读输出 ``final_only_v1`` 的真实 context mask 统计和拒绝码。

脚本只加载本地 tokenizer，不加载模型权重、不执行 GPU、不生成正文，也不写入文件。
人工短正文仅在内存中替换四条冻结 context 的最终 assistant 消息。
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
SFT_ROOT = HERE.parent
PROJECT_ROOT = SFT_ROOT.parent
DEFAULT_TOKENIZER = Path(r"D:\unsloth-workspace\models\qwopus-v3")
DEFAULT_ASSEMBLED = PROJECT_ROOT / "sft-data-gen" / "workspace" / "assembled" / "w200_v3_20260911_sparkpen_sft2.jsonl"
REAL_IDS = (
    "w200_v3_daily_rel_001_u02",
    "w200_v3_fantasy_002_u03",
    "w200_v3_comedy_003_u02",
    "w200_v3_profession_004_u04",
)


def _load_labels_module() -> Any:
    path = SFT_ROOT / "final_only_labels.py"
    spec = importlib.util.spec_from_file_location("sparkpen_final_only_diagnostic_labels", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载标注模块：{path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_rows(path: Path) -> dict[str, dict[str, Any]]:
    return {
        row["id"]: row
        for row in (
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    }


def _short_finished_messages(row: dict[str, Any]) -> list[dict[str, str]]:
    messages = copy.deepcopy(row["messages"][:2])
    sample_id = str(row["id"])
    messages.append(
        {
            "role": "assistant",
            "content": (
                "<conception>保持当前单元的视角和收束。</conception>\n\n"
                f"人工短正确作品（{sample_id}）。\n"
                "动作在当前单元自然收束，保留 Unicode：灯、é。"
            ),
        }
    )
    return messages


def main() -> int:
    parser = argparse.ArgumentParser(description="只读诊断 final_only_v1 mask")
    parser.add_argument("--tokenizer", type=Path, default=DEFAULT_TOKENIZER)
    parser.add_argument("--assembled", type=Path, default=DEFAULT_ASSEMBLED)
    args = parser.parse_args()

    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(str(args.tokenizer), local_files_only=True)
    labels = _load_labels_module()
    rows = _load_rows(args.assembled)
    output: dict[str, Any] = {
        "recipe": labels.RECIPE_NAME,
        "tokenizer": str(args.tokenizer.resolve()),
        "weights_loaded": False,
        "gpu_used": False,
        "frozen_contexts": [],
        "rejection_codes": {},
    }

    for sample_id in REAL_IDS:
        row = rows.get(sample_id)
        if row is None:
            output["frozen_contexts"].append({"id": sample_id, "status": "missing"})
            continue
        if row.get("tools") != []:
            output["frozen_contexts"].append({"id": sample_id, "status": "rejected", "reason": "tools"})
            continue
        _, _, stats = labels.final_only_v1_labels(tokenizer, _short_finished_messages(row))
        output["frozen_contexts"].append({"id": sample_id, "status": "accepted", **stats})

    invalid_cases = {
        "empty_body": "<conception>设计</conception>\n\n",
        "missing_conception": "没有设计块的正文。",
        "assistant_think": "<think>内部规划</think>\n\n<conception>设计</conception>\n\n正文。",
        "multiple_conception": "<conception>一</conception>\n\n正文。<conception>二</conception>",
    }
    base = [
        {"role": "system", "content": "只读诊断系统。"},
        {"role": "user", "content": "请写一段短正文。"},
    ]
    for name, assistant in invalid_cases.items():
        try:
            labels.final_only_v1_labels(tokenizer, base + [{"role": "assistant", "content": assistant}])
        except labels.FinalOnlyLabelError as exc:
            output["rejection_codes"][name] = exc.code
        else:
            output["rejection_codes"][name] = "unexpected_accept"

    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
