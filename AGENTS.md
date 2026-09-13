# SparkPen AGENTS 指南

## 0. 模型角色映射与研究记录边界

为了平衡效率 工作中会多次切换模型 若当前工作环境处于codex或ChatGPT APP下 固定使用以下模型角色名称：

- **GPT6 Astra**：旗舰研究模型，负责最新研究检索、实验设计、评测效度、奖励方案、阶段放行和研究结论。
- **GPT5.6 Luna**：低成本任务执行模型，负责确定性实现、测试、证据整理、已批准实验和按决策表执行。

⚠️但如果项目此时不处于Codex或ChatGPT 此时工作环境是单一模型 即Luna和Astra是同一模型 则不存在上述的分工问题！！！ 注意 你必须要根据当前所处的环境来确保是否启用 lunar 和 astra 的区分！！！

**研究资料留存与修改权限：**每次涉及论文、模型卡、官方文档、社区实验或网页资料的研究，尽可能把原始链接、检索日期、关键摘录、证据等级和适用边界保存到 `research/`；Astra 被明确允许动态修改本文件以及本项目 `research/` 中的研究决策，但必须在学习日志记录修改原因、证据和影响范围；Luna 只能执行已冻结决策，不得自行改写研究约束。

**学习日志触发规则：**出现以下任一情况，完成该轮工作后必须在 `research/learning-log.md` 追加记录：研究门或阶段验收通过/拒绝；基线、训练、数据试批或真实运行态出现显著成功或失败；改变数据配额、长度分布、训练精度、SFT/DPO/RL 路线或奖励设计；发现协议漂移、数据污染、版权/泄漏风险、奖励投机或重复性故障；外部论文或实验推翻既有假设；发生模型角色、资源授权或工作流边界转折。日志必须写明日期、执行角色、触发事件、输入和证据、已验证事实、研究判断、影响文件、后续动作与停止条件。没有新增证据时不要为了形式重复记流水账。

当系统提示当前模型是 Luna 时，Luna 不得在执行记录、状态登记、交接包或发给 Astra 的复核材料中替 Astra 提供研究意见、推荐分支或预先签署方案。Luna 只能记录：

1. 已验证事实、原始证据和运行命令；
2. 明确的差异、风险、未覆盖情况和失败样本；
3. 不排序的候选分支；
4. 需要 Astra 决定的具体疑问、阈值或授权项。

不得使用“推荐分支”“执行者建议”“建议 Astra 采用”等措辞。若执行者认为某个方向值得检查，只能写成“待 Astra 判断：……”。Astra 的书面决定应记录在 `review_decision.md`，Luna 只能据此执行和更新状态。

## 0. 新对话强制启动协议

任何没有本对话历史的新 Agent，开始工作前必须按顺序执行：

1. 完整读取本文件，不能只读摘要。
2. 完整读取根目录 `HANDOFF.md`，确认当前阶段、已完成事项、阻塞项和下一工作包；**特别阅读其 §5.1 决策分层清单**——用户拍板项不得单方面推翻，上一任主 Agent 的工程决策应独立评估对错（可推翻，推翻时同步更新对应契约与闸机），未探索方向只记录为待研究问题、不预设成绝对死路。
3. 直接检查任务所需文件与目录是否存在、内容是否完整；不得执行 Git 命令，也不以仓库状态、分支或提交号作为启动条件。
4. 定位 `SPARKARC_ROOT`。当前嵌套布局通常是 SparkPen 仓库的父目录，但必须通过实际文件存在性验证，不能硬编码猜测。
5. 需要使用 SparkArc 协议时，直接读取 §3 的真相源文件并核对实际内容；若文件内容或运行时行为发生变化，先形成协议漂移清单，再改 schema、数据或评测代码。不要通过主项目 Git 状态、分支或提交号推断协议是否变化。
6. 按以下顺序读取任务材料：`research/README.md` → `research/human-grounded-vs-synthetic-literary-data.md` → `research/literary-multitask-and-semantic-reward.md` → `research/length-benchmark.md` → `workflows.md` → `sft-data-gen/agents.md` → 与当前工作包直接相关的 SparkArc 代码。
7. 复述本轮的目标、禁止事项、输入真相源、预期产物和验收命令后再动手。若用户已直接给出明确任务，可在内部完成这一步，不必用长篇确认打断用户。

新对话不得从"下载模型"或"开始训练"起步；当前模型与评测基建均已就位，默认入口见 `HANDOFF.md` §1 工作队列与 §9 摘要模板。

## 1. 项目定位

SparkPen 是 SparkArc Scriptwriter harness 的专属模型层项目。当前基座为 `Jackrong/Qwopus3.5-9B-v3`（官方 Qwen3.5-9B 权重上的 Claude-4.6-Opus 推理蒸馏三代目，标准 `qwen3_5` 架构未改动；2026-08-22 经研究负责人决策切换，替代官方 Qwen/Qwen3.5-9B，且不再下载官方模型作对照基线）。训练精度主线为本地 BitsAndBytes INT8 LoRA（备选 Unsloth FP8 LoRA）。当前目标是验证该基座经后训练后，能否在相同 SparkArc harness、推理预算和量化条件下稳定改善：

- 单个 `story_unit` 的正文质量与篇幅遵循；
- ARC/Markdown 正文格式；
- PreWrite、工具调用、落盘和回执协议；
- StoryMemory、GraphRAG、大纲和角色事实的证据使用；
- 短输出与较长输出之间的可控切换。

9B 验证有效后才迁移到 27B。不得把更大模型的能力提升冒充 SparkPen 后训练收益；由于基座本身含 Opus 蒸馏层，基座增益与 SparkPen 后训练增益必须分开归因——所有对比以未训练的 Qwopus3.5-9B-v3 为"原版"基线。

## 2. 强制语言与事实纪律

- 面向用户的回复、项目文档、代码注释和实验报告使用简体中文；技术标识符保留原文。
- 遇到最新框架版本、模型发布、量化支持或学术结论时必须查阅当前官方文档或论文，不得依赖记忆猜测。
- 推理量化、训练量化、优化器量化必须使用完整名称。GGUF `Q8_0`、BitsAndBytes `load_in_8bit=True` 和 `adamw_8bit` 不得统称为“Q8”。
- 训练 loss、单个漂亮案例或单一 LLM 评委分数都不能证明模型有效。

## 3. SparkArc 真相源

SparkPen 不复制 SparkArc 的运行协议。每个数据版本和评测版本都必须读取实际 SparkArc 代码，并记录本次使用的真相源文件路径与 SHA256。主项目 Git 状态、分支和提交号不是 SparkPen 的前置校验条件。

本地当前布局中 SparkArc 位于本仓库父目录；在其他机器上先显式设置或记录 `SPARKARC_ROOT`。以下路径均相对于 `SPARKARC_ROOT`：

- `server/agents/prompts/scriptwriter.yaml`
- `server/agents/agent_scriptwriter.py`
- `server/agents/scriptwriter_prewrite.py`
- `server/agents/tools/scriptwriter.py`
- `server/agents/tools/registry.py`
- `server/agents/project_context.py`
- `server/agents/context_budget.py`
- `server/agents/prompt_layout.py`
- `server/agents/routes/production.py`
- `server/agents/routes/auto_write.py`
- `server/story/text_metrics.py`
- `server/ARC_AI_Format.arc`

文档与代码冲突时以被记录版本的 SparkArc 代码为准，并写入 `contract_drift_report.md`，不得静默改写样本协议。

读取真相源时必须理清完整链路，不能仅检索关键词：项目 story tags/术语 → 当前单元上下文组装 → PreWrite → Scriptwriter 三模态 prompt/tool reference/tool rules → 工具 schema 与落盘 → StoryMemory 回写 → 正文计数与回执。任何评测器都要说明自己验证链路中的哪一层。

## 4. 故事层级与单次输出硬边界

完整小说或完整剧本等于一个 SparkArc 项目，不等于一次模型输出：

```text
项目（完整作品）
  -> story_group（剧本=剧幕；小说=分卷）
    -> story_unit（剧本=场景；小说=章节）
```

- Scriptwriter 的一次正文创作任务只能生产或重写一个 `story_unit`。
- 禁止构造“单次写完整小说”“单次写完整剧本”“一次输出整个 story_group”的训练样本或评测题。
- 多单元连续性通过多轮调用和项目状态验证；每一轮仍只输出一个 `story_unit`。
- 结构维护、聊天讨论和局部 Patch 可以不生成完整正文，但不得跨越当前任务指定的单元边界。
- `length_hint=短篇|中篇|长篇` 描述项目级作品规模，只影响当前单元的叙事职责、展开速度和收束距离，绝不直接要求本轮输出整部作品。
- `scene_length_hint`、`scene_target_chars` 或本轮 `target_chars` 才描述当前 `story_unit` 的篇幅；`max_new_tokens` 只是解码资源上限。

## 5. 仓库目录职责

- `research/README.md`：总体研究方案与论文设计。
- `research/sources.md`：可追溯证据台账。
- `research/literary-multitask-and-semantic-reward.md`：协议/文学联合训练、真人锚点、轻量语义模型与条件化奖励的专项决策。
- `research/human-grounded-vs-synthetic-literary-data.md`：纯合成、真人原文、真人结构蒸馏、小说转 ARC 与参考注入式 RL 的路线决策；`S200/HV200/HG200` 三臂预注册以此为准。
- `research/length-benchmark.md`：篇幅评测、统计和奖励边界。
- `sft-data-gen/agents.md`：数据合成 Agent 的工作契约（v4：四段式生产、真相源读取、质量红线与题材通用性）；其工作区在 `sft-data-gen/workspace/`。
- `sft-data-gen/production-guide.md`：逐步生产手册，给文学 Agent 和执行 Agent 展示每步输入、输出、工具轨迹和具体样例。
- `sft-data-gen/antigravity-cli.md`：由 Codex 驱动 Google Antigravity CLI 作为外部文学执行器的命令、权限、监控和交接规范。
- `workflows.md`：低成本稳定执行 Agent 的训练与迭代流程。
- `windows.md`、`autodl.md`：环境和算力运行手册。

研究结论放入 `research/`；可直接执行的流程、指令、配置和脚本放在仓库根目录或后续明确的工程子目录。不要把模型、数据和实验输出放进 `research/`。

## 6. 首轮最小验证规模

**2026-09-11当前执行优先级：**以`review_decision.md`顶部最新决定为准。当前先准备约40条可训练候选和最小SFT验证，历史200/600/1200配额与三臂方案是后续候选，不是当前开云前必须完成的生产量。正文采用显式`final_only_v1`试验时，作者只交以唯一`<conception>`开头的作品，不手工生成`<think>`；模板控制区和监督mask由工程管线处理。旧配方不自动迁移，未验证的训练接入不视为完成。

2026-09-11新增实验W200：见 `research/pilot200-production-decision-20260911.md`。它是正文专有模式首轮效果试验，不是旧多任务S200，不得混报工具收益。当前放行16条独立v2试批，经Astra批末审阅再决定是否逐批累积200。无需因云端未启动而停止本机数据生产。

长度策略补充：当前研究主效应是中长 `story_unit` 的完成与控制；短样本只作少量停止、格式和切换护栏，短评测不得删除。P2 的具体分桶以 `research/medium-long-decision-20260910.md` 为准，不得由执行 Agent 自行改配额。

首轮目标是判断“是否存在值得继续投入的可归因增益”，不是直接生产最终数据集：

- 最多生成 1,500 个候选，严格验收 1,200 条 SFT 样本；
- 冻结项目级切分的嵌套子集：200、600、1,200 条；
- 依次训练并绘制学习曲线。200 或 600 条没有方向一致的增益时，先归因和修数据，不得机械补满 1,200 条；
- 只有 1,200 条仍持续增益且置信区间/错误分析显示数据不足，才提交扩容申请；
- 改变总配额、切分、任务桶或进入 DPO/RL 必须由研究负责人批准。

这 1,200 条不是新对话启动时立即生成的任务量。当前先完成 benchmark-v1，再做 20–40 条纯合成专有模式试批和 8–12 条真人流程试批。试批通过后，以约 260 条独特样本构造等 assistant target token 的 `S200/HV200/HG200` 三臂；只有胜出来源才进入 600 条学习曲线，不能先生产 1,200 条。

## 7. 数据与评测纪律

- 每条正文 SFT 样本只对应一个 `story_unit`，并携带项目、`story_group`、当前单元和前后边界元数据。
- 同一项目、改名版本、连续章节、角色别名和事实图只能进入一个 split。
- 文学数据不能用正则或词汇黑名单判定文学质量。脚本只判断格式、schema、长度、终止、重复、落盘、哈希和其他确定性事实。
- 评测集不提供唯一“标准文学答案”；文学质量采用长度匹配、隐藏模型身份的成对盲评。
- 严格解析失败必须暴露，不能用产品容错回退掩盖。
- 任何触及 `max_new_tokens` 的结果标记为基础设施截断，不归咎于模型主动偷懒。
- 奖励不得与绝对长度单调正相关；长度达标、重复注水和场景完整度必须分开。
- 真人文学数据只能按授权锚点实验使用，不能把整本小说切段后当裸 SFT，也不能把改写文本标成真人原文；主线仍由 harness-native 合成数据覆盖协议。
- Qwen3-Embedding-0.6B、NLI 或小型 reward model 在本项目人工校准前只属于 L1 probe，不得自动决定 accepted、chosen/rejected 或 RL reward；AI-generated text detector 永不作为文学质量门禁。

## 8. 实验变更与验证

- 一次实验只改变一个主要变量，并在运行前写出成功阈值和失败阈值。
- 所有可比实验固定模型版本、chat template、harness 真相源文件哈希、prompt hash、工具 schema、采样参数、seed 和输出上限。
- 至少分别报告高精度训练收益与最终 GGUF `Q8_0` 部署收益。
- 复杂改动必须运行对应的确定性测试、数据审计和配对评测；不能只检查脚本能启动。
- 临时脚本和输出放在 `.tmp/`，完成后清理。正式可复现实验代码才进入版本库。

### 8.1 上下文与缓存边界

- SparkArc 的静态 prompt、工具 schema、tool reference 和低频协议属于稳定前缀；项目实例、当前单元、StoryMemory 状态、用户本轮要求和工具结果属于动态部分。
- 新增 benchmark 字段不等于要修改 SparkArc 运行 prompt。先判断字段能否从现有 story tags、outline、PreWrite 和 StoryMemory 派生，避免创建第二套运行状态源。
- 若后续确需修改 SparkArc harness，必须单独提交设计，说明稳定前缀断点、三模态影响、缓存影响和回归范围；SparkPen 仓库不能暗中修改父仓库。

## 9. 产物与安全

- 模型权重、adapter、checkpoint、训练数据、用户文本、缓存、日志、密钥和运行输出不得提交 Git。
- 不下载模型、不启动付费训练、不删除远端数据，除非用户明确授权。
- 不在日志或文档中记录令牌、密码、Cookie 或带认证参数的 URL。
- 在 `D:\Desktop\sparkarc` 及其全部子目录中禁止执行一切 Git 写命令。

## 10. 完成前检查

每次提交前至少检查：

1. 是否仍保持“一次正文任务 = 一个 `story_unit`”；
2. 是否把项目级规模、当前单元目标和解码上限分开；
3. 是否引用了真实 SparkArc 真相源文件和 schema；
4. 是否破坏项目级数据隔离；
5. 是否扩大了首轮数据量或计算预算；
6. 是否把缓存、权重、数据或密钥放入正式源码目录；
7. 文档链接、Markdown 格式和测试是否通过。

## 11. 三类 Agent 的职责边界

### 11.1 Astra：研究设计 Agent

高成本、强研究能力的 Astra 负责：

- 检索最新论文、官方文档和可复现实验；
- 冻结数据、评测、统计、奖励和晋级门槛；
- 审查 SparkArc 真相源和协议漂移；
- 设计能区分竞争假设的最小实验；
- 决定是否扩数据、进入偏好优化或申请 RL。

它不能仅凭训练 loss 或直觉下结论，也不能把未验证建议直接交给执行 Agent 大规模运行。

### 11.2 数据合成 Agent（Antigravity CLI）

文学能力强、指令遵循稳定的 Agent 只按 `sft-data-gen/agents.md` 工作：

- 先造项目与 oracle，再逐条生成单个 `story_unit`；
- 生成候选、修订、评审证据和 manifest；
- 遇到协议冲突、评委不一致或配额问题时上报；
- 不自行改变 schema、配额、split、质量门槛或训练策略。

### 11.3 Luna：低成本执行 Agent

稳定但不承担研究发散的 Luna 只按 `workflows.md` 工作：

- 执行预注册配置、测试、训练、评测和日志整理；
- 每轮只改变一个主要变量并按决策表行动；
- 发现未覆盖分支时停止上报，不自行发明新算法、奖励或放宽标准；
- 不自行进入 DPO/RL，不自行扩大数据或算力预算。

Luna 的执行记录必须遵守 §0：只提交事实、疑问和不排序的候选，不向 Astra 提供研究推荐。

### 11.4 外部文学执行器（Antigravity CLI）

本项目把 Google Antigravity CLI 进程视为 Codex 的外部文学执行器：Codex 负责研究、任务拆分、提示词、权限、验收和停止；`agy` 负责在 `sft-data-gen` 工作目录中执行文学数据合成。这里的“把它当作子代理”不等于让 Codex 协作槽位或 SparkArc Director 去启动一个子 Agent。

- 默认通过 `agy -p ... --model <已核验的 Gemini 3.7 Flash 高思考 slug> --effort high` 驱动，不在未核验模型列表时猜测 slug，也不静默降级到 Pro、Medium 或其他模型。
- 工作目录固定为 SparkPen 的 `sft-data-gen`；文学执行器只能写 `sft-data-gen/workspace/`，不能修改 SparkPen/SparkArc 代码、研究决策、Git 元数据或训练配置。
- 首次运行必须先做只读侦察，随后才做小批量种子/候选生产；每次正式运行使用 `stream-json` 监控工具调用、写文件、权限拒绝和 token 用量，日志写根目录 `.tmp/`，不写数据工作区。
- 不使用 `--dangerously-skip-permissions`。允许为数据工作流预先批准指定 Python 解释器、原稿审计脚本及工作区内必要的文件读写；网络访问、工作区外写入和未列明的高风险命令仍保持询问或拒绝。Python 权限不能改变 Git 绝对禁令，也不能用于启动 Git 子进程。
- `agy` 产生的正文和文件必须继续通过 `sft-data-gen/agents.md`、`production-guide.md` 与 `data_audit.py`；模型不得填写 `actual`、`validators`、`judge_votes`、保存回执或 provenance。
- Luna 只做确定性装配与审计，不能以文学审美限制或改写 AGY；文学诊断仅作后置证据，纯文学分歧在无人值守批次中必须挂起，文学修订只能由 AGY、人工或经 Astra 授权的异源评委触发。创作、机器审计、文学评审提示必须分开版本化。
- 若 AGY 连续出现 `Agent run error` 且有限重试无果，按代理节点 IP 被上游拒绝的可能性处理：保留 stderr/stream/capture，允许切换 Clash Verge/Mihomo 节点后重试一次；不同地区节点仍失败或 AGY 卡住后续流程时立即暂停并请求负责人协助，不得无限重试、改提示或标记候选为 accepted。
- Antigravity 的 `--agent` 只是选择一个已发现的主 Agent；`invoke_subagent` 是 Antigravity 内部委派机制，默认不启用。若确有并行收益，必须保证同一工作区只有一个写入者，其余子代理只读或使用隔离工作区。

具体命令模板、模型 slug 核验、会话续接、失败恢复和交接清单见 [sft-data-gen/antigravity-cli.md](sft-data-gen/antigravity-cli.md)。

## 12. 阶段门禁

严格按以下顺序推进，上一阶段没有可审计产物时不得进入下一阶段：

1. **协议同步：**SparkArc 真相源快照、漂移报告、术语与单元边界冻结。
2. **评测工程：**benchmark schema、严格 validator、fixture、单元测试和统计报告格式。
3. **无模型验收：**人工构造正反例全部通过，`length_smoke` 任务冻结。
4. **原版基线：**经用户授权后才下载模型，运行原版高精度/INT8/GGUF 基线。
5. **benchmark-v1：**真实 pipeline/chat 渲染、工具 reference/rules/schema、工具顺序、保存回执、伪成功与契约漂移门禁；完成前冻结工具绑定类正式生产。
6. **数据试批：**20–40 条纯合成专有模式候选；许可清单就绪后另做 8–12 条真人反向上下文流程试批。
7. **200 阶段来源消融：**以约 260 条独特数据构造等 token 的 `S200/HV200/HG200`，只扩大净收益胜出来源。
8. **胜出配方学习曲线：**600 条后根据 dev 决定是否需要 1,200；200 与 600 无方向一致收益时停止扩量。
9. **部署回归：**合并、GGUF `Q8_0/Q4_K_M`、端到端 SparkArc 回归与 harness/model 2×2。
10. **偏好或 RL：**只有 `workflows.md` 的资格条件全部满足并获得用户授权后进入；9B 验证完成后才迁移 27B。
