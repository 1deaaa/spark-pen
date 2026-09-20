#!/usr/bin/env bash
# B11：在 B10 的 112 条冻结数据上只改变 EOS token loss 权重；默认仅 dry-run。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:-${DATA_ROOT}/unsloth/outputs/sparkpen-b11-eos16-112-$(date +%Y%m%d-%H%M%S)}"
FREEZE_ROOT="${SPARKPEN_B11_FREEZE_ROOT:-${REPO}/.tmp/b10-stop-anchor-112-20260916}"
TRAIN_ENTRYPOINT="${SPARKPEN_TRAIN_ENTRYPOINT:-${REPO}/sft-data-gen/formal_sft_runner.py}"
FREEZE_CHECKER="${REPO}/autodl/check_b10_stop_anchor_112_freeze.py"
TRAIN_DATA="${FREEZE_ROOT}/b10_stop_anchor_112.jsonl"
COMMISSIONS="${FREEZE_ROOT}/b10_stop_anchor_112_commissions.jsonl"
PRELAUNCH_RUN_DIR="${OUTPUT_ROOT}/prelaunch"
SFT_RUN_DIR="${OUTPUT_ROOT}/sft"
DRY_RUN=1

trap 'code=$?; echo "SparkPen B11 runner exit_code=${code} output=${OUTPUT_ROOT}"' EXIT

usage() {
  cat <<'EOF'
B11：复用 B10 的 112 条冻结数据，只启用 eos loss scheme、eos_weight=16。

参数：
  --dry-run   校验冻结输入并打印计划（默认，不加载模型）
  --execute   执行 112 步训练，保存 step-56/final adapter 和有限重载哨兵

固定变量：batch 1、16,384 训练上下文、INT8 LoRA/BF16 compute、rank/alpha 16、
seed 3407、final_only_v1、112 steps / 1 epoch / lr 5e-5、checkpoint 56。
禁止 baseline/dev、blind、merge/Q8、tail 加权、AGY 和自动关机。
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
if plan.get("status") != "READY" or plan.get("data", {}).get("row_count") != 112:
    raise SystemExit("B11 prelaunch 未就绪或训练行数不是 112")
if plan.get("eval", {}).get("status") != "NOT_RUN":
    raise SystemExit("B11 训练入口不得运行 baseline/dev")
if (plan.get("requested_steps"), plan.get("checkpoint_every")) != (112, 56):
    raise SystemExit("B11 prelaunch 不是 112 steps / checkpoint 56")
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
        raise SystemExit(f"B11 prelaunch 配置漂移：{key}={config.get(key)!r} != {value!r}")
loss = config.get("loss") or {}
if loss.get("scheme") != "eos" or loss.get("eos_weight") != 16.0:
    raise SystemExit(f"B11 必须固定 eos×16，实际 loss={loss!r}")
if loss.get("tail_tokens") != 0 or loss.get("tail_weight") != 1.0:
    raise SystemExit(f"B11 禁止 tail 加权，实际 loss={loss!r}")
print("B11 prelaunch PASS：eos×16 / 112 train / 112 steps / checkpoint 56 / lr 5e-5")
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
config = report.get("config") or {}
loss = config.get("loss") or {}
if report.get("status") != "PASS":
    raise SystemExit(f"B11 训练失败：{report.get('error')}")
if (training.get("steps"), training.get("samples"), training.get("batch_size")) != (112, 112, 1):
    raise SystemExit("B11 训练报告不是 112 条 / batch 1 / 112 steps")
if report.get("effective_steps") != 112 or abs(float(report.get("effective_epochs") or 0) - 1.0) > 1e-9:
    raise SystemExit("B11 effective steps/epochs 漂移")
if config.get("learning_rate") != 5e-5 or config.get("epochs_requested") != 1:
    raise SystemExit("B11 学习率或 epoch 漂移")
if config.get("merge_after_training") is not False or config.get("load_in_8bit") is not True:
    raise SystemExit("B11 意外启用 merge 或未启用 INT8")
if loss.get("scheme") != "eos" or loss.get("eos_weight") != 16.0:
    raise SystemExit(f"B11 训练 loss 不是 eos×16：{loss!r}")
if loss.get("tail_tokens") != 0 or loss.get("tail_weight") != 1.0:
    raise SystemExit(f"B11 训练意外启用 tail 加权：{loss!r}")
if "baseline_eval" in report or (report.get("eval") or {}).get("status") != "NOT_RUN":
    raise SystemExit("B11 训练入口意外运行 baseline/dev")
if (report.get("merge") or {}).get("status") != "SKIPPED":
    raise SystemExit("B11 训练入口不得 merge/Q8")
if any("blind" in str(value).lower() for value in (config, report.get("input_hashes"))):
    raise SystemExit("B11 训练入口不得读取 blind")
if not (run_dir / "checkpoints" / "step-000056").is_dir():
    raise SystemExit("B11 step-000056 adapter 缺失")
if not (run_dir / "checkpoints" / "adapter").is_dir():
    raise SystemExit("B11 final adapter 缺失")
if [item.get("step") for item in training.get("checkpoint_reports") or []] != [56]:
    raise SystemExit("B11 checkpoint 报告不是唯一 step-56")
if (report.get("reload") or {}).get("status") != "PASS":
    raise SystemExit("B11 final adapter 独立重载失败")
memory = ((training.get("peak_allocated_batch") or {}).get("memory") or {})
if not memory.get("peak_allocated") or not memory.get("peak_reserved"):
    raise SystemExit("B11 缺少训练峰值显存证据")
reload_report = json.loads((run_dir / "reload_report.json").read_text(encoding="utf-8"))
if reload_report.get("status") != "PASS" or int(reload_report.get("generated_token_count") or 0) <= 0:
    raise SystemExit("B11 有限 HF 重载哨兵失败")
print("B11 训练门 PASS：eos×16、step-56、final adapter、重载哨兵与显存证据完整")
PY
}

for pair in \
  "SparkPen 根目录|$REPO" \
  "B10 冻结检查器|$FREEZE_CHECKER" \
  "112 条 SFT data|$TRAIN_DATA" \
  "112 条 commissions|$COMMISSIONS" \
  "formal runner|$TRAIN_ENTRYPOINT"; do
  require_path "${pair%%|*}" "${pair#*|}"
done

if [[ "$DRY_RUN" -eq 0 ]]; then
  require_path "HF Transformers 模型" "$MODEL"
  [[ ! -e "$OUTPUT_ROOT" ]] || { echo "拒绝覆盖既有 B11 输出：$OUTPUT_ROOT" >&2; exit 2; }
  mkdir -p "$OUTPUT_ROOT"
  "$PYTHON" "$FREEZE_CHECKER" --freeze-root "$FREEZE_ROOT" --output "$OUTPUT_ROOT/b10-freeze-gate.json"
else
  echo "[DRY-RUN] 只读校验冻结输入并打印 B11 计划；不加载模型、不读 dev/blind。"
  "$PYTHON" "$FREEZE_CHECKER" --freeze-root "$FREEZE_ROOT"
fi

COMMON_ARGS=(
  --model "$MODEL" --data "$TRAIN_DATA" --commissions "$COMMISSIONS"
  --max-seq-length 16384 --eval-max-seq-length 65536 --batch-size 1
  --steps 112 --epochs 1 --seed 3407 --learning-rate 5e-5 --checkpoint-every 56
  --eval-max-new-tokens 12288 --label-recipe final_only_v1 --skip-merge
  --loss-scheme eos --eos-weight 16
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
echo "B11 训练完成：$OUTPUT_ROOT"
