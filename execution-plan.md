# SparkPen 结果优先执行总计划

> 当前版本：2026-09-14。本文是现阶段任务顺序和分支决策的唯一入口；动态事实见
> `HANDOFF.md`，命令级操作见 `workflows.md`。历史 200/600/1200、来源三臂、三种子、
> DPO/RL 和 27B 方案仍是研究资产，但不再是首个有效结果之前的前置条件。

## 1. 现在要证明什么

当前只追求一个 30% 级跃迁：在同一 Qwopus3.5-9B-v3 基座、同一 SparkArc harness、
同一冻结 dev 和同一推理预算下，得到一个比未训练基座更有用的 SparkPen 候选。

“更有用”必须同时包含：

- SparkArc 专属 ARC/Markdown 与单 `story_unit` 协议不退化；
- 能自然结束，不靠触及 `max_new_tokens` 停止；
- 当前单元篇幅更接近目标，不以重复和注水换长度；
- 隐藏模型身份后，文学质量至少没有明确净退化；
- adapter、merged 和最终 GGUF 都是真实、有限、可复现的产物。

早期不追求出版级文稿、完整论文置信度或一次解决所有能力。候选出现后，再做 5% 级的
精修、复现与统计。

## 2. 不可改变的边界

1. 一次正文任务只输出一个 `story_unit`；项目级短/中/长、单元 `target_chars` 和
   `max_new_tokens` 始终分开。
2. 冻结 blind 不用于选模型、补数据、调阈值或诊断 checkpoint。
3. 数据泄漏、真实 parser、工具/回执、mask、EOS、截断、非有限值、假 merged 和产物
   身份是低成本灾难门，任何阶段都不能跳过。
4. 文学 Agent 决定具体写法；Luna 不按个人审美改稿，Astra 不再逐篇做出版级审稿。
5. baseline 在模型、模板、后端、任务和解码参数不变时本地冻结一次；付费云端不重复。
6. 每轮最多改变一个主要变量。失败保留原 run，不用增加 step 赌反弹。

## 3. 当前事实

| 证据 | 当前结论 | 下一步影响 |
|---|---|---|
| 27 条 INT8 LoRA，2 epoch/56 steps | 训练、adapter 保存与重载闭环通过 | 不需要重跑首轮训练 |
| baseline dev | `usable=1/8`、自然完成 `7/8`、长度命中 `4/8` | 已冻结，本地复用 |
| 旧 LoRA GGUF final dev | 严格 ARC `4/4`，但 `usable=2/8`、自然完成 `5/8`、触顶 `3/8` | 已被部署路径混杂，不作为最终产品门 |
| true merged Q8_0 dev | hard pass `6/8`、ARC `2/4`、自然完成 `7/8`、长度 `4/8`、usable `2/8` | 协议阳性，但产品门未过；进入 B1 |
| step-28 dev | 7/8 触顶并循环 | 淘汰，不再投入 |
| lazy LoRA GGUF | 36 个 `Inf` | 作废；所有转换强制 `--no-lazy` |
| 历史 INT8 merge | 356 INT8 + 356 UINT8 tensor，保留量化配置 | 假 merged；不能当整模 |
| 首轮云端峰值 | allocated 25.415 GiB，reserved 30.672/32.760 GiB | 正式 batch 默认 1 |

详细证据见 `research/first-sft-dev-evaluation-20260914.md` 与
`research/first-true-merged-q8-evaluation-20260914.md`。部署归因已完成，当前阶段是
**B1 第二轮单错误桶小 SFT 数据准备**。

## 4. 当前关键路径

### A1：本地 HF adapter 两题哨兵

**状态：2026-09-14 已通过。**有效 run：
`D:\unsloth-workspace\runs\adapter-diagnostic-20260914-160749`。循环题 2,446 token、
正对照 1,125 token，均自然 EOS；决定为 `PROCEED_CLOUD_MERGE`。当前进入 A2。

目的：在免费本地环境先判断问号循环是否已存在于 HF INT8 + final adapter。这里不评判
完整文学质量。

固定输入：

- 模型：`D:\unsloth-workspace\models\qwopus-v3`；
- adapter：`D:\unsloth-workspace\runs\autodl-20260914-train-only-b1\adapter-final`；
- 任务：冻结 dev，不读取 blind；
- 后端：HF Transformers + BitsAndBytes INT8，BF16 compute，greedy；
- 评测总窗口：65,536 token。

顺序：

1. `dev_real_07_l1800` 已知循环题，最多生成 3,072 token；该预算必须覆盖同题 baseline
   的 1,904-token 自然完成量，禁止恢复已证明会制造假阳性的 1,024-token 上限；
2. 只有它自然 EOS，才运行 `dev_real_01_l1200` 正对照，最多生成 3,072 token；
3. 保存逐题原始输出、`eval_report.json`、显存和 adapter/模型指纹。

分支：

| 结果 | 决定 | 禁止的浪费 |
|---|---|---|
| 任一题在 3,072-token 有效预算下触顶或没有可靠 EOS | `STOP_TRAINING_PATH_REPRODUCED` / `STOP_POSITIVE_CONTROL_FAILED` | 不开云、不 merge、不传 10GB 整模 |
| 两题都自然 EOS | `PROCEED_CLOUD_MERGE` | 只允许部署归因，不重训 |
| OOM/环境错误 | 先修本地评测入口或释放显存后重试一次 | 不把基础设施失败写成模型失败 |

执行入口：

```powershell
& .\benchmark\independent_eval\diagnose_hf_adapter.ps1
& .\benchmark\independent_eval\diagnose_hf_adapter.ps1 -Execute
```

第一条只展示计划；第二条才加载模型。输出默认写到
`D:\unsloth-workspace\runs\adapter-diagnostic-<时间戳>`。

### A2：有条件的 AutoDL BF16 merge 与 Q8_0

**状态：2026-09-14 已完成。**BF16 merge 与 Q8_0 转换完成；首次导出暴露 Qwen3.5 MTP
缺失，源头保留与 integrity v2 门已修复。

只有 A1 产生 `02-positive-control-decision.json` 且状态为 `PROCEED_CLOUD_MERGE` 时执行。
云端必须使用相同模型和 adapter；入口会比对指纹。

动作：

1. 用 BF16 基座加载 adapter 并 merge；
2. `export_gate` 拒绝量化配置、INT8/UINT8 tensor 和非有限值；
3. 直接 `convert_hf_to_gguf.py --outtype q8_0 --no-lazy`；
4. 扫描最终 Q8_0 GGUF 浮点 storage；
5. 同步 Q8、merge/finite 报告、决定文件与 SHA256 后关机。

不运行 baseline、不重训、不读取 blind、不先生成额外 BF16 GGUF。命令见 `workflows.md`。

### A3：本地 true merged Q8_0 评测

**状态：2026-09-14 已完成。**两题自然 EOS 后完成 8 题 dev；hard pass `6/8`、ARC
`2/4`、自然完成 `7/8`、长度命中 `4/8`、usable `2/8`。未过第一产品价值门。

下载后仍按 fail-fast：

1. 先跑 A1 同两题；
2. 任一题复现循环、乱码、非有限输出或载入错误，停止完整集，归因到 merge/Q8/runtime；
3. 两题通过后才跑完整 8 条 dev；
4. 用冻结 baseline 做确定性比较，再做四对分层隐藏身份文学快评。

需要报告：严格格式、自然结束、触顶、目标长度 +/-30%、严重重复、usable、逐模式失败和
推理 wall time/显存。不能用一个总分掩盖关键维度下降。

### A4：归因决定

| 观察 | 归因 | 下一步 |
|---|---|---|
| HF adapter 已失败 | 训练/数据配方问题 | 跳过 A2/A3，进入 B1 |
| HF 通过，true merged Q8 失败 | merge/量化/runtime 问题 | 修部署链；不重训 |
| HF 与 true merged 都通过，旧 LoRA GGUF 失败 | 独立 LoRA GGUF 路径问题 | 淘汰旧转换路径 |
| true merged 完整 dev 达到价值门 | 首个候选成立 | 进入 C1 扩证据 |
| true merged 完整 dev 仍未过门 | 训练收益不足 | 进入 B1 |

## 5. 第二轮小 SFT：只有 A4 指向训练问题才启用

### B1：只选一个最大错误桶

**状态：原 B1 冻结包已就绪。**第二轮只处理“篇幅/停止稳定性（含复读）”，保留协议
replay；4,800+ 扩展不作为本轮先决条件。

按影响优先级选择：

1. 循环/无法 EOS；
2. 严重欠写与长度不可控；
3. ARC/Markdown 或单元边界；
4. 上下文事实/限知；
5. 文学可用性。

首轮已证明 ARC 可以学习，所以第二轮通常优先修终止与长度，同时保留足够协议 replay。
不能同时改数据配方、rank、学习率、epoch 和模板。

### B2：最小数据包

默认只准备 24--48 条定向样本，加首轮中无争议的协议 replay；精确数量由完整 token
预算而不是文件数决定。数据 Agent 批量生产，机器硬门全量运行，Astra 只检查：

- 每个模式/长度桶的分层样本；
- 全部确定性异常；
- 随机 10% 文学样本，至少 4 条；
- 是否出现跨样本共性崩坏。

轻微措辞、节奏或审美争议只记 `literary_flags`。格式错、泄漏、伪回执、明确事实冲突、
多单元、严重欠写/重复才隔离。单篇失败不停止独立项目；同一硬错误连续出现或随机抽样
显示系统性质量崩坏才停批修一次提示。

### B3：训练前廉价门

**状态：2026-09-15 再次复核通过。**B1 冻结包 32/32 data audit 与真实
tokenizer/context preflight 为 PASS；完整序列最大 11,847 < 16,384。公开 dev 8 条
与训练项目零重叠，冻结哈希匹配，检查器不读取 blind。

以下全量通过才允许训练，通常只需数秒到数分钟：

- train/dev/blind 项目零重叠；
- 委任和数据 ID 一一闭合，正文计数来自真实函数；
- 真实 renderer/chat template 与冻结协议一致；
- 所有完整序列小于训练 `max_seq_length`，零静默截断；
- prompt 全 `-100`、assistant target 非空、EOS 受监督；
- 数据、配置、模型和 adapter manifest/hash 完整。

文学出版级全审、360 对语义校准、三种子和完整来源消融不属于 B3。

### B4：单个候选 run

**状态：2026-09-15 已完成并通过机器产品门。**训练、final adapter 保存和独立重载均
`PASS`。规范化 HF 评测为 ARC `4/4`、小说 `4/4`、自然结束 `7/8`、长度 `6/8`、
usable `6/8`；机器门通过，但 1 条 3,600 字符剧本题严重复读并触顶。

- 基座、LoRA rank/alpha 16、batch 1、标准 gradient checkpointing 与首轮保持；
- 先保持 `1e-4` 和相近训练 target token，除非错误分析明确指向过训；
- checkpoint 只保留一个中点和 final；
- 训练中监控 loss/梯度有限、有效 label、峰值显存和吞吐；
- final adapter 必须独立重载后跑 8 题公开 dev；中点仅在 final 失败且需要判断过训时
  评测。8 题推理本身是本轮低成本决策证据，不再为了两题 fail-fast 重复加载一次模型。

这是一轮纠错候选，不是严格数据成分消融。先判断能否得到有用模型，再支付消融成本。

### B5：匹配后端部署验证（当前节点）

1. 下次 AutoDL 仅加载已同步的 B1 final adapter 与同一基座，做 BF16 true merge；
2. 强制通过 Qwen3.5 MTP 完整性门，直接转换 Q8_0 `--no-lazy`，再过有限值和真实
   llama.cpp 加载门；
3. 只同步 merged Q8、转换报告、模型指纹和必要日志；训练数据与 baseline 不重复上传运行；
4. 本地使用冻结 baseline/A3 的同一 llama.cpp、chat template、greedy 参数、任务集和
   生成预算跑 8 条 dev；
5. 同后端仍达到第一产品价值门，才进入 C1。若 ARC/usable 回退或复读扩大，先归因转换与
   停止稳定性，不扩到 80--200 条。

当前 HF 数字只能证明 adapter 候选具备部署验证资格。A3 使用 true merged Q8_0，B1 使用
HF INT8+adapter；匹配比较前不得将二者差异归因为训练数据改进。

### B4.1 长度目标解释（2026-09-15 结果优先决定）

- 产品只有三个节奏预设；训练使用的数值是连续长度条件的采样锚点，不得称为前端四档。
- 本轮原样训练冻结 B1 的 `1200/1800/2600/3600`，分布为 `4/8/10/10`。短目标仅
  4/32，不把撤除它当作训练前置工程；中长目标及短输出回归分开报告。
- 4,800 的序列估算不是新数据的实测 preflight，也不能据此预先推断 32GB OOM；
  只有本轮结果表明长端不足，才决定是否补更长训练样本及重新测窗口/显存。
- 模型不需要逐字符精确计数；主要学习目标是对长度条件产生单调响应、完成当前单元、自然
  EOS、不复读且不进入下一单元。
- `+/-30%` 仍用于冻结 baseline 的公平比较；同时报告 MAPE、过短/过长和长度响应曲线，
  不能用平均长度增长代替控制能力。
- `max_new_tokens` 是安全上限，禁止把触顶输出截短后当成成品。若产品未来确需硬字数，
  另开 Hansel/LDPE/LIFT/CAPEL 类分支，不在本轮同时改变生成协议。

研究和本地数据证据见 `research/length-control-decision-20260915.md`。

## 6. 第一产品价值门

8 题 dev 样本太小，只能作工程晋级门。首个候选至少满足：

| 指标 | 最低条件 |
|---|---:|
| 剧本严格 ARC | 4/4，不低于首轮 final |
| 自然结束 | 至少 7/8，不低于 baseline |
| 触及生成上限 | 至多 1/8 |
| 长度 +/-30% | 至少 4/8，不低于 baseline |
| usable | 至少 3/8，且高于 baseline 1/8 |
| 四对文学快评 | 无明确净退化；分歧单列 |
| L0 灾难门 | 全部通过 |

通过后的准确措辞是“首个可用候选，值得扩大证据”，不是“SparkPen 已被统计学证明”。
若只协议上升而终止/长度继续下降，仍不通过。

## 7. 候选通过后的扩证据路线

### C1：扩独立证据，而不是立刻扩模型

1. 将 dev 扩至能覆盖主要模式/长度/连续性错误桶的项目级独立集合；
2. 运行隐藏身份、长度匹配的成对人评；
3. 再做第二和第三训练 seed，估计方差；
4. 只对仍不确定的指标扩大样本，不机械补全所有题。

### C2：80--200 条定向扩产

只有小 SFT 方向一致时扩。按 dev 最大错误桶增量增加 40--80 条，机器全审、研究模型
抽样；两轮没有方向一致改善即停止该补数路线。

### C3：严格消融

候选有效后再构造等 target token、等步数、等超参的独立训练臂。优先级：

1. 协议 replay vs 协议 + 终止/长度；
2. harness-native 合成 vs 加通用文学；
3. 纯合成 vs 授权真人原文/真人结构蒸馏；
4. 最小安全 harness vs 完整 SparkArc harness 的 2x2。

step-28/final 只是学习曲线，不能冒充上述消融。

### C4：部署和论文证据

补 Q8_0 主部署、可选 Q4_K_M、吞吐/显存、失败样本、项目级 bootstrap 和人评一致性。
只有 2x2 交互效应有支持时才声称 `harness + model` 达到 1+1>2。

最终结果必须从冻结的机器评测与盲评汇总自动生成 README 可用的 SVG/PNG，不手工填写或
挑选数字。至少包含：

1. 原版 Qwen 与 SparkPen 在完整 SparkArc harness 下的协议、工具闭环、上下文遵循、
   长度/停止和端到端可用率分组对比，并同时标注样本量与项目级 95% 置信区间；
2. `模型 × harness` 2x2 的四格结果与交互效应，区分模型收益、harness 收益和二者协同收益；
3. 双方均完成协议与落盘后的文学成对盲评胜率，以及把格式、工具或落盘失败直接计负的
   end-to-end 胜率；
4. 目标字符数与实际字符数的响应曲线，以及截断、严重重复和跨 Story Unit 等主要失败率。

图表必须链接到机器可读结果、评测版本和生成命令。样本不足或后端不匹配的结果只能标为
pilot/diagnostic，不得作为仓库首页的最终效果主图。

## 8. DPO、RL 与 27B 的触发条件

这些阶段不是默认后续动作：

- SFT 已得到可用候选且两轮定向补数对同一残留缺陷饱和，才讨论偏好优化；
- 只有合法候选之间存在稳定偏好，才构造 on-policy DPO 对；
- RL 需要独立评委校准、reward 反投机题、回退模型和明确的 SFT/DPO 未解问题；
- 9B Q8_0 的产品价值通过后才迁移 27B；adapter 不跨尺寸复用。

详细研究边界见 `research/literary-multitask-and-semantic-reward.md` 与
`research/human-grounded-vs-synthetic-literary-data.md`。

## 9. 云端效率规则

1. 开机前冻结输入、命令、预期输出、停止条件和同步清单。
2. baseline、数据审计、tokenizer/mask 和脚本 dry-run 在本地完成。
3. 云端环境检查限时；不影响当前训练的可选依赖失败后立即回退。
4. GPU 训练以真实峰值和 tokens/s 逐级试探；首轮 reserved 已接近物理上限，batch 1
   是当前正式默认，不因“控制台只显示约 25GB”擅自改 batch 2。
5. 训练/merge 完成后立即做紧邻产物的廉价门、同步所需产物并关机。
6. 不在计费实例上等文学审阅、临时设计实验、重复 baseline 或下载非当前所需的 27B。
7. 当前 9B 不扩容：32GB 已完整跑通，峰值 allocated/reserved 为
   `25.415/30.672 GiB`。27B INT8/FP8 LoRA 才重新申请算力，最低 48GB、较长上下文实际
   优先 64GB；该未来路线不阻塞当前 B1。
8. B1 实测 HF 单线程 8 题生成耗时 71.2 分钟、整个评测进程 72.7 分钟，仅 5.71
   completion tokens/s，约占远端总墙钟 84%。后续云端只做训练、BF16 merge、Q8 转换和
   紧邻加载门；完整 dev 使用同步后的 Q8 在本地 llama.cpp 运行，除非并发 A/B 已证明
   云端整轮评测能在预注册时间预算内完成。

Flash Linear Attention/causal-conv1d 只做一次限时 A/B：同一样本、同配置，比较 wall
time、tokens/s、峰值和数值有限性。15 分钟内无法证明净提速就回退，不阻塞主 run。

## 10. 执行 Agent 决策表

| 观察 | 立即动作 | 是否停止整条主链 |
|---|---|---|
| blind 被读取、split 泄漏、mask/EOS 错、静默截断 | 隔离产物并报告 | 是 |
| NaN/Inf、零有效 label、假 merged、adapter 身份不符 | 停止当前 run，保留最小复现 | 是 |
| 单篇轻微文学问题 | 记录 flag，继续独立样本 | 否 |
| 单篇格式/事实硬失败 | 隔离该样本；按授权最多修订一次 | 否 |
| 同一硬错误跨样本重复 | 停批，修一个根因后小样复验 | 是，仅停止该批 |
| 可选加速依赖编译失败 | 回退已验证路径 | 否 |
| HF 循环哨兵触顶 | 写决定文件，不开云 | 是，转 B1 |
| 两道 HF 哨兵自然 EOS | 进入 A2 | 否 |
| Q8 两题失败 | 保存部署证据，不跑 8 题 | 是，修部署链 |
| 低影响文档/统计缺口 | 登记 backlog | 否 |
| 需要新付费资源、扩大配额、触碰 blind、DPO/RL/27B | 提交证据与明确问题 | 等负责人授权 |

## 11. 每个节点的最小交接

执行者只需提交：

```text
当前节点：B5（后续按 C1/C2/C3...）
输入身份：模型、adapter、数据、任务和配置指纹
实际执行：命令、wall time、GPU/内存峰值
硬门结果：逐项 PASS/FAIL/NOT_RUN
关键指标：只列能改变决定的数字
决定：进入哪个已预注册分支
保留产物：路径与 hash
待决问题：只有越权或方案分叉的问题
```

不要为了状态完整而重述全部历史。重要成功、失败、研究门或路线转折同步追加到
`research/learning-log.md`。
