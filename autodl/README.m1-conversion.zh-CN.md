# M1 匹配部署转换操作单

## 本次范围

只转换现有的真正 B1（32 条）与 B10（112 条）adapter，不训练、不跑云端 baseline、
不下载新基座、不读 blind。正式后续评测使用本地同一 llama.cpp 的 Q8_0 成品。
本地没有这两个候选的可靠 true-merged Q8；约 24GiB 空闲 RAM 不作为 CPU 整模合并
可行的保证。复用已跑通的 32GB 云端 BF16 整模合并管线，避免本地分页试错。

## 已冻结输入

本地包：`artifacts/measurement-review-20261003/m1-package/`。
包含两个 adapter、两个 `conversion.json`、完整四题 `tasks.jsonl` 与 `matrix.json`。
清单包含基座所有 safetensors、配置、tokenizer 的 SHA256，以及 adapter 目录逐文件摘要。
上传包约 330MiB；基座复用服务器现有持久数据盘，不默认重复传输。

上传子仓库本轮脚本与包到服务器，包目标：
`/root/autodl-tmp/unsloth/inputs/m1-20261003/`。
执行前核对解释器、已有基座路径、llama.cpp 转换器及 server 路径，使用既有环境，不升级依赖。
服务器数据盘至少需约 75GB 空闲；不足先停下报告，不删除已有产物腾空间。

## 开机执行

```bash
export SPARKPEN_REPO=/实际/SparkPen/目录
export SPARKPEN_PYTHON=/实际/unsloth/环境/bin/python
export SPARKPEN_MODEL=/root/autodl-tmp/unsloth/models/qwopus-v3
export SPARKPEN_LLAMA_CPP=/实际/llama.cpp/目录
export SPARKPEN_LLAMA_SERVER=/实际/llama-server
export SPARKPEN_M1_INPUT=/root/autodl-tmp/unsloth/inputs/m1-20261003
export SPARKPEN_M1_OUTPUT=/root/autodl-tmp/unsloth/outputs/m1-conversion-20261003
bash "$SPARKPEN_REPO/autodl/run_m1_conversion_once.sh" --dry-run
bash "$SPARKPEN_REPO/autodl/run_m1_conversion_once.sh" --execute
```

执行顺序固定 B1 → B10。每个候选核对输入指纹、BF16 merge、冻结 MTP 补回、整模有限性和
无量化残留、`--no-lazy` Q8 转换、GGUF 浮点 storage 扫描及真实 llama.cpp `/health`。
这里的 1,024 context 仅用于加载检查，不生成评测正文；M1 评测仍为 65,536/12,288。
Q8 storage 字节检查不等于全量反量化验证，部署文本行为仍需本地匹配评测。

## 收尾与关机

两个候选分别同步：`sparkpen-final-q8_0.gguf`、`bf16-merge/merge_report.json`、
`q8-gguf-integrity.json`、`q8-llama-load-smoke.json`、加载日志、
`conversion-input.json`、`SHA256SUMS`。两份 Q8 总共约 18–20GB。
不要下载两份 BF16 merged 整模，它们留在远端数据盘作为导出证据。
本地核对 Q8 摘要、三份报告均 PASS 后，执行 `shutdown -h now`；最后检查 SSH 不再接收连接。
平台计费终止以控制台为准。失败时保留日志，同步失败证据，不自动重训或扩大范围。
转换脚本自身不关机，避免完成产物尚未同步就丢失连接；监控任务负责完整终态流程。

## 后续本地评测

固定同一 llama-server 二进制、GGUF chat template、thinking 开启、`--jinja`、
`--reasoning-format none`、单 slot、65K context。三个模型逐个装载，不同时挤占本地显存。
使用包里的四题，repeat seed 3407–3410；先基座/B1 各 16 次，再 B10 的 16 次。
调用 `benchmark/independent_eval/run_eval.py`，逐 repeat seed 使用独立新输出目录，
显式传模型文件与 template 摘要，不复用历史结果。该入口已采用 case 稳定派生 seed。
显式配置：`--temperature 0.6 --top-p 0.95 --top-k 40 --min-p 0.05 --max-tokens 12288`；
presence/frequency/DRY=0、repeat=1 由客户端明确透传。
质量失败记结果并继续，不改变题面、不删样本；OOM、身份错误等基础设施失败须停下。
本次准备未运行 M1，不可宣称任何新候选已改善可靠性。
