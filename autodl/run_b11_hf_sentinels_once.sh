#!/usr/bin/env bash
# B11 final adapter 的逐题 HF INT8 三题哨兵；首个质量失败后立即早停。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
ADAPTER="${SPARKPEN_ADAPTER:?必须通过 SPARKPEN_ADAPTER 指定 B11 adapter}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:?必须通过 SPARKPEN_OUTPUT 指定全新 B11 HF 输出目录}"
DEV="${REPO}/benchmark/tasks/independent_eval_v1/dev.jsonl"
FREEZE_EVAL="${REPO}/benchmark/independent_eval/freeze_eval.py"
RUNNER="${REPO}/sft-data-gen/formal_sft_runner.py"
SCORER="${REPO}/benchmark/independent_eval/offline_compare.py"
SUBSET="${OUTPUT_ROOT}/three-public-dev.jsonl"
HF_RUN="${OUTPUT_ROOT}/hf"
SCORE_DIR="${OUTPUT_ROOT}/score"
EXPECTED_DEV_SHA="0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9"
TASK_IDS=(dev_real_02_l3600 dev_real_07_l3600 dev_real_01_l1200)
DRY_RUN=1

trap 'code=$?; echo "SparkPen B11 HF sentinels exit_code=${code} output=${OUTPUT_ROOT}"' EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --execute) DRY_RUN=0 ;;
    -h|--help)
      echo "用法：run_b11_hf_sentinels_once.sh [--dry-run|--execute]"
      echo "固定 65,536 context、12,288 max_new_tokens、greedy、seed 3407、batch 1。"
      echo "逐题离线评分；无 EOS/触顶、格式失败、重复率达到 0.30 或短题正文不足 840 字符即早停。"
      exit 0
      ;;
    *) echo "未知参数：$1" >&2; exit 2 ;;
  esac
  shift
done

require_path() {
  local name="$1" path="$2"
  [[ -e "$path" ]] || { echo "$name 不存在：$path" >&2; exit 2; }
}

if [[ "$PYTHON" == */* ]]; then
  [[ -x "$PYTHON" ]] || { echo "Python 不可执行：$PYTHON" >&2; exit 2; }
else
  command -v "$PYTHON" >/dev/null 2>&1 || { echo "Python 命令不存在：$PYTHON" >&2; exit 2; }
fi

for pair in \
  "HF 模型|$MODEL" \
  "B11 adapter|$ADAPTER" \
  "公开 dev|$DEV" \
  "冻结校验器|$FREEZE_EVAL" \
  "formal runner|$RUNNER" \
  "离线评分器|$SCORER"; do
  require_path "${pair%%|*}" "${pair#*|}"
done

"$PYTHON" - "$DEV" "$MODEL" "$ADAPTER" "$EXPECTED_DEV_SHA" "${TASK_IDS[@]}" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

dev, model, adapter, expected_sha, *task_ids = sys.argv[1:]
dev, model, adapter = Path(dev).resolve(), Path(model).resolve(), Path(adapter).resolve()
actual_sha = hashlib.sha256(dev.read_bytes()).hexdigest()
if actual_sha != expected_sha:
    raise SystemExit(f"公开 dev hash 漂移：{actual_sha} != {expected_sha}")
if any("blind" in value.lower() for value in (str(dev), *task_ids)):
    raise SystemExit("B11 哨兵不得读取 blind")
rows = [json.loads(line) for line in dev.read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {str(row.get("task_id")): row for row in rows}
if len(by_id) != len(rows) or any(task_id not in by_id for task_id in task_ids):
    raise SystemExit("公开 dev task_id 缺失、重复或不完整")
for root, label in ((model, "model"), (adapter, "adapter")):
    if not root.is_dir() or not any(item.is_file() for item in root.rglob("*")):
        raise SystemExit(f"{label} 目录缺失或为空：{root}")
print(json.dumps({"status": "PASS", "dev_sha256": actual_sha, "task_ids": task_ids}, ensure_ascii=False))
PY

echo "B11 HF 三题：${TASK_IDS[*]}"
echo "权威质量信封：ctx=65536 / max_new_tokens=12288 / greedy / seed=3407 / batch=1"
echo "逐题离线评分早停：no EOS/触顶、strict format、ngram/段落重复 >= 0.30、短题正文 < 840"
if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[DRY-RUN] 不创建输出目录、不加载模型。"
  exit 0
fi

[[ ! -e "$OUTPUT_ROOT" ]] || { echo "拒绝覆盖既有 B11 HF 输出：$OUTPUT_ROOT" >&2; exit 2; }
mkdir -p "$OUTPUT_ROOT"

"$PYTHON" "$FREEZE_EVAL" validate --out-root "${REPO}/benchmark/tasks/independent_eval_v1" --split dev
"$PYTHON" - "$DEV" "$SUBSET" "${TASK_IDS[@]}" <<'PY'
import json
import sys
from pathlib import Path

source, output, *task_ids = sys.argv[1:]
rows = [json.loads(line) for line in Path(source).read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {str(row["task_id"]): row for row in rows}
Path(output).write_text(
    "".join(json.dumps(by_id[task_id], ensure_ascii=False) + "\n" for task_id in task_ids),
    encoding="utf-8",
)
PY

"$PYTHON" "$RUNNER" evaluate --execute \
  --model "$MODEL" --adapter "$ADAPTER" --eval-data "$SUBSET" \
  --run-dir "$HF_RUN" --run-role sft \
  --eval-max-seq-length 65536 --eval-max-new-tokens 12288 \
  --eval-batch-size 1 --eval-attention-backend auto --seed 3407 \
  --sentinel-mode --sentinel-min-short-chars 840

"$PYTHON" - "$HF_RUN/eval_report.json" "$HF_RUN/eval/sentinel_scores.jsonl" "$OUTPUT_ROOT/sentinel_gate.json" "${TASK_IDS[@]}" <<'PY'
import json
import sys
from pathlib import Path

report_path, scores_path, output_path, *task_ids = sys.argv[1:]
report = json.loads(Path(report_path).read_text(encoding="utf-8"))
if report.get("status") not in {"PASS", "EARLY_STOP"}:
    raise SystemExit(f"B11 HF 评测基础设施失败：{report.get('status')} {report.get('error')}")
generation = report.get("generation") or {}
if generation.get("requested_inference_batch_size") != 1 or generation.get("effective_inference_batch_size") != 1:
    raise SystemExit("B11 权威质量评测必须保持串行 batch 1")
if generation.get("sentinel_mode") is not True:
    raise SystemExit("B11 未启用逐题哨兵模式")
scores = [json.loads(line) for line in Path(scores_path).read_text(encoding="utf-8").splitlines() if line.strip()]
score_ids = [row.get("task_id") for row in scores]
if score_ids != task_ids[:len(score_ids)] or not scores:
    raise SystemExit(f"B11 哨兵 task 顺序异常：{score_ids!r}")
statuses = [row.get("status") for row in scores]
if report.get("status") == "EARLY_STOP":
    if statuses[-1] != "FAIL" or len(scores) >= len(task_ids):
        raise SystemExit("B11 EARLY_STOP 没有对应的首个失败题")
    gate_status = "EARLY_STOP"
    stop_reason = scores[-1].get("gate")
else:
    if score_ids != task_ids or statuses != ["PASS"] * len(task_ids):
        raise SystemExit("B11 三题未全部通过哨兵门")
    gate_status = "PASS"
    stop_reason = None
score_gates = [row.get("gate") or {} for row in scores]
anti_degeneration_gate = "PASS" if gate_status == "PASS" else "FAIL"
length_pass_count = sum(gate.get("length_fit_30") is True for gate in score_gates)
candidate_quality_gate = (
    "PASS"
    if gate_status == "PASS" and len(scores) == len(task_ids) and length_pass_count >= 2
    else "FAIL"
)
payload = {
    "status": gate_status,
    "anti_degeneration_gate": anti_degeneration_gate,
    "length_pass_count": length_pass_count,
    "length_required_count": 2,
    "candidate_quality_gate": candidate_quality_gate,
    "task_ids": task_ids,
    "scored_task_ids": score_ids,
    "scores_path": str(Path(scores_path).resolve()),
    "stop_reason": stop_reason,
    "report_status": report.get("status"),
}
Path(output_path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(payload, ensure_ascii=False, indent=2))
PY

if [[ -f "$OUTPUT_ROOT/sentinel_gate.json" ]] && "$PYTHON" - "$OUTPUT_ROOT/sentinel_gate.json" <<'PY'
import json
import sys
from pathlib import Path

raise SystemExit(0 if json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")).get("status") == "PASS" else 1)
PY
then
  "$PYTHON" "$SCORER" --score-only \
    --tasks "$SUBSET" --sft "$HF_RUN/eval/sft_generations.jsonl" \
    --output "$SCORE_DIR" --max-seq-length 65536
fi

echo "B11 HF 三题哨兵完成：$OUTPUT_ROOT"
