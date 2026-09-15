# AutoDL 首启一次性训练

## 当前入口：B1 第二轮定向小 SFT

> 2026-09-15 结果优先复核：现有 B1 冻结包再次通过只读启动门，可以启动 32GB
> AutoDL。开机后先同步冻结包和 `plan.json`，运行 `--dry-run`；只有同机 PASS 才执行
> `--execute`。不在付费实例上补数据、改长度方案或重跑 baseline。

当前不要再运行本页下方的首轮 `run_once.sh`。B1 使用独立入口：

```bash
export SPARKPEN_REPO=/root/spark-pen
export SPARKPEN_DATA=/root/autodl-tmp
export SPARKPEN_MODEL=/root/autodl-tmp/unsloth/models/qwopus-v3
export SPARKPEN_B1_FREEZE_ROOT=/root/autodl-tmp/unsloth/datasets/b1-20260915/freeze
export SPARKPEN_B1_PLAN=/root/autodl-tmp/unsloth/datasets/b1-20260915/plan.json

bash /root/spark-pen/autodl/run_b1_once.sh --dry-run
bash /root/spark-pen/autodl/run_b1_once.sh --execute
```

`SPARKPEN_B1_FREEZE_ROOT` 需要包含以下 9 个文件：

```text
sparkpen-b1-freeze-v1.json
b1-combined-32.jsonl
b1-combined-32-commissions.jsonl
b1-data-audit.jsonl
b1-context-preflight.json
new-24.jsonl
new-24-commissions.jsonl
new-24-assembly-manifest.json
replay-source-map.json
```

`plan.json` 是冻结时的计划快照，SHA256 必须为
`f9b9aa4b1e9713aedbe4890bdfceda12c5e8a98e805722c08213ba26a4574331`。本地来源分别是
`.tmp/b1-20260914/retries/attempt-011/` 和 `.tmp/b1-20260914/plan.json`。

入口先校验 32 条 train、8 条公开 dev、全部冻结 hash、真实 preflight 和项目隔离；不会
打开 blind。随后执行 64 步训练，在 step 32 和 final 保存 adapter，独立重载 final，
再跑 8 条 dev 并写出单侧确定性评分。默认不跑 baseline、不 merge/Q8、不下载模型，
因为本轮先判断 adapter 是否越过产品价值门；通过后再执行部署转换。重点产物为：

```text
b1-freeze-gate.json
prelaunch/dry_run.json
sft/training_report.json
sft/checkpoints/step-000032/
sft/checkpoints/adapter/
dev-final/eval_report.json
dev-final/eval/sft_generations.jsonl
dev-score/score.json
```

## 历史入口：首轮 27 条 W200 v2

`run_once.sh` 是一次性编排入口。默认执行只读门禁和 dry-run；只有显式传入
`--execute` 才会加载 checkpoint、运行 M0、执行正式 SFT。主流程
不依赖预启动 HTTP 推理服务，也不下载模型；任何阶段失败都会立即退出并保留
当前 run 目录，避免付费实例空转。

## 固定输入

本轮使用 W200 v2 冻结候选：27 条训练样本、27 条委任、5 条排除。训练 manifest
必须为 `status=candidate_frozen_not_accepted`、`immutable=true`、`version=v2`，并
且会逐一校验 candidate、commissions、data audit、decisions、preflight 的 SHA256。
这不是文学 accepted 数据，带旗标样本的旗标会原样保留。

独立评测使用冻结的 8 条 dev + 8 条 blind。云端默认
`SPARKPEN_RUN_MODEL_EVAL=0`，不会重复生成本地已经冻结的原版 baseline，也不会触碰
blind。只有明确设置 `SPARKPEN_RUN_MODEL_EVAL=1` 时，才会在同一 run 中生成 baseline
与 SFT，并生成确定性离线比较和隐藏身份的成对盲评包。

## 开机准备

建议使用 AutoDL 数据盘保存模型、冻结物和输出：

```bash
export SPARKPEN_REPO=/root/spark-pen
export SPARKPEN_DATA=/root/autodl-tmp
export SPARKPEN_MODEL=/root/autodl-tmp/unsloth/models/qwopus-v3
```

将以下 v2 文件复制到同一个数据盘目录，例如
`/root/autodl-tmp/unsloth/datasets/w200-v2/`：

```text
w200_train_20260912_candidate_manifest_v2.json
w200_train_20260912_candidate_v2.jsonl
w200_train_20260912_candidate_commissions_v2.jsonl
w200_train_20260912_candidate_data_audit_v2.jsonl
w200_train_20260912_decisions_v2.jsonl
w200_train_20260912_candidate_preflight_v2.json
```

然后指定冻结目录。仓库内保留完整 `.tmp/w200-v3-prelaunch-20260913/` 时可以不
设置这一项：

```bash
export SPARKPEN_TRAIN_FREEZE_ROOT=/root/autodl-tmp/unsloth/datasets/w200-v2
```

确认 `SPARKPEN_MODEL` 是 HF Transformers checkpoint，包含 `config.json`、
tokenizer 文件和权重分片；GGUF 只能用于推理，不能作为训练输入。训练入口会
强制单 CUDA 设备、禁止 CPU offload，并在保存后独立 reload。整模导出必须使用
BF16 基座 merge；完成门会读取 `merge_report.json` 的 `export_gate`，拒绝残留
BitsAndBytes 量化配置、INT8/UINT8 tensor 或非有限值的伪 merged。

## 启动命令

### 可选加速依赖

Qwen3.5 的完整 FLA 快路径需要 `flash-linear-attention` 和 `causal-conv1d`。本地
Windows 已安装 `flash-linear-attention==0.5.2`，但当前 Python 3.12 / Torch 2.11
没有已核验的 `causal-conv1d` wheel，不强行源码编译。下一次 AutoDL Linux 实例可在
正式训练前安装两项：

```bash
python -m pip install "flash-linear-attention==0.5.2" "causal-conv1d==1.7.0"
```

安装成功不等于训练一定加速。必须用同一冻结样本、相同序列长度和相同训练参数各跑
一个短 A/B，比较 `tokens/s`、wall time、峰值显存和输出有限性；更快且数值门禁通过
才保留。依赖编译或导入失败时，不允许在计费实例上无限调试，应回退当前已验证路径。

先在同一终端执行一次 dry-run：

```bash
bash /root/spark-pen/autodl/run_once.sh --dry-run
```

确认输出包含 `v2 冻结门禁 PASS`、`27 train / 16 eval`、`56 steps` 后，在仍然
准备继续计费的实例中执行：

```bash
bash /root/spark-pen/autodl/run_once.sh --execute
```

默认训练参数为 batch 1、2 epoch / 56 steps / learning rate `1e-4`，每 28 steps
保存一次中间 adapter。首轮 batch 1 的峰值 reserved 已达 30.672/32.760 GiB，因此
不能把 batch 2 设为下一轮默认值；只有独立短探针证明不 OOM 且吞吐确有提升时才可
显式设置 `SPARKPEN_BATCH_SIZE=2`。完整输出写入：

```text
/root/autodl-tmp/unsloth/outputs/autodl-<时间戳>/
```

重点产物：

```text
m0.json
prelaunch/dry_run.json
sft/training_report.json
sft/merge_report.json
sft/checkpoints/adapter/
sft/checkpoints/merged/
```

只有设置 `SPARKPEN_RUN_MODEL_EVAL=1` 时，才额外产生
`baseline_generations.jsonl`、`sft_generations.jsonl`、离线比较和盲评包。默认云端
运行结束后，应先确认 `training_report.status=PASS`、`merge_report.status=PASS` 和
`merge_report.export_gate.status=PASS`，再备份 adapter、merged 与报告。

`comparison.json` 中的 hard validator failure 是实验结果，不会被误报成基础设施
失败；文学、事实、限知和停止边界仍需按盲评包人工复核。不要在训练中途更新
镜像、替换模型或改写冻结物；完成后先备份输出，再按 AutoDL 控制台关机。

## 首轮 adapter 的部署归因

首轮 27 条训练已经完成时，不要再次调用 `run_once.sh` 重训，也不要先开 AutoDL。先在
Windows 本地用 HF INT8 + final adapter 做两题 fail-fast 诊断：

```powershell
& .\benchmark\independent_eval\diagnose_hf_adapter.ps1
& .\benchmark\independent_eval\diagnose_hf_adapter.ps1 -Execute
```

脚本先运行已知循环题 `dev_real_07_l1800`（3,072 新 token）。只有它自然 EOS 才运行
正对照 `dev_real_01_l1200`（3,072 新 token）。任一题触顶或无可靠 EOS 时，本地证据
已经足以把故障归入训练产物路径；不要开启 AutoDL，也不要生成或传输 10GB 级整模。

只有本地产生的 `02-positive-control-decision.json` 状态为 `PROCEED_CLOUD_MERGE` 时，
才把它与同一个 final adapter 同步到云端并使用独立入口：

```bash
export SPARKPEN_ADAPTER=/root/autodl-tmp/unsloth/outputs/<首轮-run>/sft/checkpoints/adapter
export SPARKPEN_LOCAL_DIAG_DECISION=/root/autodl-tmp/unsloth/inputs/02-positive-control-decision.json
bash /root/spark-pen/autodl/diagnose_adapter_once.sh --dry-run
bash /root/spark-pen/autodl/diagnose_adapter_once.sh --execute
```

云端入口先核对决定文件中的模型身份和 adapter tree hash，再用 BF16 基座 merge，拒绝
量化配置、INT8/UINT8 tensor 和非有限值。随后由 llama.cpp 转换器直接输出
`Q8_0 --no-lazy`，避免额外写一个 BF16 GGUF；最终 Q8 必须通过 integrity v2（数值与
Qwen3.5 block/MTP 结构）和真实 `llama-server /health` 加载门。

它不训练、不生成 baseline、不重跑 HF 哨兵、不读取 blind、不删除 merged 目录，也不
自动关机。同步 `sparkpen-final-q8_0.gguf`、`SHA256SUMS`、`merge_report.json`、
`q8-gguf-integrity.json`、`q8-llama-load-smoke.json`、加载日志和本地决定后，再由
控制台关机并在本地先跑两题、通过后才跑完整 8 条 dev。
