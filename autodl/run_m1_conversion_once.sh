#!/usr/bin/env bash
# M1 仅转换已有 B1/B10，复用真实整模导出门，不训练、不评测、不自动关机。
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INPUT="${SPARKPEN_M1_INPUT:-/root/autodl-tmp/unsloth/inputs/m1-20261003}"
OUTPUT="${SPARKPEN_M1_OUTPUT:-/root/autodl-tmp/unsloth/outputs/m1-conversion-20261003}"
MODE="${1:---dry-run}"
if [[ "$MODE" != "--dry-run" && "$MODE" != "--execute" ]]; then
  echo "只接受 --dry-run 或 --execute" >&2; exit 2
fi
if [[ "$MODE" == "--execute" ]]; then
  if [[ -e "$OUTPUT" ]]; then echo "拒绝覆盖已有输出：$OUTPUT" >&2; exit 2; fi
  # 两份 BF16 整模及 Q8 成品需约 60GB；保留转换临时空间。
  AVAILABLE=$(df -Pk "$INPUT" | awk 'NR==2 {print $4}')
  if (( AVAILABLE < 75000000 )); then echo "数据盘至少需要约 75GB 空闲空间" >&2; exit 2; fi
fi
for CANDIDATE in b1 b10; do
  SPARKPEN_ADAPTER="$INPUT/$CANDIDATE/adapter" \
  SPARKPEN_CONVERSION_MANIFEST="$INPUT/$CANDIDATE/conversion.json" \
  SPARKPEN_DIAG_OUTPUT="$OUTPUT/$CANDIDATE" \
  bash "$SCRIPT_DIR/diagnose_adapter_once.sh" "$MODE"
done
echo "两候选转换结束。同步两份 Q8、merge/integrity/load 报告和 SHA256SUMS，核验后关机。"
