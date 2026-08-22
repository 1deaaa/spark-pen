# Windows 本地 Unsloth 环境手册

> 核验日期：2026-08-22
> 用途：Qwen3.5-9B 的 Q8_0 部署基线、BitsAndBytes INT8 LoRA 资格试验及小规模 SFT/RL 工程验证

## 1. 已核验硬件

```text
GPU：NVIDIA GeForce RTX 4070 Ti SUPER
物理显存：16,376 MiB（PyTorch 可见 15.992 GiB）
计算能力：8.9
驱动暴露的 CUDA UMD：13.3
本地 CUDA Toolkit / nvcc：未安装
```

PyTorch wheel 自带 CUDA runtime，因此不需要为了训练环境另装系统级 CUDA Toolkit。驱动显示的 CUDA 13.3 是驱动能力上限，不等于当前 PyTorch runtime；实验记录必须分别记录二者。

## 2. Conda 环境

环境名称与解释器：

```text
conda 环境：unsloth
Python：D:\APP\conda\envs\unsloth\python.exe
Python 版本：3.12
Jupyter 内核：Python (unsloth)
```

核心版本：

```text
torch==2.11.0+cu130
torchvision==0.26.0+cu130
torchaudio==2.11.0+cu130
unsloth==2026.8.19
unsloth_zoo==2026.8.13
transformers==5.5.0
trl==0.24.0
peft==0.20.0
bitsandbytes==0.50.1
triton-windows==3.7.1.post27
xformers==0.0.35
accelerate==1.14.0
datasets==4.3.0
```

该组合与 AutoDL 的 PyTorch 2.11.0+cu130、Unsloth 2026.8.19 同代，但 Windows 使用 `triton-windows`，AutoDL 使用 Linux Triton/FlashAttention。两端不能仅凭版本号宣称数值、吞吐或显存等价。

## 3. 已完成验收

- `pip check` 无依赖冲突；
- CUDA 可见且设备数量为 1；
- FP16 CUDA 矩阵乘前向成功；
- Unsloth、Transformers、TRL、PEFT、BitsAndBytes、Triton、xFormers 均可导入；
- `bitsandbytes.nn.Linear8bitLt` 已完成 CUDA 前向和反向，输入梯度为有限值；
- 未下载任何 Hugging Face 模型。

这只是环境和 INT8 算子验收，不等于 Qwen3.5-9B `load_in_8bit=True` 的完整训练生命周期已经通过。首次模型试验仍须完成加载、LoRA 注入、前反向、保存、恢复、继续训练、合并、导出和独立进程重载。

## 4. 工作区与缓存

Conda 环境已持久化以下变量：

```text
UNSLOTH_WORKSPACE=D:\unsloth-workspace
HF_HOME=D:\unsloth-workspace\cache\huggingface
HF_HUB_CACHE=D:\unsloth-workspace\cache\huggingface\hub
TORCH_HOME=D:\unsloth-workspace\cache\torch
TRITON_CACHE_DIR=D:\unsloth-workspace\cache\triton
UNSLOTH_COMPILE_LOCATION=D:\unsloth-workspace\cache\compiled
```

目录约定：

```text
D:\unsloth-workspace\models
D:\unsloth-workspace\datasets
D:\unsloth-workspace\outputs
D:\unsloth-workspace\runs
D:\unsloth-workspace\cache
```

必须设置 `UNSLOTH_COMPILE_LOCATION`。否则导入 Unsloth 时会在当前目录生成 `unsloth_compiled_cache`，容易污染 SparkArc 仓库。

## 5. 使用方式

```powershell
conda activate unsloth
```

Conda 的持久化变量只会在 `conda activate unsloth` 或 `conda run -n unsloth` 创建的进程中自动注入。直接调用绝对解释器不会自动加载这些变量；至少应先显式设置缓存位置，避免 Unsloth 在当前仓库写入编译缓存：

```powershell
$env:UNSLOTH_COMPILE_LOCATION = 'D:\unsloth-workspace\cache\compiled'
$env:HF_HOME = 'D:\unsloth-workspace\cache\huggingface'
$env:HF_HUB_CACHE = 'D:\unsloth-workspace\cache\huggingface\hub'
$env:TORCH_HOME = 'D:\unsloth-workspace\cache\torch'
$env:TRITON_CACHE_DIR = 'D:\unsloth-workspace\cache\triton'
& 'D:\APP\conda\envs\unsloth\python.exe' -m pip check
```

只执行一次命令时，也可以使用 `conda run -n unsloth <命令>`，由 Conda 注入该环境的持久化变量。

查看持久化环境变量：

```powershell
conda env config vars list -n unsloth
```

## 6. Q8 名称边界

本地实验必须用完整名称记录，禁止只写“Q8”：

| 名称 | 用途 | 是否训练加载格式 |
|---|---|---|
| GGUF `Q8_0` | llama.cpp/Studio 部署推理与最终回归 | 否 |
| BitsAndBytes `load_in_8bit=True` | 冻结 INT8 基座上的 LoRA 训练 | 是 |
| `adamw_8bit` | 只压缩优化器状态 | 不是模型权重量化 |

基座对比中的 `Qwen3.5-9B Q8` 默认指 GGUF `Q8_0` 推理；训练实验必须写作“Qwen3.5-9B BitsAndBytes INT8 LoRA”。二者不能互相代替证据。

## 7. 本地 16GB 的启动门槛

1. 模型加载前关闭占用显存的软件，WDDM 桌面占用单独记录；
2. 从 `max_seq_length=2048`、batch 1、rank 16 开始；
3. 首先只跑 8 条非正式样本和 3 step；
4. 峰值显存至少保留 1 GiB 才扩大到 4K；
5. 禁止 CPU/RAM offload 进入正式性能或论文结果；
6. 训练前后的对比只能证明 INT8 路线有效，不能替代 BF16 非劣对照；
7. GGUF `Q8_0` 基线与合并后 `Q8_0` 产物必须使用同一推理后端、模板、采样参数和输出上限。
