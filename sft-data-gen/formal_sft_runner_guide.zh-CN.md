# 正式 SFT Runner 使用说明

## 架构结论

`p3_training_smoke.py` 仍是资格探针：它固定少量样本并执行一次工程更新，不能
冒充正式多样本 SFT。正式入口是 `formal_sft_runner.py`，复用 p3 的以下真相源：

- `final_only_v1` 完整模板分词、offset mask 和 EOS 监督；
- 本地 HF Transformers checkpoint 的 BitsAndBytes INT8 加载；
- LoRA 注入、视觉参数冻结、标准 PyTorch gradient checkpointing；
- `data_audit.py`、adapter 保存、独立重载/生成和合并导出。

新 runner 只新增正式样本循环、checkpoint 状态、原始评测生成和运行证据，不复制
p3 的标签或模型生命周期实现。

## 默认安全边界

命令默认 dry-run，不导入 CUDA/Unsloth，不加载模型，不训练。真实执行必须在
`launch` 命令中显式传入 `--execute`。训练输入必须是 `split=train` 的冻结 JSONL，
委任清单必须与样本 ID 一一闭合；数据、模型和评测都使用本地路径，禁止隐式联网。

正式 runner 固定：

- `label_recipe=final_only_v1`；
- 一次完整模板 tokenization 后缓存 `input_ids/labels`；
- 超过 `max_seq_length` 直接失败，禁止截断、padding 或猜边界；
- assistant 内容与 EOS 必须处在监督区；
- BitsAndBytes `AdamW8bit`、BF16 autocast、batch size 1、标准 checkpointing；
- 禁止 CPU offload 和 smart gradient offload；
- 记录环境、显存峰值、吞吐、loss、checkpoint、adapter/merged hash；
- 评测只保存原始生成、token/字符数和停止原因，不发明文学 judge。

## AutoDL 命令

先做不加载权重的准备检查。`--model` 在本机不存在时，计划会标记
`NOT_READY`，不会下载模型：

```bash
cd /root/autodl-tmp/sparkpen
bash sft-data-gen/prelaunch_sft.sh \
  --data /root/autodl-tmp/sparkpen/datasets/w200_train_20260912.jsonl \
  --commissions /root/autodl-tmp/sparkpen/datasets/w200_train_20260912_commissions.jsonl \
  --model /root/autodl-tmp/sparkpen/models/qwopus-v3 \
  --eval-data /root/autodl-tmp/sparkpen/datasets/dev_blind.jsonl \
  --run-dir /root/autodl-tmp/sparkpen/runs/formal-w200-20260913 \
  --max-seq-length 16384 \
  --steps 32 \
  --seed 3407
```

M0 通过后，在同一开机周期直接进入正式基线/SFT。下面的命令只有明确出现
`--execute` 才会加载权重和训练；不应把 p3 probe 作为正式训练：

```bash
bash sft-data-gen/launch_sft.sh \
  --data /root/autodl-tmp/sparkpen/datasets/w200_train_20260912.jsonl \
  --commissions /root/autodl-tmp/sparkpen/datasets/w200_train_20260912_commissions.jsonl \
  --model /root/autodl-tmp/sparkpen/models/qwopus-v3 \
  --eval-data /root/autodl-tmp/sparkpen/datasets/dev_blind.jsonl \
  --run-dir /root/autodl-tmp/sparkpen/runs/formal-w200-20260913 \
  --max-seq-length 16384 \
  --steps 32 \
  --seed 3407 \
  --checkpoint-every 8 \
  --execute
```

如果没有可冻结的独立 `dev/blind` 任务，省略 `--eval-data` 只能得到训练和生命
周期证据；runner 会把评测记为 `NOT_RUN`，不会把 `length_smoke` 冒充正式效果评测。

## 运行产物

每个 run 目录包含：

- `dry_run.json`：prelaunch 计划、输入 hash、模型清单和数据审计状态；
- `environment.json`：Python/torch/Unsloth/Transformers/PEFT/BitsAndBytes/CUDA 版本；
- `tokenization_manifest.json`：每条样本完整 token 数、监督 token 数、EOS 和失败项；
- `logs/training_metrics.jsonl`：每 step 的样本、loss、梯度、显存和 tokens/s；
- `checkpoints/adapter/`：最终 adapter；`checkpoints/merged/`：独立合并结果；
- `eval/baseline_generations.jsonl` / `eval/sft_generations.jsonl`：同一开机周期内、
  LoRA 注入前后的评测原始生成，不含文学评分；
- `artifacts.json` / `training_report.json`：生命周期门、峰值显存、吞吐和 hash。

`merge-only` 与训练加载精度不同：训练和 adapter 评测使用 BitsAndBytes INT8 基座，
真正导出普通 HF merged checkpoint 时必须重新以 BF16 基座加载 adapter 后合并。禁止
在 `Linear8bitLt` 上 merge 后把仍含 INT8/UINT8 tensor 与 `quantization_config` 的目录
标为成功整模。保存后 runner 会扫描配置、tensor dtype 和非有限值；门禁通过后才可
转 GGUF。该 BF16 merge 需要 32 GiB 云端执行，本机 16 GiB 不作为资格要求。

当阶段目标只是先判断 adapter 是否有效时，可以在 `prelaunch` 和 `launch` 同时显式传入
`--skip-merge`。该选项只跳过 BF16 merged 导出，不跳过 final adapter 保存和独立重载；
运行配置会记录 `merge_after_training=false`，报告中的 `merge.status` 必须为 `SKIPPED`。
它不能用于把未合并 adapter 冒充整模，也不能替代候选过门后的 true merged Q8 验证。

`--resume-adapter` 可从已保存 adapter 继续创建新的正式 run；如需恢复优化器状态，
同时传入对应的 `--resume-state`。恢复不会覆盖旧 run。

## 本机验证

```powershell
& 'D:\APP\conda\envs\llm\python.exe' -m pytest -q benchmark/tests
```

本次实现的 dry-run 不会触碰权重；真实训练、AutoDL 连接、模型下载和文学盲评均不
在本地验证范围内。

## LoRA GGUF 评测前门禁

HF adapter 转为 llama.cpp LoRA GGUF 时，Qwen3.5 必须使用
`convert_lora_to_gguf.py --no-lazy`。默认 lazy 转换曾在本项目产生可加载但含
`Inf` 的 adapter，使完整 dev 结果失效。转换后必须运行
`benchmark/independent_eval/validate_gguf_finite.py`；只有退出码 `0` 且
`status=PASS` 的 GGUF 才能进入 checkpoint 对比。原始 HF adapter 的有限值扫描不能
替代转换后扫描，llama-server 成功加载也不能替代该门禁。Windows 完整命令见
`windows.md` §8。
