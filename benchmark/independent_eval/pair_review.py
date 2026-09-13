"""生成隐藏身份的 baseline/SFT 成对盲评包。"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path


BENCH_ROOT = Path(__file__).resolve().parents[1]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))


def _result_file(path: Path) -> Path:
    if path.is_dir():
        path = path / "results.jsonl"
    if not path.is_file():
        raise FileNotFoundError(f"生成结果不存在：{path}")
    return path


def _load_results(path: Path) -> dict[str, dict]:
    rows = {}
    for line in _result_file(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            task_id = str(row.get("task_id") or "")
            if not task_id or task_id in rows:
                raise ValueError(f"结果 task_id 缺失或重复：{task_id!r}")
            rows[task_id] = row
    return rows


def _load_raw(run_dir: Path, task_id: str) -> dict | None:
    if not run_dir.is_dir():
        return None
    path = run_dir / "raw" / f"{task_id}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _load_content(source: Path, task_id: str, result: dict) -> str:
    """兼容旧 run_eval 目录和 formal runner 的直接 JSONL。"""

    content = result.get("content")
    if isinstance(content, str):
        return content
    raw = _load_raw(source, task_id)
    if raw:
        nested = raw.get("response") or {}
        content = nested.get("content")
        if isinstance(content, str):
            return content
    raise RuntimeError(f"缺少 {task_id} 的原始生成正文：{source}")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with _result_file(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _body(content: str) -> str:
    content = re.sub(r"<think>[\s\S]*?</think>", "", content or "", count=1)
    content = re.sub(r"<conception>[\s\S]*?</conception>", "", content, count=1)
    return content.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="制作不暴露模型身份的成对盲评包")
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--sft", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20260913)
    args = parser.parse_args()

    tasks = {
        str(row["task_id"]): row
        for row in (
            json.loads(line)
            for line in args.tasks.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    }
    baseline = _load_results(args.baseline)
    sft = _load_results(args.sft)
    common = sorted(set(tasks) & set(baseline) & set(sft))
    if not common:
        raise SystemExit("baseline 与 sft 没有共同 task_id")
    if set(tasks) != set(baseline) or set(tasks) != set(sft):
        raise SystemExit(
            "baseline/sft 与冻结任务覆盖不一致："
            f"baseline_missing={sorted(set(tasks) - set(baseline))}, "
            f"sft_missing={sorted(set(tasks) - set(sft))}"
        )

    out = args.output.resolve()
    review_dir = out / "review"
    review_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    private_map = {}
    for index, task_id in enumerate(common, 1):
        base_content = _load_content(args.baseline, task_id, baseline[task_id])
        sft_content = _load_content(args.sft, task_id, sft[task_id])
        a_is_baseline = bool(rng.getrandbits(1))
        a_content, b_content = (base_content, sft_content) if a_is_baseline else (sft_content, base_content)
        pair_id = f"pair_{index:03d}_{hashlib.sha256(task_id.encode()).hexdigest()[:10]}"
        private_map[pair_id] = {
            "task_id": task_id,
            "A": "baseline" if a_is_baseline else "sft",
            "B": "sft" if a_is_baseline else "baseline",
        }
        task = tasks[task_id]
        target = task["length_spec"]["validator_target"]
        lines = [
            f"# {pair_id}",
            "",
            f"- 模式：{'小说' if task['workspace_mode'] == 'novel' else '剧本'}",
            f"- 当前单元：{task.get('story_scope', {}).get('story_unit', '-')}",
            f"- 长度目标：{target} 个可见正文字符（机器软窗 ±30%，不作为文学评分）",
            "- 评审规则：不要猜测 A/B 身份；文学没有唯一标准答案；按同一任务的事实、限知、停止边界和完成度比较。",
            "",
            "## A",
            "",
            _body(a_content),
            "",
            "## B",
            "",
            _body(b_content),
            "",
            "## 评审记录（由人工填写）",
            "",
            "- 胜者：A / B / 平",
            "- 事实与上下文：A / B / 平；证据：",
            "- 限知视角：A / B / 平；证据：",
            "- 当前单元停止边界：A / B / 平；证据：",
            "- 文学完成度：A / B / 平；证据：",
            "- 备注：",
        ]
        (review_dir / f"{pair_id}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    (out / "private_label_map.json").write_text(
        json.dumps(private_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / "review_manifest.json").write_text(
        json.dumps(
            {
                "schema_version": "sparkpen-independent-paired-review-v1",
                "task_file": str(args.tasks.resolve()),
                "baseline_run": str(args.baseline.resolve()),
                "sft_run": str(args.sft.resolve()),
                "task_sha256": hashlib.sha256(args.tasks.read_bytes()).hexdigest(),
                "baseline_sha256": _sha256(args.baseline),
                "sft_sha256": _sha256(args.sft),
                "pair_count": len(private_map),
                "identity_hidden_in_review_files": True,
                "private_label_map": "private_label_map.json",
                "no_unique_literary_answer": True,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"已生成 {len(private_map)} 组隐藏身份成对盲评：{review_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
