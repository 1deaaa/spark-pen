# SparkPen 长输出、重复退化与后训练路线复核

日期：2026-09-20  
结论状态：Astra 研究验收  
证据范围：13 篇已核验论文全文、B10/B11 原始生成、正式 validator 与重算结果

> 2026-09-24 更新：本文 §3.5 和 §6 的“SFT→DPO→RL”是当时针对 SparkPen 现有协议能力与预算的候选工程顺序，**不是文学能力后训练的普遍必要顺序**。新近 POLARIS、CHI 2026 以及 B10/B11 原文复核的完整判断见 [`posttraining-capability-boundaries-20260924.md`](posttraining-capability-boundaries-20260924.md)；执行时以该文的上下文归因门和各方法适用条件为准。

## 1. 执行结论

SparkPen 的总方向没有被证伪。论文支持以下主链：

```text
真实 harness 轨迹与长 Story Unit SFT
  -> 部署一致的 sampling 多 seed 评测
  -> 长度匹配的成对偏好 / DPO
  -> SFT/DPO 仍有稳定剩余缺陷时，才做条件化写作 RL
```

当前需要纠正的不是项目目标，而是故障归因：

1. B10/B11 greedy 的无 EOS 与机械循环，首先符合最大概率解码的重复吸引子，不应直接等同于“模型训练坏了”。
2. B11-D1 sampling 已消除表层机械循环并自然 EOS，但只写出 `1,497/3,600` 字符；这是真实的早停与展开不足。
3. EOS×16 只增强“在训练分布中何时停”的单点信号。它不能同时负责精确定长、反重复、叙事展开和文学质量。
4. 当前最有信息增益的实验是 B10-D2：让 B10 EOS×1 adapter 使用与部署一致的 sampling 跑同一长题。继续搜索 EOS×4/×8 的优先级更低。
5. 在 B10-D2 结果出现前，不启动新一轮付费训练，不扩大 RL，不 merge/Q8。

## 2. 先纠正一个评测事实

旧 `duplicate_paragraph_ratio` 对整份 ARC 源码按非空行去重，把每次出现的 `[旁白]` 当成重复段落。B11-D1 的 `0.4444` 基本由 44 次 `[旁白]` 造成，不是正文有 44.44% 重复。

修复为“只统计解析后的可见正文”后：

| 结果 | 旧段落重复 | 可见正文段落重复 | 8-char n-gram | 长度/EOS |
|---|---:|---:|---:|---|
| B10 `dev_real_02_l3600` greedy | `0.9119` | `0.9157` | `0.9218` | 13,062 字符、无 EOS、触顶 |
| B10 `dev_real_07_l3600` greedy | `0.8574` | `0.8637` | `0.8056` | 15,361 字符、无 EOS、触顶 |
| B11-D1 `dev_real_02_l3600` sampling | `0.4444` | `0.0222` | `0.0063` | 1,497/3,600、自然 EOS |

B10 的高重复是真实的；B11-D1 的高段落重复是结构性误报。B11-D1 仍不合格，但失败原因应从“重复超阈值”改为“长度相对误差 `58.42%`、叙事过程展开不足”。人工阅读发现的语义复述和旁白句式同构仍应保留为文学诊断，不能被低 n-gram 值抹掉。

## 3. 论文如何解释当前现象

### 3.1 B10/B11 greedy：最大概率解码进入循环吸引子

Holtzman et al.（ICLR 2020）在 5,000 个开放续写样本上发现，greedy/beam 等最大概率解码会持续选择“过于可能”的词，进入通用、低信息、重复的区域；短语一旦重复，其后续再次重复的概率会自我强化。nucleus sampling 的目的正是避开这种退化，而不是给一个已经学坏的模型做表面修饰。

Welleck et al.（ICLR 2020）补充了训练侧证据：sampling 可缓解循环，但模型的概率分布仍可能偏好重复或语义相近表达。其 sequence-level unlikelihood 在主实验中将 greedy 4-gram 重复从 `0.442` 降至 `0.013`。因此，正确顺序是先用 sampling 判断问题是否主要来自解码；只有多 seed sampling 仍循环，才申请 unlikelihood 或偏好训练。

### 3.2 训练数据中的重复会被放大

Li et al.（NeurIPS 2023）在五个域上观察到训练数据重复率与生成重复率强相关，模型可把数据重复放大十倍以上；Llama2-7B instruction tuning 也没有消除这种关系。这对 SparkPen 有两个直接含义：

- 必须对 112 条 assistant target 的可见正文做 n-gram、精确段落与语义同构审计；
- 不应把所有责任交给 repetition penalty。若数据本身反复使用同一种“旁白解释—确认—再解释”结构，模型会学习并放大它。

### 3.3 B11-D1：EOS 变强后，输出分布向短端偏移

Stergiadis et al.（2025）直接研究 EOS token loss weighting。其数学形式与 B11 基本一致，但实验是摘要：Llama2-7B QLoRA、10k–100k 样本、最长 512 target tokens，主权重 `W=10`。论文明确指出：权重越高，输出越短；长度控制与语义质量存在权衡；数据长度分布偏斜时，动态长度控制甚至可能无效。

B11 是 112 条、843–4,533 target tokens、EOS×16 的中文长篇 Story Unit。这是有理论来源的域外小样本实验，不是拍脑袋，但论文只能支持“可能减少超长”，不能支持“会精确写到 3,600 字符”。B11-D1 的自然 EOS 与明显欠写，正符合论文预测的短移风险。

### 3.4 长输出能力主要由 SFT target 长度分布建立

LongWriter 用 6,000 条 2k–10k words 长输出补充 180k 通用 SFT。消融中，去掉长输出数据后，LongBench-Write 长度分从 `78.6` 降到 `48.1`；加入后模型才稳定跨过 2k words。其 DPO 又把长度分从 `78.6` 提至 `82.6`。

这说明 SparkPen 的主要可控变量应是：训练 target 是否在 1,800/2,600/3,600 字符附近形成足够密度，结尾是否自然、完整、非模板化。EOS 权重只能微调停止倾向，不能替代长度分布学习。

### 3.5 长篇质量改进：SFT 后再做偏好或 RL

LongDPO 用 2.5k 指令、MCTS 分步偏好、全局 memory 和外部 critique 做 stepwise DPO；Qwen 系在 LongGenBench 32K 的 completion rate 从 `58.67` 提至 `84.95`。Writing-RL 在 12k SFT 强基线上，再用每个来源 1.5k prompt、成对 judge reward 和动态参考课程做 PPO/GRPO；Qwen2.5-7B 三项平均从 `82.17` 提至约 `84.5`，Llama3.1-8B 从 `84.04` 提至 `87.29`。

二者共同说明：开放写作 RL 不是先于 SFT 的救火工具。先用 SFT 建立稳定长度和协议，再对“同样合法、长度匹配的两个回答谁更好”做偏好学习，成功概率更高。

### 3.6 写作质量不能靠固定一个总分

WritingBench 为每题动态生成 5 个标准，再由 critic 逐项评分；其 query-dependent criteria 与人工一致率为 `84%`，静态全局/域标准为 `67%/58%`。UniCreative 也使用任务特定 criteria，并把长文本的规划模式与短文本的直接生成模式分开。

SparkPen 因此应保留两层：

- 确定性硬门：ARC/小说解析、工具顺序、真实落盘、角色 ID、括号动作、Story Unit 边界；
- 任务特定质量：从当前 seed、beat、人物知情边界和本场功能生成 rubric，再做长度匹配、身份隐藏、A/B 换位的成对评判。

格式分不能补偿文学差，文学分也不能补偿伪保存或非法 ARC。

### 3.7 单次成功不能证明长度稳定

VOLTBench 研究同一 prompt 多次采样的长度波动，并提出推理期 GLoBo：在目标未到时抑制 EOS，在自然边界或硬上限处提升结构 token/logits。论文报告其长度波动系数从 `45.4%` 降到 `14.02%`，但这属于解码控制，不等于模型学会了长度。

对 SparkPen 的低成本结论是：产品评测至少三 seed；单 seed 用于快筛，不用于论文结论。GLoBo 可作为后期单独消融，不应现在改写训练主线。

## 4. “重合率”应分层回答

不存在一个学术上诚实的总重合百分比。当前检索是有明确纳排标准的深度范围检索，不是证明“全世界没有相似实现”的系统综述。为了可决策，按八个功能层比较：

| SparkPen 组成 | 最接近论文 | 重合判断 | 未覆盖部分 |
|---|---|---|---|
| 用长 target SFT 建立长输出 | LongWriter | 高，约 `80–90%` 概念重合 | 中文 Story Unit、真实 harness context |
| Agent/教师合成长写作数据 | AgentWrite、WritingBench | 高，约 `70–85%` | SparkArc 前置链路与 ARC 工具轨迹 |
| sampling 缓解开放生成循环 | Holtzman、Welleck | 高，约 `80–90%` | 9B 中文 64K 场景的参数需实测 |
| EOS loss weighting | Stergiadis et al. | 方法高、任务低；综合约 `40–55%` | 长篇、精确定长、文学展开均未覆盖 |
| DPO/RL 提升长篇写作 | LongDPO、Writing-RL、UniCreative | 中高，约 `60–75%` | ARC 合法性、工具落盘、中文剧本 reward |
| 动态写作评价 | WritingBench、UniCreative | 中高，约 `60–75%` | SparkPen 本地 rubric 与人类校准尚未建成 |
| 多 Story Unit + 全局项目 context | LongDPO memory、层级写作 | 部分，约 `30–45%` | SparkArc 项目状态、知情边界、跨单元状态 |
| ARC/小说双格式 + 工具调用 + 真实落盘 | 未发现端到端同类论文 | 低，约 `0–20%` | 这是当前最明确的应用创新层 |

若一定要压缩：**训练方法模块约有 `60–75%` 的概念先例；端到端任务定义与系统实现的重合度不高于约 `25%`。** 这不是相似度算法算出的客观常数，而是上述八层证据矩阵的工程区间。论文价值不能写成“我们发明了长写作 SFT/RL”，应写成：在真实创作 harness 中，把 context、Story Unit、结构化格式、工具落盘和模型后训练闭环共同建模，并用分层消融证明专属模型层的增益。

## 5. 对此前调查的评价

此前调查抓住了 LongWriter、长度控制、SFT 后再考虑 DPO/RL 的主方向，因而总路线没有走反。但不充分之处有四项：

1. B11 设计时没有找到直接研究 EOS weighting 的 2025 论文，导致 EOS×16 的适用边界写得过宽。
2. 没有先验证 `duplicate_paragraph_ratio` 是否在可见正文上计算，使 `[旁白]` 污染了关键质量门。
3. greedy 被当作产品候选的一票否决条件，混淆了模型能力与开放生成解码策略。
4. 单次生成承担了稳定性结论；2026 的 VOLTBench 表明同 prompt 跨 seed 波动本身就是待测对象。

这四项解释了为什么连续训练 B10/B11 得到的信息量低于成本。它们已经转化为评测和决策规则，不应继续用“再试一个权重”补救。

## 6. 下一阶段决策树

### 6.1 立即执行：B10-D2

冻结同一题与上下文：

```text
adapter: B10 EOS×1 final
task: dev_real_02_l3600
temperature: 0.6
top_p: 0.95
seed: 3407
context: 65,536
max_new_tokens: 12,288
```

只跑一题即可形成第一处分叉：

- B10 sampling 接近 3,600 且文学质量优于 B11-D1：拒绝 EOS×16，保留 B10，补三 seed 稳定性；
- B10 与 B11 sampling 都约 1,500：主因更可能是 SFT 长度/结尾分布或 prompt 长度信号，不再搜索 EOS 权重；
- B10 sampling 仍触顶复读：审计 112 条数据重复，再比较 sequence-level unlikelihood 或反重复偏好对；
- B10 sampling 自然 EOS 但远超 3,600：再讨论温和上限控制或 GLoBo，不先重训。

### 6.2 评测制度调整

1. 部署一致 sampling 是产品主评测；greedy 保留为退化压力测试，单列，不一票否决产品候选。
2. 单 seed 只做阶段快筛；晋级候选至少三 seed，报告中位数、范围、EOS 率、长度命中率和失败类型。
3. `dup_para_ratio` 只在可见正文上计算；ARC 标签、`<conception>`、`@intro` 不进入正文重复率。
4. n-gram 只抓表层复读；语义复述、同构句式和叙事推进不足由任务 rubric 与盲评判断。
5. 文学比较必须长度匹配，否则评委容易把“更长”错当“更好”。

### 6.3 训练路线调整

1. 暂停 EOS×4/×8 搜索。
2. 若 B10-D2 指向数据分布问题，先扩大 1,800/2,600/3,600 字符的高质量 Story Unit 密度，并审计自然结尾形态；不要只增加短终止锚点。
3. SFT 能稳定输出后，优先构造同 prompt、同长度、同格式的 chosen/rejected 做 DPO/SimPO；chosen 应在场景推进、人物声音、连续性和非复述上更好。
4. 只有 DPO 后仍有稳定缺陷，才上 Writing-RL 风格的成对 reward + 动态参考课程。规则硬门与文学 judge 分层，非法样本不得靠文学分补偿。
5. 精确字符控制若成为论文变量，再单独比较 Hansel/LDPE/GLoBo；当前不把 tokenizer/forward/inference 三处同时改掉。

## 7. 对论文和项目价值的判断

当前失败不是“方向没有价值”，反而形成了一个可发表的工程问题：标准 SFT 在 harness 协议上可以进步，但长篇生成会同时受到数据长度分布、解码退化、EOS 监督和评价误差影响。只有把四者拆开，才能证明专属模型层贡献了什么。

最有说服力的论文实验不是一个漂亮总分，而是以下消融链：

```text
Base Qwen 9B
vs 协议 SFT
vs 协议 + 长 Story Unit 分布 SFT
vs 上述 + 长度匹配 DPO
vs 可选的条件化 RL / 解码控制
```

每层同时报告协议成功、真实落盘、长度稳定、重复退化、任务特定文学偏好和通用能力保持。这样已有论文提供方法依据，SparkPen 提供真实 harness 场景、联合目标、系统实现与消融证据，两者不是“撞车”，而是“使用已知方法解决未被完整覆盖的应用问题”。

## 8. 引文与核验

13 篇引文已由 OpenAlex/Crossref 核验：`13 verified / 0 mismatched / 0 not_found / 0 retracted`。核验输入见 `research/raw/long-generation-control-20260920/refs.json`，全文与逐篇笔记位于同目录 `papers/`。

- Holtzman et al. The Curious Case of Neural Text Degeneration. ICLR 2020. arXiv:1904.09751.
- Welleck et al. Neural Text Generation with Unlikelihood Training. ICLR 2020. arXiv:1908.04319.
- Li et al. Repetition In Repetition Out. NeurIPS 2023. arXiv:2310.10226.
- Bai et al. LongWriter. arXiv:2408.07055.
- Wu et al. LongGenBench. ICLR 2025. arXiv:2409.02076.
- Butcher et al. Precise Length Control for Large Language Models. NLP Journal 2025. DOI:10.1016/j.nlp.2025.100143.
- Song et al. Hansel. arXiv:2412.14033.
- Ping et al. LongDPO. Findings of ACL 2025. DOI:10.18653/v1/2025.findings-acl.395.
- Wu et al. WritingBench. NeurIPS 2025. DOI:10.52202/085713-1737.
- Stergiadis et al. Controlling Summarization Length Through EOS Token Weighting. arXiv:2506.05017.
- Lei et al. Writing-RL. ACL 2026. DOI:10.18653/v1/2026.acl-long.255.
- Wei et al. UniCreative. arXiv:2604.05517.
- He et al. On Stable Long-Form Generation. arXiv:2605.01357.

## 9. 证据边界

- B10/B11 都是少任务诊断，不能外推总体成功率。
- B11-D1 的文学问题来自一次人工阅读，尚未形成人类盲评统计。
- 2026 两篇工作仍属较新论文/预印本，应当作为候选机制，不当作已建立共识。
- “重合度区间”是逐层工程映射，不是论文查重率，也不是新颖性法律意见。
- 尚未执行 B10-D2；在它完成前，不宣称已定位唯一根因。
