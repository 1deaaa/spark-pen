#!/usr/bin/env bash
# 未训练基座与 B10 adapter 的同后端公开 dev 匹配对照。
# 只推理，不训练、不读取 blind、不 merge/Q8。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-/root/.unsloth/studio/unsloth_studio/bin/python}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
B10_ADAPTER="${SPARKPEN_B10_ADAPTER:-${DATA_ROOT}/unsloth/inputs/b10-d2-adapter/adapter}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:?必须指定全新的输出目录}"
SEED_LIST="${SPARKPEN_SEEDS:-3407 3408}"
TEMPERATURE="${SPARKPEN_TEMPERATURE:-0.6}"
TOP_P="${SPARKPEN_TOP_P:-0.95}"
DEV="${REPO}/benchmark/tasks/independent_eval_v1/dev.jsonl"
RUNNER="${REPO}/sft-data-gen/formal_sft_runner.py"
SCORER="${REPO}/benchmark/independent_eval/offline_compare.py"
EXPECTED_DEV_SHA="0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9"
SENTINEL_IDS="dev_real_01_l1200 dev_real_07_l3600"
DRY_RUN=1

trap 'code=$?; echo "SparkPen matched-public-probe exit_code=${code} output=${OUTPUT_ROOT}"' EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --execute) DRY_RUN=0 ;;
    -h|--help)
      echo "用法：run_matched_public_probe_once.sh [--dry-run|--execute]"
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
  "公开 dev|${DEV}" \
  "formal runner|${RUNNER}" \
  "离线评分器|${SCORER}"; do
  require_path "${pair%%|*}" "${pair#*|}"
done

case "${B10_ADAPTER,,}" in
  *b11*|*eos16*) echo "拒绝把 B11/EOS×16 adapter 冒充 B10：${B10_ADAPTER}" >&2; exit 2 ;;
esac

"${PYTHON}" - "${DEV}" "${EXPECTED_DEV_SHA}" "${SENTINEL_IDS}" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

dev, expected_sha, sentinel_text = sys.argv[1:]
path = Path(dev).resolve()
actual_sha = hashlib.sha256(path.read_bytes()).hexdigest()
if actual_sha != expected_sha:
    raise SystemExit(f"公开 dev hash 漂移：{actual_sha} != {expected_sha}")
rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
ids = [str(row.get("task_id")) for row in rows]
if len(rows) != 8 or len(ids) != len(set(ids)) or any(not item for item in ids):
    raise SystemExit(f"公开 dev 必须是 8 条唯一任务，实际 {len(rows)} 条")
sentinels = sentinel_text.split()
if any(item not in ids for item in sentinels):
    raise SystemExit(f"哨兵不在公开 dev：{sentinels}")
print(json.dumps({"status": "PASS", "dev_sha256": actual_sha, "sentinel_ids": sentinels}, ensure_ascii=False))
PY

if [[ "${DRY_RUN}" -eq 1 ]]; then
  echo "[DRY-RUN] 前置门通过；不创建输出目录、不加载模型、不启动生成。"
  exit 0
fi

[[ ! -e "${OUTPUT_ROOT}" ]] || { echo "拒绝覆盖既有输出：${OUTPUT_ROOT}" >&2; exit 2; }
mkdir -p "${OUTPUT_ROOT}/inputs" "${OUTPUT_ROOT}/sentinels" "${OUTPUT_ROOT}/full"

"${PYTHON}" - "${DEV}" "${OUTPUT_ROOT}/inputs/dev-subset-sentinel.jsonl" "${SENTINEL_IDS}" <<'PY'
import json
import sys
from pathlib import Path

source, target, sentinel_text = sys.argv[1:]
wanted = sentinel_text.split()
rows = [json.loads(line) for line in Path(source).read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {str(row["task_id"]): row for row in rows}
Path(target).write_text("".join(json.dumps(by_id[item], ensure_ascii=False) + "\n" for item in wanted), encoding="utf-8")
PY
cp "${DEV}" "${OUTPUT_ROOT}/inputs/dev-full.jsonl"

run_side() {
  local role="$1" seed="$2" tasks="$3" run_dir="$4" sentinel="$5"
  local adapter_args=()
  local sentinel_args=()
  if [[ "$role" == "sft" ]]; then
    adapter_args=(--adapter "${B10_ADAPTER}")
  fi
  if [[ "$sentinel" == "1" ]]; then
    sentinel_args=(--sentinel-mode --sentinel-min-short-chars 840)
  fi
  "${PYTHON}" "${RUNNER}" evaluate --execute \
    --model "${MODEL}" "${adapter_args[@]}" --eval-data "${tasks}" \
    --run-dir "${run_dir}" --run-role "${role}" \
    --eval-max-seq-length 65536 --eval-max-new-tokens 12288 \
    --eval-batch-size 1 --eval-attention-backend auto \
    --seed "${seed}" --temperature "${TEMPERATURE}" --top-p "${TOP_P}" \
    "${sentinel_args[@]}"
}

run_pair() {
  local label="$1" seed="$2" tasks="$3" run_root="$4"
  mkdir -p "${run_root}"
  echo "开始 ${label} seed=${seed}：baseline"
  if [[ "$label" == "sentinel" ]]; then
    # 基座是对照观察对象；即使它在第一道题失败，也必须继续生成长哨兵，
    # 否则没有与候选相同任务的可归因对照。
    run_side baseline "${seed}" "${tasks}" "${run_root}/baseline" 0
  else
    run_side baseline "${seed}" "${tasks}" "${run_root}/baseline" 0
  fi
  echo "开始 ${label} seed=${seed}：B10"
  if [[ "$label" == "sentinel" ]]; then
    run_side sft "${seed}" "${tasks}" "${run_root}/sft" 1
  else
    run_side sft "${seed}" "${tasks}" "${run_root}/sft" 0
  fi
  if [[ "$label" != "sentinel" ]]; then
    "${PYTHON}" "${SCORER}" \
      --tasks "${tasks}" --baseline "${run_root}/baseline" --sft "${run_root}/sft" \
      --output "${run_root}/comparison" --max-seq-length 65536
  fi
}

check_sentinel() {
  local run_root="$1"
  "${PYTHON}" - "${run_root}" <<'PY'
import json
import sys
from pathlib import Path

run_root = Path(sys.argv[1])
baseline_path = run_root / "baseline" / "eval" / "baseline_generations.jsonl"
sft_path = run_root / "sft" / "eval" / "sft_generations.jsonl"
baseline_rows = [json.loads(line) for line in baseline_path.read_text(encoding="utf-8").splitlines() if line.strip()]
sft_rows = [json.loads(line) for line in sft_path.read_text(encoding="utf-8").splitlines() if line.strip()]
if len(baseline_rows) != 2:
    raise SystemExit(f"baseline 哨兵任务数异常：{len(baseline_rows)}")
if len(sft_rows) != 2:
    raise SystemExit(f"B10 哨兵任务数异常：{len(sft_rows)}")
failures = []
for row in sft_rows:
    score = row.get("sentinel") or {}
    if score.get("status") != "PASS":
        failures.append({"task_id": row.get("task_id"), "reason": "candidate_sentinel_failed", "score": score})
    if row.get("generation_limit_hit") or not row.get("eos_token_found"):
        failures.append({"task_id": row.get("task_id"), "reason": "candidate_generation_not_natural"})
if failures:
    raise SystemExit(json.dumps({"status": "FAIL", "failures": failures}, ensure_ascii=False))
comparison = run_root / "comparison"
comparison.mkdir(parents=True, exist_ok=True)
(comparison / "sentinel_gate.json").write_text(
    json.dumps({
        "status": "PASS",
        "baseline_task_count": len(baseline_rows),
        "candidate_task_count": len(sft_rows),
        "tool_save_closure": "NOT_MEASURED_BY_FORMAL_RUNNER",
    }, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
print(json.dumps({"status": "PASS", "tool_save_closure": "NOT_MEASURED_BY_FORMAL_RUNNER"}, ensure_ascii=False))
PY
}

FIRST_SEED="${SEED_LIST%% *}"
run_pair sentinel "${FIRST_SEED}" "${OUTPUT_ROOT}/inputs/dev-subset-sentinel.jsonl" "${OUTPUT_ROOT}/sentinels/seed-${FIRST_SEED}"
check_sentinel "${OUTPUT_ROOT}/sentinels/seed-${FIRST_SEED}"
"${PYTHON}" "${SCORER}" \
  --tasks "${OUTPUT_ROOT}/inputs/dev-subset-sentinel.jsonl" \
  --baseline "${OUTPUT_ROOT}/sentinels/seed-${FIRST_SEED}/baseline" \
  --sft "${OUTPUT_ROOT}/sentinels/seed-${FIRST_SEED}/sft" \
  --output "${OUTPUT_ROOT}/sentinels/seed-${FIRST_SEED}/comparison" --max-seq-length 65536

for seed in ${SEED_LIST}; do
  run_pair full "${seed}" "${OUTPUT_ROOT}/inputs/dev-full.jsonl" "${OUTPUT_ROOT}/full/seed-${seed}"
done

echo "匹配公开 dev 对照完成：${OUTPUT_ROOT}"
