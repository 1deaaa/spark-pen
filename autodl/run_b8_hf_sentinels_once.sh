#!/usr/bin/env bash
# B8 历史诊断复现：保留当时 3,072-token 围栏，不得用于当前模型价值门。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
ADAPTER="${SPARKPEN_ADAPTER:-/root/sparkpen-b8-96-step48-20260916-official/sft/checkpoints/adapter}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:-/root/sparkpen-b8-hf-sentinels-20260916-official}"
DEV="${REPO}/benchmark/tasks/independent_eval_v1/dev.jsonl"
FREEZE_EVAL="${REPO}/benchmark/independent_eval/freeze_eval.py"
RUNNER="${REPO}/sft-data-gen/formal_sft_runner.py"
SCORER="${REPO}/benchmark/independent_eval/offline_compare.py"
SUBSET="${OUTPUT_ROOT}/three-public-dev.jsonl"
HF_RUN="${OUTPUT_ROOT}/hf"
SCORE_DIR="${OUTPUT_ROOT}/score"
SCORE_JSON="${SCORE_DIR}/score.json"
EXPECTED_DEV_SHA="0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9"
DRY_RUN=1

TASK_IDS=(dev_real_02_l3600 dev_real_07_l3600 dev_real_01_l1200)

trap 'code=$?; echo "SparkPen B8 HF sentinels exit_code=${code} output=${OUTPUT_ROOT}"' EXIT

usage() {
  sed -n '1,2p' "$0"
  cat <<'EOF'

参数：
  --dry-run   校验静态输入并打印计划（默认，不加载模型）
  --execute   一次加载模型，串行运行两个 3600 长题和一个 1200 正对照

历史固定信封：HF Transformers、BitsAndBytes INT8 + B8 final LoRA、65,536 总窗口、
每题最多 3,072 completion tokens、greedy、seed 3407、efficient-expanded-gqa。
本脚本只复现已发生实验；当前云端价值评测必须使用 12,288-token 正式信封。
不训练、不读 blind、不跑 baseline、不执行 merge/Q8，也不自动关机。
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --execute) DRY_RUN=0 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "未知参数：$1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

require_path() {
  local label="$1" path="$2"
  if [[ ! -e "$path" ]]; then
    echo "$label 不存在：$path" >&2
    exit 2
  fi
}

for pair in \
  "Python|$PYTHON" \
  "HF 模型|$MODEL" \
  "B8 final adapter|$ADAPTER" \
  "公开 dev|$DEV" \
  "冻结校验器|$FREEZE_EVAL" \
  "formal runner|$RUNNER" \
  "离线评分器|$SCORER"; do
  require_path "${pair%%|*}" "${pair#*|}"
done

"$PYTHON" - "$DEV" "$MODEL" "$ADAPTER" "$EXPECTED_DEV_SHA" "${TASK_IDS[@]}" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

dev, model, adapter, expected_sha, *task_ids = sys.argv[1:]
dev = Path(dev).resolve()
model = Path(model).resolve()
adapter = Path(adapter).resolve()
actual_sha = hashlib.sha256(dev.read_bytes()).hexdigest()
if actual_sha != expected_sha:
    raise SystemExit(f"公开 dev hash 漂移：{actual_sha} != {expected_sha}")
if any("blind" in value.lower() for value in (str(dev), *task_ids)):
    raise SystemExit("B8 哨兵不得读取 blind")
rows = [json.loads(line) for line in dev.read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {str(row.get("task_id")): row for row in rows}
if len(by_id) != len(rows):
    raise SystemExit("公开 dev task_id 缺失或重复")
missing = [task_id for task_id in task_ids if task_id not in by_id]
if missing:
    raise SystemExit(f"公开 dev 缺少任务：{missing}")
for task_id in task_ids:
    if by_id[task_id].get("split") != "independent_eval_v1_dev":
        raise SystemExit(f"任务 split 异常：{task_id}")
for root, label in ((model, "model"), (adapter, "adapter")):
    if not root.is_dir() or not any(item.is_file() for item in root.rglob("*")):
        raise SystemExit(f"{label} 目录缺失或为空：{root}")
print(json.dumps({
    "status": "PASS",
    "dev_sha256": actual_sha,
    "task_ids": task_ids,
    "model": str(model),
    "adapter": str(adapter),
}, ensure_ascii=False))
PY

echo "B8 HF 三题计划：${TASK_IDS[*]}"
echo "信封：ctx=65536 / max_new_tokens=3072 / greedy / seed=3407 / efficient-expanded-gqa"
echo "模型只加载一次，三题串行；不训练、不读 blind、不 merge/Q8。"
if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[DRY-RUN] 不创建输出目录、不加载模型。"
  exit 0
fi

if [[ -e "$OUTPUT_ROOT" ]]; then
  echo "拒绝覆盖既有 B8 HF 输出：$OUTPUT_ROOT" >&2
  exit 2
fi
mkdir -p "$OUTPUT_ROOT"

"$PYTHON" "$FREEZE_EVAL" validate \
  --out-root "${REPO}/benchmark/tasks/independent_eval_v1" --split dev

"$PYTHON" - "$DEV" "$SUBSET" "${TASK_IDS[@]}" <<'PY'
import json
import sys
from pathlib import Path

source, output, *task_ids = sys.argv[1:]
rows = [json.loads(line) for line in Path(source).read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {str(row["task_id"]): row for row in rows}
payload = "".join(json.dumps(by_id[task_id], ensure_ascii=False, separators=(",", ":")) + "\n" for task_id in task_ids)
Path(output).write_text(payload, encoding="utf-8")
PY

"$PYTHON" "$RUNNER" evaluate --execute \
  --model "$MODEL" --adapter "$ADAPTER" --eval-data "$SUBSET" \
  --run-dir "$HF_RUN" --run-role sft \
  --eval-max-seq-length 65536 --eval-max-new-tokens 3072 \
  --eval-attention-backend efficient-expanded-gqa --seed 3407

"$PYTHON" "$SCORER" --score-only \
  --tasks "$SUBSET" --sft "$HF_RUN/eval/sft-generations.jsonl" \
  --output "$SCORE_DIR" --max-seq-length 65536

"$PYTHON" - "$HF_RUN/eval_report.json" "$HF_RUN/eval/sft-generations.jsonl" "$SCORE_JSON" "${TASK_IDS[@]}" <<'PY'
import json
import sys
from pathlib import Path

report_path, generations_path, score_path, *task_ids = sys.argv[1:]
report = json.loads(Path(report_path).read_text(encoding="utf-8"))
rows = [json.loads(line) for line in Path(generations_path).read_text(encoding="utf-8").splitlines() if line.strip()]
score = json.loads(Path(score_path).read_text(encoding="utf-8"))
generation = report.get("generation") or {}
actual_ids = [str(row.get("task_id")) for row in rows]
if report.get("status") != "PASS" or report.get("training_performed") is not False:
    raise SystemExit("B8 HF eval report 状态或 training_performed 异常")
if generation.get("task_count") != 3 or actual_ids != task_ids:
    raise SystemExit(f"B8 HF 三题身份/顺序异常：{actual_ids}")
config = report.get("config") or {}
expected = {
    "eval_max_seq_length": 65536,
    "eval_max_new_tokens": 3072,
    "eval_attention_backend": "efficient-expanded-gqa",
    "seed": 3407,
}
for key, value in expected.items():
    if config.get(key) != value:
        raise SystemExit(f"B8 HF 配置漂移：{key}={config.get(key)!r} != {value!r}")
if score.get("status") != "PASS" or len(score.get("rows") or []) != 3:
    raise SystemExit("B8 HF 离线评分未形成三行 PASS")
print("B8 HF 三题门 PASS：单次加载 / 3 tasks / 固定信封 / score-only")
PY

echo "B8 HF 三题评测完成：$OUTPUT_ROOT"
