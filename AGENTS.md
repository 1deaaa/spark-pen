# SparkPen AGENTS 指南

> **2026-10-03 状态提示：**本文件 §6 内标作“当前入口/当前节点”的 2026-09-15—17
> 段落是历史阶段记录，不得据此重新训练 B1、B10 或 B11。当前是测量修复和既有候选复测，唯一执行入口以
> [`execution-plan.md`](execution-plan.md) §0 和 [`HANDOFF.md`](HANDOFF.md) 顶部为准；
> 4–32B 研究范围、B10/B11 原文归因与方法适用边界见
> [`research/posttraining-capability-boundaries-20260924.md`](research/posttraining-capability-boundaries-20260924.md)。
> 测量混杂、B1/A3 身份更正和下一轮 M0/M1 见
> [`research/measurement-and-route-review-20261003.md`](research/measurement-and-route-review-20261003.md)。

## 0. 主/子 Agent 角色与研究记录边界

角色由本次任务的委派关系决定，不由模型 ID、价格、推理强度或历史称呼决定。同一模型在不同任务中可以担任不同角色：

- **主 Agent**：直接承接用户任务、未被明确委派为子 Agent 的当前 Agent。负责研究检索、实验设计、评测效度、奖励方案、阶段放行、文学抽样验收和研究结论，并对委派结果负责。
- **子 Agent**：接受主 Agent 委派的 Agent。只在明确的任务范围和权限内执行实现、测试、资料查证、证据整理、已批准实验或监控，提交事实、风险和待决问题；不替主 Agent 签署阶段结论。

主 Agent 委派时应在任务开头标注 `角色：子 Agent`，并写清目标、输入与范围、交付物与验收、停止与回报条件、权限，例如：

```text
角色：子 Agent
任务：<一个有边界的任务>
输入与范围：<可读材料、可改文件、禁止动作>
交付与验收：<产物、验证方法>
停止与回报：<完成或无法自行解决时回报什么>
权限：<是否允许费用、远程操作或其他有状态动作>
```

漏写角色标记不改变已经发生的委派关系。没有委派机制或未实际委派时，当前 Agent 独立承担主 Agent 职责，不虚构另一名 Agent。关键研究与审美验收应由具备相应能力的主 Agent 承担；确定性长任务可委派成本与能力匹配的子 Agent。角色名称本身不保证能力，不足时须上报。历史文档中的 Astra/Luna 是当时的模型及角色称呼，不作为现行模型选择规则。

**研究资料与日志分层：**涉及论文、模型卡、官方文档、社区实验或网页资料时，尽可能把原始链接、检索日期、关键摘录、证据等级和适用边界保存到 `research/`。运行报告、完整命令、SSH/轮询、逐文件哈希和产物清单属于 `HANDOFF.md` 或具体 `reports/`；`research/learning-log.md` 是研究学习叙事，不是运行流水账。主 Agent 可依据证据动态修改本文件以及本项目 `research/` 中的研究决策；子 Agent 只能执行已冻结决策，不得自行改写研究约束。

**学习日志触发规则：**只有下列事件改变了研究判断、实验分支、资源决策或可迁移方法时，完成终态后才在 `research/learning-log.md` 追加一个研究节点：研究门或阶段验收通过/拒绝；基线、训练、数据试批或真实运行态出现足以改变路线的成功或失败；改变数据配额、长度分布、训练精度、SFT/DPO/RL 路线或奖励设计；发现协议漂移、数据污染、版权/泄漏风险、奖励投机或重复性故障；外部论文或实验推翻既有假设；发生模型角色、资源授权或工作流边界转折。一个研究问题或一次决策只写一个节点，不按命令、重试、子代理回报或每个 checkpoint 拆条目；没有新增证据或没有改变决定时不写。

学习节点必须回答：研究问题/假设、实验设计与主要变量、改变判断的关键证据、结果、归因边界（包括“尚未证明什么”）、研究判断、影响与下一步。完整命令、环境细节、哈希、SSH、轮询和中间状态只在运行报告或交接文件保留，学习日志只引用其路径并保留必要的决策数字。不得把“运行成功”直接写成“研究成功”，也不得把机器硬门通过写成文学质量提升。

接受委派的子 Agent 不得在执行记录、状态登记、交接包或发给主 Agent 的复核材料中替主 Agent 提供研究意见、推荐分支或预先签署方案。子 Agent 只能记录：

1. 已验证事实、原始证据和运行命令；
2. 明确的差异、风险、未覆盖情况和失败样本；
3. 不排序的候选分支；
4. 需要主 Agent 决定的具体疑问、阈值或授权项。

不得使用“推荐分支”“执行者建议”“建议主 Agent 采用”等措辞。若执行者认为某个方向值得检查，只能写成“待主 Agent 判断：……”。主 Agent 的书面决定应记录在 `review_decision.md`，子 Agent 只能据此执行和更新状态。

## 0. 新对话强制启动协议

任何没有本对话历史的新 Agent，开始工作前必须按顺序执行：

1. 完整读取本文件，不能只读摘要。
2. 读取 `HANDOFF.md` 顶部最新状态与当前入口；历史节点只在当前任务引用时按需读取，
   不要求从头通读整份历史。
3. 完整读取 `execution-plan.md`，确认当前节点、允许分支、停止条件和明确后置事项。
4. 读取本轮直接涉及的脚本、报告、输入 manifest 和对应的 `workflows.md` 小节；直接检查
   路径与内容，不能用文档描述代替实际文件。
5. 只有任务涉及数据格式、SparkArc 协议或某项研究结论时，才继续读取
   `sft-data-gen/agents.md`、对应 `research/` 文件或 §3 的 SparkArc 真相源。需要
   `SPARKARC_ROOT` 时通过实际文件存在性定位，不能硬编码猜测。
6. 若真实代码与已冻结协议不同，先形成漂移清单，再改 schema、数据或评测代码；不通过
   主项目 Git 状态推断协议是否变化。
7. 在内部明确目标、禁止事项、输入身份、预期产物和验收命令后立即执行。用户任务明确时
   不用长篇复述或等待一句“继续”。

启动入口不是固定的“下载模型”或“开始训练”，而是 `execution-plan.md` 当前尚未完成的
最高优先级节点。已存在且身份匹配的产物必须复用。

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

### 2.1 结果优先与防废门

首个可用候选出现前，按决策影响安排工作：优先运行能让路线从 0 跳到可判断状态的最小
实验，候选有效后再补统计、消融和论文精修。检查只有在以下任一条件成立时才能阻塞当前
阶段：失败会使本轮证据失效；结果会改变继续/停止/归因/重训决定；涉及不可逆操作、费用、
安全或冻结 blind。两者都不满足的低影响缺口登记后继续。

这不允许放弃廉价预防性验证。数据泄漏、真实 parser、mask/EOS、静默截断、非有限值、
adapter 身份、假 merged、真实工具/保存回执和冻结集隔离属于高性价比灾难门，始终全量
执行。详细分层见 `research/results-first-workflow-audit-20260914.md`。

## 3. SparkArc 真相源

SparkPen 不复制 SparkArc 的运行协议。每个数据版本和评测版本都必须读取实际 SparkArc 代码，并在 manifest、运行报告或评测报告中记录本次使用的真相源文件路径与 SHA256。学习日志只在真相源变化改变了研究判断时摘要该证据。主项目 Git 状态、分支和提交号不是 SparkPen 的前置校验条件。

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
- 长度训练采用“条件响应 + 自然收束”，不采用“只训练最长正文、推理时按字符或 token
  直接截短”。中长专项可把短目标移到独立 dev 作防退化护栏，不要求在训练中消耗短文本
  配额；但仍须保留多个中长条件锚点，防止模型只学会“总是写最长”。触及 `max_new_tokens` 一律记为
  基础设施截断，不能作为完成样本。精确字数、宽区间、最低长度、最高长度和自然 EOS 是
  不同任务，评测与奖励必须分开。研究依据见
  `research/length-control-decision-20260915.md`。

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

**2026-09-17 当前入口：**B10 的 112 条训练工程闭环通过，但终止锚点假设未通过产品门。
final 的两个 3,600 字符长题均生成满 12,288 tokens、无 EOS 且严重机械重复；step-56 在
已见过 10/16 条新增短锚点后，最难 ARC 题仍触顶、严格解析失败并严重重复。因此停止完整
dev、merge/Q8、继续堆短 `u04`、纯步数搜索和付费云端运行。当前只允许在本地设计 B11：
审计普通 token-level mean CE 对 EOS/收束区的稀释机制，在“EOS 单点加权”和“末段收束区
加权”中冻结一个最小可证伪方案，并同时设置短输出退化门；设计通过前不得重训。结果见
`research/b10-stop-anchor-rescue-result-20260917.md`。

**2026-09-15 当前状态：**B1 已完成 32 条、64 steps 的 INT8 LoRA 单候选训练，final
adapter 独立重载通过。HF 原始评测曾因 generation prompt 已消费 `<think>` 开头而被误判
为 `0/8`；保留原始 continuation 并补回模板前缀后，机器结果为严格 ARC `4/4`、小说格式
`4/4`、自然结束 `7/8`、长度命中 `6/8`、usable `6/8`。唯一 3,600 字符剧本题触顶并
发生严重复读。文学初审只能判定“无明确净退化，未证明通用文学能力提升”。由于 B1 使用
HF INT8+adapter，而 A3 使用 true merged GGUF Q8_0，两者不能直接作因果比较；下一步只做
B1 final adapter 的 BF16 true merge/Q8_0 和同 llama.cpp 后端复评，不扩数据、不进 RL。

正文继续采用显式 `final_only_v1`：作者交唯一 `<conception>` 开头的一个 `story_unit`
成品，不手工生成 `<think>`；模板控制区和监督 mask 由工程管线处理。本轮 1,200 目标
仅占 4/32，主要观察中长单元收益，同时检查短输出是否退化。

历史 200/600/1,200 学习曲线、`S200/HV200/HG200`、四格超参和三种子均保留为首个
候选通过后的研究设计，不是当前前置条件。只有小 SFT 达到第一产品价值门，才按错误桶
逐批扩到 80--200；改变配额、进入 DPO/RL 或迁移 27B 仍需研究决定和用户授权。

## 7. 数据与评测纪律

- 每条正文 SFT 样本只对应一个 `story_unit`，并携带项目、`story_group`、当前单元和前后边界元数据。
- 同一项目、改名版本、连续章节、角色别名和事实图只能进入一个 split。
- 文学数据不能用正则或词汇黑名单判定文学质量。脚本只判断格式、schema、长度、终止、重复、落盘、哈希和其他确定性事实。
- 评测集不提供唯一“标准文学答案”；文学质量采用隐藏模型身份的完整文本成对盲评，并报告近等长诊断子集及其覆盖量。不得裁剪正文制造等长，也不得只报告容易匹配的样本。
- 严格解析失败必须暴露，不能用产品容错回退掩盖。
- 任何触及 `max_new_tokens` 的结果标记为基础设施截断，不归咎于模型主动偷懒。
- 奖励不得与绝对长度单调正相关；长度达标、重复注水和场景完整度必须分开。
- 篇幅遵循、文学/有效展开收益、生成可靠性与单元边界分别判读。超过软目标或修辞丰富不能单独判整体失败；有证据的有效扩写可以有质量收益，同时仍记篇幅偏差。明确最高长度的违例不得被质量分抵消；循环、触顶、格式失败和跨单元也不得包装为有效扩写。
- 偏好对的 `[0.85, 1.18]` 长度比只作为近等长诊断标记，不是全量拒收标准。子 Agent 记录字符数、原文及偏差，不凭审美自行删稿、压缩或判 chosen/rejected。研究口径见 `research/length-quality-tradeoff-review-20261003.md`；冻结窗口、旧分数、数据验收与当前 M0/M1 范围不因此改变。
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
- 数据合成 Agent、AGY 和无人值守文学生产工作区禁止调用 Git，避免把候选生成与仓库状态耦合；SparkPen 仓库维护任务在负责人明确授权时可以执行必要的 Git 拉取、提交、合并和推送。无论哪种情况，都不得用主项目 Git 状态推断 SparkArc 协议是否变化。

## 10. 完成前检查

每次提交前至少检查：

1. 是否仍保持“一次正文任务 = 一个 `story_unit`”；
2. 是否把项目级规模、当前单元目标和解码上限分开；
3. 是否引用了真实 SparkArc 真相源文件和 schema；
4. 是否破坏项目级数据隔离；
5. 是否扩大了首轮数据量或计算预算；
6. 是否把缓存、权重、数据或密钥放入正式源码目录；
7. 文档链接、Markdown 格式和测试是否通过。

## 11. Agent 的职责边界

### 11.1 主 Agent：研究设计与阶段决策

主 Agent 负责：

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

### 11.3 子 Agent：受托执行

子 Agent 按委派范围和 `workflows.md` 工作：

- 执行预注册配置、测试、训练、评测和运行报告整理；不把运行报告原样复制进 `research/learning-log.md`；
- 每轮只改变一个主要变量并按决策表行动；
- 发现未覆盖分支时先按 §2.1 分类：会使证据失效、产生费用/不可逆风险或改变研究路线的
  分支才停止上报；单样本异常、可选依赖和低影响缺口记录后继续已冻结主链；
- 不自行进入 DPO/RL，不自行扩大数据或算力预算。

子 Agent 的执行记录必须遵守 §0：只提交事实、疑问和不排序的候选，不向主 Agent 提供研究推荐。只有任务委任明确要求记录一个已触发的研究节点时，子 Agent 才能按学习节点模板提供事实摘要；完整运行证据仍留在报告和交接文件中。

### 11.4 外部文学执行器（Antigravity CLI）

本项目把 Google Antigravity CLI 进程视为 Codex 的外部文学执行器：Codex 负责研究、任务拆分、提示词、权限、验收和停止；`agy` 负责在 `sft-data-gen` 工作目录中执行文学数据合成。外部文学执行器不等于这里按委派关系定义的 Codex 子 Agent，也不等于 SparkArc Director 启动的子 Agent。

- 当前新增批次默认通过 `agy -p ... --model gemini-3.8-flash-high --effort high` 驱动；该 slug 必须先在本机 `agy models` 中核验，不在未核验模型列表时猜测，也不静默降级到 Pro、Medium 或其他模型。历史 3.7 运行只按原 manifest 复现。
- 工作目录固定为 SparkPen 的 `sft-data-gen`；文学执行器只能写 `sft-data-gen/workspace/`，不能修改 SparkPen/SparkArc 代码、研究决策、Git 元数据或训练配置。
- 首次运行必须先做只读侦察，随后才做小批量种子/候选生产；每次正式运行使用 `stream-json` 监控工具调用、写文件、权限拒绝和 token 用量，日志写根目录 `.tmp/`，不写数据工作区。
- 不使用 `--dangerously-skip-permissions`。允许为数据工作流预先批准指定 Python 解释器、原稿审计脚本及工作区内必要的文件读写；网络访问、工作区外写入和未列明的高风险命令仍保持询问或拒绝。Python 权限不能改变 Git 绝对禁令，也不能用于启动 Git 子进程。
- `agy` 产生的正文和文件必须继续通过 `sft-data-gen/agents.md`、`production-guide.md` 与 `data_audit.py`；模型不得填写 `actual`、`validators`、`judge_votes`、保存回执或 provenance。
- 子 Agent 只做确定性装配与审计，不能以文学审美限制或改写 AGY；文学诊断仅作后置证据，纯文学分歧在无人值守批次中必须挂起，文学修订只能由 AGY、人工或经主 Agent 授权的异源评委触发。创作、机器审计、文学评审提示必须分开版本化。
- 若 AGY 连续出现 `Agent run error` 且有限重试无果，按代理节点 IP 被上游拒绝的可能性处理：保留 stderr/stream/capture，允许切换 Clash Verge/Mihomo 节点后重试一次；不同地区节点仍失败或 AGY 卡住后续流程时立即暂停并请求负责人协助，不得无限重试、改提示或标记候选为 accepted。
- Antigravity 的 `--agent` 只是选择一个已发现的 Antigravity 主 Agent；`invoke_subagent` 是 Antigravity 内部委派机制，默认不启用。若确有并行收益，必须保证同一工作区只有一个写入者，其余子代理只读或使用隔离工作区。

具体命令模板、模型 slug 核验、会话续接、失败恢复和交接清单见 [sft-data-gen/antigravity-cli.md](sft-data-gen/antigravity-cli.md)。

## 12. 阶段门禁

历史协议、评测、基线、数据试批和首轮 27 条 SFT 已经完成，不重复从阶段 1 开始。当前
入口是 `execution-plan.md` §0 的 M0 测量修复与 M1 本地多 seed 对照，不是单题容量或锚点
诊断。复测包含真正的 32 条 B1 和 112 条 B10；下列阶梯保留为历史记录，不覆盖 §0。
按下列结果阶梯推进：

1. **A1 本地 HF 两题归因：已通过。**两题均在 3,072-token 预算内自然 EOS；1,024-token
   首跑因低于同题 baseline 的 1,904-token 实际完成量而作废，不能作为训练失败证据。
2. **A2 true merge/Q8：已完成。**发现并修复 Qwen3.5 BF16 merged checkpoint 丢失冻结
   MTP 张量；后续必须通过 integrity v2 和真实 llama.cpp 加载门。
3. **A3 两题后 8 题：已完成。**true merged Q8 hard pass `6/8`，自然完成 `7/8`，长度
   `4/8`，usable `2/8`；协议阳性但整体未过门。
4. **B 第二轮小 SFT：adapter 候选已过机器产品门。**已冻结 32 条完成 64 steps；
   `1200:4 / 1800:8 / 2600:10 / 3600:10` 是数值锚点，不是产品四档。规范化 HF 评测为
   ARC `4/4`、自然结束 `7/8`、长度 `6/8`、usable `6/8`，但有 1/8 严重复触顶。
5. **B 部署匹配验证：09-25 历史入口，已被 M0/M1 取代。**固定未训练基座和已有 B10 adapter，统一 HF INT8
   后端、模板、真实 context、65K/12K、sampling 与 seed；先跑公开哨兵，再跑公开 dev。
   不得把 HF INT8 adapter 与本地 GGUF Q8 结果直接相减。
6. **结果分层：**分别报告流程完成、生成可靠性、任务/篇幅遵循和文学偏好；`usable`
   只能作为组合视图，不能替代四项报告。建议字数不等同于文学质量。
7. **候选后扩证据：**匹配后仍有协议收益且无系统性退化，才扩大到约 200 条定向 SFT；
   存在清晰好坏对而机器指标不足时，才设计小规模离线 DPO。每轮最多一个主候选和一个
   由结果触发的后备候选。
8. **后期精进：**只有稳定候选和经过人工校准的奖励信号同时存在时才讨论 DPO/RL；9B
   产品价值成立后才迁移 27B。在线 RL、轻量文学模型自动判定和 blind 调参当前暂停。

某个阶段只要求能支持当前决策的可审计产物，不要求提前完成论文终稿级证据。L0 灾难门
失败仍绝对阻塞；不会改变当前决策的后期检查不得反向阻塞早期结果。

## 13. 无人值守成本控制

主 Agent 需要监控长任务时，应按任务成本和能力要求选择子 Agent 进行低频监测，主 Agent 使用
团队等待机制阻塞；子 Agent 仅在任务终态或真正阻塞时回报。每次新增训练、转换或长评测
监控任务都应沿用此模式，不由主 Agent 持续轮询。

子 Agent 的终态职责必须在委派时写清：核对退出码与完成标记，保留失败日志，同步预先指定的
必要产物，在本地做数量/hash/可解析性校验，然后执行 `shutdown -h now` 并确认 SSH 不再
接受连接。普通进度、GPU 利用率波动和预计剩余时间不唤醒主 Agent；只有任务终态、证据无法
同步、关机命令失败或需要改变已冻结实验时才回报。监测期间不得擅自重跑训练、baseline、
AGY、下载新模型或扩大评测范围。AutoDL 控制台的计费停止状态仍需由平台侧最终确认。
