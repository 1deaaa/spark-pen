# SGLang + Qwen3.5-2B 蒸馏版 FP8 点火部署手册

> 目标：在 WSL（Ubuntu-24.04）里用 SGLang 跑通
> `Jackrong/Qwen3.5-2B-Claude-4.6-Opus-Reasoning-Distilled`（safetensors BF16 版），
> 以 FP8 在线量化启动，通过 OpenAI 兼容接口完成点火。
>
> 全程零源码补丁，所有命令均可手敲复刻。
> 实测环境：Windows WSL2 + Ubuntu-24.04，RTX 4070 Ti SUPER 16GB，驱动 616.56。
> 实测版本：SGLang 0.5.20，torch 2.13.0+cu130，transformers 5.12.1，
> Python 3.12.3，flashinfer 0.6.18，cuda-toolkit（pip 包）13.0.3.0。

---

## 0. 路线说明（先看这段，省时间）

- SGLang 对 Qwen3.5 的 **safetensors 是正式支持**，对 **GGUF 是实验性支持**。
  同一个微调作者名下有两个仓库，不要下错：
  - `Jackrong/Qwen3.5-2B-Claude-4.6-Opus-Reasoning-Distilled`（safetensors，约 4.3GB）← 本手册用这个
  - `Jackrong/Qwen3.5-2B-Claude-4.6-Opus-Reasoning-Distilled-GGUF`（GGUF，给 llama.cpp / Ollama 用的）
- GGUF 的 Q8_0 是**离线焊死**的量化文件；SGLang 这边的等价做法是
  **BF16 safetensors + 启动时 `--quantization fp8` 在线量化**，省的是显存不是磁盘，
  同一份 BF16 文件可以换量化选项反复跑。
- 2B 模型 BF16 权重约 4.5GB，FP8 后约 2.3GB。16GB 卡直接跑 BF16 也行，
  本手册用 FP8 只是演示在线量化链路。

---

## 1. 前置条件

1. WSL 里能看到显卡（任选其一执行，有输出即可）：
   ```bash
   nvidia-smi -L
   ```
2. 磁盘空间：safetensors 约 4.3GB + venv（含 torch/CUDA 轮子）约 15~20GB，
   建议根分区至少留 30GB 可用：
   ```bash
   df -h /
   ```
   若之前调过 `~/.wslconfig` 的 `defaultVhdSize` 但 `df` 仍显示旧大小，
   那是因为该值只对**新建**分发有效。已存在的分发需在 PowerShell 里执行
   （会关闭全部 WSL，约 1 分钟）：
   ```powershell
   wsl.exe --shutdown
   wsl.exe --manage Ubuntu-24.04 --resize 100GB
   ```
3. WSL 里有 `uv`（没有就先装，见 SGLang 官方文档）：
   ```bash
   /root/.local/bin/uv --version
   ```

---

## 2. 建干净虚拟环境并安装 SGLang（官方版本，不改源码）

```bash
sudo apt-get install -y python3-venv python3-dev
mkdir -p /root/sgl-fp8
python3 -m venv /root/sgl-fp8/venv
/root/sgl-fp8/venv/bin/pip install -q --upgrade pip
VIRTUAL_ENV=/root/sgl-fp8/venv /root/.local/bin/uv pip install "sglang[all]"
/root/sgl-fp8/venv/bin/python -c "import sglang; print('sglang installed')"
/root/sgl-fp8/venv/bin/python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

最后一行应打印类似 `2.13.0+cu130 True`。

---

## 3. 下载模型（safetensors 版，注意仓库名不带 -GGUF）

```bash
/root/sgl-fp8/venv/bin/pip install -q huggingface_hub
mkdir -p /root/sgl-fp8/models
/root/sgl-fp8/venv/bin/hf download Jackrong/Qwen3.5-2B-Claude-4.6-Opus-Reasoning-Distilled --local-dir /root/sgl-fp8/models/distilled-2b
ls -lh /root/sgl-fp8/models/distilled-2b/
```

应看到 `model.safetensors-00001-of-00001.safetensors`（约 4.3G）、
`config.json`、`tokenizer.json` 等 9 个文件。

---

## 4. 安装系统 CUDA toolkit（flashinfer 默认后端用，推荐）

WSL 里没有系统 CUDA 时，SGLang 依赖的 `deep_ep` 在 import 时要求
`CUDA_HOME` 指向的 nvcc 可用，且 `sgl-kernel` JIT 链接时要在
`$CUDA_HOME/lib64` 下找到 `libcudart.so`。
不要用 Ubuntu 自带的 `nvidia-cuda-toolkit`（12.0，与 torch cu130/flashinfer
版本错代，JIT 仍失败）；加 NVIDIA 官方源装 13.0，与 torch 对齐：

```bash
wget -q https://developer.download.nvidia.com/compute/cuda/repos/wsl-ubuntu/x86_64/cuda-keyring_1.1-1_all.deb -O /tmp/cuda-keyring.deb
sudo dpkg -i /tmp/cuda-keyring.deb
sudo apt-get update -qq
sudo apt-get install -y cuda-toolkit-13-0
/usr/local/cuda-13.0/bin/nvcc --version
ls /usr/local/cuda-13.0/lib64/libcudart.so && echo "system cudart OK"
```

> 备选（无系统 toolkit 时的最小顶替）：pip 的 `cuda-toolkit` 包可提供 nvcc
> 过 `deep_ep` 检查，但其 13.4 nvcc 与 flashinfer 自带 cccl 头文件不兼容，
> 此时启动命令须加 `--attention-backend triton --sampling-backend pytorch`
> 绕开 flashinfer JIT（官方参数，非补丁），性能低于默认后端。

---

## 5. 启动服务（FP8 在线量化）

写启动脚本：

```bash
cat > /root/sgl-fp8/run.sh << "EOF"
#!/bin/bash
export CUDA_HOME=/usr/local/cuda-13.0
export PATH=$CUDA_HOME/bin:$PATH
exec /root/sgl-fp8/venv/bin/python -m sglang.launch_server \
  --model-path /root/sgl-fp8/models/distilled-2b \
  --quantization fp8 \
  --host 127.0.0.1 --port 30000 \
  --mem-fraction-static 0.7 \
  --context-length 8192 \
  --trust-remote-code
EOF
chmod +x /root/sgl-fp8/run.sh
nohup /root/sgl-fp8/run.sh > /root/sgl-fp8/server.log 2>&1 &
```

参数说明：

- `--model-path` 指向 safetensors 目录（不是某个文件）。
- `--quantization fp8`：BF16 权重加载时在线量化为 FP8，权重显存约减半。
  去掉它就是纯 BF16 全精度启动，其余不动。
- `--context-length 8192`：2B 点火够用；KV cache 随它线性增长，
  长上下文不够再往上加（受显存限制）。
- 默认即 flashinfer attention + flashinfer sampling（NVIDIA 卡最优）。
  日志里 `torchcodec / libavutil.so.60` 的 Traceback 是视频编解码可选依赖缺失，
  不影响文本推理，可忽略；只要最终打印
  `The server is fired up and ready to roll!` 即成功，
  若进程直接退出，则是真失败，按第 7 节排查。

等 3~6 分钟（FP8 量化 + warmup），看到就绪即成功：

```bash
grep -n "ready to roll" /root/sgl-fp8/server.log
```

---

## 6. 点火测试（OpenAI 兼容接口）

英文算术（验证 `<think>` 推理链）：

```bash
/root/sgl-fp8/venv/bin/python - << "PYEOF"
import json, urllib.request
payload = json.dumps({
    "model": "distilled-2b",
    "messages": [{"role": "user", "content": "What is 84 * 3 / 2? Answer briefly."}],
    "max_tokens": 256, "temperature": 0.7,
}).encode()
req = urllib.request.Request("http://127.0.0.1:30000/v1/chat/completions",
    data=payload, headers={"Content-Type": "application/json"})
resp = json.loads(urllib.request.urlopen(req, timeout=180).read().decode())
print(resp["choices"][0]["message"]["content"][:1500])
print(resp.get("usage"))
PYEOF
```

期望：返回分步推理过程并得出 126（实测 256 token 内给出完整推导）。

中文（验证中文生成）：

```bash
/root/sgl-fp8/venv/bin/python - << "PYEOF"
import json, urllib.request
payload = json.dumps({
    "model": "distilled-2b",
    "messages": [{"role": "user", "content": "用三句话介绍《三体》这部小说。"}],
    "max_tokens": 256, "temperature": 0.7,
}).encode()
req = urllib.request.Request("http://127.0.0.1:30000/v1/chat/completions",
    data=payload, headers={"Content-Type": "application/json"})
resp = json.loads(urllib.request.urlopen(req, timeout=180).read().decode())
print(resp["choices"][0]["message"]["content"][:800])
PYEOF
```

期望：返回三句中文介绍（实测正常，附带英文思考过程属该蒸馏版的正常行为）。

显存对照（实测，供参考）：

```bash
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
```

实测 FP8 + context 8192 就绪后整卡占用约 14.8GB（含桌面等其他进程，
裸卡会更低）。同条件纯 BF16 启动预计多约 2GB。

---

## 7. 常见失败对照表

| 现象 | 原因 | 解法 |
|---|---|---|
| `AssertionError` 于 `deep_ep/__init__.py find_cuda_home` | 无 nvcc，`CUDA_HOME` 未设 | 回到第 4 节装系统 `cuda-toolkit-13-0` 并在 `run.sh` 导出 `CUDA_HOME` |
| `ld: 找不到 -lcudart`（sgl-kernel JIT） | `CUDA_HOME/lib64` 下无 cudart | 系统 toolkit 自带，无需处理；仅 pip 顶替方案才需手工软链 |
| `cuda_toolkit.h ... incompatible`（flashinfer JIT） | pip nvcc 13.4 与 flashinfer 自带 cccl 版本打架 | 按第 4 节换系统 toolkit 13.0；或临时加 `--attention-backend triton --sampling-backend pytorch` 绕开（性能较低） |
| `GGUF model with architecture ... is not supported` | 下成了 `-GGUF` 仓库或把 `--model-path` 指向了 `.gguf` 文件 | 换第 3 节的 safetensors 仓库，`--model-path` 指向目录 |
| 输出全是 `!`/token 0 | 走了 GGUF 实验路线且 embed 未加载 | 不要修，直接换本手册 safetensors 路线 |
| `df -h /` 仍是扩容前大小 | `.wslconfig` 只对新建分发有效 | 第 1 节的 `wsl --manage --resize` |

---

## 8. 停服与重跑

```bash
pkill -f launch_server
# 重跑：
nohup /root/sgl-fp8/run.sh > /root/sgl-fp8/server.log 2>&1 &
grep -n "ready to roll" /root/sgl-fp8/server.log
```

---

## 9. 与训练成品的关系（给 SparkPen 项目）

- 本手册的输入（Jackrong BF16 safetensors）在性质上等价于你自己的
  `checkpoints/merged/`（BF16 true merge 整模）：都是标准 HF safetensors。
- 同一个 merged 整模，llama.cpp 走 `q8_0 --no-lazy` 转 GGUF，
  SGLang 走本手册 `--model-path` 直跑 + 可选 `--quantization fp8`。
  一份 BF16 成品，两个后端都能吃，不必为 SGLang 单独训练或转换。
- GGUF 产物永远只是 llama.cpp 部署物，不进 SGLang，不进训练。

## 10. 作废记录（免得后人重蹈）

- SGLang 0.5.20 对 `qwen35` 架构 GGUF 系实验性支持：
  transformers 侧 `load_gguf_checkpoint` 直接拒 `qwen35`；
  需自制 sidecar config + 给 `processor.py`/`loader.py`/`qwen3_next.py`/
  `linear.py`/`qwen3_5.py` 打 5 处本地补丁才能点亮，且 embed 映射仍未通
  （输出全 token 0）。已整体删除，不保留。
