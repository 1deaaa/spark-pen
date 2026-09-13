#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# 默认仍是 dry-run；调用方必须显式把 --execute 传入本脚本。
exec python3 "$SCRIPT_DIR/formal_sft_runner.py" launch "$@"
