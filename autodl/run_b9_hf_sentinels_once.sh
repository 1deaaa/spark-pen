#!/usr/bin/env bash
# B9 任一 adapter 的云端 HF INT8 三题哨兵；使用正式 65K/12K 评测信封。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
ADAPTER="${SPARKPEN_ADAPTER:?必须通过 SPARKPEN_ADAPTER 指定 B9 adapter}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:?必须通过 SPARKPEN_OUTPUT 指定全新输出目录}"
EVAL_BATCH_SIZE="${SPARKPEN_EVAL_BATCH_SIZE:-1}"
DEV="${REPO}/benchmark/tasks/independent_eval_v1/dev.jsonl"
FREEZE_EVAL="${REPO}/benchmark/independent_eval/freeze_eval.py"
RUNNER="${REPO}/sft-data-gen/formal_sft_runner.py"
SCORER="${REPO}/benchmark/independent_eval/offline_compare.py"
SUBSET="${OUTPUT_ROOT}/three-public-dev.jsonl"
HF_RUN="${OUTPUT_ROOT}/hf"
SCORE_DIR="${OUTPUT_ROOT}/score"
EXPECTED_DEV_SHA="0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9"
TASK_IDS=(dev_real_02_l3600 dev_real_07_l3600 dev_real_01_l1200)
DRY_RUN=1

trap 'code=$?; echo "SparkPen B9 HF sentinels exit_code=${code} output=${OUTPUT_ROOT}"' EXIT

usage() {
  cat <<'EOF'
B9 云端 HF INT8 三题哨兵。

参数：
  --dry-run   校验输入并打印计划（默认）
  --execute   单次加载模型，按指定 batch 生成三题并离线评分

固定信封：65,536 总上下文、每题最多 12,288 completion tokens、greedy、seed 3407。
12,288 只防止无限循环，不是正文目标；触顶必须登记为基础设施截断。
不训练、不读 blind、不跑 baseline、不 merge/Q8、不自动关机。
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

[[ "$EVAL_BATCH_SIZE" =~ ^[1-9][0-9]*$ ]] || {
  echo "SPARKPEN_EVAL_BATCH_SIZE 必须为正整数：$EVAL_BATCH_SIZE" >&2
  exit 2
}

require_path() {
  local name="$1" path="$2"
  [[ -e "$path" ]] || { echo "$name 不存在：$path" >&2; exit 2; }
}

for pair in \
  "Python|$PYTHON" \
  "HF 模型|$MODEL" \
  "B9 final adapter|$ADAPTER" \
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
    raise SystemExit("B9 哨兵不得读取 blind")
rows = [json.loads(line) for line in dev.read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {str(row.get("task_id")): row for row in rows}
if len(by_id) != len(rows) or any(task_id not in by_id for task_id in task_ids):
    raise SystemExit("公开 dev task_id 缺失、重复或不完整")
for root, label in ((model, "model"), (adapter, "adapter")):
    if not root.is_dir() or not any(item.is_file() for item in root.rglob("*")):
        raise SystemExit(f"{label} 目录缺失或为空：{root}")
print(json.dumps({"status": "PASS", "dev_sha256": actual_sha, "task_ids": task_ids}, ensure_ascii=False))
PY

echo "B9 HF 三题：${TASK_IDS[*]}"
echo "信封：ctx=65536 / max_new_tokens=12288 / greedy / seed=3407 / attention=auto / batch=${EVAL_BATCH_SIZE}"
if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[DRY-RUN] 不创建输出目录、不加载模型。"
  exit 0
fi

[[ ! -e "$OUTPUT_ROOT" ]] || { echo "拒绝覆盖既有 B9 HF 输出：$OUTPUT_ROOT" >&2; exit 2; }
mkdir -p "$OUTPUT_ROOT"
"$PYTHON" "$FREEZE_EVAL" validate --out-root "${REPO}/benchmark/tasks/independent_eval_v1" --split dev
"$PYTHON" - "$DEV" "$SUBSET" "${TASK_IDS[@]}" <<'PY'
import json
import sys
from pathlib import Path

source, output, *task_ids = sys.argv[1:]
rows = [json.loads(line) for line in Path(source).read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {str(row["task_id"]): row for row in rows}
Path(output).write_text("".join(json.dumps(by_id[task_id], ensure_ascii=False) + "\n" for task_id in task_ids), encoding="utf-8")
PY

"$PYTHON" "$RUNNER" evaluate --execute \
  --model "$MODEL" --adapter "$ADAPTER" --eval-data "$SUBSET" \
  --run-dir "$HF_RUN" --run-role sft \
  --eval-max-seq-length 65536 --eval-max-new-tokens 12288 \
  --eval-batch-size "$EVAL_BATCH_SIZE" --eval-attention-backend auto --seed 3407

"$PYTHON" "$SCORER" --score-only \
  --tasks "$SUBSET" --sft "$HF_RUN/eval/sft_generations.jsonl" \
  --output "$SCORE_DIR" --max-seq-length 65536

"$PYTHON" - "$HF_RUN/eval_report.json" "$SCORE_DIR/score.json" "$EVAL_BATCH_SIZE" "${TASK_IDS[@]}" <<'PY'
import json
import sys
from pathlib import Path

report_path, score_path, requested_batch_size, *task_ids = sys.argv[1:]
requested_batch_size = int(requested_batch_size)
report = json.loads(Path(report_path).read_text(encoding="utf-8"))
score = json.loads(Path(score_path).read_text(encoding="utf-8"))
generation = report.get("generation") or {}
if report.get("status") != "PASS" or report.get("training_performed") is not False:
    raise SystemExit(f"B9 HF 评测失败：{report.get('status')} {report.get('error')}")
if [row.get("task_id") for row in generation.get("results") or []] != task_ids:
    raise SystemExit("B9 HF 三题身份或顺序异常")
config = report.get("config") or {}
expected = {
    "eval_max_seq_length": 65536,
    "eval_max_new_tokens": 12288,
    "eval_batch_size": requested_batch_size,
    "eval_attention_backend": "auto",
    "seed": 3407,
}
for key, value in expected.items():
    if config.get(key) != value:
        raise SystemExit(f"B9 HF 配置漂移：{key}={config.get(key)!r} != {value!r}")
effective_batch_size = min(requested_batch_size, len(task_ids))
if generation.get("requested_inference_batch_size") != requested_batch_size:
    raise SystemExit("B9 HF requested batch 记录异常")
if generation.get("effective_inference_batch_size") != effective_batch_size:
    raise SystemExit("B9 HF effective batch 记录异常")
if not (generation.get("peak_allocated_request") or {}).get("memory", {}).get("peak_allocated"):
    raise SystemExit("B9 HF 缺少 batch 峰值显存证据")
if score.get("status") != "PASS" or (score.get("summary") or {}).get("task_count") != 3:
    raise SystemExit("B9 HF 离线评分未形成三行 PASS")
print(
    "B9 HF 三题门 PASS：正式 65K/12K 信封、单次加载、"
    f"batch={effective_batch_size}、3 tasks、score-only"
)
PY

echo "B9 HF 三题评测完成：$OUTPUT_ROOT"
