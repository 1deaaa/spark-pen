#!/usr/bin/env bash
# SparkPen Google Colab 一键环境初始化脚本
# 设计原则：依赖 Google Drive 持久化缓存 + uv 极速装包；通过官方 colab-mcp 控制，不配置 SSH 隧道或明文密钥。
set -euo pipefail

DRIVE_ROOT="${SPARKPEN_DRIVE_ROOT:-/content/drive/MyDrive/sparkpen-colab}"
WORK_ROOT="${SPARKPEN_WORK_ROOT:-/content/sparkpen}"
BUNDLE_PATH="${SPARKPEN_BUNDLE_PATH:-$DRIVE_ROOT/bundles/sparkpen-csft56-upload-20261018.tar.gz}"

echo "=== [1/4] 检查硬件与挂载点 ==="
if [ ! -d "/content/drive/MyDrive" ]; then
  echo "ERROR: 未检测到 Google Drive 挂载点 (/content/drive/MyDrive)。请先在 Notebook 中执行 drive.mount('/content/drive')。" >&2
  exit 1
fi

nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader || echo "WARN: 未检测到 GPU（当前为 CPU 运行时）"
free -h | awk 'NR==1 || NR==2 {print}'
df -h /content | awk 'NR==1 || NR==2 {print}'

echo "=== [2/4] 初始化 Google Drive 持久化目录与缓存环境变量 ==="
mkdir -p \
  "$DRIVE_ROOT/bundles" \
  "$DRIVE_ROOT/models" \
  "$DRIVE_ROOT/datasets" \
  "$DRIVE_ROOT/outputs" \
  "$DRIVE_ROOT/cache/huggingface" \
  "$DRIVE_ROOT/cache/torch" \
  "$DRIVE_ROOT/cache/triton" \
  "$DRIVE_ROOT/cache/uv" \
  "$WORK_ROOT"

export HF_HOME="$DRIVE_ROOT/cache/huggingface"
export HF_HUB_CACHE="$DRIVE_ROOT/cache/huggingface/hub"
export TORCH_HOME="$DRIVE_ROOT/cache/torch"
export TRITON_CACHE_DIR="$DRIVE_ROOT/cache/triton"
export UV_CACHE_DIR="$DRIVE_ROOT/cache/uv"
export UNSLOTH_WORKSPACE="$DRIVE_ROOT"

echo "=== [3/4] 安装/同步训练依赖（使用 uv + Drive 缓存加速） ==="
if ! command -v uv >/dev/null 2>&1; then
  pip install -q uv
fi

python3 - <<'PY'
import importlib.util
missing = [pkg for pkg in ("unsloth", "bitsandbytes", "datasets", "peft") if importlib.util.find_spec(pkg) is None]
print("MISSING_PKGS=" + ",".join(missing))
PY

# 仅在缺少 unsloth 或显式要求升级时安装，避免每次重复耗时
if ! python3 -c "import unsloth" >/dev/null 2>&1 || [ "${SPARKPEN_FORCE_UPGRADE:-0}" = "1" ]; then
  uv pip install --system --no-deps unsloth unsloth_zoo
  uv pip install --system bitsandbytes accelerate peft trl datasets sentencepiece protobuf
fi

echo "=== [4/4] 解压最新上传包到高速本地盘 ($WORK_ROOT) ==="
if [ -f "$BUNDLE_PATH" ]; then
  echo "发现数据包：$BUNDLE_PATH"
  sha256sum "$BUNDLE_PATH"
  tar -xzf "$BUNDLE_PATH" -C "$WORK_ROOT"
  echo "已解包到：$WORK_ROOT"
else
  echo "INFO: 尚未在 $BUNDLE_PATH 发现上传包（可跳过或通过 colab-mcp / Drive 上传后重跑）。"
fi

python3 - <<'PY'
import torch
print("torch:", torch.__version__, "cuda:", torch.version.cuda, "available:", torch.cuda.is_available())
if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    print(f"gpu0: {p.name} | VRAM={p.total_memory / 1024**3:.2f} GiB | cc={p.major}.{p.minor}")
PY

echo "=== SPARKPEN_COLAB_ENV_READY ==="
