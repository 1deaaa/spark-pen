#!/usr/bin/env bash
# 轮询一个已启动的 matched public probe；主进程结束后写出可审计状态并退出。
set -Eeuo pipefail

MAIN_PID="${1:?用法：monitor_matched_public_probe.sh MAIN_PID OUTPUT_ROOT [POLL_SECONDS]}"
OUTPUT_ROOT="${2:?用法：monitor_matched_public_probe.sh MAIN_PID OUTPUT_ROOT [POLL_SECONDS]}"
POLL_SECONDS="${3:-30}"
STATUS_FILE="${OUTPUT_ROOT}/monitor_status.json"
SNAPSHOT_FILE="${OUTPUT_ROOT}/monitor_snapshots.jsonl"

[[ "${MAIN_PID}" =~ ^[0-9]+$ ]] || { echo "MAIN_PID 必须是数字" >&2; exit 2; }
[[ "${POLL_SECONDS}" =~ ^[1-9][0-9]*$ ]] || { echo "POLL_SECONDS 必须是正整数" >&2; exit 2; }
mkdir -p "${OUTPUT_ROOT}"

write_status() {
  local phase="$1" detail="$2" exit_code="$3"
  MAIN_PID="${MAIN_PID}" OUTPUT_ROOT="${OUTPUT_ROOT}" PHASE="${phase}" DETAIL="${detail}" EXIT_CODE="${exit_code}" STATUS_FILE="${STATUS_FILE}" SNAPSHOT_FILE="${SNAPSHOT_FILE}" \
    /root/.unsloth/studio/unsloth_studio/bin/python - <<'PY'
import json, os, time
from pathlib import Path

payload = {
    "monitor_version": "sparkpen-matched-public-monitor-v1",
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "main_pid": int(os.environ["MAIN_PID"]),
    "output_root": os.environ["OUTPUT_ROOT"],
    "phase": os.environ["PHASE"],
    "detail": os.environ["DETAIL"],
    "exit_code": int(os.environ["EXIT_CODE"]),
}
status = Path(os.environ["STATUS_FILE"])
tmp = status.with_suffix(status.suffix + ".tmp")
tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
tmp.replace(status)
with Path(os.environ["SNAPSHOT_FILE"]).open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
PY
}

write_status "RUNNING" "正在等待评测主进程 ${MAIN_PID}" 0
while kill -0 "${MAIN_PID}" 2>/dev/null; do
  state="$(ps -o stat= -p "${MAIN_PID}" 2>/dev/null | tr -d '[:space:]' || true)"
  if [[ -z "${state}" ]]; then
    break
  fi
  write_status "RUNNING" "主进程仍在运行，状态=${state}" 0
  sleep "${POLL_SECONDS}"
done

if [[ -f "${OUTPUT_ROOT}/run_manifest.json" ]] && \
   [[ -f "${OUTPUT_ROOT}/full/seed-3407/comparison/comparison.json" ]] && \
   [[ -f "${OUTPUT_ROOT}/full/seed-3408/comparison/comparison.json" ]]; then
  write_status "COMPLETED" "完整公开 dev 对照与两个 seed 均已生成" 0
  exit 0
fi

if [[ -f "${OUTPUT_ROOT}/sentinels/seed-3407/comparison/comparison.json" ]]; then
  write_status "INCOMPLETE" "主进程已退出，但完整公开 dev 结果尚未齐全" 1
else
  write_status "FAILED_OR_ABORTED" "主进程已退出，连哨兵对照结果也不完整" 1
fi
exit 1
