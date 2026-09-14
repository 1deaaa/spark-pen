#!/usr/bin/env bash
# 首轮最终 adapter 的一次性归因：两题 HF 诊断 -> BF16 merge -> Q8_0 -> finite gate。
# 默认 dry-run；不训练、不生成 baseline、不读取 blind、不自动关机。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
ADAPTER="${SPARKPEN_ADAPTER:-}"
LLAMA_CPP="${SPARKPEN_LLAMA_CPP:-/root/llama.cpp}"
OUTPUT_ROOT="${SPARKPEN_DIAG_OUTPUT:-${DATA_ROOT}/unsloth/outputs/adapter-diagnostic-$(date +%Y%m%d-%H%M%S)}"

TASK_ROOT="${SPARKPEN_EVAL_TASKS:-${REPO}/benchmark/tasks/independent_eval_v1}"
GOOD_TASK="${SPARKPEN_DIAG_GOOD_TASK:-dev_real_01_l1200}"
LOOP_TASK="${SPARKPEN_DIAG_LOOP_TASK:-dev_real_07_l1800}"
DEV_EVAL="${TASK_ROOT}/dev.jsonl"
DIAG_EVAL="${OUTPUT_ROOT}/eval/hf-two-task-diagnostic.jsonl"
HF_RUN="${OUTPUT_ROOT}/hf-adapter"
MERGE_RUN="${OUTPUT_ROOT}/bf16-merge"
MERGED="${MERGE_RUN}/checkpoints/merged"
BF16_GGUF="${OUTPUT_ROOT}/sparkpen-final-bf16.gguf"
Q8_GGUF="${OUTPUT_ROOT}/sparkpen-final-q8_0.gguf"
CONVERT_HF="${SPARKPEN_CONVERT_HF:-${LLAMA_CPP}/convert_hf_to_gguf.py}"
QUANTIZE="${SPARKPEN_QUANTIZE:-${LLAMA_CPP}/build/bin/llama-quantize}"
GGUF_PYTHON_PATH="${SPARKPEN_GGUF_PYTHON_PATH:-${LLAMA_CPP}/gguf-py}"
MAX_SEQ_LENGTH="${SPARKPEN_MAX_SEQ_LENGTH:-16384}"
EVAL_MAX_SEQ_LENGTH="${SPARKPEN_EVAL_MAX_SEQ_LENGTH:-65536}"
EVAL_MAX_NEW_TOKENS="${SPARKPEN_DIAG_MAX_NEW_TOKENS:-4096}"
DRY_RUN=1

usage() {
  sed -n '1,3p' "$0"
  cat <<'EOF'

用法：
  diagnose_adapter_once.sh --dry-run
  diagnose_adapter_once.sh --execute

执行前必须设置 SPARKPEN_ADAPTER，并确保 MODEL、adapter 和 llama.cpp 都在数据盘或
持久目录中。默认只选择 dev_real_01_l1200 与 dev_real_07_l1800；不得改为 blind ID。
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

require_path() {
  local name="$1" path="$2"
  if [[ ! -e "$path" ]]; then
    echo "$name 不存在：$path" >&2
    return 1
  fi
}

if [[ "$GOOD_TASK" == *blind* || "$LOOP_TASK" == *blind* ]]; then
  echo "诊断任务不得使用 blind：$GOOD_TASK / $LOOP_TASK" >&2
  exit 2
fi

if [[ -z "$ADAPTER" ]]; then
  echo "运行前必须设置 SPARKPEN_ADAPTER" >&2
  exit 2
fi

if [[ "$DRY_RUN" -eq 0 ]]; then
  require_path SPARKPEN_MODEL "$MODEL"
  require_path SPARKPEN_ADAPTER "$ADAPTER"
  require_path dev评测冻结物 "$DEV_EVAL"
  require_path convert_hf_to_gguf.py "$CONVERT_HF"
  require_path llama-quantize "$QUANTIZE"
  require_path gguf-py "$GGUF_PYTHON_PATH"
  mkdir -p "$OUTPUT_ROOT/eval"
fi

run_cmd "$PYTHON" "$REPO/benchmark/independent_eval/freeze_eval.py" validate --out-root "$TASK_ROOT"

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "+ 选择 dev 任务：$GOOD_TASK, $LOOP_TASK -> $DIAG_EVAL"
else
  "$PYTHON" - "$DEV_EVAL" "$DIAG_EVAL" "$GOOD_TASK" "$LOOP_TASK" <<'PY'
import json
import sys
from pathlib import Path

source, output = map(Path, sys.argv[1:3])
wanted = sys.argv[3:]
rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {str(row.get("task_id") or ""): row for row in rows}
missing = [task_id for task_id in wanted if task_id not in by_id]
if missing:
    raise SystemExit(f"诊断任务不存在：{missing}")
selected = [by_id[task_id] for task_id in wanted]
output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in selected), encoding="utf-8")
print(f"两题 HF 诊断输入 PASS：{wanted}")
PY
fi

run_cmd "$PYTHON" "$REPO/sft-data-gen/formal_sft_runner.py" evaluate --execute \
  --model "$MODEL" --adapter "$ADAPTER" --eval-data "$DIAG_EVAL" \
  --run-dir "$HF_RUN" --run-role sft \
  --eval-max-seq-length "$EVAL_MAX_SEQ_LENGTH" \
  --eval-max-new-tokens "$EVAL_MAX_NEW_TOKENS" --seed 3407

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "+ 检查两题 HF generation_limit_hit；命中则停止，不做 merge/转换"
else
  set +e
  "$PYTHON" - "$HF_RUN/eval_report.json" "$OUTPUT_ROOT/hf-gate-decision.json" <<'PY'
import json
import sys
from pathlib import Path

report_path, decision_path = map(Path, sys.argv[1:])
report = json.loads(report_path.read_text(encoding="utf-8"))
results = (report.get("generation") or {}).get("results") or []
limit_hits = [str(row.get("task_id")) for row in results if row.get("generation_limit_hit")]
decision = {
    "status": "STOP_TRAINING_PATH_REPRODUCED" if limit_hits else "PROCEED_DEPLOYMENT_ATTRIBUTION",
    "task_count": len(results),
    "generation_limit_hits": limit_hits,
    "reason": (
        "HF INT8+adapter 已在 4096 token 哨兵上触顶；问题存在于训练产物路径，跳过 BF16 merge 和 Q8 转换。"
        if limit_hits
        else "两道 HF 哨兵均自然终止；继续检查 merge、GGUF 转换与 Q8 部署路径。"
    ),
}
decision_path.write_text(json.dumps(decision, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(decision["reason"])
raise SystemExit(20 if limit_hits else 0)
PY
  hf_gate_status=$?
  set -e
  if [[ "$hf_gate_status" -eq 20 ]]; then
    echo "归因提前完成：$OUTPUT_ROOT"
    echo "请同步 HF 评测和 hf-gate-decision.json；本轮无需生成或下载 10GB 级整模。"
    exit 0
  fi
  if [[ "$hf_gate_status" -ne 0 ]]; then
    echo "HF 哨兵门禁执行失败：exit=$hf_gate_status" >&2
    exit "$hf_gate_status"
  fi
fi

run_cmd "$PYTHON" "$REPO/sft-data-gen/p3_training_smoke.py" --merge-only \
  --model "$MODEL" --adapter "$ADAPTER" --run-dir "$MERGE_RUN" \
  --max-seq-length "$MAX_SEQ_LENGTH" --label-recipe final_only_v1

run_cmd "$PYTHON" "$CONVERT_HF" "$MERGED" --outfile "$BF16_GGUF" --outtype bf16 --no-lazy
run_cmd "$PYTHON" "$REPO/benchmark/independent_eval/validate_gguf_finite.py" \
  --model "$BF16_GGUF" --gguf-python-path "$GGUF_PYTHON_PATH" \
  --output "$OUTPUT_ROOT/bf16-gguf-finite.json"
run_cmd "$QUANTIZE" "$BF16_GGUF" "$Q8_GGUF" Q8_0
run_cmd "$PYTHON" "$REPO/benchmark/independent_eval/validate_gguf_finite.py" \
  --model "$Q8_GGUF" --gguf-python-path "$GGUF_PYTHON_PATH" \
  --output "$OUTPUT_ROOT/q8-gguf-finite.json"

if [[ "$DRY_RUN" -eq 0 ]]; then
  sha256sum "$ADAPTER/adapter_model.safetensors" "$Q8_GGUF" > "$OUTPUT_ROOT/SHA256SUMS"
  echo "归因产物完成：$OUTPUT_ROOT"
  echo "请先同步 Q8 GGUF、HF/merge/finite 报告和 SHA256SUMS，再由控制台关机。"
else
  echo "[DRY-RUN] 不加载模型、不合并、不转换、不关机。"
fi
