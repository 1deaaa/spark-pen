#!/usr/bin/env bash
# B8：同一 96 条数据只训练 48 步，保存 step-24/final adapter；默认仅 dry-run。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:-${DATA_ROOT}/unsloth/outputs/sparkpen-b8-96-step48-$(date +%Y%m%d-%H%M%S)}"
FREEZE_ROOT="${SPARKPEN_96_FREEZE_ROOT:-${REPO}/.tmp/r2-380-production/final/combined-108-20260915}"
TRAIN_ENTRYPOINT="${SPARKPEN_TRAIN_ENTRYPOINT:-${REPO}/sft-data-gen/formal_sft_runner.py}"
FREEZE_CHECKER="${REPO}/autodl/check_b8_96_step48_freeze.py"
TRAIN_DATA="${FREEZE_ROOT}/r2_r3_b1_20260915_96.jsonl"
COMMISSIONS="${FREEZE_ROOT}/r2_r3_b1_20260915_96_commissions.jsonl"
PRELAUNCH_RUN_DIR="${OUTPUT_ROOT}/prelaunch"
SFT_RUN_DIR="${OUTPUT_ROOT}/sft"

MAX_SEQ_LENGTH=16384
EVAL_MAX_SEQ_LENGTH=65536
BATCH_SIZE=1
MAX_STEPS=48
EPOCHS=2
LEARNING_RATE=1e-4
CHECKPOINT_EVERY=24
EVAL_MAX_NEW_TOKENS=12288
SEED=3407
LABEL_RECIPE=final_only_v1
DRY_RUN=1

trap 'code=$?; echo "SparkPen B8 runner exit_code=${code} output=${OUTPUT_ROOT}"' EXIT

usage() {
  sed -n '1,2p' "$0"
  cat <<'EOF'

参数：
  --dry-run   校验冻结输入并打印计划（默认，不加载模型）
  --execute   执行 48 步训练，保存 step-24/final adapter 和有限重载哨兵

固定变量：96 条、batch 1、16,384 context、INT8 LoRA/BF16 compute、lr 1e-4、seed 3407。
相对 192-step 参考实验唯一主要变化是 optimizer steps=48；requested epochs 保留为 2，
实际训练强度由 steps 优先，effective epochs 应为 0.5。本入口不评测、不 merge/Q8、不关机。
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
  local name="$1" path="$2"
  if [[ ! -e "$path" ]]; then
    echo "$name 不存在：$path" >&2
    exit 2
  fi
}

check_prelaunch() {
  "$PYTHON" - "$PRELAUNCH_RUN_DIR/dry_run.json" <<'PY'
import json
import sys
from pathlib import Path

plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if plan.get("status") != "READY" or plan.get("data", {}).get("row_count") != 96:
    raise SystemExit("B8 prelaunch 未就绪或训练行数不是 96")
if plan.get("eval", {}).get("status") != "NOT_RUN":
    raise SystemExit("B8 云端 prelaunch 不得带 baseline/dev")
if (plan.get("requested_steps"), plan.get("checkpoint_every")) != (48, 24):
    raise SystemExit("B8 prelaunch 不是 48 steps / checkpoint 24")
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
        raise SystemExit(f"B8 prelaunch 配置漂移：{key}={config.get(key)!r} != {value!r}")
print("B8 prelaunch PASS：96 train / 48 steps / checkpoint 24 / adapter-only")
PY
}

check_training() {
  "$PYTHON" - "$SFT_RUN_DIR/training_report.json" "$SFT_RUN_DIR" <<'PY'
import json
import sys
from pathlib import Path

report_path, run_dir = map(Path, sys.argv[1:])
report = json.loads(report_path.read_text(encoding="utf-8"))
training = report.get("training") or {}
if report.get("status") != "PASS":
    raise SystemExit(f"B8 训练失败：{report.get('error')}")
if (training.get("steps"), training.get("samples"), training.get("batch_size")) != (48, 96, 1):
    raise SystemExit("B8 训练报告不是 96 条 / batch 1 / 48 steps")
if report.get("effective_steps") != 48 or abs(float(report.get("effective_epochs") or 0) - 0.5) > 1e-9:
    raise SystemExit("B8 effective steps/epochs 漂移")
config = report.get("config") or {}
if config.get("merge_after_training") is not False or config.get("load_in_8bit") is not True:
    raise SystemExit("B8 意外启用 merge 或未启用 INT8")
if not (run_dir / "checkpoints" / "step-000024").is_dir():
    raise SystemExit("B8 step-000024 adapter 缺失")
if not (run_dir / "checkpoints" / "adapter").is_dir():
    raise SystemExit("B8 final adapter 缺失")
if [item.get("step") for item in training.get("checkpoint_reports") or []] != [24]:
    raise SystemExit("B8 checkpoint 报告不是唯一 step-24")
if (report.get("reload") or {}).get("status") != "PASS":
    raise SystemExit("B8 final adapter 独立重载失败")
if (report.get("merge") or {}).get("status") != "SKIPPED":
    raise SystemExit("B8 不得执行 BF16 merge")
if (report.get("eval") or {}).get("status") != "NOT_RUN":
    raise SystemExit("B8 不得生成云端 baseline/dev")
memory = ((training.get("peak_allocated_batch") or {}).get("memory") or {})
if not memory.get("peak_allocated") or not memory.get("peak_reserved"):
    raise SystemExit("B8 缺少训练峰值显存证据")
reload_path = run_dir / "reload_report.json"
reload_report = json.loads(reload_path.read_text(encoding="utf-8"))
if reload_report.get("status") != "PASS" or int(reload_report.get("generated_token_count") or 0) <= 0:
    raise SystemExit("B8 有限 HF 重载哨兵失败")
print("B8 训练门 PASS：step-24、final adapter、重载哨兵与显存证据完整")
PY
}

for pair in \
  "SparkPen 根目录|$REPO" \
  "B8 冻结检查器|$FREEZE_CHECKER" \
  "96 条 SFT data|$TRAIN_DATA" \
  "96 条 commissions|$COMMISSIONS" \
  "formal runner|$TRAIN_ENTRYPOINT"; do
  require_path "${pair%%|*}" "${pair#*|}"
done

if [[ "$DRY_RUN" -eq 0 ]]; then
  require_path "HF Transformers 模型" "$MODEL"
  if [[ -e "$OUTPUT_ROOT" ]]; then
    echo "拒绝覆盖既有 B8 输出：$OUTPUT_ROOT" >&2
    exit 2
  fi
  mkdir -p "$OUTPUT_ROOT"
  "$PYTHON" "$FREEZE_CHECKER" --freeze-root "$FREEZE_ROOT" --output "$OUTPUT_ROOT/b8-freeze-gate.json"
else
  echo "[DRY-RUN] 只读校验冻结输入并打印 B8 计划；不加载模型、不读取 dev/blind。"
  "$PYTHON" "$FREEZE_CHECKER" --freeze-root "$FREEZE_ROOT"
fi

COMMON_ARGS=(
  --model "$MODEL" --data "$TRAIN_DATA" --commissions "$COMMISSIONS"
  --max-seq-length "$MAX_SEQ_LENGTH" --eval-max-seq-length "$EVAL_MAX_SEQ_LENGTH"
  --batch-size "$BATCH_SIZE" --steps "$MAX_STEPS" --epochs "$EPOCHS"
  --seed "$SEED" --learning-rate "$LEARNING_RATE" --checkpoint-every "$CHECKPOINT_EVERY"
  --eval-max-new-tokens "$EVAL_MAX_NEW_TOKENS" --label-recipe "$LABEL_RECIPE" --skip-merge
)

if [[ "$DRY_RUN" -eq 1 ]]; then
  printf '+ %q ' "$PYTHON" "$TRAIN_ENTRYPOINT" prelaunch --run-dir "$PRELAUNCH_RUN_DIR" "${COMMON_ARGS[@]}"
  printf '\n'
  printf '+ %q ' "$PYTHON" "$TRAIN_ENTRYPOINT" launch --execute --run-dir "$SFT_RUN_DIR" "${COMMON_ARGS[@]}"
  printf '\n'
  echo "[DRY-RUN] 已打印 B8 48-step 命令；不会训练、评测、merge/Q8 或 shutdown。"
  exit 0
fi

"$PYTHON" "$TRAIN_ENTRYPOINT" prelaunch --run-dir "$PRELAUNCH_RUN_DIR" "${COMMON_ARGS[@]}"
check_prelaunch
"$PYTHON" "$TRAIN_ENTRYPOINT" launch --execute --run-dir "$SFT_RUN_DIR" "${COMMON_ARGS[@]}"
check_training
echo "B8 训练完成：$OUTPUT_ROOT"
echo "同步 step-000024、final adapter、training_report、reload_report、freeze gate 和日志后再关机。"
