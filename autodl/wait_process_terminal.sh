#!/usr/bin/env bash
# 静默阻塞等待受管进程终态；不启动任务、不判断文学质量、不执行关机。
set -uo pipefail
PID="${1:?需要受管进程 PID}"
TERMINAL="${2:?需要终态文件绝对路径}"
[[ "$PID" =~ ^[0-9]+$ && "$TERMINAL" == /* ]] || exit 2
while true; do
  if [[ -f "$TERMINAL" ]]; then
    CODE=$(cat "$TERMINAL")
    [[ "$CODE" =~ ^[0-9]+$ ]] || { echo 'BLOCKED: 非法终态'; exit 2; }
    echo "TERMINAL: exit_code=$CODE"
    exit "$CODE"
  fi
  if ! kill -0 "$PID" 2>/dev/null || [[ "$(ps -o stat= -p "$PID" 2>/dev/null)" == Z* ]]; then
    # 允许进程退出和终态文件原子提交之间的小窗口。
    sleep 5
    if [[ ! -f "$TERMINAL" ]]; then echo 'BLOCKED: 进程退出但缺终态'; exit 3; fi
    continue
  fi
  sleep 5
done
