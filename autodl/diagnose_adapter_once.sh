#!/usr/bin/env bash
# 本地两题已经放行后的云端部署归因：BF16 merge -> 直接 Q8_0 -> finite gate。
# 默认 dry-run；不训练、不生成 baseline、不读取 blind、不自动关机。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
ADAPTER="${SPARKPEN_ADAPTER:-}"
LOCAL_DECISION="${SPARKPEN_LOCAL_DIAG_DECISION:-}"
LLAMA_CPP="${SPARKPEN_LLAMA_CPP:-/root/llama.cpp}"
OUTPUT_ROOT="${SPARKPEN_DIAG_OUTPUT:-${DATA_ROOT}/unsloth/outputs/adapter-deployment-$(date +%Y%m%d-%H%M%S)}"

GATE="${REPO}/benchmark/independent_eval/adapter_diagnostic_gate.py"
MERGE_RUN="${OUTPUT_ROOT}/bf16-merge"
MERGED="${MERGE_RUN}/checkpoints/merged"
MERGE_REPORT="${MERGE_RUN}/merge_report.json"
Q8_GGUF="${OUTPUT_ROOT}/sparkpen-final-q8_0.gguf"
CONVERT_HF="${SPARKPEN_CONVERT_HF:-${LLAMA_CPP}/convert_hf_to_gguf.py}"
GGUF_PYTHON_PATH="${SPARKPEN_GGUF_PYTHON_PATH:-${LLAMA_CPP}/gguf-py}"
MAX_SEQ_LENGTH="${SPARKPEN_MAX_SEQ_LENGTH:-16384}"
DRY_RUN=1

usage() {
  sed -n '1,3p' "$0"
  cat <<'EOF'

用法：
  export SPARKPEN_ADAPTER=/root/.../adapter-final
  export SPARKPEN_LOCAL_DIAG_DECISION=/root/.../02-positive-control-decision.json
  diagnose_adapter_once.sh --dry-run
  diagnose_adapter_once.sh --execute

前置条件：先在本地运行 diagnose_hf_adapter.ps1；只有决定状态为
PROCEED_CLOUD_MERGE 才能执行。本入口会核对模型和 adapter 指纹，随后只做云端
BF16 merge 与直接 Q8_0 转换。它不会重跑 HF 哨兵、baseline 或训练。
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

if [[ -z "$ADAPTER" ]]; then
  echo "运行前必须设置 SPARKPEN_ADAPTER" >&2
  exit 2
fi
if [[ -z "$LOCAL_DECISION" ]]; then
  echo "运行前必须设置 SPARKPEN_LOCAL_DIAG_DECISION" >&2
  exit 2
fi

if [[ "$DRY_RUN" -eq 0 ]]; then
  require_path SPARKPEN_MODEL "$MODEL"
  require_path SPARKPEN_ADAPTER "$ADAPTER"
  require_path SPARKPEN_LOCAL_DIAG_DECISION "$LOCAL_DECISION"
  require_path adapter_diagnostic_gate.py "$GATE"
  require_path convert_hf_to_gguf.py "$CONVERT_HF"
  require_path gguf-py "$GGUF_PYTHON_PATH"
  mkdir -p "$OUTPUT_ROOT"
fi

run_cmd "$PYTHON" "$GATE" verify-cloud-input \
  --decision "$LOCAL_DECISION" --model "$MODEL" --adapter "$ADAPTER"

run_cmd "$PYTHON" "$REPO/sft-data-gen/p3_training_smoke.py" --merge-only \
  --model "$MODEL" --adapter "$ADAPTER" --run-dir "$MERGE_RUN" \
  --max-seq-length "$MAX_SEQ_LENGTH" --label-recipe final_only_v1

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "+ 检查 $MERGE_REPORT：status=PASS、export_gate=PASS、无量化残留和非有限值"
else
  "$PYTHON" - "$MERGE_REPORT" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
report = json.loads(path.read_text(encoding="utf-8"))
gate = report.get("export_gate") or {}
if report.get("status") != "PASS" or gate.get("status") != "PASS":
    raise SystemExit(f"BF16 merge 门禁失败：status={report.get('status')}, export_gate={gate}")
if gate.get("quantization_config_present") or int(gate.get("quantized_tensor_count") or 0):
    raise SystemExit(f"BF16 merge 仍含量化残留：{gate}")
if int(gate.get("nonfinite_values") or 0):
    raise SystemExit(f"BF16 merge 含非有限值：{gate}")
print("BF16 merge export gate PASS")
PY
fi

# llama.cpp 当前转换器原生支持 q8_0。直接转换避免先写一个额外 BF16 GGUF，
# 但仍保留 merged HF checkpoint 和 merge_report 作为高精度导出证据。
run_cmd "$PYTHON" "$CONVERT_HF" "$MERGED" \
  --outfile "$Q8_GGUF" --outtype q8_0 --no-lazy
run_cmd "$PYTHON" "$REPO/benchmark/independent_eval/validate_gguf_finite.py" \
  --model "$Q8_GGUF" --gguf-python-path "$GGUF_PYTHON_PATH" \
  --output "$OUTPUT_ROOT/q8-gguf-finite.json"

if [[ "$DRY_RUN" -eq 0 ]]; then
  cp "$LOCAL_DECISION" "$OUTPUT_ROOT/local-hf-diagnostic-decision.json"
  sha256sum \
    "$ADAPTER/adapter_model.safetensors" \
    "$LOCAL_DECISION" \
    "$MERGE_REPORT" \
    "$Q8_GGUF" > "$OUTPUT_ROOT/SHA256SUMS"
  echo "部署归因产物完成：$OUTPUT_ROOT"
  echo "请同步 Q8 GGUF、merge_report、finite 报告、本地决定与 SHA256SUMS 后关机。"
else
  echo "[DRY-RUN] 不加载模型、不合并、不转换、不关机。"
fi
