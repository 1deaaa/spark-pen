#!/usr/bin/env bash
# B1：冻结校验 -> 64 步定向 SFT -> adapter 独立重载 -> 8 条公开 dev 评测。
# 默认只做只读冻结校验并打印计划；真实执行必须显式传 --execute。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:-${DATA_ROOT}/unsloth/outputs/sparkpen-b1-$(date +%Y%m%d-%H%M%S)}"

FREEZE_ROOT="${SPARKPEN_B1_FREEZE_ROOT:-${REPO}/.tmp/b1-20260914/retries/attempt-011}"
MANIFEST="${SPARKPEN_B1_MANIFEST:-${FREEZE_ROOT}/sparkpen-b1-freeze-v1.json}"
PLAN="${SPARKPEN_B1_PLAN:-${REPO}/.tmp/b1-20260914/plan.json}"
TRAIN_DATA="${SPARKPEN_B1_DATA:-${FREEZE_ROOT}/b1-combined-32.jsonl}"
COMMISSIONS="${SPARKPEN_B1_COMMISSIONS:-${FREEZE_ROOT}/b1-combined-32-commissions.jsonl}"
DATA_AUDIT="${SPARKPEN_B1_DATA_AUDIT:-${FREEZE_ROOT}/b1-data-audit.jsonl}"
CONTEXT_PREFLIGHT="${SPARKPEN_B1_CONTEXT_PREFLIGHT:-${FREEZE_ROOT}/b1-context-preflight.json}"
NEW_ASSEMBLY="${SPARKPEN_B1_NEW_ASSEMBLY:-${FREEZE_ROOT}/new-24.jsonl}"
NEW_ASSEMBLY_MANIFEST="${SPARKPEN_B1_NEW_ASSEMBLY_MANIFEST:-${FREEZE_ROOT}/new-24-assembly-manifest.json}"
NEW_COMMISSIONS="${SPARKPEN_B1_NEW_COMMISSIONS:-${FREEZE_ROOT}/new-24-commissions.jsonl}"
REPLAY_SOURCE_MAP="${SPARKPEN_B1_REPLAY_SOURCE_MAP:-${FREEZE_ROOT}/replay-source-map.json}"

DEV_ROOT="${SPARKPEN_DEV_ROOT:-${REPO}/benchmark/tasks/independent_eval_v1}"
DEV_MANIFEST="${SPARKPEN_DEV_MANIFEST:-${DEV_ROOT}/manifest.json}"
DEV_DATA="${SPARKPEN_DEV_DATA:-${DEV_ROOT}/dev.jsonl}"
TRAIN_ENTRYPOINT="${SPARKPEN_TRAIN_ENTRYPOINT:-${REPO}/sft-data-gen/formal_sft_runner.py}"
FREEZE_CHECKER="${REPO}/autodl/check_b1_freeze.py"

PRELAUNCH_RUN_DIR="${OUTPUT_ROOT}/prelaunch"
SFT_RUN_DIR="${OUTPUT_ROOT}/sft"
FINAL_EVAL_RUN_DIR="${OUTPUT_ROOT}/dev-final"
FINAL_ADAPTER="${SFT_RUN_DIR}/checkpoints/adapter"

MAX_SEQ_LENGTH=16384
EVAL_MAX_SEQ_LENGTH=65536
BATCH_SIZE=1
MAX_STEPS=64
EPOCHS=2
LEARNING_RATE=1e-4
CHECKPOINT_EVERY=32
EVAL_MAX_NEW_TOKENS=12288
SEED=3407
LABEL_RECIPE=final_only_v1
DRY_RUN=1

usage() {
  sed -n '1,3p' "$0"
  cat <<'EOF'

参数：
  --dry-run   校验 B1 冻结物与公开 dev，并打印完整命令（默认）
  --execute   执行训练及 final adapter 的 8 条公开 dev 评测

不会读取 blind，不重跑 baseline，不调用 AGY，不下载模型，不自动 merge/Q8。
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

say_cmd() {
  printf '+ '
  printf '%q ' "$@"
  printf '\n'
}

run_cmd() {
  say_cmd "$@"
  if [[ "$DRY_RUN" -eq 0 ]]; then
    "$@"
  fi
}

require_file() {
  local name="$1" path="$2"
  if [[ ! -f "$path" && ! -d "$path" ]]; then
    echo "$name 不存在：$path" >&2
    return 1
  fi
}

check_prelaunch() {
  "$PYTHON" - "$PRELAUNCH_RUN_DIR/dry_run.json" <<'PY'
import json
import sys
from pathlib import Path

plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if plan.get("status") != "READY":
    raise SystemExit(f"B1 prelaunch 未就绪：{plan.get('status')}")
if (plan.get("data", {}).get("row_count"), plan.get("eval", {}).get("row_count")) != (32, 8):
    raise SystemExit("B1 prelaunch 不是 32 train / 8 dev")
if (plan.get("requested_steps"), plan.get("checkpoint_every")) != (64, 32):
    raise SystemExit("B1 prelaunch 不是 64 steps / checkpoint 32")
config = plan.get("config") or {}
expected = {
    "max_seq_length": 16384,
    "batch_size": 1,
    "epochs_requested": 2,
    "learning_rate": 1e-4,
    "label_recipe": "final_only_v1",
    "merge_after_training": False,
}
for key, value in expected.items():
    if config.get(key) != value:
        raise SystemExit(f"B1 prelaunch 配置漂移：{key}={config.get(key)!r} != {value!r}")
print("B1 formal prelaunch PASS：32 train / 8 dev / 64 steps / adapter-only")
PY
}

check_training() {
  "$PYTHON" - "$SFT_RUN_DIR/training_report.json" "$SFT_RUN_DIR" <<'PY'
import json
import sys
from pathlib import Path

report_path, run_dir = map(Path, sys.argv[1:])
report = json.loads(report_path.read_text(encoding="utf-8"))
if report.get("status") != "PASS":
    raise SystemExit(f"B1 训练失败：{report.get('status')} {report.get('error')}")
training = report.get("training") or {}
if training.get("steps") != 64 or training.get("samples") != 32 or training.get("batch_size") != 1:
    raise SystemExit("B1 训练报告配置漂移")
if not (run_dir / "checkpoints" / "step-000032").is_dir():
    raise SystemExit("B1 step-32 adapter 缺失")
if not (run_dir / "checkpoints" / "adapter").is_dir():
    raise SystemExit("B1 final adapter 缺失")
if (report.get("reload") or {}).get("status") != "PASS":
    raise SystemExit("B1 final adapter 独立重载失败")
if (report.get("merge") or {}).get("status") != "SKIPPED":
    raise SystemExit("B1 本轮应显式跳过 merge")
peak = training.get("peak_allocated_batch") or {}
if not peak or not (peak.get("memory") or {}).get("peak_allocated"):
    raise SystemExit("B1 训练峰值显存证据缺失")
print("B1 训练门 PASS：step-32、final adapter、独立重载与显存证据完整")
PY
}

check_final_eval() {
  "$PYTHON" - "$FINAL_EVAL_RUN_DIR/eval_report.json" <<'PY'
import json
import sys
from pathlib import Path

report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
generation = report.get("generation") or {}
if report.get("status") != "PASS" or generation.get("status") != "PASS":
    raise SystemExit(f"B1 final dev 推理失败：{report.get('status')} {report.get('error')}")
if generation.get("task_count") != 8:
    raise SystemExit("B1 final dev 不是 8 题")
if not (generation.get("peak_allocated_request") or {}).get("memory", {}).get("peak_allocated"):
    raise SystemExit("B1 dev 推理峰值显存证据缺失")
print("B1 final dev 生成门 PASS：8/8 请求完成且显存证据完整")
PY
}

for pair in \
  "SparkPen 根目录|$REPO" \
  "B1 manifest|$MANIFEST" \
  "B1 plan|$PLAN" \
  "B1 data|$TRAIN_DATA" \
  "B1 commissions|$COMMISSIONS" \
  "B1 data audit|$DATA_AUDIT" \
  "B1 context preflight|$CONTEXT_PREFLIGHT" \
  "B1 new assembly|$NEW_ASSEMBLY" \
  "B1 new assembly manifest|$NEW_ASSEMBLY_MANIFEST" \
  "B1 new commissions|$NEW_COMMISSIONS" \
  "B1 replay source map|$REPLAY_SOURCE_MAP" \
  "公开 dev manifest|$DEV_MANIFEST" \
  "公开 dev|$DEV_DATA" \
  "B1 freeze checker|$FREEZE_CHECKER" \
  "formal runner|$TRAIN_ENTRYPOINT"; do
  require_file "${pair%%|*}" "${pair#*|}"
done

FREEZE_ARGS=(
  --manifest "$MANIFEST" --plan "$PLAN" --data "$TRAIN_DATA" --commissions "$COMMISSIONS"
  --new-assembly "$NEW_ASSEMBLY" --new-assembly-manifest "$NEW_ASSEMBLY_MANIFEST"
  --new-commissions "$NEW_COMMISSIONS" --replay-source-map "$REPLAY_SOURCE_MAP"
  --data-audit "$DATA_AUDIT" --context-preflight "$CONTEXT_PREFLIGHT"
  --dev-manifest "$DEV_MANIFEST" --dev "$DEV_DATA" --max-seq-length "$MAX_SEQ_LENGTH"
)

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[DRY-RUN] 执行只读冻结门；随后只打印训练与评测命令。"
  "$PYTHON" "$FREEZE_CHECKER" "${FREEZE_ARGS[@]}"
else
  require_file "HF Transformers 模型" "$MODEL"
  mkdir -p "$OUTPUT_ROOT"
  "$PYTHON" "$FREEZE_CHECKER" "${FREEZE_ARGS[@]}" --output "$OUTPUT_ROOT/b1-freeze-gate.json"
fi

run_cmd "$PYTHON" "$TRAIN_ENTRYPOINT" prelaunch \
  --model "$MODEL" --data "$TRAIN_DATA" --commissions "$COMMISSIONS" --eval-data "$DEV_DATA" \
  --run-dir "$PRELAUNCH_RUN_DIR" --max-seq-length "$MAX_SEQ_LENGTH" \
  --eval-max-seq-length "$EVAL_MAX_SEQ_LENGTH" --batch-size "$BATCH_SIZE" \
  --steps "$MAX_STEPS" --epochs "$EPOCHS" --seed "$SEED" --learning-rate "$LEARNING_RATE" \
  --checkpoint-every "$CHECKPOINT_EVERY" --eval-max-new-tokens "$EVAL_MAX_NEW_TOKENS" \
  --label-recipe "$LABEL_RECIPE" --skip-merge
if [[ "$DRY_RUN" -eq 0 ]]; then
  check_prelaunch
fi

run_cmd "$PYTHON" "$TRAIN_ENTRYPOINT" launch --execute \
  --model "$MODEL" --data "$TRAIN_DATA" --commissions "$COMMISSIONS" \
  --run-dir "$SFT_RUN_DIR" --max-seq-length "$MAX_SEQ_LENGTH" \
  --eval-max-seq-length "$EVAL_MAX_SEQ_LENGTH" --batch-size "$BATCH_SIZE" \
  --steps "$MAX_STEPS" --epochs "$EPOCHS" --seed "$SEED" --learning-rate "$LEARNING_RATE" \
  --checkpoint-every "$CHECKPOINT_EVERY" --eval-max-new-tokens "$EVAL_MAX_NEW_TOKENS" \
  --label-recipe "$LABEL_RECIPE" --skip-merge
if [[ "$DRY_RUN" -eq 0 ]]; then
  check_training
fi

run_cmd "$PYTHON" "$TRAIN_ENTRYPOINT" evaluate --execute \
  --model "$MODEL" --adapter "$FINAL_ADAPTER" --eval-data "$DEV_DATA" \
  --run-dir "$FINAL_EVAL_RUN_DIR" --run-role sft \
  --eval-max-seq-length "$EVAL_MAX_SEQ_LENGTH" --eval-max-new-tokens "$EVAL_MAX_NEW_TOKENS" \
  --eval-attention-backend auto --seed "$SEED"
if [[ "$DRY_RUN" -eq 0 ]]; then
  check_final_eval
fi

say_cmd "$PYTHON" "$REPO/benchmark/independent_eval/offline_compare.py" \
  --score-only --tasks "$DEV_DATA" --sft "$FINAL_EVAL_RUN_DIR/eval/sft_generations.jsonl" \
  --output "$OUTPUT_ROOT/dev-score" --eval-manifest "$DEV_MANIFEST" \
  --max-seq-length "$EVAL_MAX_SEQ_LENGTH"
if [[ "$DRY_RUN" -eq 0 ]]; then
  "$PYTHON" "$REPO/benchmark/independent_eval/offline_compare.py" \
    --score-only --tasks "$DEV_DATA" --sft "$FINAL_EVAL_RUN_DIR/eval/sft_generations.jsonl" \
    --output "$OUTPUT_ROOT/dev-score" --eval-manifest "$DEV_MANIFEST" \
    --max-seq-length "$EVAL_MAX_SEQ_LENGTH"
fi

echo "B1 流程完成：$OUTPUT_ROOT"
