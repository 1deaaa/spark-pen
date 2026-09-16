#!/usr/bin/env bash
# B9：同一 96 条数据完整训练一轮，并把学习率降至 5e-5；默认仅 dry-run。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:-${DATA_ROOT}/unsloth/outputs/sparkpen-b9-96-step96-lr5e5-$(date +%Y%m%d-%H%M%S)}"
FREEZE_ROOT="${SPARKPEN_96_FREEZE_ROOT:-${REPO}/.tmp/r2-380-production/final/combined-108-20260915}"
TRAIN_ENTRYPOINT="${SPARKPEN_TRAIN_ENTRYPOINT:-${REPO}/sft-data-gen/formal_sft_runner.py}"
FREEZE_CHECKER="${REPO}/autodl/check_b9_96_step96_lr5e5_freeze.py"
TRAIN_DATA="${FREEZE_ROOT}/r2_r3_b1_20260915_96.jsonl"
COMMISSIONS="${FREEZE_ROOT}/r2_r3_b1_20260915_96_commissions.jsonl"
PRELAUNCH_RUN_DIR="${OUTPUT_ROOT}/prelaunch"
SFT_RUN_DIR="${OUTPUT_ROOT}/sft"

DRY_RUN=1
trap 'code=$?; echo "SparkPen B9 runner exit_code=${code} output=${OUTPUT_ROOT}"' EXIT

usage() {
  cat <<'EOF'
B9：96 条完整一轮低学习率训练。

参数：
  --dry-run   校验冻结输入并打印计划（默认，不加载模型）
  --execute   执行 96 步训练，保存 step-48/final adapter 和有限重载哨兵

固定变量：batch 1、16,384 训练上下文、INT8 LoRA/BF16 compute、rank/alpha 16、
seed 3407、final_only_v1。B9 使用 96 steps / 1 epoch / lr 5e-5。
不跑 baseline/dev，不读 blind，不 merge/Q8，不自动关机。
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
  [[ -e "$path" ]] || { echo "$name 不存在：$path" >&2; exit 2; }
}

check_prelaunch() {
  "$PYTHON" - "$PRELAUNCH_RUN_DIR/dry_run.json" <<'PY'
import json
import sys
from pathlib import Path

plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if plan.get("status") != "READY" or plan.get("data", {}).get("row_count") != 96:
    raise SystemExit("B9 prelaunch 未就绪或训练行数不是 96")
if plan.get("eval", {}).get("status") != "NOT_RUN":
    raise SystemExit("B9 云端 prelaunch 不得带 baseline/dev")
if (plan.get("requested_steps"), plan.get("checkpoint_every")) != (96, 48):
    raise SystemExit("B9 prelaunch 不是 96 steps / checkpoint 48")
config = plan.get("config") or {}
expected = {
    "max_seq_length": 16384,
    "batch_size": 1,
    "epochs_requested": 1,
    "learning_rate": 5e-5,
    "label_recipe": "final_only_v1",
    "merge_after_training": False,
}
for key, value in expected.items():
    if config.get(key) != value:
        raise SystemExit(f"B9 prelaunch 配置漂移：{key}={config.get(key)!r} != {value!r}")
print("B9 prelaunch PASS：96 train / 96 steps / checkpoint 48 / lr 5e-5")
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
    raise SystemExit(f"B9 训练失败：{report.get('error')}")
if (training.get("steps"), training.get("samples"), training.get("batch_size")) != (96, 96, 1):
    raise SystemExit("B9 训练报告不是 96 条 / batch 1 / 96 steps")
if report.get("effective_steps") != 96 or abs(float(report.get("effective_epochs") or 0) - 1.0) > 1e-9:
    raise SystemExit("B9 effective steps/epochs 漂移")
config = report.get("config") or {}
if config.get("learning_rate") != 5e-5 or config.get("epochs_requested") != 1:
    raise SystemExit("B9 学习率或 epoch 漂移")
if config.get("merge_after_training") is not False or config.get("load_in_8bit") is not True:
    raise SystemExit("B9 意外启用 merge 或未启用 INT8")
if not (run_dir / "checkpoints" / "step-000048").is_dir():
    raise SystemExit("B9 step-000048 adapter 缺失")
if not (run_dir / "checkpoints" / "adapter").is_dir():
    raise SystemExit("B9 final adapter 缺失")
if [item.get("step") for item in training.get("checkpoint_reports") or []] != [48]:
    raise SystemExit("B9 checkpoint 报告不是唯一 step-48")
if (report.get("reload") or {}).get("status") != "PASS":
    raise SystemExit("B9 final adapter 独立重载失败")
if (report.get("merge") or {}).get("status") != "SKIPPED":
    raise SystemExit("B9 不得执行 BF16 merge")
if (report.get("eval") or {}).get("status") != "NOT_RUN":
    raise SystemExit("B9 不得在训练入口生成 dev")
memory = ((training.get("peak_allocated_batch") or {}).get("memory") or {})
if not memory.get("peak_allocated") or not memory.get("peak_reserved"):
    raise SystemExit("B9 缺少训练峰值显存证据")
reload_report = json.loads((run_dir / "reload_report.json").read_text(encoding="utf-8"))
if reload_report.get("status") != "PASS" or int(reload_report.get("generated_token_count") or 0) <= 0:
    raise SystemExit("B9 有限 HF 重载哨兵失败")
print("B9 训练门 PASS：step-48、final adapter、重载哨兵与显存证据完整")
PY
}

for pair in \
  "SparkPen 根目录|$REPO" \
  "B9 冻结检查器|$FREEZE_CHECKER" \
  "96 条 SFT data|$TRAIN_DATA" \
  "96 条 commissions|$COMMISSIONS" \
  "formal runner|$TRAIN_ENTRYPOINT"; do
  require_path "${pair%%|*}" "${pair#*|}"
done

if [[ "$DRY_RUN" -eq 0 ]]; then
  require_path "HF Transformers 模型" "$MODEL"
  [[ ! -e "$OUTPUT_ROOT" ]] || { echo "拒绝覆盖既有 B9 输出：$OUTPUT_ROOT" >&2; exit 2; }
  mkdir -p "$OUTPUT_ROOT"
  "$PYTHON" "$FREEZE_CHECKER" --freeze-root "$FREEZE_ROOT" --output "$OUTPUT_ROOT/b9-freeze-gate.json"
else
  echo "[DRY-RUN] 只读校验冻结输入并打印 B9 计划；不加载模型、不读 dev/blind。"
  "$PYTHON" "$FREEZE_CHECKER" --freeze-root "$FREEZE_ROOT"
fi

COMMON_ARGS=(
  --model "$MODEL" --data "$TRAIN_DATA" --commissions "$COMMISSIONS"
  --max-seq-length 16384 --eval-max-seq-length 65536 --batch-size 1
  --steps 96 --epochs 1 --seed 3407 --learning-rate 5e-5 --checkpoint-every 48
  --eval-max-new-tokens 12288 --label-recipe final_only_v1 --skip-merge
)

if [[ "$DRY_RUN" -eq 1 ]]; then
  printf '+ %q ' "$PYTHON" "$TRAIN_ENTRYPOINT" prelaunch --run-dir "$PRELAUNCH_RUN_DIR" "${COMMON_ARGS[@]}"
  printf '\n'
  printf '+ %q ' "$PYTHON" "$TRAIN_ENTRYPOINT" launch --execute --run-dir "$SFT_RUN_DIR" "${COMMON_ARGS[@]}"
  printf '\n'
  echo "[DRY-RUN] 不训练、不评测、不 merge/Q8、不关机。"
  exit 0
fi

"$PYTHON" "$TRAIN_ENTRYPOINT" prelaunch --run-dir "$PRELAUNCH_RUN_DIR" "${COMMON_ARGS[@]}"
check_prelaunch
"$PYTHON" "$TRAIN_ENTRYPOINT" launch --execute --run-dir "$SFT_RUN_DIR" "${COMMON_ARGS[@]}"
check_training
echo "B9 训练完成：$OUTPUT_ROOT"
