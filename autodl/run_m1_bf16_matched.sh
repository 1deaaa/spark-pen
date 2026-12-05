#!/usr/bin/env bash
# 按实测吞吐执行三模型同精度方向筛选，不训练、不改变正式输出预算。
set -Eeuo pipefail
REPO=/root/sparkpen-hf-throughput-code-20261004
PY=/root/.unsloth/studio/unsloth_studio/bin/python
MODEL=/root/autodl-tmp/unsloth/models/qwopus-v3
OUT=/root/autodl-tmp/unsloth/outputs/m1-bf16-matched-20261004
TASKS="$REPO/artifacts/measurement-review-20261003/m1-package/tasks.jsonl"
B1=/root/autodl-tmp/unsloth/outputs/sparkpen-b1-20260915-unattended/sft/checkpoints/adapter
B10=/root/sparkpen-b10-stop-anchor-112-20260916-official/sft/checkpoints/adapter
export PYTHONUNBUFFERED=1
export SPARKPEN_CACHE_ROOT=/root/cache
[[ ! -e "$OUT" ]] || { echo '拒绝覆盖已有输出'; exit 2; }
[[ "$(sha256sum "$TASKS" | cut -d ' ' -f 1)" == 0c7c972af471db83c4e47212665581600cf4a87f7d3e1a1d2839dda327bc25b3 ]] || exit 2
[[ "$(sha256sum "$B1/adapter_model.safetensors" | cut -d ' ' -f 1)" == 29c1ff48298eb09616487a921decfdf8a220ded7212835875bcf11ea0e6cedf5 ]] || exit 2
[[ "$(sha256sum "$B10/adapter_model.safetensors" | cut -d ' ' -f 1)" == 0a101fe6b33c20d8907a68be238b39b57f710b1413205c3cdc9b2129d0fd8bd2 ]] || exit 2
mkdir -p "$OUT"
trap 'code=$?; printf "%s\n" "$code" > "$OUT/terminal.tmp"; mv "$OUT/terminal.tmp" "$OUT/terminal.exit"' EXIT
for SIDE in baseline b1 b10; do
  ARGS=()
  ROLE=baseline
  if [[ "$SIDE" == b1 ]]; then ARGS=(--adapter "$B1"); ROLE=sft; fi
  if [[ "$SIDE" == b10 ]]; then ARGS=(--adapter "$B10"); ROLE=sft; fi
  for SEED in 3407 3408; do
    mkdir -p "$OUT/$SIDE"
    echo "开始 side=$SIDE seed=$SEED $(date -Is)"
    # 四题全部触顶按热探针约需 33 分钟；45 分钟覆盖加载与增长，不无限慢跑。
    timeout --signal=TERM --kill-after=30s 2700s "$PY" "$REPO/sft-data-gen/formal_sft_runner.py" evaluate --execute \
      --model "$MODEL" "${ARGS[@]}" --eval-data "$TASKS" --run-dir "$OUT/$SIDE/seed-$SEED" --run-role "$ROLE" \
      --eval-weight-dtype bf16 --eval-max-seq-length 65536 --eval-max-new-tokens 12288 --eval-batch-size 1 \
      --eval-attention-backend auto --seed "$SEED" --temperature 0.6 --top-p 0.95 --top-k 40 --min-p 0.05 \
      > "$OUT/$SIDE/seed-$SEED.log" 2>&1
    echo "完成 side=$SIDE seed=$SEED $(date -Is)"
  done
done
echo 'M1_BF16_24_COMPLETE'
