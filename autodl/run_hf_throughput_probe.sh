#!/usr/bin/env bash
# 仅测试完整真实上下文的 HF 吞吐，不评分文学、不训练、不修改冻结评测。
set -Eeuo pipefail
REPO="${SPARKPEN_REPO:?需要实际上传的 SparkPen 目录}"
PY="${SPARKPEN_PYTHON:-/root/.unsloth/studio/unsloth_studio/bin/python}"
MODEL="${SPARKPEN_MODEL:-/root/autodl-tmp/unsloth/models/qwopus-v3}"
TASKS="${SPARKPEN_PROBE_TASKS:?需要四题冻结 tasks.jsonl}"
OUT="${SPARKPEN_OUTPUT:?需要全新探针输出目录}"
[[ ! -e "$OUT" ]] || { echo '拒绝覆盖探针产物'; exit 2; }
mkdir -p "$OUT"
trap 'code=$?; printf "%s\n" "$code" > "$OUT/terminal.tmp"; mv "$OUT/terminal.tmp" "$OUT/terminal.exit"' EXIT
export PYTHONUNBUFFERED=1
"$PY" - "$TASKS" "$OUT/probe-tasks.jsonl" <<'PY'
import copy
import hashlib
import json
import sys
from pathlib import Path

source, target = map(Path, sys.argv[1:])
if hashlib.sha256(source.read_bytes()).hexdigest() != '0c7c972af471db83c4e47212665581600cf4a87f7d3e1a1d2839dda327bc25b3':
    raise SystemExit('冻结输入指纹不匹配')
rows = [json.loads(line) for line in source.read_text(encoding='utf-8').splitlines() if line.strip()]
original = next(row for row in rows if row['task_id'] == 'dev_real_07_l3600')
result = []
for suffix in ('cold', 'warm'):
    row = copy.deepcopy(original)
    row['eval_case_id'] = original['task_id']
    row['task_id'] = original['task_id'] + '__performance_' + suffix
    result.append(row)
target.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in result), encoding='utf-8')
PY
for DTYPE in bf16 int8; do
  echo "开始性能探针：$DTYPE $(date -Is)"
  CODE=0
  timeout --signal=TERM --kill-after=30s 420s "$PY" "$REPO/sft-data-gen/formal_sft_runner.py" evaluate --execute \
    --model "$MODEL" --eval-data "$OUT/probe-tasks.jsonl" --run-dir "$OUT/$DTYPE" --run-role baseline \
    --eval-weight-dtype "$DTYPE" --performance-probe --eval-max-seq-length 65536 \
    --eval-max-new-tokens 256 --eval-batch-size 1 --seed 3407 \
    --temperature 0.6 --top-p 0.95 --top-k 40 --min-p 0.05 > "$OUT/$DTYPE.log" 2>&1 || CODE=$?
  printf '%s\n' "$CODE" > "$OUT/$DTYPE.exit"
done
"$PY" - "$OUT" <<'PY'
import json
import sys
from pathlib import Path

out = Path(sys.argv[1])
report = {'scope': 'performance_only_not_quality', 'models': {}}
failed = False
for dtype in ('bf16', 'int8'):
    code = int((out / (dtype + '.exit')).read_text().strip())
    result_path = out / dtype / 'eval/baseline_generations.jsonl'
    rows = ([json.loads(line) for line in result_path.read_text(encoding='utf-8').splitlines() if line.strip()]
            if result_path.exists() else [])
    complete = code == 0 and len(rows) == 2 and all('generation_elapsed_seconds' in row for row in rows)
    failed = failed or not complete
    observations = []
    for row in rows:
        if 'generation_elapsed_seconds' not in row:
            observations.append({'task_id': row['task_id'], 'error': row.get('error'),
                'stop_source': row.get('stop_source')})
            continue
        elapsed = row['generation_elapsed_seconds']
        first = row['first_token_seconds']
        tokens = row['completion_tokens']
        observations.append({'task_id': row['task_id'], 'first_token_seconds': first,
            'elapsed_seconds': elapsed, 'completion_tokens': tokens,
            'decode_tokens_per_second': ((tokens - 1) / (elapsed - first)
                if first is not None and elapsed > first and tokens > 1 else None),
            'peak_allocated': row['memory']['peak_allocated'],
            'actual_seed': row['actual_seed']})
    report['models'][dtype] = {'exit_code': code, 'complete': complete, 'observations': observations}
(out / 'throughput.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, ensure_ascii=False))
raise SystemExit(1 if failed else 0)
PY
