#!/usr/bin/env bash
# 同 adapter 当前单元上下文投影快筛；复用既有完整上下文 A 结果。
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${SPARKPEN_REPO:-$(cd "${SCRIPT_DIR}/.." && pwd)}"
PYTHON="${SPARKPEN_PYTHON:-/root/.unsloth/studio/unsloth_studio/bin/python}"
DATA_ROOT="${SPARKPEN_DATA:-/root/autodl-tmp}"
MODEL="${SPARKPEN_MODEL:-${DATA_ROOT}/unsloth/models/qwopus-v3}"
B10_ADAPTER="${SPARKPEN_B10_ADAPTER:-${DATA_ROOT}/unsloth/inputs/b10-d2-adapter/adapter}"
B11_ADAPTER="${SPARKPEN_B11_ADAPTER:-${DATA_ROOT}/unsloth/outputs/sparkpen-b11-eos16-112-20260920-agent2-fused/sft/checkpoints/adapter}"
A_ROOT="${SPARKPEN_A_ROOT:-${DATA_ROOT}/unsloth/outputs/sparkpen-b10-b11-capacity-probe-seed3407-20260920}"
PROJECTED="${SPARKPEN_PROJECTED_TASK:?必须指定已校验的 projected-task.jsonl}"
PROJECTION_MANIFEST="${SPARKPEN_PROJECTION_MANIFEST:?必须指定 projection-manifest.json}"
OUTPUT="${SPARKPEN_OUTPUT:?必须指定全新的输出目录}"
DEV="${REPO}/benchmark/tasks/independent_eval_v1/dev.jsonl"
RUNNER="${REPO}/sft-data-gen/formal_sft_runner.py"
SCORER="${REPO}/benchmark/independent_eval/offline_compare.py"
TASK_ID="dev_real_07_l3600"
SEED=3407
MAX_SEQ=65536
MAX_NEW=12288
TEMPERATURE=0.6
TOP_P=0.95

[[ ! -e "${OUTPUT}" ]] || { echo "拒绝覆盖输出目录：${OUTPUT}" >&2; exit 2; }
for path in "${PYTHON}" "${MODEL}" "${B10_ADAPTER}" "${B11_ADAPTER}" "${A_ROOT}" \
  "${PROJECTED}" "${PROJECTION_MANIFEST}" "${DEV}" "${RUNNER}" "${SCORER}"; do
  [[ -e "${path}" ]] || { echo "必要输入不存在：${path}" >&2; exit 2; }
done

"${PYTHON}" - "${DEV}" "${PROJECTED}" "${PROJECTION_MANIFEST}" "${A_ROOT}" "${B10_ADAPTER}" "${B11_ADAPTER}" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

dev, projected, manifest, a_root, b10_adapter, b11_adapter = map(Path, sys.argv[1:])
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
if sha(dev) != "0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9":
    raise SystemExit("公开 dev 文件漂移")
meta = json.loads(manifest.read_text(encoding="utf-8"))
rows = [json.loads(x) for x in dev.read_text(encoding="utf-8").splitlines() if x.strip()]
source = next((x for x in rows if x.get("task_id") == "dev_real_07_l3600"), None)
target_rows = [json.loads(x) for x in projected.read_text(encoding="utf-8").splitlines() if x.strip()]
if source is None or len(target_rows) != 1 or target_rows[0].get("task_id") != source["task_id"]:
    raise SystemExit("投影任务数量或身份异常")
target = target_rows[0]
canonical = lambda obj: json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
if meta.get("source_file_sha256") != sha(dev) or meta.get("projected_task_file_sha256") != sha(projected):
    raise SystemExit("投影 manifest 与输入文件不一致")
if meta.get("source_message_sha256") != source["frozen_message_sha256"]:
    raise SystemExit("投影来源消息身份漂移")
if hashlib.sha256(canonical(target["messages"])).hexdigest() != meta.get("projected_message_sha256"):
    raise SystemExit("投影消息身份漂移")
for key in ("story_scope", "length_spec", "story_tags", "evaluation_contract"):
    if target[key] != source[key]:
        raise SystemExit(f"非上下文字段改变：{key}")
if target["messages"][0] != source["messages"][0]:
    raise SystemExit("系统提示改变")
for name, adapter in (("b10", b10_adapter), ("b11", b11_adapter)):
    report_path = a_root / name / "hf" / "eval_report.json"
    raw_path = a_root / name / "hf" / "eval" / "sft_generations.jsonl"
    score_path = a_root / name / "score" / "score.json"
    if not all(p.is_file() for p in (report_path, raw_path, score_path)):
        raise SystemExit(f"{name} 完整上下文 A 结果缺失")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    config = report["config"]
    if Path(config["adapter"]).resolve() != adapter.resolve():
        raise SystemExit(f"{name} A 组 adapter 不符")
    expected = {"eval_max_seq_length": 65536, "eval_max_new_tokens": 12288,
                "eval_batch_size": 1, "seed": 3407}
    if any(config.get(k) != v for k, v in expected.items()):
        raise SystemExit(f"{name} A 组预算或 seed 不符")
    if config.get("sampling") != {"temperature": 0.6, "top_p": 0.95, "do_sample": True, "mode": "sampling"}:
        raise SystemExit(f"{name} A 组采样配置不符")
    if report.get("status") not in {"PASS", "EARLY_STOP"}:
        raise SystemExit(f"{name} A 组不是完整基础设施结果")
print("投影身份、原题和两个 A 组配置均已核对")
PY

mkdir -p "${OUTPUT}"
trap 'code=$?; printf "%s\n" "${code}" > "${OUTPUT}/exit-code.txt"; echo "SparkPen context-projection exit_code=${code} output=${OUTPUT}"' EXIT
cp "${PROJECTED}" "${PROJECTION_MANIFEST}" "${OUTPUT}/"

run_projected() {
  local name="$1" adapter="$2" run_dir="${OUTPUT}/${1}"
  echo "开始 ${name} 投影组：task=${TASK_ID} seed=${SEED} max_new=${MAX_NEW}"
  "${PYTHON}" "${RUNNER}" evaluate --execute \
    --model "${MODEL}" --adapter "${adapter}" --eval-data "${PROJECTED}" \
    --run-dir "${run_dir}/hf" --run-role sft \
    --eval-max-seq-length "${MAX_SEQ}" --eval-max-new-tokens "${MAX_NEW}" \
    --eval-batch-size 1 --eval-attention-backend auto --seed "${SEED}" \
    --temperature "${TEMPERATURE}" --top-p "${TOP_P}" \
    --sentinel-mode --sentinel-min-short-chars 840
  "${PYTHON}" "${SCORER}" --score-only \
    --tasks "${PROJECTED}" --sft "${run_dir}/hf/eval/sft_generations.jsonl" \
    --output "${run_dir}/score" --max-seq-length "${MAX_SEQ}"
}

run_projected b10 "${B10_ADAPTER}"
run_projected b11 "${B11_ADAPTER}"

"${PYTHON}" - "${A_ROOT}" "${OUTPUT}" <<'PY'
import json
import sys
from pathlib import Path

a_root, output = map(Path, sys.argv[1:])
comparison = {"schema_version": "sparkpen-context-projection-ab-v1", "status": "COMPLETE",
              "task_id": "dev_real_07_l3600", "seed": 3407,
              "max_new_tokens": 12288, "candidates": {}}
for name in ("b10", "b11"):
    sides = {}
    for label, root in (("full", a_root), ("projected", output)):
        score = json.loads((root / name / "score" / "score.json").read_text(encoding="utf-8"))
        report = json.loads((root / name / "hf" / "eval_report.json").read_text(encoding="utf-8"))
        rows = score["rows"]
        if len(rows) != 1 or rows[0]["task_id"] != "dev_real_07_l3600":
            raise SystemExit(f"{name}/{label} score 身份或数量错误")
        row = rows[0]
        sides[label] = {k: row.get(k) for k in (
            "body_chars", "target", "rel_error", "finish_reason", "completion_tokens",
            "prompt_tokens", "ngram_repeat", "dup_para_ratio", "generation_limit_hit",
            "format_pass", "hard_pass", "length_fit_30")}
        sides[label]["adapter_tree_sha256"] = report["input_hashes"]["adapter_tree"]
        sides[label]["status"] = report["status"]
    if sides["full"]["adapter_tree_sha256"] != sides["projected"]["adapter_tree_sha256"]:
        raise SystemExit(f"{name} A/B adapter 内容不一致")
    comparison["candidates"][name] = sides
(output / "comparison.json").write_text(json.dumps(comparison, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(comparison, ensure_ascii=False, indent=2))
PY
