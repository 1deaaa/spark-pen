#!/usr/bin/env bash
# B10-D2：只评测一个公开 dev 题，隔离 EOS×16 与采样影响；不训练、不 merge/Q8。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
ADAPTER="${SPARKPEN_ADAPTER:?必须通过 SPARKPEN_ADAPTER 指定 B10/EOS×1 final adapter}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:?必须通过 SPARKPEN_OUTPUT 指定全新 B10-D2 输出目录}"
TASK_ID="${SPARKPEN_TASK_ID:-dev_real_02_l3600}"
SEED="${SPARKPEN_SEED:-3407}"
TEMPERATURE="${SPARKPEN_TEMPERATURE:-0.6}"
TOP_P="${SPARKPEN_TOP_P:-0.95}"
DEV="${REPO}/benchmark/tasks/independent_eval_v1/dev.jsonl"
FREEZE_EVAL="${REPO}/benchmark/independent_eval/freeze_eval.py"
RUNNER="${REPO}/sft-data-gen/formal_sft_runner.py"
SCORER="${REPO}/benchmark/independent_eval/offline_compare.py"
SUBSET="${OUTPUT_ROOT}/dev-subset.jsonl"
HF_RUN="${OUTPUT_ROOT}/hf"
SCORE_DIR="${OUTPUT_ROOT}/score"
EXPECTED_DEV_SHA="0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9"
DRY_RUN=1

trap 'code=$?; echo "SparkPen B10-D2 exit_code=${code} output=${OUTPUT_ROOT}"' EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --execute) DRY_RUN=0 ;;
    -h|--help)
      echo "用法：run_b10_d2_decode_once.sh [--dry-run|--execute]"
      echo "单题=${TASK_ID} seed=${SEED} temperature=${TEMPERATURE} top_p=${TOP_P}"
      exit 0
      ;;
    *) echo "未知参数：$1" >&2; exit 2 ;;
  esac
  shift
done

require_path() {
  local name="$1" path="$2"
  [[ -e "$path" ]] || { echo "${name} 不存在：${path}" >&2; exit 2; }
}

for pair in \
  "HF 模型|${MODEL}" \
  "B10/EOS×1 adapter|${ADAPTER}" \
  "公开 dev|${DEV}" \
  "冻结校验器|${FREEZE_EVAL}" \
  "formal runner|${RUNNER}" \
  "离线评分器|${SCORER}"; do
  require_path "${pair%%|*}" "${pair#*|}"
done

case "${ADAPTER,,}" in
  *b11*|*eos16*)
    echo "拒绝把 B11/EOS×16 adapter 冒充 B10-D2 候选：${ADAPTER}" >&2
    exit 2
    ;;
esac

"${PYTHON}" - "${DEV}" "${MODEL}" "${ADAPTER}" "${EXPECTED_DEV_SHA}" "${TASK_ID}" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

dev, model, adapter, expected_sha, task_id = sys.argv[1:]
dev, model, adapter = Path(dev).resolve(), Path(model).resolve(), Path(adapter).resolve()
actual_sha = hashlib.sha256(dev.read_bytes()).hexdigest()
if actual_sha != expected_sha:
    raise SystemExit(f"公开 dev hash 漂移：{actual_sha} != {expected_sha}")
if "blind" in str(dev).lower() or "blind" in task_id.lower():
    raise SystemExit("B10-D2 不得读取 blind")
rows = [json.loads(line) for line in dev.read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {str(row.get("task_id")): row for row in rows}
if len(by_id) != len(rows) or task_id not in by_id:
    raise SystemExit(f"公开 dev task_id 缺失、重复或不完整：{task_id}")
for root, label in ((model, "model"), (adapter, "adapter")):
    if not root.is_dir() or not any(item.is_file() for item in root.rglob("*")):
        raise SystemExit(f"{label} 目录缺失或为空：{root}")
print(json.dumps({"status": "PASS", "dev_sha256": actual_sha, "task_id": task_id}, ensure_ascii=False))
PY

echo "B10-D2（B10/EOS×1）：task=${TASK_ID} seed=${SEED} temperature=${TEMPERATURE} top_p=${TOP_P}"
echo "固定信封：ctx=65536 / max_new_tokens=12288 / batch=1 / sentinel mode"
if [[ "${DRY_RUN}" -eq 1 ]]; then
  echo "[DRY-RUN] 不创建输出目录、不加载模型。候选=B10/EOS×1。"
  exit 0
fi

[[ ! -e "${OUTPUT_ROOT}" ]] || { echo "拒绝覆盖既有 B10-D2 输出：${OUTPUT_ROOT}" >&2; exit 2; }
mkdir -p "${OUTPUT_ROOT}"
"${PYTHON}" "${FREEZE_EVAL}" validate --out-root "${REPO}/benchmark/tasks/independent_eval_v1" --split dev
"${PYTHON}" - "${DEV}" "${SUBSET}" "${TASK_ID}" <<'PY'
import json
import sys
from pathlib import Path

source, output, task_id = sys.argv[1:]
rows = [json.loads(line) for line in Path(source).read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {str(row["task_id"]): row for row in rows}
Path(output).write_text(json.dumps(by_id[task_id], ensure_ascii=False) + "\n", encoding="utf-8")
PY

"${PYTHON}" "${RUNNER}" evaluate --execute \
  --model "${MODEL}" --adapter "${ADAPTER}" --eval-data "${SUBSET}" \
  --run-dir "${HF_RUN}" --run-role sft \
  --eval-max-seq-length 65536 --eval-max-new-tokens 12288 \
  --eval-batch-size 1 --eval-attention-backend auto --seed "${SEED}" \
  --temperature "${TEMPERATURE}" --top-p "${TOP_P}" \
  --sentinel-mode --sentinel-min-short-chars 840

"${PYTHON}" - "${HF_RUN}/eval_report.json" "${HF_RUN}/eval/sentinel_scores.jsonl" "${OUTPUT_ROOT}/sentinel_gate.json" "${TASK_ID}" "${TEMPERATURE}" "${TOP_P}" <<'PY'
import json
import sys
from pathlib import Path

report_path, scores_path, gate_path, task_id, expected_temperature, expected_top_p = sys.argv[1:]
report = json.loads(Path(report_path).read_text(encoding="utf-8"))
if report.get("status") not in {"PASS", "EARLY_STOP"}:
    raise SystemExit(f"D2 评测基础设施失败：{report.get('status')} {report.get('error')}")
generation = report.get("generation") or {}
sampling = generation.get("sampling") or {}
if sampling.get("do_sample") is not True:
    raise SystemExit(f"D2 未启用采样：{sampling!r}")
if abs(float(sampling.get("temperature")) - float(expected_temperature)) > 1e-12:
    raise SystemExit(f"D2 temperature 漂移：{sampling!r}")
if abs(float(sampling.get("top_p")) - float(expected_top_p)) > 1e-12:
    raise SystemExit(f"D2 top_p 漂移：{sampling!r}")
if generation.get("requested_inference_batch_size") != 1 or generation.get("effective_inference_batch_size") != 1:
    raise SystemExit("D2 必须保持串行 batch 1")
scores = [json.loads(line) for line in Path(scores_path).read_text(encoding="utf-8").splitlines() if line.strip()]
score_ids = [row.get("task_id") for row in scores]
if score_ids != [task_id] or len(scores) != 1:
    raise SystemExit(f"D2 哨兵 task 顺序异常：{score_ids!r}")
score = scores[0]
if report.get("status") == "EARLY_STOP" and score.get("status") != "FAIL":
    raise SystemExit("D2 EARLY_STOP 没有对应失败评分")
if report.get("status") == "PASS" and score.get("status") != "PASS":
    raise SystemExit("D2 PASS 报告没有对应通过评分")
gate_status = "PASS" if report.get("status") == "PASS" and score.get("status") == "PASS" else "EARLY_STOP"
score_gate = score.get("gate") or {}
anti_degeneration_gate = score_gate.get("anti_degeneration_status", score.get("status"))
product_quality_gate = score_gate.get("product_quality_status")
if product_quality_gate not in {"PASS", "FAIL"}:
    raise SystemExit("D2 哨兵缺少 product_quality_status")
payload = {
    "status": gate_status,
    "anti_degeneration_gate": anti_degeneration_gate,
    "length_gate": "PASS" if score_gate.get("length_fit_30") is True else "FAIL",
    "candidate_quality_gate": product_quality_gate,
    "diagnostic": "eos-weight-isolation-under-deployment-similar-decoding",
    "candidate": "B10/EOS×1",
    "task_ids": [task_id],
    "scored_task_ids": score_ids,
    "seed": int(report.get("config", {}).get("seed")),
    "sampling": sampling,
    "scores_path": str(Path(scores_path).resolve()),
    "stop_reason": score_gate if gate_status == "EARLY_STOP" else None,
    "report_status": report.get("status"),
}
Path(gate_path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(payload, ensure_ascii=False, indent=2))
PY

"${PYTHON}" "${SCORER}" --score-only \
  --tasks "${SUBSET}" --sft "${HF_RUN}/eval/sft_generations.jsonl" \
  --output "${SCORE_DIR}" --max-seq-length 65536

echo "B10-D2 单题证据完成（候选=B10/EOS×1）：${OUTPUT_ROOT}"
