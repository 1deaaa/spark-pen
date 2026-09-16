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

### 7.1 推理资源分工（2026-09-16 实测）

本机约 15.3 GiB 可用独显不能把两种“8 bit”推理视为同一资源档：

- true-merged GGUF `Q8_0` + llama.cpp 已在 `ctx-size=65,536`、全 GPU layers、Flash
  Attention 条件下稳定完成 8 条公开 dev，适合作为本地 64K 基线、候选回归和最终部署
  benchmark 主路径。
- HF Transformers + BitsAndBytes `load_in_8bit=True` + LoRA 在 65,536 总窗口、约
  19K--20K prompt 和 3,072 completion-token 的长题诊断中，会吃满本机独显并进入 Windows
  WDDM 共享内存/分页。B6 实测基座加载后 allocated/reserved 为
  `11,539,681,280/11,582,570,496` bytes，挂 adapter 后为
  `11,712,794,624/11,928,600,576` bytes；单题峰值达到
  `15,690,291,712/17,767,071,744` bytes。B8 final 诊断运行中，`nvidia-smi` 现场为
  `16,038/16,376 MiB`、GPU 利用率 100%。
- 上述 HF INT8 峰值不等于权重被整体按 BF16 加载。额外占用来自量化元数据、非量化层、
  LoRA、PyTorch/CUDA 运行时、KV cache 与注意力临时工作区；reserved 超过物理显存时也
  不能宣称“纯 16GB VRAM 可稳定承载”。

因此，本机默认只承担 GGUF `Q8_0` 的 64K 完整 benchmark。HF INT8 + adapter 只保留为
少量串行、可容忍低吞吐的方向哨兵；需要多道长题或稳定吞吐时使用 32GB Linux GPU。不要因
两者都带 `8 bit/Q8` 字样而外推相同显存需求，也不要用 HF/WDDM 数据替代 GGUF 部署显存。

## 8. Qwen3.5 LoRA 转 GGUF 的强制门禁

2026-09-14 的首次转换发现：llama.cpp `convert_lora_to_gguf.py` 默认 lazy 路径可在
原始 `safetensors` 完全有限时，仍把 Qwen3.5 的部分
`ssm_alpha/ssm_beta.weight.lora_b` 写成 `Inf`。损坏的 GGUF 仍可能被
`llama-server` 正常加载，因此“能启动、能生成”不是完整性证明。

转换必须显式使用 `--no-lazy`。命令中的基座、adapter 和输出路径按实际环境替换：

```powershell
& 'D:\APP\conda\envs\unsloth\python.exe' `
  'D:\unsloth-workspace\tools\llama.cpp\llamacpp-src\convert_lora_to_gguf.py' `
  '--base' 'D:\unsloth-workspace\models\qwopus-v3' `
  '--outfile' 'D:\unsloth-workspace\runs\example\adapter-q8_0.gguf' `
  '--outtype' 'q8_0' `
  '--no-lazy' `
  'D:\unsloth-workspace\runs\example\adapter-final'
```

转换后、启动评测前必须扫描 GGUF 的浮点 storage：

```powershell
& 'D:\APP\conda\envs\unsloth\python.exe' `
  'benchmark\independent_eval\validate_gguf_finite.py' `
  '--model' 'D:\unsloth-workspace\runs\example\adapter-q8_0.gguf' `
  '--gguf-python-path' 'D:\unsloth-workspace\tools\llama.cpp\llamacpp-src\gguf-py' `
  '--output' 'D:\unsloth-workspace\runs\example\gguf_finite_report.json'
```

退出码 `0` 且报告 `status=PASS` 才允许评测或部署；退出码 `2` 表示发现
`NaN/Inf`，必须拒绝该产物。检查器会完整扫描 F16/F32 等直接浮点 storage；Q8_0
等量化字节 storage 只统计类型，不假装完成反量化数值验证。

## 9. Qwen3.5 混合架构加速依赖

本机已安装并验证 `flash-linear-attention==0.5.2`，Transformers
`is_flash_linear_attention_available()` 返回 `True`。它加速 Qwen3.5 混合架构的
gated delta rule 路径，不等同于普通全注意力层的 FlashAttention。

`causal-conv1d==1.7.0` 当前对本机 Windows、Python 3.12、Torch 2.11 组合没有已核验
wheel，不在 Windows 上强制源码编译。AutoDL Linux 可安装两项依赖，但正式采用前
必须用同一首批样本做短训练 A/B，分别记录导入状态、峰值显存和 tokens/s；仅导入
成功不能证明训练实际走到快速路径，也不能证明净提速。
