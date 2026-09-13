# 正式 SFT Runner 工程实现报告

日期：2026-09-13  
执行角色：GPT5.6 Luna  
范围：SparkPen 正式多样本 BitsAndBytes INT8 LoRA SFT 入口建设；未下载模型、未连接 AutoDL、未执行训练。

## 2026-09-13 终验更正

本报告早期段落中的“32 条 W200”“使用 `length_smoke`”是 runner 初版 dry-run 记录，不能作为当前开机输入。当前唯一预启动训练输入是 W200 v2 冻结物：27 条候选、27 条委任，状态 `candidate_frozen_not_accepted`，文件及哈希以 `.tmp/w200-v3-prelaunch-20260913/w200_train_20260912_candidate_manifest_v2.json` 为准。AutoDL 编排器已切换到 v2，并自动合并独立 8 条 dev + 8 条 blind 评测。

当前终验事实：本机使用 `unsloth` 解释器运行不依赖 SparkArc 服务的相关测试为 `71 passed`；bash 语法、Python 编译、v2 冻结门禁和入口 dry-run 均通过。全量测试在该环境仍因既有 SparkArc 导入路径缺少 `fastapi` 而无法收集一项，不能复述早期“86 passed, 16 skipped”为本机当前结果。上述差异不改变正式 runner 的训练逻辑，但开机时仍由 M0 检查实际 Linux 依赖。

## 架构核验

仓库原有 `sft-data-gen/p3_training_smoke.py` 只提供固定烟雾样本/单样本资格路径：
一次 probe 更新、adapter 保存、独立重载生成和合并导出。它没有正式 JSONL 多样本
循环、显式 steps/seed、checkpoint 状态、基线与 SFT 双阶段评测或 dry-run/execute
闸门，因此不能作为正式训练 runner。

新增 `sft-data-gen/formal_sft_runner.py`。它通过 Python 导入复用 p3 的模型加载、
LoRA 注入、`final_only_v1` 标签器、数据审计和生命周期子进程；正式 runner 自己只
负责冻结数据闭合校验、一次完整 tokenization 后的缓存、逐样本多步训练、checkpoint
与优化器状态、同一模型加载中的 base/SFT 原始评测生成以及运行证据。

为使 LoRA 初始化可复现实验 seed，p3 的 `inject_lora` 增加了可选 `seed` 参数，旧
入口默认值仍为 `3407`，不改变历史调用行为。

## 硬边界

- 正式入口固定 `final_only_v1`；data 与 commissions 的 ID 必须一一闭合。
- 完整模板 tokenization 每条训练样本调用一次共享标签器；超过 `max_seq_length`、
  mask 泄漏、assistant target 为空或 EOS 未监督都会 fail closed。
- 训练配置显式记录 data、commissions、model、eval、run dir、max sequence length、
  steps、seed、learning rate、checkpoint interval、dtype、optimizer 和 offload 状态。
- 仅接受单 CUDA 设备、模型参数和可训练参数均在 CUDA；smart gradient offload 被拒绝。
- 输出不写 `workspace/accepted/`，评测不产生文学 judge。
- `launch` 没有 `--execute` 时仍执行 dry-run；真实模型加载只能由显式 `--execute` 触发。

## 入口与产物

- `sft-data-gen/prelaunch_sft.sh`：调用 `prelaunch`，只做路径、数据、commission、
  模型清单和确定性审计，输出 `dry_run.json`。
- `sft-data-gen/launch_sft.sh`：调用 `launch`；默认仍是 dry-run，显式追加 `--execute`
  才进入真实训练。
- `sft-data-gen/formal_sft_runner_guide.zh-CN.md`：AutoDL 命令、缓存边界和产物说明。
- `benchmark/tests/test_formal_sft_runner.py`：无 GPU 单元测试。

真实执行 run 目录包含环境、tokenization manifest、每步 loss/梯度/显存/吞吐、adapter、
合并模型、恢复状态、`baseline_generations.jsonl`、`sft_generations.jsonl` 和 hash。

## 验证事实

使用本地 `.tmp/w200-v3-assembled/w200_train_20260912.jsonl`（32 条）及对应
`w200_train_20260912_commissions.jsonl` 做 dry-run，数据审计为 `PASS`，模型清单识别
为 `qwen3_5`，独立 `benchmark/tasks/length_smoke.jsonl` 24 条评测任务项目级不重叠，
且报告记录 `model_load_performed=false`。

使用 `D:\APP\conda\envs\llm\python.exe` 执行 benchmark 测试：

```text
86 passed, 16 skipped, 2 warnings
```

使用 `D:\APP\conda\envs\unsloth\python.exe` 只加载本地 tokenizer（未加载模型权重）
执行新 runner 的真实 tokenization：32/32 `PASS`，32 次调用，完整序列
`8114–13434` tokens，失败项为 0。

本轮没有真实 CUDA 训练结果；Linux/AutoDL 的依赖、显存和实际首 batch 仍须在用户
明确开机后按 `research/autodl-first-start-package-20260911.md` 做一次 M0，再在同一
开机周期执行正式基线和 SFT。

## 待 Astra 判断

- 当前 W200 32 条仍是机器通过候选，`accepted=0`；是否把它作为本轮正式 SFT 输入
  由研究负责人依现有数据门决定，runner 不自动放行。
- 当前 `benchmark/tasks/length_smoke.jsonl` 与训练项目不重叠且可作为协议 smoke，
  但不能替代已冻结的独立 `dev/blind` 正式效果集；正式开机前应传入负责人冻结的
  dev/blind JSONL。
