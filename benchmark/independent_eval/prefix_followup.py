"""校验并合并前缀模式补测，输出完整公开 dev 四格原文和离线评分。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from independent_eval.continue_public_dev import CONFIG_KEYS, ENV_KEYS, DEV_SHA, checked_rows
from independent_eval.freeze_eval import load_jsonl, sha256_file, write_json, write_jsonl
from independent_eval.offline_compare import compare
from independent_eval.prefix_boundary_probe import SELECTED, verify_pair
from sparkbench.measurement import digest_json

ROOT = Path(__file__).resolve().parents[2]


def ordered_complete(parts: list[list[dict]], tasks: list[dict]) -> list[dict]:
    rows = [row for part in parts for row in part]
    by_id = {row['task_id']: row for row in rows}
    if len(by_id) != len(rows) or set(by_id) != {row['task_id'] for row in tasks}:
        raise ValueError('结果重复、遗漏或含额外题目')
    return [by_id[task['task_id']] for task in tasks]


def execute(initial: Path, followup: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError('拒绝覆盖已有结果')
    tasks_path = ROOT / 'benchmark/tasks/independent_eval_v1/dev.jsonl'
    if sha256_file(tasks_path) != DEV_SHA:
        raise ValueError('公开dev身份漂移')
    tasks = load_jsonl(tasks_path)
    selected = [t for t in tasks if t['task_id'] in SELECTED]
    rest = [t for t in tasks if t['task_id'] not in SELECTED]
    cells, sources = {}, {}
    old_root = ROOT / 'artifacts/public-dev-continuation-20261006/assembled'
    for side in ('baseline', 'b1'):
        filename = 'baseline_generations.jsonl' if side == 'baseline' else 'sft_generations.jsonl'
        for seed in (3407, 3408):
            old_path = old_root / side / f'seed-{seed}.jsonl'
            old = checked_rows(old_path, tasks, seed)
            new_run = followup / side / f'seed-{seed}'
            paths = [new_run / 'eval' / filename]
            if side == 'b1':
                paths.insert(0, initial / f'seed-{seed}/eval/sft_generations.jsonl')
                new = ordered_complete([checked_rows(paths[0], selected, seed),
                                        checked_rows(paths[1], rest, seed)], tasks)
            else:
                new = checked_rows(paths[0], tasks, seed)
                new = ordered_complete([new], tasks)
            for before, after in zip(old, new):
                verify_pair(before, after)
            source_runs = [new_run]
            if side == 'b1':
                source_runs.append(initial / f'seed-{seed}')
            for old_run in (
                ROOT / f'artifacts/measurement-review-20261004/hf-matched/m1-bf16-matched-20261004/{side}/seed-{seed}',
                ROOT / f'artifacts/public-dev-continuation-20261006/result/{side}/seed-{seed}',
            ):
                config = json.loads((old_run / 'run_config.json').read_text(encoding='utf-8'))
                env = json.loads((old_run / 'environment.json').read_text(encoding='utf-8'))
                for run in source_runs:
                    new_config = json.loads((run / 'run_config.json').read_text(encoding='utf-8'))
                    new_env = json.loads((run / 'environment.json').read_text(encoding='utf-8'))
                    if new_config.get('eval_prefix_mode') != 'train-empty-think':
                        raise ValueError('运行前缀模式漂移')
                    if any(config[k] != new_config.get(k) for k in CONFIG_KEYS):
                        raise ValueError('运行配置漂移')
                    if any(env[k] != new_env.get(k) for k in ENV_KEYS):
                        raise ValueError('环境漂移')
            for path in [old_path, *paths]:
                sources[str(path)] = sha256_file(path)
            cells[(side, seed)] = new
            write_jsonl(output / 'assembled' / side / f'seed-{seed}.jsonl', new)
    reports = {}
    for seed in (3407, 3408):
        base, sft = cells[('baseline', seed)], cells[('b1', seed)]
        for a, b in zip(base, sft):
            for key in ('actual_seed', 'messages_sha256', 'template_sha256', 'prompt_token_ids_sha256', 'decoding'):
                if digest_json(a[key]) != digest_json(b[key]):
                    raise ValueError(f'模型间配对漂移：{key}')
        reports[str(seed)] = compare(tasks_path,
            output / f'assembled/baseline/seed-{seed}.jsonl',
            output / f'assembled/b1/seed-{seed}.jsonl', output / f'comparison/seed-{seed}')
    summary = {'status': 'VERIFIED', 'reports': reports, 'source_hashes': sources,
               'blind_read': False, 'literary_net_gain': 'NOT_ESTABLISHED',
               'comparison': '相同空思考前缀下基座与B1；四格另结合既有thinking原文'}
    write_json(output / 'summary.json', summary)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--initial', type=Path, required=True)
    parser.add_argument('--followup', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = execute(args.initial, args.followup, args.output)
    print(json.dumps({'status': result['status'], 'output': str(args.output)}, ensure_ascii=False))
