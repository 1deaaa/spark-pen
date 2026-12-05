#!/usr/bin/env bash
# 只补公开 dev 四题，复用旧四题；不训练、不转换、不安装依赖。
set -Eeuo pipefail
REPO="${SPARKPEN_REPO:-/root/sparkpen-public-dev-code-20261006}"
PY="${SPARKPEN_PYTHON:-/root/.unsloth/studio/unsloth_studio/bin/python}"
MODEL="${SPARKPEN_MODEL:-/root/autodl-tmp/unsloth/models/qwopus-v3}"
B1="${SPARKPEN_B1:-/root/autodl-tmp/unsloth/outputs/sparkpen-b1-20260915-unattended/sft/checkpoints/adapter}"
OUT="${SPARKPEN_OUTPUT:-/root/autodl-tmp/unsloth/outputs/public-dev-remaining-20261006}"
TASKS="$REPO/artifacts/public-dev-continuation-20261006/package/tasks.jsonl"
DRY_RUN=false
if [[ "${1:-}" == --dry-run ]]; then DRY_RUN=true; elif [[ $# != 0 ]]; then exit 2; fi
[[ "$(sha256sum "$TASKS" | cut -d ' ' -f 1)" == 5a7561e460e5d28f59a73c4eeed542eb870e4cfb224e5af62db488d4b2dcfe1b ]] || exit 2
if ! "$DRY_RUN"; then
  [[ ! -e "$OUT" && -x "$PY" && -d "$MODEL" ]] || { echo '输入缺失或输出已存在'; exit 2; }
  [[ "$(sha256sum "$B1/adapter_model.safetensors" | cut -d ' ' -f 1)" == 29c1ff48298eb09616487a921decfdf8a220ded7212835875bcf11ea0e6cedf5 ]] || exit 2
  # 只核对已验证镜像版本，不能在计费实例临时升级造成新旧证据混杂。
  "$PY" -c 'import importlib.metadata as m; expected={"torch":"2.11.0", "transformers":"5.5.0", "unsloth":"2026.8.19", "peft":"0.18.1"}; assert all(m.version(k).split("+")[0]==v for k,v in expected.items()), "运行环境版本漂移"'
  mkdir -p "$OUT"
  trap 'code=$?; printf "%s\n" "$code" > "$OUT/terminal.tmp"; mv "$OUT/terminal.tmp" "$OUT/terminal.exit"' EXIT
fi
export PYTHONUNBUFFERED=1
export SPARKPEN_CACHE_ROOT=/root/cache
for SIDE in baseline b1; do
  ARGS=()
  ROLE=baseline
  if [[ "$SIDE" == b1 ]]; then ARGS=(--adapter "$B1"); ROLE=sft; fi
  for SEED in 3407 3408; do
    COMMAND=(timeout --signal=TERM --kill-after=30s 2700s "$PY" "$REPO/sft-data-gen/formal_sft_runner.py" evaluate --execute
      --model "$MODEL" "${ARGS[@]}" --eval-data "$TASKS" --run-dir "$OUT/$SIDE/seed-$SEED" --run-role "$ROLE"
      --eval-weight-dtype bf16 --eval-max-seq-length 65536 --eval-max-new-tokens 12288 --eval-batch-size 1
      --eval-attention-backend auto --seed "$SEED" --temperature 0.6 --top-p 0.95 --top-k 40 --min-p 0.05)
    if "$DRY_RUN"; then
      printf '%q ' "${COMMAND[@]}"; printf '\n'
    else
      mkdir -p "$OUT/$SIDE"
      echo "开始 side=$SIDE seed=$SEED $(date -Is)"
      "${COMMAND[@]}" > "$OUT/$SIDE/seed-$SEED.log" 2>&1
      echo "完成 side=$SIDE seed=$SEED $(date -Is)"
    fi
  done
done
if ! "$DRY_RUN"; then echo 'PUBLIC_DEV_REMAINING_16_COMPLETE'; fi
# 主 Agent 同步并核对证据后关机；不能在结果同步前由脚本自行关机。
