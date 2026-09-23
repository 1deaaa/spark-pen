# SparkPen 后训练探索学习日志

> 记录范围：2026-08-22—2026-09-23。本文是研究与学习记录，不是 SSH、轮询、部署交接或完整运行报告。每个节点只保留能够改变实验决策的假设、变量、证据、归因边界和经验。
>
> 原始运行流水仍保存在 [`raw/learning-log-pre-rewrite-20260923.md`](raw/learning-log-pre-rewrite-20260923.md)，用于追溯命令、路径和完整过程；具体实验报告位于同目录的专题 Markdown。后续只有在研究判断、实验解释或路线发生变化时才追加本文件。

## 研究阶段索引

| 阶段 | 核心问题 | 当前结论 |
|---|---|---|
| 2026-08-22—09-10 | SparkArc 的真实 harness 是否能成为模型训练目标，应该训练什么粒度 | 训练单位是一个 `story_unit`；真实上下文、工具协议和 ARC/小说解析优先于自定义格式；中长单元为主、短单元作停止护栏 |
| P2/P3 | 数据是否能真实装配，9B INT8 LoRA 是否具备训练资格 | 数据装配和 8K 级序列资格通过；这只证明工程可行，不证明文学收益 |
| 首轮 27 条 SFT | 小规模 SFT 能否取得可归因净收益 | ARC 协议明显改善，但自然终止、长度和整体可用性没有形成净收益；历史 merge 假阳性被排除 |
| B1、B8、B9 | 数据规模、训练强度和学习率是否是主要瓶颈 | 96 条候选的 final 学会格式却长端循环；半程 checkpoint 更弱；继续只调步数/学习率的信息增益低 |
| B10、B11 | 短终止锚点或 EOS 加权能否修复长端停止 | 短尾锚点不足以修复长端；EOS×16 在不同事件容量上分别欠写或循环，路线淘汰 |
| 当前 | 失败来自训练、解码、题目容量，还是完整上下文与当前单元契约冲突 | 已转向同一 adapter 的 context A/B 投影诊断；暂停新训练、DPO/RL、扩数据和 27B |

## 研究对象与证据纪律

SparkPen 的目标不是让模型一次生成整部小说或整本剧本，而是让一个通用模型在 SparkArc Scriptwriter harness 中可靠完成一次 `story_unit`：读取项目上下文，理解当前单元职责，按小说或 ARC 协议创作，必要时调用工具落盘，并返回真实保存结果。完整作品由多轮状态推进：

```text
项目（完整小说或剧本）
  -> story_group（小说=分卷；剧本=剧幕）
    -> story_unit（小说=章节；剧本=场景）
```

因此，格式通过、自然 EOS、长度命中、反重复、单元边界和文学可用性是不同指标。任何一个指标的提升都不能替代其他指标。研究证据按以下优先级解释：

1. 原始生成正文、真实 parser、真实 tokenizer/mask、训练报告和可重载产物；
2. 冻结数据、独立 dev/blind 划分和同题同后端对照；
3. 机器指标与人工/盲评；
4. 运行日志、命令和平台状态只作为复现材料，不作为研究结论。

后续节点采用统一结构：**研究问题/假设 → 实验变量与对照 → 关键证据 → 结果 → 归因边界 → 决策与停止条件 → 证据文件**。普通命令成功、SSH 端口、轮询、同步、关机和重复哈希不单独写入本日志。

## 2026-08-22—2026-09-10：从产品边界到真实协议

### 问题与假设

要验证的不是“模型能否写出一段漂亮文字”，而是“后训练是否让 9B 模型学会 SparkArc 的上下文优先级、工具闭环、ARC/小说格式和单元边界，同时不破坏通用创作能力”。若训练数据脱离真实 harness，格式收益可能只是记忆模板，不能迁移到实际 Agent。

### 主要变量与路线决策

- 输入必须由真实 `scriptwriter` context build 渲染：system/user、项目上下文、PreWrite、工具 reference、`tool_rules`、StoryMemory、解析器和正文计数使用同一真相源。
- 文学 Agent 只负责内容；`actual` 字数、validator、保存回执、provenance 和 judge 结果由机器装配或审计，禁止作者模型自报。
- 数据生产采用“委任/oracle → 文学创作 → 机器装配 → 零信任审计”四段式。
- 9B 训练主线为 HF Transformers + BitsAndBytes INT8 基座、BF16 计算、LoRA；GGUF Q8/Q4 只承担部署回归，不能把推理量化称为训练精度。
- 当前长度主线为可见正文约 1,800–4,000 字符；600/800 只作停止护栏，5,000–8,000 作为后续压力测试，不把一次 completion 当完整作品。

### 关键证据与结果

- 早期数据出现正文塌陷、`actual` 虚报、target 倒填、评审空转和伪保存回执。四段式管线和独立审计由此产生。
- Benchmark 从正则格式检查扩展为真实上下文、三模态 prompt、工具 reference/rules/schema、PreWrite→建章→保存、物理文件、StoryMemory 和生命周期审计。
- 真实运行态 P1 通过：Director 与 Auto-Write 能走 PreWrite、建章、保存、物理文件和 StoryMemory；失败后的合法重试也被覆盖。

### 归因边界与学习

此阶段证明了训练目标和数据协议可以被工程化，尚未证明模型能力收益。最大的早期浪费是分别完善作者提示、上下文、装配、mask、工具协议和审计，直到后期才用同一条样本贯穿闭环。可迁移规则是：任何新后训练项目先用 2–4 条样本完成“真实 prompt → teacher → 装配 → mask → 单步训练 → 保存/重载 → 同题评测”的纵向闭环，再横向扩产。

证据：[`research/README.md`](README.md)、[`research/length-benchmark.md`](length-benchmark.md)、[`research/medium-long-decision-20260910.md`](medium-long-decision-20260910.md)、[`research/production-efficiency-retrospective-20260912.md`](production-efficiency-retrospective-20260912.md)。

## 2026-09-10—2026-09-13：P2/P3 数据与训练资格

### P2 数据生产

**假设：** 在真实 prompt 装配和零信任审计下，中长 `story_unit` 能批量生成可进入盲评的候选。

**设计：** 32 条候选（16 小说、16 ARC），使用真实 `build_messages`，原稿逐字作为 assistant，机器用 `count_story_body_chars` 回填实际字数；不把候选直接写入 `accepted`。

**关键证据：**

- 32/32 通过原稿和装配硬审计；小说总量 40,703 字符，ARC 总量 39,738 字符；全批实测 80,441 字符，委任目标总量 82,400，平均相对误差约 6.98%。
- 结构均为 `system → user → assistant`，无未替换占位符，`tools=[]`，`human_reviewed=false`。
- 这只证明数据生产和硬格式管线可运行；`continuity_pass`、`dedup_pass` 保持空态，文学 accepted 仍为 0。后续人工抽查发现限知越界、算术错误和技术因果未闭合。

### P3 本机训练资格

**假设：** Windows WDDM 下的 9B INT8 LoRA 训练可以完成最小前向、反向、更新、保存和重载，并能为云端配方提供边界证据。

**结果：**

- 2K 生命周期探针通过；标准 Gradient Checkpointing 下 5,791/7,815 token 单步通过；14,710 token OOM。
- `p2_script_001`（6,638 token）完成训练、保存、重载和合并；这属于工程资格，不是 SFT 收益。
- 必须区分 Windows 的 WDDM 共享显存、smart offload 和 Linux 物理显存，不能用本机“能跑”直接推断 AutoDL 长序列稳定。

### 数据分层与 AutoDL 资格

P2 candidate、R2 revision、fixture 和历史旧批被分层，避免把 32 条候选直接称为 accepted。AutoDL 入口增加 manifest、行数、tokenizer/context preflight、mask/EOS、无截断、有限值、重载和导出门。云端只承担本地无法高效完成的训练、真实 merge 和必要的部署评测。

证据：[`research/autodl-first-start-package-20260911.md`](autodl-first-start-package-20260911.md)、[`research/p3-migration-risk-audit-20260911.md`](p3-migration-risk-audit-20260911.md)、[`research/pilot200-production-decision-20260911.md`](pilot200-production-decision-20260911.md)。

## 2026-09-14：首轮 27 条 SFT 与第一个产品门

### 假设与设计

冻结 27 条训练候选；单卡 RTX 4080 SUPER、32,760 MiB、batch 1、16,384 context、INT8 LoRA、BF16 compute、2 epoch、56 steps。baseline 与 SFT 使用同一模板和任务集合，训练后保存 step-28、final adapter，并验证独立重载。

### 关键结果

训练完成 56/56 steps；训练本体 543.93 秒，558,972 tokens，1,027.65 tokens/s；峰值 allocated 25.415 GiB、reserved 30.672 GiB；adapter reload 通过。单个完整 adapter 约 185 MiB，不需要为本地推理下载 10–12 GiB 的 merged 权重。

冻结 dev 的首轮对照如下：

| 组 | hard pass | 自然完成 | 长度 ±30% | usable | 触顶 |
|---|---:|---:|---:|---:|---:|
| 未训练 baseline | 3/8 | 7/8 | 4/8 | 1/8 | 1/8 |
| step-28 | 0/8 | 1/8 | 0/8 | 0/8 | 7/8 |
| final | 6/8 | 5/8 | 2/8 | 2/8 | 3/8 |

四道 ARC 题严格解析由 `0/4` 提升到 `4/4`，说明专属协议可以被学到；但自然终止、长度和整体产品可用性没有形成净收益。历史 INT8 merge 虽报告 PASS，后续检查仍含 BitsAndBytes INT8/UINT8 tensor；历史 GGUF lazy 转换出现 `Inf`。因此不能把首轮结果写成“模型已经有效”，也不能把伪 merged 当部署证据。

### 归因边界与决策

首轮证明的是：数据可以进入训练、32GB 单卡能够完成训练生命周期、adapter 可以恢复；没有证明文学质量提升。后续必须先排除部署路径，再扩大数据或进入 RL。Baseline 应本地冻结一次；付费云端不重复跑已经可在本地完成的推理。

证据：[`research/first-sft-dev-evaluation-20260914.md`](first-sft-dev-evaluation-20260914.md)、[`research/first-true-merged-q8-evaluation-20260914.md`](first-true-merged-q8-evaluation-20260914.md)、[`research/results-first-workflow-audit-20260914.md`](results-first-workflow-audit-20260914.md)。

## 2026-09-15—2026-09-16：96 条中期训练、训练强度与部署边界

### 96 条候选与部署链

R2 中长 48 + R3 中长 16 + B1 32，共 96 条；模式为小说 52、ARC 44，完整序列 7,851–12,954 tokens，0/96 超过 16,384；mask、assistant target、EOS、parser 截断均通过。训练完成后峰值约 28.3 GB allocated、33.2 GB reserved。首次 true BF16 merge 因磁盘不足失败，清理后 BF16 merge、Q8 转换、finite gate 和 llama.cpp health 通过。

同后端 Q8 评测暴露长端回归：协议格式仍可学，但长题出现触顶、循环或跨 Story Unit。HF INT8+adapter 适合切换 checkpoint 做训练归因，Q8 GGUF+llama.cpp 才是最终部署门；二者混用会把训练差异与量化/后端差异混在一起。

### B8/B9

- B8 低强度配方仍在短题和长题上出现不稳定；HF INT8 推理单路峰值约 15.7–17.8 GB。
- B9 固定 96 条、1 epoch、96 steps、`lr=5e-5`。final 三题中两题各生成满 12,288 tokens，正文 11,915/11,173 字符，重复率 0.87–0.95；第三题自然 EOS、3,671 字符，但越过当前 Story Unit 写到 Level 1。step-48 更弱：格式 1/3、长度 0/3、usable 0/3。
- B9 串行权威结果耗时 5,232 秒、吞吐 5.42 tokens/s；batch=3 只把有效吞吐提高约 13.3%，wall time 仅缩短约 1.4%，并产生输出漂移和重复的左填充路径，不能作为质量等价后端。性能证据不能替代质量证据。

### 路线判断

只继续搜索 epoch、step 或学习率的信息增益已经很低。下一变量应针对长端停止和 Story Unit 边界，而不是继续为 batch 或部署细节付费。完整报告：[`research/r2-r3-b1-96-mid-sft-evaluation-20260916.md`](r2-r3-b1-96-mid-sft-evaluation-20260916.md)。

## 2026-09-16—2026-09-21：B10/B11 长端停止诊断

### B10：短终止锚点

**假设：** 在 96 条 replay 中加入 16 条唯一短 `u04` 锚点，可提高自然 EOS 和短单元切换曝光率，同时保留协议能力。

**设计：** 112 条、1 epoch、112 steps、`lr=5e-5`、batch 1、16K、INT8 LoRA/BF16。所有 112 条 data audit、template、mask、EOS、去重门通过，目标分布为 900/1200/1800/2600/3600/4800 字符多个档位。

**结果：** 训练工程通过，峰值约 28.3 GB allocated、33.0 GB reserved；两个 3,600 字符长题 greedy 均触顶且无 EOS，正文 13,062/15,361 字符，重复率 0.81–0.92。短尾锚点不足以修复长端停止。

### B11：EOS×16

**假设：** 普通 EOS token 只占 assistant target 的 0.042538%，将最终 EOS 权重设为 16（加权后约 0.676293%）可以避免被长正文 token 稀释。

**设计与工程结果：** 完全复用 B10 的 112 条和训练变量，只改变 EOS 权重；普通 CE 在完整 logits 上额外占用约 9.86 GiB 并 OOM，改用 Unsloth `Fast_CrossEntropyLoss` 后 112/112 steps 通过，峰值 allocated 28.32 GB、reserved 31.57 GB。

**行为结果：** greedy 首题即触发早停门：12,288 tokens、无 EOS、`ngram_repeat=0.7792`、可见段落重复 0.8307，严格 ARC 失败。sampling（temperature 0.6、top-p 0.95）改变了表层循环并自然 EOS，但只写 1,497/3,600 字符且仍有重复；在高事件容量题上 B10 EOS×1 可自然结束但只有 2,204/3,600，未达到预注册 Hit@30% 下界 2,520，B11 EOS×16 则再次触顶并写到 14,955 字符。

### 指标纠偏与原文验收

旧 validator 对整份 ARC 源码计算段落重复，把 `[旁白]` 标签误判为正文段落重复。修正为只在解析后的可见正文上计算后，B11-D1 精确段落重复为 0.0222、8-char n-gram 为 0.0063；B10 的两题仍为真实机械循环（可见段落重复约 0.9157/0.8637）。这说明先验证指标测量对象，再优化模型，比继续搜索 EOS 权重更重要。

原始正文显示：B10 能完成坠落、机械表、痛觉自检、环境参数、指南针和杏仁水，但有物理数值矛盾和说明式语言；B11 在 `<think>` 阶段提前规划被禁止的未来实体，正文约 2,377 字符后复制避险段落约 13 次，未兑现杏仁水和探索纪律。B10/B11 的差异不能简单归结为 EOS 数值不足。

### 归因边界与路线决定

- B10 证明短锚点不能直接修复长端；B11 证明 EOS 单点加权不能稳定控制长度或边界。
- sampling 是产品解码变量，greedy 是退化压力诊断；sampling 偶尔自然结束不等于训练成功。
- 当前证据同时支持四个竞争解释：训练数据长端分布不足、完整上下文与当前单元契约冲突、题目事件容量不足、解码循环吸引子。不同 adapter 的单题结果不足以唯一归因。
- 暂停 EOS×4/×8/×16、继续调学习率、扩数据、DPO/RL、27B 和 blind。下一实验只做同一 B10 adapter、同一任务/seed/采样预算的 context A/B：A 为真实完整 context，B 为保留事实但投影到当前单元所需上下文，C 可选为只提高当前契约优先级的声明。

证据：[`research/b10-stop-anchor-rescue-result-20260917.md`](b10-stop-anchor-rescue-result-20260917.md)、[`research/b11-eos16-loss-design-20260920.md`](b11-eos16-loss-design-20260920.md)、[`research/b10-b11-capacity-probe-result-20260921.md`](b10-b11-capacity-probe-result-20260921.md)、[`research/b10-b11-raw-text-acceptance-20260921.md`](b10-b11-raw-text-acceptance-20260921.md)、[`research/long-generation-repetition-strategy-review-20260920.md`](long-generation-repetition-strategy-review-20260920.md)。

## 跨阶段学习：什么有效，什么浪费时间

### 高价值、应继续保留

1. **真实 harness 装配。** 训练输入必须来自真实 context build；否则格式收益无法证明能迁移到线上 Agent。
2. **硬门与文学门分层。** parser、mask、EOS、截断、有限值、保存/重载和物理文件是低成本零容忍门；文学质量用分层抽样和独立盲评，不能让 Luna 把审美诊断写成 AGY 的硬黑名单。
3. **先哨兵后付费。** 已知坏题和正对照先在 HF adapter 上判断；只有通过才支付 merge、Q8 和完整 dev 的成本。
4. **保留原始正文。** 机器指标只回答表层属性；未来实体泄漏、单元越界、重复的叙事功能和事实矛盾必须回看原文。
5. **一次只改变能回答问题的变量。** B10/B11 失败后停止继续搜索表面超参，转向 context 投影诊断。

### 最大时间消耗及修正

- 契约、作者交付、审计和训练 mask 对齐太晚：以后 2–4 条先贯穿全接口。
- 逐篇做出版级文学返修：以后全量硬审、分层抽样文学评审；轻微措辞问题不阻塞批次，系统性崩坏才停批修提示。
- 过早展开 200/600/1200 学习曲线、三 seed、完整消融和 RL：在首个候选未过产品门前，这些不进入关键路径。
- 把云端当作 baseline 和长推理场所：baseline 在本地冻结一次，云端只做训练和本地无法高效完成的 merge/评测。
- 把性能、格式、文学和部署混为一个分数：每个指标必须写清测量对象和可归因范围。

## 当前状态与下一阶段门

截至 2026-09-23，SparkPen 已证明：

- 真实 SparkArc 上下文、ARC/小说格式和工具协议可以被装配成可训练样本；
- 9B INT8 LoRA 在 32GB 单卡上能完成训练、保存和重载，训练峰值约 28.3GB allocated、约 31.6–33.2GB reserved；
- 小规模 SFT 对 ARC 结构有明确正向信号；
- 尚未证明长端自然终止、Story Unit 边界、目标长度和通用文学质量存在稳定净收益；
- EOS 加权和短终止锚点两条直接路线已经被淘汰，不能继续堆同类实验。

下一阶段只允许先完成 context A/B（必要时 C）诊断，并比较：未来实体泄漏、当前单元覆盖、自然 EOS、正文长度、可见正文重复和产品门。若投影显著改善边界遵循，再新增“完整 context 下当前单元优先”的正例并做小规模复验；若无差异，优先重做高事件容量 dev 题或调整长端数据分布，只选择一个训练变量。

**停止条件：** A/B 未形成可解释差异前，不启动新一轮大批量合成、DPO/SimPO/GRPO/RL、27B 迁移、三 seed 扩展、blind 扩评或完整 Q8 发布链。任何新实验若不能改变上述路线判断，只应记录在运行报告，不追加本学习日志。

## 证据索引

- 数据与协议：[`research/README.md`](README.md)、[`research/medium-long-decision-20260910.md`](medium-long-decision-20260910.md)、[`research/p3-migration-risk-audit-20260911.md`](p3-migration-risk-audit-20260911.md)。
- 生产与效率：[`research/production-efficiency-retrospective-20260912.md`](production-efficiency-retrospective-20260912.md)、[`research/results-first-workflow-audit-20260914.md`](results-first-workflow-audit-20260914.md)。
- 首轮与 96 条：[`research/first-sft-dev-evaluation-20260914.md`](first-sft-dev-evaluation-20260914.md)、[`research/r2-r3-b1-96-mid-sft-evaluation-20260916.md`](r2-r3-b1-96-mid-sft-evaluation-20260916.md)。
- 长端诊断：[`research/b10-stop-anchor-rescue-design-20260916.md`](b10-stop-anchor-rescue-design-20260916.md)、[`research/b11-eos16-loss-design-20260920.md`](b11-eos16-loss-design-20260920.md)、[`research/long-generation-repetition-strategy-review-20260920.md`](long-generation-repetition-strategy-review-20260920.md)。
- 完整历史流水：[`research/raw/learning-log-pre-rewrite-20260923.md`](raw/learning-log-pre-rewrite-20260923.md)。

## 追加规则

后续追加必须回答至少一个研究问题，写出实验变量、改变判断的证据和归因边界。若节点只有“运行完成、文件同步、SSH 恢复、关机成功或子代理轮询”，不追加本文件；若工程事故改变了实验结论，只摘要事故如何改变决策，并把完整命令和路径放入对应运行报告。
