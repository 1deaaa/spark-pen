#!/usr/bin/env bash
# 只改变 B1 推理的空思考预填边界；不训练、不改题面、不安装依赖。
set -Eeuo pipefail
REPO="${SPARKPEN_REPO:-/root/sparkpen-prefix-code-20261006}"
PY="${SPARKPEN_PYTHON:-/root/.unsloth/studio/unsloth_studio/bin/python}"
MODEL="${SPARKPEN_MODEL:-/root/autodl-tmp/unsloth/models/qwopus-v3}"
B1="${SPARKPEN_B1:-/root/autodl-tmp/unsloth/outputs/sparkpen-b1-20260915-unattended/sft/checkpoints/adapter}"
OUT="${SPARKPEN_OUTPUT:-/root/autodl-tmp/unsloth/outputs/b1-prefix-boundary-20261006}"
TASKS="$REPO/artifacts/prefix-boundary-20261006/package-ready/tasks.jsonl"
DRY_RUN=false
if [[ "${1:-}" == --dry-run ]]; then DRY_RUN=true; elif [[ $# != 0 ]]; then exit 2; fi
[[ "$(sha256sum "$TASKS" | cut -d ' ' -f 1)" == 999218153828b26eaf3f7666c6642b140491bd8fe81355c7ad34b0eeef5e20d0 ]] || exit 2
if ! "$DRY_RUN"; then
  [[ ! -e "$OUT" && -x "$PY" && -d "$MODEL" ]] || { echo '输入缺失或输出已存在'; exit 2; }
  [[ "$(sha256sum "$B1/adapter_model.safetensors" | cut -d ' ' -f 1)" == 29c1ff48298eb09616487a921decfdf8a220ded7212835875bcf11ea0e6cedf5 ]] || exit 2
  "$PY" -c 'import importlib.metadata as m; expected={"torch":"2.11.0", "transformers":"5.5.0", "unsloth":"2026.8.19", "peft":"0.18.1"}; assert all(m.version(k).split("+")[0]==v for k,v in expected.items()), "运行环境版本漂移"'
  mkdir -p "$OUT"
  trap 'code=$?; printf "%s\n" "$code" > "$OUT/terminal.tmp"; mv "$OUT/terminal.tmp" "$OUT/terminal.exit"' EXIT
fi
export PYTHONUNBUFFERED=1
export SPARKPEN_CACHE_ROOT=/root/cache
for SEED in 3407 3408; do
  COMMAND=(timeout --signal=TERM --kill-after=30s 2700s "$PY" "$REPO/sft-data-gen/formal_sft_runner.py" evaluate --execute
    --model "$MODEL" --adapter "$B1" --eval-data "$TASKS" --run-dir "$OUT/seed-$SEED" --run-role sft
    --eval-weight-dtype bf16 --eval-prefix-mode train-empty-think
    --eval-max-seq-length 65536 --eval-max-new-tokens 12288 --eval-batch-size 1
    --eval-attention-backend auto --seed "$SEED" --temperature 0.6 --top-p 0.95 --top-k 40 --min-p 0.05)
  if "$DRY_RUN"; then
    printf '%q ' "${COMMAND[@]}"; printf '\n'
  else
    echo "开始 seed=$SEED $(date -Is)"
    "${COMMAND[@]}" > "$OUT/seed-$SEED.log" 2>&1
    echo "完成 seed=$SEED $(date -Is)"
  fi
done
if ! "$DRY_RUN"; then echo 'B1_PREFIX_BOUNDARY_8_COMPLETE'; fi
# 同步并核对证据后关机；不留在计费实例上等文学验收。
