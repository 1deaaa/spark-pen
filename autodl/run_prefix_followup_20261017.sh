#!/usr/bin/env bash
# 补齐前缀模式的公开对照，不重跑已完成八次，不训练、不读取 blind。
set -Eeuo pipefail
REPO=/root/prefix-code-20261007
PY=/root/.unsloth/studio/unsloth_studio/bin/python
MODEL=/root/autodl-tmp/unsloth/models/qwopus-v3
B1=/root/autodl-tmp/unsloth/outputs/sparkpen-b1-20260915-unattended/sft/checkpoints/adapter
OUT=/root/autodl-tmp/unsloth/outputs/prefix-followup-20261017
FULL="$REPO/prefix-followup/dev.jsonl"
REST="$REPO/prefix-followup/remaining.jsonl"
[[ ! -e "$OUT" ]] || exit 2
[[ "$(sha256sum "$FULL" | cut -d ' ' -f 1)" == 0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9 ]] || exit 2
[[ "$(sha256sum "$B1/adapter_model.safetensors" | cut -d ' ' -f 1)" == 29c1ff48298eb09616487a921decfdf8a220ded7212835875bcf11ea0e6cedf5 ]] || exit 2
mkdir -p "$OUT"
trap 'code=$?; printf "%s\n" "$code" > "$OUT/terminal.tmp"; mv "$OUT/terminal.tmp" "$OUT/terminal.exit"' EXIT
export PYTHONUNBUFFERED=1 SPARKPEN_CACHE_ROOT=/root/cache
for SIDE in b1 baseline; do
  ARGS=(); TASKS="$FULL"; ROLE=baseline; LIMIT=3600
  if [[ "$SIDE" == b1 ]]; then ARGS=(--adapter "$B1"); TASKS="$REST"; ROLE=sft; LIMIT=2700; fi
  for SEED in 3407 3408; do
    mkdir -p "$OUT/$SIDE"
    echo "开始 side=$SIDE seed=$SEED $(date -Is)"
    timeout --signal=TERM --kill-after=30s "${LIMIT}s" "$PY" "$REPO/sft-data-gen/formal_sft_runner.py" evaluate --execute \
      --model "$MODEL" "${ARGS[@]}" --eval-data "$TASKS" --run-dir "$OUT/$SIDE/seed-$SEED" --run-role "$ROLE" \
      --eval-weight-dtype bf16 --eval-prefix-mode train-empty-think --eval-max-seq-length 65536 \
      --eval-max-new-tokens 12288 --eval-batch-size 1 --eval-attention-backend auto \
      --seed "$SEED" --temperature 0.6 --top-p 0.95 --top-k 40 --min-p 0.05 > "$OUT/$SIDE/seed-$SEED.log" 2>&1
    echo "完成 side=$SIDE seed=$SEED $(date -Is)"
  done
done
echo PREFIX_FOLLOWUP_24_COMPLETE
