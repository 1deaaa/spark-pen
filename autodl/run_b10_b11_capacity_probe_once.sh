#!/usr/bin/env bash
# B10/B11 高内容容量公开题快筛：只推理，不训练、不读取 blind、不 merge/Q8。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
B10_ADAPTER="${SPARKPEN_B10_ADAPTER:?必须指定 B10 EOS×1 final adapter}"
B11_ADAPTER="${SPARKPEN_B11_ADAPTER:?必须指定 B11 EOS×16 final adapter}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:?必须指定全新的双候选输出目录}"
TASK_ID="dev_real_07_l3600"
SEED="${SPARKPEN_SEED:-3407}"
TEMPERATURE="0.6"
TOP_P="0.95"
B10_RUNNER="${SCRIPT_DIR}/run_b10_d2_decode_once.sh"
B11_RUNNER="${SCRIPT_DIR}/run_b11_d1_decode_once.sh"
DRY_RUN=1

trap 'code=$?; echo "SparkPen capacity-probe exit_code=${code} output=${OUTPUT_ROOT}"' EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --execute) DRY_RUN=0 ;;
    -h|--help)
      echo "用法：run_b10_b11_capacity_probe_once.sh [--dry-run|--execute]"
      echo "固定题=${TASK_ID} seed=${SEED} temperature=${TEMPERATURE} top_p=${TOP_P}"
      exit 0
      ;;
    *) echo "未知参数：$1" >&2; exit 2 ;;
  esac
  shift
done

[[ "${B10_ADAPTER}" != "${B11_ADAPTER}" ]] || {
  echo "B10/B11 adapter 不能是同一路径：${B10_ADAPTER}" >&2
  exit 2
}
case "${B10_ADAPTER,,}" in
  *b11*|*eos16*) echo "B10 adapter 路径疑似指向 B11：${B10_ADAPTER}" >&2; exit 2 ;;
esac
case "${B11_ADAPTER,,}" in
  *b11*|*eos16*) ;;
  *) echo "B11 adapter 路径必须显式包含 b11 或 eos16：${B11_ADAPTER}" >&2; exit 2 ;;
esac

for path in "${B10_RUNNER}" "${B11_RUNNER}" "${B10_ADAPTER}" "${B11_ADAPTER}"; do
  [[ -e "${path}" ]] || { echo "必要输入不存在：${path}" >&2; exit 2; }
done

run_candidate() {
  local candidate="$1" adapter="$2" runner="$3" output="$4" mode="$5"
  echo "开始 ${candidate}：task=${TASK_ID} seed=${SEED}"
  SPARKPEN_REPO="${REPO}" \
  SPARKPEN_PYTHON="${PYTHON}" \
  SPARKPEN_ADAPTER="${adapter}" \
  SPARKPEN_OUTPUT="${output}" \
  SPARKPEN_TASK_ID="${TASK_ID}" \
  SPARKPEN_SEED="${SEED}" \
  SPARKPEN_TEMPERATURE="${TEMPERATURE}" \
  SPARKPEN_TOP_P="${TOP_P}" \
    bash "${runner}" "${mode}"
}

if [[ "${DRY_RUN}" -eq 1 ]]; then
  run_candidate "B10/EOS×1" "${B10_ADAPTER}" "${B10_RUNNER}" "${OUTPUT_ROOT}/b10" --dry-run
  run_candidate "B11/EOS×16" "${B11_ADAPTER}" "${B11_RUNNER}" "${OUTPUT_ROOT}/b11" --dry-run
  echo "[DRY-RUN] 双候选公开题快筛前置门通过；未创建输出目录、未加载模型。"
  exit 0
fi

[[ ! -e "${OUTPUT_ROOT}" ]] || { echo "拒绝覆盖既有输出：${OUTPUT_ROOT}" >&2; exit 2; }
mkdir -p "${OUTPUT_ROOT}"
run_candidate "B10/EOS×1" "${B10_ADAPTER}" "${B10_RUNNER}" "${OUTPUT_ROOT}/b10" --execute
run_candidate "B11/EOS×16" "${B11_ADAPTER}" "${B11_RUNNER}" "${OUTPUT_ROOT}/b11" --execute

"${PYTHON}" - "${OUTPUT_ROOT}" "${TASK_ID}" "${SEED}" <<'PY'
import json
import sys
from pathlib import Path

root, task_id, seed = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
rows = []
for candidate in ("b10", "b11"):
    gate_path = root / candidate / "sentinel_gate.json"
    score_path = root / candidate / "score" / "score.json"
    if not gate_path.is_file() or not score_path.is_file():
        raise SystemExit(f"{candidate} 结果不完整：{gate_path} / {score_path}")
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    score = json.loads(score_path.read_text(encoding="utf-8"))
    score_rows = score.get("rows") or []
    if len(score_rows) != 1 or score_rows[0].get("task_id") != task_id:
        raise SystemExit(f"{candidate} score task 漂移")
    row = score_rows[0]
    rows.append(
        {
            "candidate": candidate,
            "anti_degeneration_gate": gate.get("anti_degeneration_gate"),
            "length_gate": gate.get("length_gate"),
            "product_quality_gate": gate.get("candidate_quality_gate"),
            "finish_reason": row.get("finish_reason"),
            "body_chars": row.get("body_chars"),
            "target": row.get("target"),
            "rel_error": row.get("rel_error"),
            "ngram_repeat": row.get("ngram_repeat"),
            "duplicate_paragraph_ratio": row.get("dup_para_ratio"),
            "generation_limit_hit": row.get("generation_limit_hit"),
        }
    )

payload = {
    "schema_version": "sparkpen-capacity-probe-v1",
    "status": "COMPLETE",
    "task_id": task_id,
    "seed": seed,
    "sampling": {"temperature": 0.6, "top_p": 0.95},
    "candidates": rows,
    "three_seed_authorized": [
        row["candidate"]
        for row in rows
        if row["anti_degeneration_gate"] == "PASS"
        and row["length_gate"] == "PASS"
        and row["product_quality_gate"] == "PASS"
    ],
    "note": "单 seed 只作快筛；列表非空也不等于产品或论文结论。",
}
(root / "comparison.json").write_text(
    json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
print(json.dumps(payload, ensure_ascii=False, indent=2))
PY

echo "B10/B11 高容量公开题快筛完成：${OUTPUT_ROOT}/comparison.json"

