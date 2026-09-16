#!/usr/bin/env bash
# 96 条中期 SFT：冻结校验 -> 192 步 INT8 LoRA -> step-96/final adapter -> 有限 HF 重载哨兵。
# 默认只做只读冻结校验并打印计划；真实训练必须显式传 --execute。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:-${DATA_ROOT}/unsloth/outputs/sparkpen-r2-r3-b1-96-$(date +%Y%m%d-%H%M%S)}"

FREEZE_ROOT="${SPARKPEN_96_FREEZE_ROOT:-${REPO}/.tmp/r2-380-production/final/combined-108-20260915}"
TRAIN_ENTRYPOINT="${SPARKPEN_TRAIN_ENTRYPOINT:-${REPO}/sft-data-gen/formal_sft_runner.py}"
FREEZE_CHECKER="${REPO}/autodl/check_r2_r3_b1_96_freeze.py"

MANIFEST="${FREEZE_ROOT}/r2_r3_b1_real_capture_108_candidate_manifest.json"
TRAIN_DATA="${FREEZE_ROOT}/r2_r3_b1_20260915_96.jsonl"
COMMISSIONS="${FREEZE_ROOT}/r2_r3_b1_20260915_96_commissions.jsonl"
DATA_AUDIT="${FREEZE_ROOT}/r2_r3_b1_20260915_96_data_audit.jsonl"
CONTEXT_PREFLIGHT="${FREEZE_ROOT}/r2_r3_b1_20260915_96_context_preflight.json"
SOURCE_MAP="${FREEZE_ROOT}/source_map.jsonl"
CROSS_BATCH_DEDUP="${FREEZE_ROOT}/cross_batch_dedup.json"
PROJECT_LEAKAGE="${FREEZE_ROOT}/cross_batch_project_leakage.json"

PRELAUNCH_RUN_DIR="${OUTPUT_ROOT}/prelaunch"
SFT_RUN_DIR="${OUTPUT_ROOT}/sft"
FINAL_ADAPTER="${SFT_RUN_DIR}/checkpoints/adapter"

MAX_SEQ_LENGTH=16384
EVAL_MAX_SEQ_LENGTH=65536
BATCH_SIZE=1
GRADIENT_ACCUMULATION_STEPS=1
MAX_STEPS=192
EPOCHS=2
LEARNING_RATE=1e-4
CHECKPOINT_EVERY=96
EVAL_MAX_NEW_TOKENS=12288
SEED=3407
LABEL_RECIPE=final_only_v1
DRY_RUN=1

finish() {
  local code=$?
  echo "SparkPen 96 runner exit_code=${code} output=${OUTPUT_ROOT}"
}
trap finish EXIT

usage() {
  sed -n '1,3p' "$0"
  cat <<'EOF'

参数：
  --dry-run   本地/开机后冻结校验并打印计划（默认，不加载模型）
  --execute   执行 192 步训练、保存 step-96/final adapter 并运行有限 HF 重载哨兵

本入口固定 96 条 SFT、2 epoch、batch 1、无 gradient accumulation、16,384 context、
INT8 LoRA/BF16 compute、learning rate 1e-4。它不跑 baseline/dev，不读取 blind，
不执行 BF16 merge/Q8，不调用 AGY，不覆盖已有输出，也不自动关机。
训练失败时保留已有日志、checkpoint 和 training_report，退出码非零。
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
    raise SystemExit(f"96 条 formal runner prelaunch 未就绪：{plan.get('status')}")
if plan.get("data", {}).get("row_count") != 96:
    raise SystemExit("prelaunch 训练行数不是 96")
if plan.get("eval", {}).get("status") != "NOT_RUN":
    raise SystemExit("云端 prelaunch 不得带 baseline/dev 输入")
if (plan.get("requested_steps"), plan.get("checkpoint_every")) != (192, 96):
    raise SystemExit("prelaunch 不是 192 steps / checkpoint 96")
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
        raise SystemExit(f"96 条 prelaunch 配置漂移：{key}={config.get(key)!r} != {value!r}")
print("96 条 formal prelaunch PASS：96 train / 无云端 dev / 192 steps / adapter-only")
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
    raise SystemExit(f"96 条训练失败：{report.get('status')} {report.get('error')}")
training = report.get("training") or {}
if (
    training.get("steps"),
    training.get("samples"),
    training.get("batch_size"),
) != (192, 96, 1):
    raise SystemExit("训练报告不是 96 条 / batch 1 / 192 optimizer steps")
if report.get("effective_steps") != 192 or abs(float(report.get("effective_epochs") or 0) - 2.0) > 1e-9:
    raise SystemExit("训练报告 epoch/step 语义漂移")
config = report.get("config") or {}
if config.get("merge_after_training") is not False or config.get("load_in_8bit") is not True:
    raise SystemExit("训练报告意外启用 merge 或未启用 INT8")
if not (run_dir / "checkpoints" / "step-000096").is_dir():
    raise SystemExit("step-000096 adapter 缺失")
if not (run_dir / "checkpoints" / "adapter").is_dir():
    raise SystemExit("final adapter 缺失")
training_checkpoints = (training.get("checkpoint_reports") or [])
if [item.get("step") for item in training_checkpoints] != [96]:
    raise SystemExit("中点 checkpoint 报告不是唯一 step-96")
if (report.get("reload") or {}).get("status") != "PASS":
    raise SystemExit("final adapter 独立重载失败")
if (report.get("merge") or {}).get("status") != "SKIPPED":
    raise SystemExit("本 runner 不得执行 BF16 merge")
if (report.get("eval") or {}).get("status") != "NOT_RUN":
    raise SystemExit("本 runner 不得生成云端 baseline/dev")
peak = training.get("peak_allocated_batch") or {}
memory = peak.get("memory") or {}
if not memory.get("peak_allocated") or not memory.get("peak_reserved"):
    raise SystemExit("训练峰值 allocated/reserved 证据缺失")
reload_path = run_dir / "reload_report.json"
if not reload_path.is_file():
    raise SystemExit("有限 HF 重载哨兵报告缺失")
reload_report = json.loads(reload_path.read_text(encoding="utf-8"))
if reload_report.get("status") != "PASS" or int(reload_report.get("generated_token_count") or 0) <= 0:
    raise SystemExit("有限 HF 重载哨兵失败")
if not isinstance(reload_report.get("generated_text"), str):
    raise SystemExit("有限 HF 重载哨兵未保存原始文本")
print("96 条训练门 PASS：step-96、final adapter、独立重载、有限 HF 哨兵与峰值显存证据完整")
PY
}

for pair in \
  "SparkPen 根目录|$REPO" \
  "96 条冻结检查器|$FREEZE_CHECKER" \
  "96 条 manifest|$MANIFEST" \
  "96 条 SFT data|$TRAIN_DATA" \
  "96 条 commissions|$COMMISSIONS" \
  "96 条 data audit|$DATA_AUDIT" \
  "96 条 context preflight|$CONTEXT_PREFLIGHT" \
  "96 条 source map|$SOURCE_MAP" \
  "跨批次去重报告|$CROSS_BATCH_DEDUP" \
  "项目泄漏报告|$PROJECT_LEAKAGE" \
  "formal runner|$TRAIN_ENTRYPOINT"; do
  require_file "${pair%%|*}" "${pair#*|}"
done

if [[ "$DRY_RUN" -eq 0 ]]; then
  require_file "HF Transformers 模型" "$MODEL"
  if [[ -e "$OUTPUT_ROOT" ]]; then
    echo "拒绝覆盖既有训练输出：$OUTPUT_ROOT" >&2
    exit 2
  fi
  mkdir -p "$OUTPUT_ROOT"
  "$PYTHON" "$FREEZE_CHECKER" \
    --freeze-root "$FREEZE_ROOT" \
    --max-seq-length "$MAX_SEQ_LENGTH" \
    --output "$OUTPUT_ROOT/96-freeze-gate.json"
else
  echo "[DRY-RUN] 只读校验冻结输入并打印计划；不加载模型、不训练、不读取 dev/blind。"
  "$PYTHON" "$FREEZE_CHECKER" \
    --freeze-root "$FREEZE_ROOT" \
    --max-seq-length "$MAX_SEQ_LENGTH"
fi

run_cmd "$PYTHON" "$TRAIN_ENTRYPOINT" prelaunch \
  --model "$MODEL" --data "$TRAIN_DATA" --commissions "$COMMISSIONS" \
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

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[DRY-RUN] 已打印 192 步训练命令；不会执行 merge/Q8、baseline/dev、blind 或 shutdown。"
else
  echo "96 条训练流程完成：$OUTPUT_ROOT"
  echo "请同步 checkpoints/adapter、step-000096、training_report.json、reload_report.json、96-freeze-gate.json 和 logs。"
  echo "完整 8 题评测留给本地匹配 Q8 后端；本入口不执行 shutdown。"
fi
