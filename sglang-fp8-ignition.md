# SGLang + Qwen3.5-2B 蒸馏版 FP8 点火部署手册

> 目标：在 WSL（Ubuntu-24.04）里用 SGLang 跑通
> `Jackrong/Qwen3.5-2B-Claude-4.6-Opus-Reasoning-Distilled`（safetensors BF16 版），
> 以 FP8 在线量化启动，通过 OpenAI 兼容接口完成点火。
>
> 全程零源码补丁，所有命令均可手敲复刻。
> 实测环境：Windows WSL2 + Ubuntu-24.04，RTX 4070 Ti SUPER 16GB，驱动 616.56。
> 实测版本：SGLang 0.5.20，torch 2.13.0+cu130，transformers 5.12.1，
> Python 3.12.3，flashinfer 0.6.18，系统 CUDA toolkit 13.0（NVIDIA WSL 官方源 `cuda-toolkit-13-0 13.0.3-1`）。
>
> 阅读指南：除第 1 节第 2 条明确标注 PowerShell 外，本手册所有命令都在
> **WSL 的 Ubuntu 终端里**执行（提示符一般是 `root@...` 或 `user@...`）。
> 每个代码块前面都写了「在哪执行 / 干什么 / 要多久 / 成功长什么样」，
> 照着敲即可，不用理解原理也能跑通。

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

### 1.1 显卡在 WSL 里可见

- 在哪执行：WSL 终端。
- 干什么：确认 GPU 直通正常，后面一切都依赖它。
- 要多久：2 秒。
- 成功长什么样：打印出你的显卡型号。

```bash
# 显示 WSL 能看到的 NVIDIA 显卡，有一行输出即正常
nvidia-smi -L
# 期望输出类似：GPU 0: NVIDIA GeForce RTX 4070 Ti SUPER (UUID: ...)
```

### 1.2 磁盘空间足够

- 在哪执行：WSL 终端。
- 干什么：safetensors 约 4.3GB + venv（含 torch/CUDA 轮子）约 15~20GB + 系统 CUDA toolkit 约 4GB，建议根分区至少留 30GB 可用。
- 要多久：2 秒。

```bash
# 看根分区可用空间，只看 / 那一行的 Avail 列
df -h /
```

- 若之前调过 `~/.wslconfig` 的 `defaultVhdSize` 但 `df` 仍显示旧大小，
  那是因为该值只对**新建**分发有效，已存在的分发不受影响。
- 已存在的分发扩容需在 **Windows PowerShell（管理员可不加，但 WSL 必须全关）** 里执行，会关闭全部 WSL（含 Docker Desktop），约 1 分钟：

```powershell
# 先关掉所有 WSL（无输出即成功，稍等 8 秒再执行下一条）
wsl.exe --shutdown
# 把 Ubuntu-24.04 的虚拟盘上限扩到 100GB（只能调大不能调小）
wsl.exe --manage Ubuntu-24.04 --resize 100GB
# 回到 WSL 里再 df -h / 确认，已用% 会明显下降
```

### 1.3 有 `uv` 包管理器

- 在哪执行：WSL 终端。
- 干什么：`uv pip` 比原生 pip 装 SGLang 这一大堆依赖快得多，本手册统一用它。
- 成功长什么样：打印版本号。

```bash
# 若你按本手册之前步骤装过，一般在 /root/.local/bin/uv；换成你自己的路径即可
/root/.local/bin/uv --version
# 期望输出类似：uv 0.12.17 (x86_64-unknown-linux-gnu)
# 若提示找不到，先装 uv（见 SGLang 官方文档），再继续
```

---

## 2. 建干净虚拟环境并安装 SGLang（官方版本，不改源码）

- 在哪执行：WSL 终端。
- 干什么：建一个与系统隔离的 Python 环境，把 SGLang 官方发布版装进去。
  全程不改 SGLang 源码，后面删目录即卸载干净。
- 要多久：`uv pip install "sglang[all]"` 首次约 5~10 分钟（看网速），其余几十秒。
- 成功长什么样：最后两行分别打印 `sglang installed` 和类似 `2.13.0+cu130 True`（True 表示 torch 能用 GPU）。

```bash
# 1) 装 venv 工具（Ubuntu 24.04 自带 python3.12，这里补上建环境用的模块）
sudo apt-get install -y python3-venv python3-dev

# 2) 建工作目录（后面模型、脚本、日志全放这里，删它即卸载）
mkdir -p /root/sgl-fp8

# 3) 建虚拟环境（系统 Python 3.12.3，不污染系统包）
python3 -m venv /root/sgl-fp8/venv

# 4) 升级 venv 里的 pip（老 pip 装大包容易卡住）
/root/sgl-fp8/venv/bin/pip install -q --upgrade pip

# 5) 装 SGLang 全功能版（[all] 含 server、量化、前端语言等；用 uv 装，快很多）
#    注意：VIRTUAL_ENV=... 是告诉 uv 把包装进这个 venv，不要漏
VIRTUAL_ENV=/root/sgl-fp8/venv /root/.local/bin/uv pip install "sglang[all]"

# 6) 验证：能 import 即成功
/root/sgl-fp8/venv/bin/python -c "import sglang; print('sglang installed')"

# 7) 验证：torch 版本 + CUDA 可用（True 才继续，False 说明驱动/WSL GPU 有问题，先回第 1 节）
/root/sgl-fp8/venv/bin/python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

---

## 3. 下载模型（safetensors 版，注意仓库名不带 -GGUF）

- 在哪执行：WSL 终端。
- 干什么：从 HuggingFace 把 BF16 原生权重下到本地。注意仓库名**不带 `-GGUF`** 后缀，带后缀的是给 llama.cpp 用的，本手册不用。
- 要多久：4.3GB，首次约 1~3 分钟。
- 成功长什么样：`ls` 看到 `model.safetensors-00001-of-00001.safetensors`（约 4.3G）+ `config.json` + `tokenizer.json` 等共 9 个文件。

```bash
# 1) 装 HuggingFace 下载工具（装进 venv，不污染系统）
/root/sgl-fp8/venv/bin/pip install -q huggingface_hub

# 2) 建模型目录
mkdir -p /root/sgl-fp8/models

# 3) 下载（仓库名逐字敲对，不要加 -GGUF；--local-dir 是本地落盘位置）
/root/sgl-fp8/venv/bin/hf download Jackrong/Qwen3.5-2B-Claude-4.6-Opus-Reasoning-Distilled --local-dir /root/sgl-fp8/models/distilled-2b

# 4) 确认文件齐全（重点看那个 4.3G 的 safetensors 在不在）
ls -lh /root/sgl-fp8/models/distilled-2b/
```

---

## 4. 安装系统 CUDA toolkit（flashinfer 默认后端用，推荐）

- 在哪执行：WSL 终端。
- 干什么（小白版）：SGLang 启动时要现场编译一点 GPU 代码（叫 JIT），
  编译器就是这里装的 `nvcc`。没有它，SGLang 连 import 都会直接报错退出。
- 为什么不用 Ubuntu 自带的：Ubuntu 源里只有 CUDA 12.0，
  和本手册的 torch（cu130，即 CUDA 13.0 运行时）差一代，装了也照样编译失败。
  所以加 NVIDIA 官方的 WSL 源，装 13.0，对齐版本，一次到位。
- 要多久：下载约 3~5GB，安装几分钟。
- 成功长什么样：`nvcc --version` 打印 13.0，`ls ...libcudart.so` 打印路径 + `system cudart OK`。

```bash
# 1) 加 NVIDIA 官方 WSL 源的钥匙（一行一条敲）
wget -q https://developer.download.nvidia.com/compute/cuda/repos/wsl-ubuntu/x86_64/cuda-keyring_1.1-1_all.deb -O /tmp/cuda-keyring.deb
sudo dpkg -i /tmp/cuda-keyring.deb
sudo apt-get update -qq

# 2) 装 13.0 toolkit（包名逐字敲对：cuda-toolkit-13-0）
sudo apt-get install -y cuda-toolkit-13-0

# 3) 验证 nvcc 可用（期望打印 Cuda compilation tools, release 13.0）
/usr/local/cuda-13.0/bin/nvcc --version

# 4) 验证 cudart 开发库存在（sgl-kernel 链接要用；打印路径 + OK 即成功）
ls /usr/local/cuda-13.0/lib64/libcudart.so && echo "system cudart OK"
```

> 备选（实在不想装几 GB 系统包时的最小顶替）：pip 的 `cuda-toolkit` 包可提供 nvcc
> 过 `deep_ep` 检查，但其 13.4 nvcc 与 flashinfer 自带 cccl 头文件不兼容，
> 此时启动命令须加 `--attention-backend triton --sampling-backend pytorch`
> 绕开 flashinfer JIT（官方参数，非补丁），性能低于默认后端。
> 本手册默认不走这条，仅应急用。

---

## 5. 启动服务（FP8 在线量化）

- 在哪执行：WSL 终端。
- 干什么：写一个一键启动脚本 `run.sh`，后台启动 SGLang 服务，日志写进 `server.log`。
- 要多久：首次 FP8 量化 + warmup 约 3~6 分钟，之后重跑更快（有缓存）。
- 成功长什么样：`grep "ready to roll" server.log` 能搜到
  `The server is fired up and ready to roll!`。

```bash
# 1) 写启动脚本（heredoc，整段复制粘贴即可；每行含义见下面的逐行注释）
cat > /root/sgl-fp8/run.sh << "EOF"
#!/bin/bash
# 告诉 SGLang 用第 4 节装的系统 CUDA（deep_ep 和 JIT 编译都靠它找 nvcc）
export CUDA_HOME=/usr/local/cuda-13.0
export PATH=$CUDA_HOME/bin:$PATH
# 启动 SGLang（exec 表示脚本进程直接变成服务进程，方便 pkill 管理）
exec /root/sgl-fp8/venv/bin/python -m sglang.launch_server \
  --model-path /root/sgl-fp8/models/distilled-2b \
  --quantization fp8 \
  --host 127.0.0.1 --port 30000 \
  --mem-fraction-static 0.7 \
  --context-length 8192 \
  --trust-remote-code
EOF

# 2) 加可执行权限
chmod +x /root/sgl-fp8/run.sh

# 3) 后台启动，日志重定向到 server.log（nohup 表示关终端也不死）
nohup /root/sgl-fp8/run.sh > /root/sgl-fp8/server.log 2>&1 &

# 4) 等几分钟后查是否就绪（有输出即成功，无输出说明还在加载，多等会儿再查）
grep -n "ready to roll" /root/sgl-fp8/server.log
```

参数说明（小白版，只记加粗的两条就行）：

- `--model-path` 指向 safetensors **目录**（不是某个文件）。
- **`--quantization fp8`**：BF16 权重加载时在线量化为 FP8，权重显存约减半。**去掉它就是纯 BF16 全精度启动**，其余不动。
- `--host 127.0.0.1 --port 30000`：只监听本机 30000 端口，局域网连不进来，安全。
- `--mem-fraction-static 0.7`：最多用 70% 显存装权重+KV，给桌面留余量。爆显存先调小它。
- `--context-length 8192`：2B 点火够用；KV cache 随它线性增长，长上下文不够再往上加（受显存限制）。
- `--trust-remote-code`：Qwen3.5 的 config/modeling 需要执行仓库自带代码，必须开。
- 默认即 flashinfer attention + flashinfer sampling（NVIDIA 卡最优，无需再加参数）。
- 日志里 `torchcodec / libavutil.so.60` 的 Traceback 是视频编解码可选依赖缺失，
  不影响文本推理，可忽略；只要最终打印 ready to roll 即成功，
  若进程直接退出，则是真失败，按第 7 节排查。

---

## 6. 点火测试（OpenAI 兼容接口）

- 在哪执行：WSL 终端（服务跑在 WSL 里，`127.0.0.1:30000` 只有 WSL 内部能连，
  所以测试脚本也在 WSL 里跑；Windows 浏览器打不开这个地址是正常的）。
- 干什么：调 OpenAI 兼容的 `/v1/chat/completions` 接口，确认模型能正常说话。
- 要多久：每个几秒到十几秒。

英文算术（验证 `<think>` 推理链）：

```bash
# 整段复制粘贴：发一句英文数学题，让模型边想边答，最多回 256 token
/root/sgl-fp8/venv/bin/python - << "PYEOF"
import json, urllib.request
payload = json.dumps({
    "model": "distilled-2b",  # 名字随便填，单模型服务会忽略它
    "messages": [{"role": "user", "content": "What is 84 * 3 / 2? Answer briefly."}],
    "max_tokens": 256, "temperature": 0.7,
}).encode()
req = urllib.request.Request("http://127.0.0.1:30000/v1/chat/completions",
    data=payload, headers={"Content-Type": "application/json"})
resp = json.loads(urllib.request.urlopen(req, timeout=180).read().decode())
print(resp["choices"][0]["message"]["content"][:1500])  # 只打印前 1500 字
print(resp.get("usage"))  # 打印 token 用量：prompt/completion/total
PYEOF
```

期望：返回分步推理过程并得出 126（实测 256 token 内给出完整推导）。

中文（验证中文生成）：

```bash
# 同上，换一句中文题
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
# 看整卡已用/总量（里面含桌面等其他进程，裸卡会更低）
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
```

实测 FP8 + context 8192 就绪后整卡占用约 15GB（含桌面等其他进程）。
同条件纯 BF16 启动预计多约 2GB。

---

## 6.5 前缀缓存验证（可选，证明 RadixAttention 在干活）

- 在哪执行：WSL 终端（服务必须已就绪）。
- 干什么：同一个长 system prompt 连发 100 次，每次只换 user 的一句话，
  看服务端日志里的 `#cached-token` 是否稳定命中。
- 要多久：实测 100 轮约 17 秒。
- 成功长什么样：每轮 `#cached-token: 320` 纹丝不动，命中率约 83%。

```bash
# 整段复制粘贴：100 轮，每 20 轮打印一次进度
/root/sgl-fp8/venv/bin/python - << "PYEOF"
import json, urllib.request, time
SYS = "You are a helpful assistant. " * 60  # 故意很长的 system prompt，制造可复用的前缀
t0 = time.time()
for i in range(100):
    payload = json.dumps({"model": "distilled-2b",
        "messages": [{"role": "system", "content": SYS},
                     {"role": "user", "content": "Say the word apple. Round %d." % i}],
        "max_tokens": 32, "temperature": 0}).encode()
    req = urllib.request.Request("http://127.0.0.1:30000/v1/chat/completions",
        data=payload, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=180).read()
    if (i + 1) % 20 == 0:
        print("done %d/100, %.1fs" % (i + 1, time.time() - t0), flush=True)
print("TOTAL %.1fs for 100 rounds" % (time.time() - t0))
PYEOF

# 看命中数（每轮 new 约 66、cached 稳定 320 即正常）
grep "Prefill batch" /root/sgl-fp8/server.log | tail -5 | cut -c1-200
```

实测：100 轮总 17 秒，`#new-token≈66、#cached-token=320`，命中率 320/(320+66)≈83%，
prefill 吞吐稳态 340~430 token/s（首轮冷启动仅约 4.5）。
原理一句话：SGLang 按解码后的 token 前缀复用 KV，模板、空格差一个 token 都可能对不上，
所以验证时每次发的 messages 必须**完全相同**（只换 user 尾巴那句）。

---

## 7. 常见失败对照表

| 现象 | 原因 | 解法 |
|---|---|---|
| `AssertionError` 于 `deep_ep/__init__.py find_cuda_home` | 无 nvcc，`CUDA_HOME` 未设 | 回到第 4 节装系统 `cuda-toolkit-13-0` 并确认 `run.sh` 里导出了 `CUDA_HOME` |
| `ld: 找不到 -lcudart`（sgl-kernel JIT） | `CUDA_HOME/lib64` 下无 cudart | 系统 toolkit 自带，无需处理；仅 pip 顶替方案才需手工软链 |
| `cuda_toolkit.h ... incompatible`（flashinfer JIT） | pip nvcc 13.4 与 flashinfer 自带 cccl 版本打架 | 按第 4 节换系统 toolkit 13.0；或临时加 `--attention-backend triton --sampling-backend pytorch` 绕开（性能较低） |
| `GGUF model with architecture ... is not supported` | 下成了 `-GGUF` 仓库或把 `--model-path` 指向了 `.gguf` 文件 | 换第 3 节的 safetensors 仓库，`--model-path` 指向目录 |
| 输出全是 `!`/token 0 | 走了 GGUF 实验路线且 embed 未加载 | 不要修，直接换本手册 safetensors 路线 |
| `df -h /` 仍是扩容前大小 | `.wslconfig` 只对新建分发有效 | 第 1 节的 `wsl --manage --resize`（PowerShell 执行） |
| 日志里 `torchcodec / libavutil.so.60` 的 Traceback，服务照常 ready | 视频编解码可选依赖缺失 | 忽略，不影响文本推理 |

---

## 8. 停服与重跑

- 在哪执行：WSL 终端。
- `pkill` 没反应时（偶发，多进程卡住），用 `kill -9` 按 PID 杀，
  再不行直接 `wsl.exe --shutdown`（PowerShell）整个关掉重进。

```bash
# 1) 停服（无输出即成功）
pkill -f launch_server
# 睡 5 秒再确认还有没有残留（无输出=杀干净了）
sleep 5; ps aux | grep -E "launch_server|sglang::" | grep -v grep || echo "sglang processes gone"

# 2) 重跑（服务+日志全新开始；跑完等几分钟再 grep ready）
nohup /root/sgl-fp8/run.sh > /root/sgl-fp8/server.log 2>&1 &
grep -n "ready to roll" /root/sgl-fp8/server.log

# 3) 彻底关机省显存（PowerShell 执行；下次进 WSL 按第 2 步重跑即可，模型/环境都在）
# wsl.exe --shutdown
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
  曾需自制 sidecar config + 给 `processor.py`/`loader.py`/`qwen3_next.py`/
  `linear.py`/`qwen3_5.py` 打 5 处本地补丁才能点亮，且 embed 映射仍未通
  （输出全 token 0）。已整体删除，不保留。
- pip `cuda-toolkit` 顶替 + `--attention-backend triton` 路线已作废，
  保留为第 4 节备选备注。线上实际跑的是系统 toolkit 13.0 + 默认 flashinfer。
