# AutoDL 首启包：SparkPen 训练前迁移资格

> 适用日期：2026-09-11
>
> 目的：为 AutoDL 首次开机建立可复现的 Unsloth SFT/RL 通用环境，并完成第一条
> Linux 迁移资格测试。本文不授权正式 SFT、数据扩产、DPO/RL 或 27B 训练。
>
> 当前已知硬件来自此前记录：AutoDL 容器曾暴露 1 个 CUDA 设备、约 32,760 MiB，
> `NVIDIA GeForce RTX 4080 SUPER`，计算能力 8.9。首启必须重新实测；这条历史记录
> 不能代替本次实例的 `nvidia-smi` 输出。

## 1. 基础镜像决定

首选 AutoDL 官方 PyTorch 镜像：

```text
Ubuntu 22.04
Python 3.12
PyTorch 2.8.0
CUDA 12.8
```

理由是它与当前 Unsloth 文档和 RTX 40 系列硬件处在同一兼容范围，且基础镜像的
依赖来源清楚。若控制台只有同等维护状态的 Python 3.11 版本，可以选择 3.11；不
因为“系统 CUDA 版本更高”就自行叠加另一个 Toolkit。

Unsloth Studio/Core 的实际隔离环境可能解析为比基础镜像更新的 PyTorch/CUDA
runtime。当前本地参考环境是 `Unsloth 2026.8.19`、`PyTorch 2.11.0+cu130`，但
AutoDL 首启不得直接把本地版本当作云端事实。升级或安装后必须把实际版本写入本
次 run 的环境清单，并在同一个环境中运行后续命令。

不选 TensorFlow、TensorRT 或来源不明的“训练整合镜像”。不把 GGUF 镜像当训练
镜像；GGUF 只用于后续 llama.cpp/Studio 推理回归。

## 2. 首次开机：只做机器和环境基线

先确认当前 shell 和 GPU：

```bash
set -euo pipefail
export SPARKPEN_ROOT=/root/autodl-tmp/sparkpen
export SPARKPEN_ENV=/root/autodl-tmp/sparkpen/env
mkdir -p "$SPARKPEN_ENV" "$SPARKPEN_ROOT/logs"

date -Is | tee "$SPARKPEN_ENV/started_at.txt"
hostname | tee "$SPARKPEN_ENV/hostname.txt"
nvidia-smi | tee "$SPARKPEN_ENV/nvidia-smi.txt"
nvidia-smi -L | tee "$SPARKPEN_ENV/nvidia-smi-L.txt"
nvidia-smi topo -m | tee "$SPARKPEN_ENV/nvidia-smi-topo.txt" || true
```

然后在**实际用于 Unsloth 的 Python 环境**中记录版本。不要只运行基础镜像的
`python` 后声称 Studio 环境通过：

```bash
which python
python --version
python -m pip --version
python -m pip check | tee "$SPARKPEN_ENV/pip-check.txt"
python - <<'PY' | tee "$SPARKPEN_ENV/runtime.txt"
import importlib
import torch

print("torch:", torch.__version__)
print("torch_cuda_runtime:", torch.version.cuda)
print("cuda_available:", torch.cuda.is_available())
print("gpu_count:", torch.cuda.device_count())
for index in range(torch.cuda.device_count()):
    prop = torch.cuda.get_device_properties(index)
    print(index, prop.name, prop.total_memory, prop.major, prop.minor)
for name in ("unsloth", "transformers", "trl", "peft", "bitsandbytes", "accelerate"):
    module = importlib.import_module(name)
    print(name, getattr(module, "__version__", "unknown"))
PY
python -m pip freeze | tee "$SPARKPEN_ENV/pip-freeze.txt"
python - <<'PY' | tee "$SPARKPEN_ENV/cuda-matmul.txt"
import torch

if not torch.cuda.is_available():
    raise SystemExit("CUDA 不可用")
a = torch.randn((1024, 1024), device="cuda", dtype=torch.float16)
b = torch.randn((1024, 1024), device="cuda", dtype=torch.float16)
c = a @ b
torch.cuda.synchronize()
print("matmul_shape:", tuple(c.shape))
print("matmul_finite:", bool(torch.isfinite(c).all().item()))
if not torch.isfinite(c).all().item():
    raise SystemExit("CUDA 矩阵乘结果非有限")
PY
```

首启机器门：

- `torch.cuda.device_count()` 必须是 `1`；不按“双卡”理解 vGPU；
- `total_memory` 必须接近控制台承诺值，若低于约 30 GiB，停止并记录，不继续
  使用“32GB 路线”名称；
- CUDA 可用、PyTorch 能完成最小矩阵乘，且 `pip check` 无冲突；
- 任何依赖实际落在 CPU 或安装失败，都先修环境，不进入模型试验。

## 3. AutoDL 学术资源加速

只在安装依赖、获取公开 HF/GitHub 资源时于当前终端临时启用：

```bash
source /etc/network_turbo
env | grep -i proxy
```

Notebook 内核不会自动继承另一个终端后来执行的 `source`。需要在 Notebook 下载
时，在该内核中执行平台提供的代理注入逻辑；不要把代理 URL 写死进仓库、训练
配置、`.bashrc` 或镜像脚本。完成下载后关闭当前 shell 的代理：

```bash
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY
```

代理不等于缓存，也不等于网络稳定性保证。下载失败要保留原始错误、URL、文件
大小和校验信息；不得反复重试到覆盖一个已有检查点。

## 4. 缓存、数据和输出目录

大文件全部放数据盘，避免系统盘被模型或编译缓存撑满：

```bash
export SPARKPEN_DATA=/root/autodl-tmp/sparkpen
export HF_HOME="$SPARKPEN_DATA/cache/huggingface"
export HF_HUB_CACHE="$HF_HOME/hub"
export TORCH_HOME="$SPARKPEN_DATA/cache/torch"
export TRITON_CACHE_DIR="$SPARKPEN_DATA/cache/triton"
export UNSLOTH_WORKSPACE="$SPARKPEN_DATA/unsloth"
export UNSLOTH_COMPILE_LOCATION="$SPARKPEN_DATA/cache/compiled"
mkdir -p "$HF_HUB_CACHE" "$TORCH_HOME" "$TRITON_CACHE_DIR" \
  "$UNSLOTH_WORKSPACE" "$UNSLOTH_COMPILE_LOCATION" \
  "$SPARKPEN_DATA/models" "$SPARKPEN_DATA/datasets" \
  "$SPARKPEN_DATA/outputs" "$SPARKPEN_DATA/runs" "$SPARKPEN_DATA/logs"
```

把上述变量加入实例自己的启动脚本可以，但保存镜像前必须确认其中没有 token、
代理明文或用户密码。不要依赖 `/root/autodl-tmp` 随镜像保存：

| 内容 | 建议位置 | 是否随系统镜像保存 |
|---|---|---|
| Python/Unsloth/Studio 环境、启动脚本 | 系统盘 | 是 |
| HF、Torch、Triton 缓存 | `/root/autodl-tmp/sparkpen/cache` | 否 |
| 数据集、manifest、评测集 | `/root/autodl-tmp/sparkpen/datasets` | 否 |
| adapter、checkpoint、merged、日志 | `/root/autodl-tmp/sparkpen/{outputs,runs,logs}` | 否 |
| 长期成果 | AutoDL 文件存储/对象存储/本地备份 | 独立备份 |

镜像适合保存“干净通用环境”，不适合保存模型、数据和实验结果。

## 5. Unsloth Studio 安装和升级

本机已有通用维护约定：

```bash
/root/start-unsloth-studio.sh
/root/stop-unsloth-studio.sh
/root/update-unsloth-studio.sh
```

首启先检查脚本是否存在并做语法检查：

```bash
for script in \
  /root/start-unsloth-studio.sh \
  /root/stop-unsloth-studio.sh \
  /root/update-unsloth-studio.sh; do
  if [[ -x "$script" ]]; then
    bash -n "$script"
    echo "可用：$script"
  else
    echo "未安装：$script；当前只能完成 M0，安装官方 Studio 后再进入 M2" >&2
  fi
done
```

若基础镜像没有这些脚本，按 Unsloth 官方安装文档安装 Studio；不要从本项目自
行复制一个未知安装器。安装/升级后只在隔离的 Studio 环境中复核：

```bash
which python
python -c 'import torch, unsloth, transformers, trl, peft, bitsandbytes; print(torch.__version__)'
python -m pip check
```

一键升级脚本用于“环境维护”，不应在一个正在进行的训练 run 中调用。升级前保
存版本清单和 Studio 日志；升级失败保留旧环境和错误，不覆盖成功版本。升级后
重新做第 2 节机器门和第 6 节短 fixture 门。

## 6. 首条迁移资格测试顺序

### M0：环境资格（今晚可做）

只记录硬件、Python、依赖和缓存路径，不下载具体模型、不启动正式训练。M0 通过
条件是 GPU 数、显存、CUDA、导入和最小矩阵乘全部通过。

### M1：数据和 tokenizer 资格（不加载模型权重）

先把 SparkPen 子项目复制到云端，并把 `SPARKPEN_REPO` 设置为**包含
`benchmark` 和 `sft-data-gen` 的目录**。它不是主仓库父目录，也不是数据盘根目录：

```bash
export SPARKPEN_REPO=/root/sparkpen
test -f "$SPARKPEN_REPO/sft-data-gen/preflight_context_audit.py"
test -d "$SPARKPEN_REPO/benchmark"
mkdir -p "$SPARKPEN_DATA/reports"
```

把以下材料放在 `SPARKPEN_REPO` 下，保持只读语义：

```text
sft-data-gen/preflight_context_audit.py
sft-data-gen/workspace/candidates/p2_medium_long_v1_20260910.jsonl
sft-data-gen/workspace/manifests/commissions_p2_medium_long_v1_20260910.jsonl
sft-data-gen/workspace/reports/preflight_data_audit_p2_20260911.jsonl
sft-data-gen/workspace/reports/preflight_context_audit_p2_20260911.json
```

设置本地 HF Transformers 检查点路径后，只运行 tokenizer/parser 预检。不要用
GGUF 作为训练输入，也不要把 P2 candidate 复制到 `accepted/`：

```bash
export HF_MODEL_DIR=/root/autodl-tmp/sparkpen/models/qwopus-v3
test -f "$HF_MODEL_DIR/config.json"
test -f "$HF_MODEL_DIR/tokenizer_config.json"
if compgen -G "$HF_MODEL_DIR/*.gguf" > /dev/null; then
  echo "训练输入不能是 GGUF：$HF_MODEL_DIR" >&2
  exit 2
fi
python "$SPARKPEN_REPO/sft-data-gen/data_audit.py" \
  "$SPARKPEN_REPO/sft-data-gen/workspace/candidates/p2_medium_long_v1_20260910.jsonl" \
  --commissions "$SPARKPEN_REPO/sft-data-gen/workspace/manifests/commissions_p2_medium_long_v1_20260910.jsonl" \
  --out "$SPARKPEN_DATA/reports/cloud_data_audit.jsonl"
python "$SPARKPEN_REPO/sft-data-gen/preflight_context_audit.py" \
  --data "$SPARKPEN_REPO/sft-data-gen/workspace/candidates/p2_medium_long_v1_20260910.jsonl" \
  --model "$HF_MODEL_DIR" \
  --out-json "$SPARKPEN_DATA/reports/cloud_context_preflight.json" \
  --out-md "$SPARKPEN_DATA/reports/cloud_context_preflight.md"
```

本地预检的事实是：32 条完整模板序列为 5,568–14,710 tokens，全部超过 4K，16
条超过 8K；这不是云端显存通过，也不是文学质量通过。

### M2：短 fixture 生命周期（首条 GPU 训练测试）

只使用 P3 脚本内明确标记的非质量 `minimal_probe_messages()` fixture，建议 `batch=1`、LoRA `rank=16`、标准 PyTorch
gradient checkpointing（传 `True`，不要使用会触发 smart gradient offload 的
字符串路径）、BF16 计算、`AdamW8bit`、不使用 CPU offload。当前可复现入口先做
一次 probe step，并完成 adapter 保存、独立重载生成和 merged 序列化；不要把这
个最小探针当作文学训练样本。多 step 稳定性属于 M3 前的独立资格任务，不在首启
命令里隐式扩大。

直接执行：

```bash
export M2_RUN_DIR="$SPARKPEN_DATA/runs/m2-minimal-probe-$(date +%Y%m%d-%H%M%S)"
python "$SPARKPEN_REPO/sft-data-gen/p3_training_smoke.py" \
  --data "$SPARKPEN_REPO/sft-data-gen/workspace/candidates/p2_medium_long_v1_20260910.jsonl" \
  --commissions "$SPARKPEN_REPO/sft-data-gen/workspace/manifests/commissions_p2_medium_long_v1_20260910.jsonl" \
  --model "$HF_MODEL_DIR" \
  --run-dir "$M2_RUN_DIR" \
  --max-seq-length 2048
```

要记录：实际完整 token 数、prompt/assistant target、loss 是否有限、梯度是否
更新、峰值显存、adapter 保存、独立重载和恢复。P3 命令的 `probe_step` 是内联
非质量 fixture；它同时会对输入 P2 做 schema/确定性审计，但不会把 P2 写入
`accepted`。任何一步失败就保留独立 run 并停在 M2，不扩大数据。

### M3：生产长度资格（后续，不要首启盲跑）

只有 M2 通过，且 R2 文学/Oracle 门与基座决策已通过，才允许在独立 run 中按
短到长测试代表性 story_unit。顺序应是约 2K、约 4K、约 6K–8K，再由负责人
决定是否测试 12K–16K。每次禁止静默截断，必须验证 assistant EOS 仍在监督区。

32GB 不能默认承诺 16K/32K 长文；Windows WDDM 上的虚拟 allocated/reserved
数值也不能替代 Linux 物理显存证据。

### M4：正式数据小试批（后续）

只有 M3 的目标长度通过、P2/R2 进入 accepted、B0 基座决策完成后，才讨论小试
批。小试批不是正式三臂训练；正式路线仍是等 token 的 `S200/HV200/HG200`，
当前 P2 的 32 条 candidate 不足以构成该三臂。

## 7. 9B 与 27B 的边界

- 首条迁移资格默认针对 9B HF checkpoint，验证 Linux 环境和真实 Scriptwriter
  story_unit 的训练生命周期。
- 27B 不因为容器名义上有 32GB 就直接开始。先做独立的 Q4 QLoRA/FP8/INT8
  资源资格对照；每个精度都要记录权重设备、是否 offload、峰值显存和保存/恢复。
- GGUF `Q8_0` 是部署/推理基线；BitsAndBytes INT8、Unsloth FP8 和 Q4 QLoRA
  是不同训练路径，报告中不能只写“Q8”或“量化训练”。

## 8. 镜像保存门

建议保存黄金镜像，但只在以下全部满足后保存：

1. M0 通过，实际版本和硬件记录已落盘；
2. Studio 启动/停止/升级脚本通过 `bash -n`；
3. 最小 GPU 矩阵乘和包导入通过；
4. 系统盘没有模型、数据、失败下载、token 或代理明文；
5. `/root/autodl-tmp` 下的数据、模型、输出不会被误认为已随镜像保存；
6. Studio 已停止，控制台关机前确认日志完整；
7. 在“更多操作 → 保存镜像”中保存，并记录镜像名称、创建时间和版本清单。

建议名称：

```text
unsloth-studio-sft-rl-vgpu32-20260911
```

以后租其他实例时可选择“我的镜像”恢复系统盘环境，但仍需重新执行第 2 节硬件
门，并把数据盘/文件存储挂载到正确位置。

## 9. 强制停止条件

遇到以下任一情况，停止当前分支、保留日志并上报，不用截断或 offload 掩盖：

- 可见 GPU 数不是 1，或实际显存明显低于目标；
- Python/Unsloth/Transformers/TRL/PEFT/BitsAndBytes 导入失败或 `pip check` 冲突；
- HF checkpoint 不是本地 Transformers 格式，只有 GGUF；
- `SPARKPEN_REPO` 缺少 `benchmark`、`sft-data-gen` 或 P2 commissions，导致 M1 只能靠猜路径；
- `data_audit.py` 不是 32/32 PASS，或 tokenizer 预检出现 prompt label leak、空 assistant target、EOS 未监督或模板异常；
- 参数或梯度被放到 CPU，或自动启用 smart gradient/权重 offload；
- loss、梯度或权重出现非有限值；
- chat template 无法构造无歧义 assistant mask、assistant target 为空或 EOS 不在监督区；
- 真实长度被静默截断；
- adapter 保存、独立重载、继续训练或部署导出失败；
- 运行中发现代理、token、项目路径或数据来源被写入镜像/实验产物。

首启资格的成功只意味着“环境可以继续做受控实验”，不意味着可以立即启动三
臂 SFT、DPO 或 RL。
