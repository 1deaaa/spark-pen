#!/usr/bin/env bash
# B10 adapter 的单题时间锚点反事实评测。
# 只推理，不训练、不读取 blind、不运行完整 dev、不 merge/Q8。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-/root/.unsloth/studio/unsloth_studio/bin/python}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
B10_ADAPTER="${SPARKPEN_B10_ADAPTER:-${DATA_ROOT}/unsloth/inputs/b10-d2-adapter/adapter}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:?必须指定全新的输出目录}"
CF_DIR="${SPARKPEN_CF_DIR:-${OUTPUT_ROOT}/inputs/local-counterfactual-anchor}"
CF_TASK="${CF_DIR}/counterfactual-task.jsonl"
SOURCE_DEV="${REPO}/benchmark/tasks/independent_eval_v1/dev.jsonl"
CREATE_CF="${REPO}/benchmark/independent_eval/create_anchor_counterfactual.py"
RUNNER="${REPO}/sft-data-gen/formal_sft_runner.py"
EXPECTED_DEV_SHA="0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9"
TEMPERATURE="${SPARKPEN_TEMPERATURE:-0.6}"
TOP_P="${SPARKPEN_TOP_P:-0.95}"
SEED="${SPARKPEN_SEED:-3407}"
DRY_RUN=1

trap 'code=$?; echo "SparkPen b10-anchor-counterfactual exit_code=${code} output=${OUTPUT_ROOT}"' EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --execute) DRY_RUN=0 ;;
    -h|--help)
      echo "用法：run_b10_anchor_counterfactual_once.sh [--dry-run|--execute]"
      exit 0
      ;;
    *) echo "未知参数：$1" >&2; exit 2 ;;
  esac
  shift
done

require_path() {
  local label="$1" path="$2"
  [[ -e "$path" ]] || { echo "${label} 不存在：${path}" >&2; exit 2; }
}

for pair in \
  "Python|${PYTHON}" \
  "HF 模型|${MODEL}" \
  "B10 adapter|${B10_ADAPTER}" \
  "公开 dev|${SOURCE_DEV}" \
  "反事实构造器|${CREATE_CF}" \
  "formal runner|${RUNNER}"; do
  require_path "${pair%%|*}" "${pair#*|}"
done

case "${B10_ADAPTER,,}" in
  *b11*|*eos16*) echo "拒绝把 B11/EOS×16 adapter 冒充 B10：${B10_ADAPTER}" >&2; exit 2 ;;
esac

"${PYTHON}" - "${SOURCE_DEV}" "${EXPECTED_DEV_SHA}" <<'PY'
import hashlib
import sys
from pathlib import Path

path = Path(sys.argv[1]).resolve()
expected = sys.argv[2]
actual = hashlib.sha256(path.read_bytes()).hexdigest()
if actual != expected:
    raise SystemExit(f"公开 dev hash 漂移：{actual} != {expected}")
print(f"source dev hash PASS: {actual}")
PY

if [[ "${DRY_RUN}" -eq 1 ]]; then
  echo "[DRY-RUN] 前置门通过；不创建输出目录、不生成任务、不加载模型。"
  exit 0
fi

[[ ! -e "${OUTPUT_ROOT}" ]] || { echo "拒绝覆盖既有输出：${OUTPUT_ROOT}" >&2; exit 2; }
mkdir -p "${OUTPUT_ROOT}/inputs" "${OUTPUT_ROOT}/eval"

"${PYTHON}" "${CREATE_CF}" --source "${SOURCE_DEV}" --output-dir "${CF_DIR}"
require_path "反事实任务" "${CF_TASK}"

"${PYTHON}" "${RUNNER}" evaluate --execute \
  --model "${MODEL}" \
  --adapter "${B10_ADAPTER}" \
  --eval-data "${CF_TASK}" \
  --run-dir "${OUTPUT_ROOT}/eval/b10" \
  --run-role sft \
  --eval-max-seq-length 65536 \
  --eval-max-new-tokens 12288 \
  --eval-batch-size 1 \
  --eval-attention-backend auto \
  --seed "${SEED}" \
  --temperature "${TEMPERATURE}" \
  --top-p "${TOP_P}"

"${PYTHON}" - "${OUTPUT_ROOT}/eval/b10/eval/sft_generations.jsonl" "${OUTPUT_ROOT}/decision-input.json" <<'PY'
import json
import sys
from pathlib import Path

generation_path = Path(sys.argv[1])
rows = [json.loads(line) for line in generation_path.read_text(encoding="utf-8").splitlines() if line.strip()]
if len(rows) != 1:
    raise SystemExit(f"反事实生成条数异常：{len(rows)}")
row = rows[0]
result = {
    "schema_version": "sparkpen-b10-anchor-counterfactual-decision-input-v1",
    "task_id": row.get("task_id"),
    "run_role": row.get("run_role"),
    "generation_limit_hit": row.get("generation_limit_hit"),
    "eos_token_found": row.get("eos_token_found"),
    "finish_reason": row.get("finish_reason"),
    "body_chars": row.get("body_chars"),
    "ngram_repeat": row.get("ngram_repeat"),
    "dup_para_ratio": row.get("dup_para_ratio"),
    "hard_pass": row.get("hard_pass"),
    "failures": row.get("failures", []),
    "interpretation": "需与 2026-09-26 B10 原题 HF INT8 结果进行配对审阅；本文件不自动签署研究结论。",
}
Path(sys.argv[2]).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
PY

echo "B10 单题时间锚点反事实评测完成：${OUTPUT_ROOT}"
