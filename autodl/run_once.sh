#!/usr/bin/env bash
# AutoDL 一次性执行入口：冻结校验 -> eval 合并 -> M0 -> baseline/SFT -> 离线比较/盲评。
# 默认只打印计划；真实执行必须显式传 --execute。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-python3}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
OUTPUT_ROOT="${SPARKPEN_OUTPUT:-${DATA_ROOT}/unsloth/outputs/autodl-$(date +%Y%m%d-%H%M%S)}"

TASK_ROOT="${SPARKPEN_EVAL_TASKS:-${REPO}/benchmark/tasks/independent_eval_v1}"
EVAL_DATA="${SPARKPEN_EVAL_DATA:-${OUTPUT_ROOT}/eval/independent_eval_v1.jsonl}"
EVAL_MANIFEST="${SPARKPEN_EVAL_MANIFEST:-${OUTPUT_ROOT}/eval/independent_eval_v1.manifest.json}"

TRAIN_FREEZE_ROOT="${SPARKPEN_TRAIN_FREEZE_ROOT:-${REPO}/.tmp/w200-v3-prelaunch-20260913}"
TRAIN_MANIFEST="${SPARKPEN_TRAIN_MANIFEST:-${TRAIN_FREEZE_ROOT}/w200_train_20260912_candidate_manifest_v2.json}"
TRAIN_DATA="${SPARKPEN_TRAIN_DATA:-${TRAIN_FREEZE_ROOT}/w200_train_20260912_candidate_v2.jsonl}"
TRAIN_COMMISSIONS="${SPARKPEN_TRAIN_COMMISSIONS:-${TRAIN_FREEZE_ROOT}/w200_train_20260912_candidate_commissions_v2.jsonl}"
TRAIN_DATA_AUDIT="${SPARKPEN_TRAIN_DATA_AUDIT:-${TRAIN_FREEZE_ROOT}/w200_train_20260912_candidate_data_audit_v2.jsonl}"
TRAIN_DECISIONS="${SPARKPEN_TRAIN_DECISIONS:-${TRAIN_FREEZE_ROOT}/w200_train_20260912_decisions_v2.jsonl}"
TRAIN_PREFLIGHT="${SPARKPEN_TRAIN_PREFLIGHT:-${TRAIN_FREEZE_ROOT}/w200_train_20260912_candidate_preflight_v2.json}"

TRAIN_ENTRYPOINT="${SPARKPEN_TRAIN_ENTRYPOINT:-${REPO}/sft-data-gen/formal_sft_runner.py}"
SFT_RUN_DIR="${SPARKPEN_SFT_RUN_DIR:-${OUTPUT_ROOT}/sft}"
PRELAUNCH_RUN_DIR="${SPARKPEN_PRELAUNCH_RUN_DIR:-${OUTPUT_ROOT}/prelaunch}"
SFT_ADAPTER="${SPARKPEN_SFT_ADAPTER:-${SFT_RUN_DIR}/checkpoints/adapter}"
SFT_MERGED="${SPARKPEN_SFT_MERGED:-${SFT_RUN_DIR}/checkpoints/merged}"
FORMAL_BASELINE="${SPARKPEN_FORMAL_BASELINE:-${SFT_RUN_DIR}/eval/baseline_generations.jsonl}"
FORMAL_SFT="${SPARKPEN_FORMAL_SFT:-${SFT_RUN_DIR}/eval/sft_generations.jsonl}"
OFFLINE_COMPARE_DIR="${SPARKPEN_OFFLINE_COMPARE_DIR:-${OUTPUT_ROOT}/offline-comparison}"
PAIR_REVIEW_DIR="${SPARKPEN_PAIR_REVIEW_DIR:-${OUTPUT_ROOT}/paired-review}"

MAX_SEQ_LENGTH="${SPARKPEN_MAX_SEQ_LENGTH:-16384}"
EVAL_MAX_SEQ_LENGTH="${SPARKPEN_EVAL_MAX_SEQ_LENGTH:-65536}"
BATCH_SIZE="${SPARKPEN_BATCH_SIZE:-2}"
MAX_STEPS="${SPARKPEN_MAX_STEPS:-56}"
EPOCHS="${SPARKPEN_EPOCHS:-2}"
LEARNING_RATE="${SPARKPEN_LEARNING_RATE:-1e-4}"
CHECKPOINT_EVERY="${SPARKPEN_CHECKPOINT_EVERY:-28}"
EVAL_MAX_NEW_TOKENS="${SPARKPEN_EVAL_MAX_NEW_TOKENS:-6144}"
RUN_MODEL_EVAL="${SPARKPEN_RUN_MODEL_EVAL:-0}"
SEED="${SPARKPEN_SEED:-3407}"
LABEL_RECIPE="final_only_v1"
DRY_RUN=1

usage() {
  sed -n '1,9p' "$0"
  cat <<'EOF'

参数：
  --dry-run     只校验冻结物并打印完整阶段命令（默认）
  --execute     执行；任一阶段失败立即退出

执行前必须确认：
  SPARKPEN_MODEL             已存在的数据盘 HF Transformers checkpoint 目录
  v2 候选与评测冻结物已复制到仓库或通过 SPARKPEN_TRAIN_* 指定

默认训练数据为 v2 冻结物：
  .tmp/w200-v3-prelaunch-20260913/*_v2.{jsonl,json}
默认模型为：
  /root/autodl-tmp/unsloth/models/qwopus-v3

常用环境变量：
  SPARKPEN_REPO SPARKPEN_PYTHON SPARKPEN_DATA SPARKPEN_OUTPUT SPARKPEN_MODEL
  SPARKPEN_EVAL_TASKS SPARKPEN_EVAL_DATA SPARKPEN_EVAL_MANIFEST
  SPARKPEN_TRAIN_FREEZE_ROOT SPARKPEN_TRAIN_MANIFEST SPARKPEN_TRAIN_DATA
  SPARKPEN_TRAIN_COMMISSIONS SPARKPEN_TRAIN_DATA_AUDIT SPARKPEN_TRAIN_DECISIONS
  SPARKPEN_TRAIN_PREFLIGHT SPARKPEN_TRAIN_ENTRYPOINT
  SPARKPEN_SFT_RUN_DIR SPARKPEN_PRELAUNCH_RUN_DIR
  SPARKPEN_MAX_SEQ_LENGTH SPARKPEN_MAX_STEPS SPARKPEN_EPOCHS
  SPARKPEN_LEARNING_RATE SPARKPEN_CHECKPOINT_EVERY SPARKPEN_EVAL_MAX_NEW_TOKENS
  SPARKPEN_SEED SPARKPEN_OFFLINE_COMPARE_DIR SPARKPEN_PAIR_REVIEW_DIR

主流程不依赖预启动 HTTP endpoint；formal runner 在同一 run 内生成原版 baseline 和 SFT。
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

run_check_cmd() {
  say_cmd "$@"
  "$@"
}

require_value() {
  local name="$1" value="$2"
  if [[ -z "$value" ]]; then
    echo "缺少参数：$name" >&2
    return 1
  fi
}

require_file() {
  local name="$1" path="$2"
  if [[ ! -f "$path" && ! -d "$path" ]]; then
    echo "$name 不存在：$path" >&2
    return 1
  fi
}

check_train_freeze() {
  "$PYTHON" - "$TRAIN_MANIFEST" "$TRAIN_DATA" "$TRAIN_COMMISSIONS" \
    "$TRAIN_DATA_AUDIT" "$TRAIN_DECISIONS" "$TRAIN_PREFLIGHT" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

manifest_path, data_path, commissions_path, audit_path, decisions_path, preflight_path = map(Path, sys.argv[1:])

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()

def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"冻结文件不可读：{path}: {exc}") from exc

def load_jsonl(path: Path):
    rows = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line_no, line in enumerate(handle, 1):
                if line.strip():
                    value = json.loads(line)
                    if not isinstance(value, dict):
                        raise ValueError(f"第 {line_no} 行不是 JSON 对象")
                    rows.append(value)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise SystemExit(f"冻结 JSONL 不可读：{path}: {exc}") from exc
    return rows

for path in (manifest_path, data_path, commissions_path, audit_path, decisions_path, preflight_path):
    if not path.is_file():
        raise SystemExit(f"v2 冻结文件不存在：{path}")

manifest = load_json(manifest_path)
if manifest.get("status") != "candidate_frozen_not_accepted":
    raise SystemExit(f"训练 manifest 状态不允许启动：{manifest.get('status')!r}")
if manifest.get("immutable") is not True or manifest.get("version") != "v2":
    raise SystemExit("训练 manifest 不是不可变 v2")
if manifest.get("label_recipe") != "final_only_v1":
    raise SystemExit(f"训练标签配方异常：{manifest.get('label_recipe')!r}")

expected_hashes = {
    data_path: manifest.get("candidate_sha256"),
    commissions_path: manifest.get("candidate_commissions_sha256"),
    audit_path: manifest.get("candidate_data_audit_sha256"),
    decisions_path: manifest.get("decision_sha256"),
    preflight_path: manifest.get("preflight_sha256"),
}
for path, expected in expected_hashes.items():
    actual = sha256(path)
    if not expected or actual != expected:
        raise SystemExit(f"v2 文件 hash 漂移：{path}: {actual} != {expected}")

rows = load_jsonl(data_path)
commissions = load_jsonl(commissions_path)
audits = load_jsonl(audit_path)
decisions = load_jsonl(decisions_path)
preflight = load_json(preflight_path)
ids = [str(row.get("id") or "") for row in rows]
commission_ids = [str(row.get("id") or "") for row in commissions]
audit_ids = [str(row.get("id") or "") for row in audits]
if len(rows) != 27 or len(commissions) != 27 or len(audits) != 27:
    raise SystemExit(f"v2 行数异常：data={len(rows)}, commissions={len(commissions)}, audit={len(audits)}")
if len(set(ids)) != len(ids) or not all(ids):
    raise SystemExit("v2 candidate id 缺失或重复")
if commission_ids != ids or audit_ids != ids:
    raise SystemExit("v2 candidate/commission/audit 顺序或 ID 不一致")
if any(str(row.get("verdict")) != "PASS" for row in audits):
    raise SystemExit("v2 candidate data audit 存在非 PASS")
if preflight.get("status") != "PASS":
    raise SystemExit(f"v2 candidate preflight 非 PASS：{preflight.get('status')}")

row_hash_ids = [str(item.get("id") or "") for item in manifest.get("row_hashes") or []]
if row_hash_ids != ids:
    raise SystemExit("v2 manifest row_hashes 与 candidate 不一致")
if manifest.get("counts", {}).get("candidate_rows") != 27:
    raise SystemExit("v2 manifest candidate_rows 不是 27")
included_ids = [str(row.get("id") or "") for row in decisions if row.get("decision") == "include"]
if included_ids != ids or len(decisions) != 32:
    raise SystemExit("v2 decisions 与 candidate 覆盖不一致")
print(f"v2 冻结门禁 PASS：27 条 candidate；manifest={manifest_path}")
PY
}

check_eval_input() {
  "$PYTHON" - "$EVAL_DATA" "$EVAL_MANIFEST" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

tasks_path, manifest_path = map(Path, sys.argv[1:])
def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()

manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
if manifest.get("status") != "FROZEN" or manifest.get("immutable") is not True:
    raise SystemExit("合并评测 manifest 不是 FROZEN/immutable")
actual = sha256(tasks_path)
if actual != manifest.get("tasks_sha256"):
    raise SystemExit(f"合并评测 hash 漂移：{actual} != {manifest.get('tasks_sha256')}")
rows = [json.loads(line) for line in tasks_path.read_text(encoding="utf-8").splitlines() if line.strip()]
ids = [str(row.get("task_id") or "") for row in rows]
if len(rows) != 16 or len(set(ids)) != 16 or not all(ids):
    raise SystemExit(f"合并评测任务数或 ID 异常：{len(rows)}")
for split in ("dev", "blind"):
    count = sum(row.get("split") == f"independent_eval_v1_{split}" for row in rows)
    if count != 8:
        raise SystemExit(f"合并评测 {split} 数量异常：{count}")
print(f"独立评测合并门禁 PASS：16 条；manifest={manifest_path}")
PY
}

check_prelaunch_plan() {
  "$PYTHON" - "$PRELAUNCH_RUN_DIR/dry_run.json" <<'PY'
import json
import sys
from pathlib import Path
path = Path(sys.argv[1])
plan = json.loads(path.read_text(encoding="utf-8"))
if plan.get("status") != "READY":
    raise SystemExit(f"正式 SFT prelaunch 未就绪：{plan.get('status')}")
if plan.get("data", {}).get("row_count") != 27:
    raise SystemExit("prelaunch 训练行数不是 27")
if plan.get("eval", {}).get("status") == "PASS" and plan.get("eval", {}).get("row_count") != 16:
    raise SystemExit("prelaunch 评测行数不是 16")
print("formal runner prelaunch PASS：27 train / 16 eval")
PY
}

check_formal_run() {
  "$PYTHON" - "$SFT_RUN_DIR/training_report.json" "$FORMAL_BASELINE" "$FORMAL_SFT" "$SFT_ADAPTER" "$SFT_MERGED" "$RUN_MODEL_EVAL" <<'PY'
import json
import sys
from pathlib import Path

report_path, baseline_path, sft_path, adapter_path, merged_path = map(Path, sys.argv[1:6])
require_eval = sys.argv[6] == "1"
report = json.loads(report_path.read_text(encoding="utf-8"))
if report.get("status") != "PASS":
    raise SystemExit(f"formal runner 未 PASS：{report.get('status')}")
if require_eval:
    for path in (baseline_path, sft_path):
        if not path.is_file() or not path.stat().st_size:
            raise SystemExit(f"formal runner 生成文件缺失或为空：{path}")
for path in (adapter_path, merged_path):
    if not path.is_dir():
        raise SystemExit(f"formal runner checkpoint 缺失：{path}")
print("formal runner 完成门禁 PASS：baseline/SFT 生成、adapter、merged 均存在")
PY
}

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[DRY-RUN] 只读校验冻结物并打印计划；不加载模型、不调用 endpoint、不训练。"
fi

require_file "SparkPen 根目录" "$REPO"
require_file "独立评测任务目录" "$TASK_ROOT"
require_file "独立评测 manifest" "$TASK_ROOT/manifest.json"
require_file "v2 训练 manifest" "$TRAIN_MANIFEST"
require_file "v2 candidate" "$TRAIN_DATA"
require_file "v2 commissions" "$TRAIN_COMMISSIONS"
require_file "v2 data audit" "$TRAIN_DATA_AUDIT"
require_file "v2 decisions" "$TRAIN_DECISIONS"
require_file "v2 preflight" "$TRAIN_PREFLIGHT"
check_train_freeze

if [[ "$DRY_RUN" -eq 0 ]]; then
  require_value SPARKPEN_MODEL "${SPARKPEN_MODEL:-$MODEL}"
  require_file "SPARKPEN_MODEL" "$MODEL"
  require_file "SPARKPEN_TRAIN_ENTRYPOINT" "$TRAIN_ENTRYPOINT"
  mkdir -p "$OUTPUT_ROOT"
fi

run_check_cmd "$PYTHON" "$REPO/benchmark/independent_eval/freeze_eval.py" validate --out-root "$TASK_ROOT"
if [[ "$RUN_MODEL_EVAL" -eq 1 ]]; then
  run_cmd "$PYTHON" "$REPO/benchmark/independent_eval/merge_eval.py" \
    --tasks-root "$TASK_ROOT" --output "$EVAL_DATA" --manifest-output "$EVAL_MANIFEST"
  if [[ "$DRY_RUN" -eq 0 ]]; then
    check_eval_input
  fi
fi

EVAL_ARGS=()
if [[ "$RUN_MODEL_EVAL" -eq 1 ]]; then
  EVAL_ARGS+=(--eval-data "$EVAL_DATA")
fi

run_cmd "$PYTHON" "$TRAIN_ENTRYPOINT" \
  prelaunch \
  --model "$MODEL" --data "$TRAIN_DATA" --commissions "$TRAIN_COMMISSIONS" \
  "${EVAL_ARGS[@]}" --run-dir "$PRELAUNCH_RUN_DIR" \
  --max-seq-length "$MAX_SEQ_LENGTH" --label-recipe "$LABEL_RECIPE" \
  --eval-max-seq-length "$EVAL_MAX_SEQ_LENGTH" \
  --batch-size "$BATCH_SIZE" \
  --steps "$MAX_STEPS" --epochs "$EPOCHS" --seed "$SEED" \
  --learning-rate "$LEARNING_RATE" --checkpoint-every "$CHECKPOINT_EVERY" \
  --eval-max-new-tokens "$EVAL_MAX_NEW_TOKENS"
if [[ "$DRY_RUN" -eq 0 ]]; then
  check_prelaunch_plan
fi

run_cmd "$PYTHON" "$REPO/autodl/m0_check.py" \
  --model "$MODEL" --data-root "$DATA_ROOT" \
  --output "$OUTPUT_ROOT/m0.json" --max-seq-length 2048 --label-recipe "$LABEL_RECIPE"
if [[ "$DRY_RUN" -eq 0 ]]; then
  "$PYTHON" - "$OUTPUT_ROOT/m0.json" <<'PY'
import json
import sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
if data.get("status") != "PASS":
    raise SystemExit("M0 失败，停止，不进入付费空转")
print("M0 PASS：进入 formal SFT")
PY
fi

run_cmd "$PYTHON" "$TRAIN_ENTRYPOINT" \
  launch --execute \
  --model "$MODEL" --data "$TRAIN_DATA" --commissions "$TRAIN_COMMISSIONS" \
  "${EVAL_ARGS[@]}" --run-dir "$SFT_RUN_DIR" \
  --max-seq-length "$MAX_SEQ_LENGTH" --label-recipe "$LABEL_RECIPE" \
  --eval-max-seq-length "$EVAL_MAX_SEQ_LENGTH" \
  --batch-size "$BATCH_SIZE" \
  --steps "$MAX_STEPS" --epochs "$EPOCHS" --seed "$SEED" \
  --learning-rate "$LEARNING_RATE" --checkpoint-every "$CHECKPOINT_EVERY" \
  --eval-max-new-tokens "$EVAL_MAX_NEW_TOKENS"
if [[ "$DRY_RUN" -eq 0 ]]; then
  check_formal_run
fi

if [[ "$RUN_MODEL_EVAL" -eq 1 ]]; then
  run_cmd "$PYTHON" "$REPO/benchmark/independent_eval/offline_compare.py" \
    --tasks "$EVAL_DATA" --baseline "$FORMAL_BASELINE" --sft "$FORMAL_SFT" \
    --output "$OFFLINE_COMPARE_DIR" --eval-manifest "$EVAL_MANIFEST" \
    --max-seq-length "$EVAL_MAX_SEQ_LENGTH"
  run_cmd "$PYTHON" "$REPO/benchmark/independent_eval/pair_review.py" \
    --tasks "$EVAL_DATA" --baseline "$FORMAL_BASELINE" --sft "$FORMAL_SFT" \
    --output "$PAIR_REVIEW_DIR" --seed "$SEED"
fi

if [[ "$DRY_RUN" -eq 0 && "$RUN_MODEL_EVAL" -eq 1 ]]; then
  "$PYTHON" - "$OFFLINE_COMPARE_DIR/comparison.json" "$PAIR_REVIEW_DIR/review_manifest.json" <<'PY'
import json
import sys
for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as handle:
        json.load(handle)
print("离线比较与匿名盲评包门禁 PASS")
PY
fi

echo "流程完成：$OUTPUT_ROOT"
