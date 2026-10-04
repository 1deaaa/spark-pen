# 96 条中期 SFT 同后端验收报告

日期：2026-09-16  
审查角色：Astra  
实验身份：`sparkpen-r2-r3-b1-96-20260916-official`

> 身份更正（2026-10-03）：本文历史表格中的“旧 B1 true-merged Q8”是
> `D:/unsloth-workspace/runs/true-merged-q8-eval-20260914/`，对应首轮 27 条 A3，
> 不是 2026-09-15 的 32 条 B1。原始分数与路径不改；涉及 B1 的比较必须以
> `artifacts/b1-20260915-unattended/output/` 为准。本文的 96 条结论不因此自动改变。
> 下文“稳定”仅限该冻结八题的格式表现，不代表跨采样稳定；步骤选择是历史决定，
> 当前执行入口以 `execution-plan.md` §0 的 M0/M1 为准。

## 1. 决策结论

本轮证明了一个明确但有限的结果：96 条 `final_only_v1` SFT 能让 Qwopus3.5-9B-v3
稳定遵循 SparkArc 的专有输出协议，却没有得到可晋级的整体产品候选。在冻结的 8 条公开
dev 上，原版基座的严格格式通过率为 `3/8`，本轮 final 为 `8/8`；其中 ARC 从 `0/4`
提升到 `4/4`。这个变化与训练监督的专有格式直接对应，足以支持“协议学习有效”。

长度与停止行为同时回退。final 仅 `2/8` 命中目标字符数的 +/-30%，`2/8` 触及
12,288 completion-token 上限；两个 3,600 字符任务分别生成 11,970 和 14,074 个正文
字符，并出现 `0.9532` 与 `0.8522` 的 n-gram 重复率。Astra 阅读确认这两题不是合理的
长篇扩展，而是机械循环。中间的 1,800/2,600 字符任务则普遍过短。

因此，96 条 final 未通过第一产品价值门。当前冻结正式扩产、DPO/RL、27B 迁移和“文学
能力提升”主张。下一步只评估已经存在的 `step-000096` checkpoint，以区分第二个 epoch
过训与数据/停止监督缺陷；在该归因完成前不再生成大批数据或支付新一轮训练费用。

## 2. 训练与产物闭环

| 项目 | 实际值 |
|---|---:|
| 基座 | `Jackrong/Qwopus3.5-9B-v3` |
| 训练方式 | BitsAndBytes INT8 基座、BF16 compute、LoRA |
| LoRA rank / alpha | 16 / 16 |
| 训练数据 | 96 条：R2 中长 48 + R3 中长 16 + B1 32 |
| 训练窗口 | 16,384 tokens |
| batch / gradient accumulation | 1 / 1 |
| epoch / step | 2 / 192 |
| learning rate | `1e-4` |
| 总训练 token | 1,971,344 |
| 训练本体耗时 | 1,626.637 秒 |
| runner 总耗时 | 1,797.156 秒 |
| 训练吞吐 | 1,211.914 total tokens/s |
| assistant target 吞吐 | 299.736 tokens/s |
| 峰值 allocated | 28,325,429,760 bytes（约 26.38 GiB） |
| 峰值 reserved | 33,179,041,792 bytes（约 30.90 GiB） |
| final adapter 独立重载 | PASS |

训练生成了 `step-000096` 和 final 两个 adapter。final adapter 重载后完成 32-token
有限输出，训练 runner 退出码为 0。所有数据、计划和产物身份沿用冻结 manifest；公开
dev 用于决策，blind 未被读取。

首次 BF16 true merge 在写第 4/10 个 safetensors shard 时因 `/root/autodl-tmp` 剩余
约 868 MiB 而失败。该失败发生在部署写盘，不改写训练成功的事实。核验旧产物已有本地
副本后，只清理三个精确的远端旧目录，释放约 30 GiB，再从本轮 final adapter 恢复部署。

恢复后的部署链全部通过：BF16 true merge 中量化 tensor 为 0、非有限值为 0；Q8_0
使用 `--no-lazy` 转换；GGUF 有限值、Qwen3.5 33 blocks、MTP 层和 llama.cpp `/health`
均为 PASS。Q8 SHA256 为：

```text
7fa56bc288c6e463c7cde961c04ab1a207dee8d931e173d6232914b887f80020
```

本机对远端 `SHA256SUMS` 的 36 个条目复算为 `36/36 MATCH`。随后远端执行
`shutdown -h now`，SSH 已拒绝连接；是否停止计费仍只能由 AutoDL 控制台确认。

## 3. 同后端评测设计

评测在本地 RTX 4070 Ti SUPER 上运行，使用 final 的 true-merged Q8_0、llama.cpp
build 10566、65,536 context、全 GPU layers、Flash Attention、Jinja 模板和 greedy
解码。固定参数为 `temperature=0`、`top_p=1`、`seed=20260913`，单题上限为 12,288
completion tokens。原版 baseline、A3（27 条）true-merged Q8_0 与本轮 final 使用相同的
公开 dev、解析器和后端，排除了上一阶段 HF INT8+adapter 与 llama.cpp Q8 混比的问题。

`hard_pass` 只表示协议/格式通过；`usable` 定义为
`hard_pass AND natural EOS AND Hit@30%`。报告不能用 `hard_pass` 代替完整产品质量。

## 4. 机器结果

| 指标 | 原版 Q8 baseline | A3（27 条）true-merged Q8 | 96 条 final Q8 |
|---|---:|---:|---:|
| hard pass | 3/8 | 6/8 | 8/8 |
| 严格 ARC | 0/4 | 2/4 | 4/4 |
| 长度 +/-30% | 4/8 | 4/8 | 2/8 |
| 触及生成上限 | 1/8 | 1/8 | 2/8 |
| usable | 1/8 | 2/8 | 2/8 |

逐题结果揭示了分段失稳，而不是整体向“更长”平移：

| 任务 | 模式 | 目标字符 | 实际字符 | 结束 | n-gram 重复率 |
|---|---|---:|---:|---|---:|
| `dev_real_01_l1200` | ARC | 1,200 | 1,104 | 自然 EOS | 0.0000 |
| `dev_real_01_l2600` | ARC | 2,600 | 1,447 | 自然 EOS | 0.0013 |
| `dev_real_02_l1800` | ARC | 1,800 | 1,021 | 自然 EOS | 0.0009 |
| `dev_real_02_l3600` | ARC | 3,600 | 11,970 | 触顶 | 0.9532 |
| `dev_real_06_l1200` | 小说 | 1,200 | 996 | 自然 EOS | 0.0000 |
| `dev_real_06_l2600` | 小说 | 2,600 | 1,739 | 自然 EOS | 0.0244 |
| `dev_real_07_l1800` | 小说 | 1,800 | 1,185 | 自然 EOS | 0.0015 |
| `dev_real_07_l3600` | 小说 | 3,600 | 14,074 | 触顶 | 0.8522 |

格式提升跨 ARC 与小说两种模式一致；长端失败也跨两种模式一致。后者降低了“单个题目偶然
异常”的可信度，但 8 题 dev 仍太小，不能给出稳定的总体发生率或统计显著性结论。

## 5. Astra 文学抽样

评审在揭示模型身份前阅读了与 A3（27 条）配对的 ARC 1,200、1,800、3,600 和小说 1,200、
2,600、3,600 样本。96 条 final 在两个 1,200 档有局部改善：结构完整、场景更聚焦，
未因协议学习明显损害可读性。ARC 1,800 两边都偏模板化，本轮没有明确文学优势。

小说 2,600 的本轮输出出现重复台词、不必要的角色扩展和说明书式解释，弱于 A3。
ARC 3,600 反复循环同三段“测量夹角”；小说 3,600 将同一组“刻痕—铁门—回廊”循环
约 28 次。两个样本的失败同时破坏逻辑推进、节奏、人物行动和自然终止，不能解释为“篇幅
更充分”。

文学判定为：短档局部持平或略有改善，中长档没有一致收益，最长档明确退化。当前证据不
支持“通用文学能力提升”，也不支持把 final 发布为可用的长文本 Scriptwriter 模型。

## 6. 竞争解释与最小诊断

当前证据支持训练导致行为变化，但还不能确定是哪一部分训练设计造成长端循环。优先级如下：

1. **第二个 epoch 过训。** `step-000096` 恰好对应 1 epoch，已经存在且无需重新训练；若它
   在两个 3,600 题上自然结束，final 的主要问题可归到 96→192 steps。
2. **条件与正文分布不一致。** 训练中的 3,600/4,800 条件若经常配较短正文，模型可能学到
   错误的长条件状态切换，而非稳定的长度响应。
3. **EOS/停止监督不足。** `final_only_v1` 虽监督 EOS，但长样本的单元收束形态可能不够
   一致；更长的最大生成预算只会暴露循环，不会修复它。
4. **量化或部署路径。** 该解释目前较弱：true merge、finite、MTP、health 均通过，且短中
   档能稳定解析；仍需用同后端的 step-96 诊断彻底排除。

下一实验先改变 checkpoint：用 step-96 跑两个 3,600 故障题，再跑一个 1,200 正对照。
该诊断已完成，其中 `dev_real_02_l3600` 在 3,072 tokens 触顶并机械循环，
`dev_real_07_l3600` 自然 EOS，1,200 正对照自然 EOS但只有 675 字符。一个长题仍失败，
所以 step-96 不具备直接部署资格。HF/3,072 与 final Q8/12,288 并非严格同后端对照，不能
据此证明第二 epoch 是主因；当前转向只读审计训练数据的长条件、真实正文长度、EOS 监督和
结束形态，再选择一个主要修正变量。不先扩大数据、不进入 RL，也不读取 blind。

## 7. 证据位置

- 官方训练与部署产物：`artifacts/r2-r3-b1-96-20260916-official/`
- 完整 dev：`D:\unsloth-workspace\runs\sparkpen-96-q8-eval-20260916\full-dev`
- 对原版比较：`D:\unsloth-workspace\runs\sparkpen-96-q8-eval-20260916\compare-vs-baseline`
- 对 A3 比较（目录名保留历史 b1）：`D:\unsloth-workspace\runs\sparkpen-96-q8-eval-20260916\compare-vs-b1-q8`
- 隐藏身份评审包：`D:\unsloth-workspace\runs\sparkpen-96-q8-eval-20260916\paired-vs-b1-q8`
