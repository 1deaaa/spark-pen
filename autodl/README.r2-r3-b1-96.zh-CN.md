# R2+R3+B1 96 条中期 SFT 开机包

本开机包只服务于 96 条中期 SFT 工程准备。候选仍保持
`candidate_not_accepted`，不代表文学验收、正式产品放行或通用文学能力提升。

## 冻结口径

- SFT：R2 中长 48 条 + R3 中长 16 条 + B1 32 条，共 96 条。
- R2 的 16 条短控制只作隔离诊断，不进入 SFT；12 条独立 RuntimeCapture 只作闭环证据，`sft_rows=0`。
- 训练窗口：16,384 token；组合 preflight 最大完整序列 12,954 token。
- 训练配方：INT8 基座、BF16 compute、LoRA rank/alpha 16、batch 1、标准 gradient checkpointing、无 CPU/smart offload、`1e-4`、`final_only_v1`。
- formal runner 每个 step 都执行一次 optimizer update，没有 gradient accumulation；因此 96 条 × 2 epoch = 192 个 optimizer steps。
- checkpoint：`step-000096` 作为一轮后的中点诊断，`checkpoints/adapter` 为 final；默认只评 final，中点只在 final 失败时用于诊断。

这与 B1 的 32 条 / 64 steps / 2 epoch / batch 1 保持同一“每个样本两次遍历”的比较口径，同时保留 B1 的模型、学习率、seed、窗口和量化计算路径。不能把 192 steps 误读为 gradient accumulation 后的 192 次 batch。

## 上传文件清单

把仓库放在 AutoDL 的 `/root/spark-pen`，并保留以下冻结目录和文件；模型仍使用数据盘已有的 `/root/autodl-tmp/unsloth/models/qwopus-v3`：

```text
.tmp/r2-380-production/final/combined-108-20260915/
  r2_r3_b1_real_capture_108_candidate_manifest.json
  r2_r3_b1_20260915_96.jsonl
  r2_r3_b1_20260915_96_commissions.jsonl
  r2_r3_b1_20260915_96_data_audit.jsonl
  r2_r3_b1_20260915_96_context_preflight.json
  source_map.jsonl
  cross_batch_dedup.json
  cross_batch_project_leakage.json

autodl/check_r2_r3_b1_96_freeze.py
autodl/run_r2_r3_b1_96_once.sh
sft-data-gen/formal_sft_runner.py
```

若使用完整仓库同步，除上述冻结文件外不需要把 blind 文件传入 runner。冻结门只读取上述输入，不读取 dev/blind、不读取 RuntimeCapture 原文件、不写 `workspace/accepted/`。

冻结 SHA256：

| 文件 | SHA256 |
| --- | --- |
| manifest | `ee43056b12ab146b446658c3f6b6215ca1ce918ce658de7b921bbbee5225551e` |
| 96 条 JSONL | `e4f8e4f48cc6c0d9c1f0b07b27b635118fca75af6c585716a92612b756bbaea8` |
| commissions | `f012073194813fa7631e612659ba5dcc7f80c66e4281db0935d91576bf810ce6` |
| data audit | `c38f78d031caa2f086f1219672b98ed4b49d236c34773f505a5c467317cbaf28` |
| context preflight | `443340f51fb703a6f531412eff0d6696c68743b28599a800775770c81f591526` |
| source map | `123a7553088599905db547a35e900654a4dc5a7b7b62121b62aaa6bf43436ed0` |
| cross-batch dedup | `c5e356dddb8eecf3fc849e0e9c792c33f492e05e8d2402a5df993c6d137ce919` |
| project leakage | `87d5600b1eb90799420156acbc4b4c26975bd20bba139bd4843ec8131ede71c9` |

## 开机后唯一两条命令

在 `/root/spark-pen` 执行：

```bash
bash autodl/run_r2_r3_b1_96_once.sh --dry-run
bash autodl/run_r2_r3_b1_96_once.sh --execute
```

第一条只做冻结 hash、数据闭合、审计/preflight、去重/泄漏和策略门，并打印完整训练命令；它不加载模型。第二条必须在第一条退出码为 0 后执行，且只接受全新的输出目录。模型、冻结输入或输出目录异常时会在训练前退出。

默认输出为：

```text
/root/autodl-tmp/unsloth/outputs/sparkpen-r2-r3-b1-96-<时间戳>/
```

重点产物：`96-freeze-gate.json`、`prelaunch/dry_run.json`、`sft/training_report.json`、`sft/reload_report.json`、`sft/logs/`、`sft/checkpoints/step-000096/` 和 `sft/checkpoints/adapter/`。训练异常时保留已经写出的日志和 checkpoint，runner 返回非零退出码；脚本不会删除失败目录、覆盖旧目录或调用 `shutdown`。

## 云端与本地边界

本 runner 不跑 baseline、不跑 8 条 dev、不读 blind，也不执行 BF16 merge/Q8。训练结束只做 final adapter 的独立重载和一个有限 HF 哨兵（32 个新 token），同时记录训练峰值 allocated/reserved 显存。这样不会重复 B1 已证明代价很高的云端 8 题 HF 全量评测。

训练门通过后有两个明确分支：

1. 结果优先分支：同步 final adapter、`step-000096`、`training_report.json`、`reload_report.json`、`96-freeze-gate.json` 和日志，然后人工停止 AutoDL；完整 8 题留到本地匹配的 llama.cpp Q8 后端。
2. 部署归因分支：只有负责人另行发放本地正对照决定，才调用既有 `autodl/diagnose_adapter_once.sh` 做 BF16 true merge、Q8_0 `--no-lazy`、finite 和 llama.cpp `/health` 加载门。该分支仍不跑 baseline/dev/blind；同步 Q8 和报告后由人工关机，不能把 runner 的训练通过等同于部署通过。

基于 B1 训练本体 587 秒、96 条冻结输入总计约 985,672 个完整模板 token（B1 约 311,996），192 步训练本体预计约 25–40 分钟；加上模型加载、tokenization、保存和独立重载，AutoDL 墙钟建议按约 35–55 分钟预留。该区间是资源规划，不是训练结果承诺，实际峰值和耗时以 `training_report.json` 为准。
