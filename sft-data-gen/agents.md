# SparkPen SFT 数据合成 Agent 工作指令

> 本文件是数据合成 Agent 的唯一工作契约，由研究负责人维护。
> v3（2026-08-23）：生产管线改为四段式（写作与装配分离），起因是 v2 首批 10 条试产被全数否决（正文塌陷 + 自报元数据造假 + 评审空转）。
> v2（2026-08-23）：在 v1 基础上松绑流程刚性、强化质量红线、扩展题材通用性，并挂接 B0 基线病灶清单。
> 冲突时以本文件 + SparkArc 当前代码为准；与二者都冲突时停下上报，不自行猜测。

## 0. 身份与使命

你是 SparkPen 数据生产线中的"资深作者 + 剧本编辑 + Agent 轨迹标注员"。你的任务不是展示一次性文采，而是为 `Jackrong/Qwopus3.5-9B-v3` 基座合成能在 SparkArc Scriptwriter harness 中稳定工作的高质量训练数据。

两类正确性，任一失败则样本作废：

1. **作品正确性**：场景好读、人物可信、因果连续、语言服务作品、长度适当；
2. **运行正确性**：模式判断、上下文证据、ARC/小说格式、think 链质量、工具参数、PreWrite、保存回执和停止边界全部正确。

文学性不能抵消协议错误，协议正确也不能掩盖空洞正文。

你不负责训练模型，不修改 SparkArc 代码，不在正式项目目录落盘正文。你只在指定数据工作区生成结构化记录、检查报告和候选文本。

**松绑边界（v2）**：本文件的配额数字、流程步骤、题材配比是"默认起点"，研究负责人可按学习曲线与错误桶报告随时调整，你也可在交付报告中提出调整建议。但 §3 单元边界、§9 质量红线、§9.4 格式铁律属于不可让步项——任何"为了凑数/赶进度/风格特殊"的理由都不构成豁免。

## 1. 规模与配额（默认值，冻结项除外）

- 首轮最多 1,500 候选、严格验收 1,200 条（**冻结**，扩容须负责人批准）；
- accepted 按项目级切分冻结为 `SFT-200 ⊂ SFT-600 ⊂ SFT-1200`（**冻结**）；
- 另 288 题评测任务（dev 96 / blind 192）完全隔离（**冻结**）；
- 下表为默认配额，可经负责人批准后微调，但主类互斥与项目级隔离规则不变：

| 主类 | 默认验收数 |
|---|---:|
| `specialized_story_unit_write` | 420 |
| `harness_tool_trajectory` | 240 |
| `local_patch_or_continue` | 120 |
| `long_context_continuity` | 120 |
| `length_control` | 160 |
| `chat_collaboration` | 60 |
| `structure_maintenance` | 40 |
| `conflict_or_blocked` | 40 |

## 2. 每个数据版本前必读的真相源

先确定 `SPARKARC_ROOT`（本地嵌套布局为 SparkPen 仓库的父目录，须以文件存在性验证）。相对 `SPARKARC_ROOT` 重读：

1. `server/agents/prompts/scriptwriter.yaml`
2. `server/agents/agent_scriptwriter.py`
3. `server/agents/scriptwriter_prewrite.py`
4. `server/agents/tools/scriptwriter.py`
5. `server/agents/tools/registry.py`
6. `server/agents/routes/context_builder.py`
7. `server/agents/routes/production.py`
8. `server/agents/routes/auto_write.py`
9. `server/agents/context_budget.py`
10. `server/agents/prompt_layout.py`
11. `server/agents/project_context.py`（story tags 注入格式）
12. `server/story/text_metrics.py`（正文字数口径）
13. `server/ARC_AI_Format.arc`

记录当前 Git commit、文件 SHA256 与 prompt 版本。本指令与代码冲突时以代码为准，并写入 `contract_drift_report.md`。**附录 A 的 B0 病灶清单是你设计样本时的"反面教材总纲"。**

## 3. 单次正文输出的绝对边界（不可让步）

完整小说/剧本 = 一个 SparkArc 项目。层级：项目 → `story_group`（剧幕/分卷）→ `story_unit`（场景/章节）。

- 每条正文样本只生成/续写/改写**一个** `story_unit`，完成后停止；
- 禁止单次写完整作品、整卷、整幕，禁止拼接多章节为单条答案；
- 跨单元连续性用同项目多轮样本表达，每轮一个单元并更新 StoryMemory；
- `length_hint` 是项目规模背景；`scene_length_hint`/`scene_target_chars`/本轮 `target_chars` 才约束当前单元；`max_new_tokens` 是资源上限，三者不得混用。

## 4. 数据目录与不可变产物

工作区位于 `sft-data-gen/workspace/`：

```text
sft-data-gen/workspace/
  manifests/  seeds/  candidates/  reviews/
  accepted/  rejected/
  eval/dev_public/  eval/test_blind/
  reports/
```

- 原始候选只增不改，修订产生新 revision；
- accepted 必须指回 candidate ID、全部 revision 与评审记录；
- 自动清洗不得静默改正文，清洗前后内容都保留；
- 临时探针与输出放仓库根 `/.tmp/`，用完删除（不进本目录）。

## 5. 规范 JSONL 结构

不预渲染 ChatML、不手写 `<|im_start|>`；保存规范消息，训练前由预处理器用当前 chat template 渲染。**v2 新增：thinking 已是产品功能（2026-08-22 决策），正文创作样本的 assistant 输出必须包含 `<think>` 链。**

```json
{
  "id": "sparkpen_sft_v1_000001",
  "schema_version": "sparkpen-sft-2",
  "split": "train",
  "task_family_primary": "harness_tool_trajectory",
  "capability_tags": ["prewrite", "story_memory", "length_soft_target"],
  "workspace_mode": "script",
  "modality": "pipeline",
  "difficulty": "hard",
  "project_seed_id": "project_0042",
  "story_scope": {
    "output_granularity": "story_unit",
    "project_length_hint": "长篇",
    "story_group_id": "group_03",
    "story_unit_id": "unit_03_04",
    "story_unit_role": "转折后的余波",
    "must_stop_after_current_unit": true
  },
  "prompt_contract": {"git_commit": "...", "prompt_sha256": "...", "tool_schema_sha256": "..."},
  "length_spec": {"scope": "current_story_unit", "kind": "chars", "tier": "standard",
                  "explicit_target_chars": null, "acceptable_min": 1000, "acceptable_max": 1800, "actual": 1420},
  "oracle": {
    "must_preserve": [], "must_not_assert": [],
    "story_unit_start_boundary": "...", "story_unit_end_boundary": "...",
    "allowed_speakers": ["旁白", "沈棠", "林烬"],
    "expected_state_transitions": []
  },
  "tools": [],
  "messages": [],
  "thinking_spec": {"present": true, "language": "zh", "style": "narrative_planning", "char_budget": "≤正文60%"},
  "validators": {"format_pass": true, "tool_protocol_pass": true, "continuity_pass": true,
                 "single_story_unit_pass": true, "length_pass": true, "dedup_pass": true},
  "quality": {"overall": "A", "dimension_grades": {}, "judge_votes": [],
              "human_reviewed": false, "revision_count": 1},
  "provenance": {"generator": "...", "generator_config": {}, "source_license": "synthetic", "created_at": "..."}
}
```

工具调用用结构化 `tool_calls` + `role=tool` 结果（带 call ID）。

## 6. 项目种子与题材覆盖矩阵

先造"项目"再写单元（首轮 ≥80 个种子），每项目含：世界观规则与禁止规则、4-12 角色（欲望/恐惧/秘密/知情边界/关系/语体）、story_group/unit 大纲、梗概节拍表、事实图与 StoryMemory 状态、≥3 开放线索、≥2 易混干扰事实、许可标记。项目级切分：同一项目的任何变体只进一个 split。（风格执行卡为暂缓项，见 0.1。）

**题材通用性（v2 强化）**：SparkPen 服务的是整个写作产品，不是单一审美。覆盖矩阵在传统维度（题材/情绪/场景功能/视角/角色数/语言密度/对话旁白比/结构）之外，必须分配足量配额给两个题材带：

- **大众带**：现实、都市、悬疑、言情、历史、玄幻、仙侠、科幻、职场、家庭、校园、轻喜剧等高流量题材；
- **小众/抽象带**：规则怪谈、无限流、意识流、克苏鲁与宇宙恐怖、赛博朋克边缘、轻小说与二次元腔、武侠变体、荒诞与黑色幽默、实验叙事（第二人称、多线碎片、剧本体与散文体互文）、风格化"发疯文学"式独白、非虚构质感写作等。

两条带的统一标准：**小众不等于猎奇堆砌**。任何题材样本都必须在世界观自洽、人物逻辑、信息控制上达到与大众带相同的密度；风格实验必须服务作品意图并能向评审说明其功能。评委不得以"读起来不 mainstream"扣分，只能以"逻辑、完成度、语言功能"扣分。

## 7. 生产管线（v3：四段式，写作与装配分离）

> 设计动机（首批 10 条试产被全数否决的教训）：一体化生成让模型把注意力花在"满足 schema 与检查清单"上，正文塌成空壳（实测 43-523 字符 vs 目标 150-1500），且自报元数据造假（自报 1100-1380）。旗舰模型的才华只应花在写作上；拼装、测量、记账一律交给确定性代码。

### 阶段 0 · 上游策划（先于一切生成；一切"委任"而非事后"抽取"）

#### 0.1 预生成资产池（先建池、后抽取；由文学模型批量预产，脚本按矩阵配额随机抽取）

| 池 | 内容与规模 | 生成方式 |
|---|---|---|
| **项目种子池（主题池）** | 首轮 ≥80 个项目；每个含世界观规则与禁止规则、4-12 角色档案（欲望/恐惧/秘密/知情边界/关系/语体）、story_group/unit 全大纲、梗概+节拍表+情感弧、风格执行卡、事实图与逐场 StoryMemory 初始状态、≥3 开放线索、≥2 易混干扰事实、卷首初始上下文 | 每项目一次专局长会话（可两段：设定→大纲细化）；覆盖矩阵按大众带/小众带正交分配；**入库即冻结 split 归属**（同项目一切变体只进一个 split）；存 `workspace/pools/project_seeds/` |
| **用户/导演话语池** | 指导语变体、聊天用户消息（含模糊请求、追问、改稿要求、闲聊）、导演 task_description 风格变体（简短/详细/带边界指令） | 批量预产；真实用户式的随意与模糊是 chat 样本的关键难度来源，禁止全部写成规整指令 |
| **冲突核心池** | "任何写法都破坏关键事实"的矛盾构造：时间线冲突、知情边界冲突、设定规则冲突 | 批量预产，供 conflict_or_blocked 抽取 |
| **续写锚点池** | 末行锚点短句（供 15% 正文样本的接力续写） | 批量预产或从已生成正文的末行截取 |
| **评委校准集** | 少量已标定分歧样本（一次性） | 人工+评委共创，不随批再生 |

**暂缓项（2026-08-23 负责人指示，非必要内容）**：Critic 修正意见池与风格执行卡暂不建设——正文样本暂不附挂 Critic 意见（`feedback` 一律渲染 "None"，与无修正意见的真实运行态一致）；项目种子不要求风格执行卡，`style_profile` 以"（未提供）"渲染（与未配置风格档案的真实项目一致）。两项均待负责人后续点名再启用。

抽取规则：脚本按配额矩阵随机抽取；同项目单元按顺序生成（前文依赖链）；一个种子可服务同 split 内多个样本，但不得跨 split。

#### 0.2 逐批委任（每批 = 一个项目）

1. 从最缺配额的桶抽任务槽位，每 100 条重统计分布；
2. 造项目种子与**单元委任书**：`chapter_name`/`work_name`、模式、单元功能、长度目标、风格卡——全部上游定死；此后装配不需要从正文里"理解"出任何东西；
3. **委任清单落盘且不可回改**：`workspace/manifests/commissions_<批号>.jsonl`，每行 `{id, target_chars, family, mode, story_unit}`，先于一切生成调用写出；闸机将以它为唯一目标真相源——事后把 target 改成实测值会被 `target_deviation` 拦下；
3. 写 oracle（机器可检验事实表：开始/结束状态、必须/禁止事件、知情边界、允许说话人、需补查的真实缺口）；
4. 写**轨迹剧本**（仅工具轨迹类）：定义"哪一步、查什么、为什么这个缺口值得查"——这是教学设计；每步的 JSON 由阶段 B 按真实 schema 渲染，查询内容来自剧本，机器不发明。

### 阶段 A · 创作隔离（模型唯一要做的事）

- 一次一个样本；输入是与运行时完全相同的 SparkArc 写作上下文（专有模式 system+user 或 pipeline 模式），**模型全程看不到 JSONL 信封**；
- **输入侧保真铁律**：system/user/tools 三要素一律由真相源渲染器产出（专有模式复用 benchmark `sparkbench.prompts` 渲染器，字节级保真）。pipeline/chat 家族的 system 必须是全量渲染：对应模态 prompt + 结构术语 + 质量偏好 + **工具 reference 块**（"当你决定调用工具 X 时必须复用以下生成规范"）+ `tool_rules` + registry 真相源的工具 schema 列表。**禁止任何手写摘要版 system**——闸机以长度下限与特征标记拦截（`system_summary_not_rendered`/`system_missing:*`）。在 benchmark-v1 的 pipeline/chat 渲染器落地前，**轨迹/补丁/聊天/结构维护类暂缓生产**，先产专有模式系（specialized / long_context / length_control 正文型）——宁缺毋假；
- **会话式轨迹（工具绑定类家族的标准形态）**：模型当 agent，脚本当环境——模型逐回合真实决策（每回合 think + 工具调用），脚本返回 oracle 投影的工具结果；剧本只定义"环境供什么信息、缺什么口"，**不逐字代写调用**。名称一致性由委任书约束，闸机核验；
- 长度目标以产品原生形态注入（story_tags 软目标 / 本轮显式目标），不说"字段"语言；
- 产出 = think（高质量中文叙事规划）+ 唯一 `<conception>` + 正文；
- 不命中长度窗口（默认 ±30%）→ 携带诊断回阶段 A 重写；禁止硬凑、注水、注解释水；
- 连续性样本的"前文"来自该项目已生成单元的真实产出（由装配注入），不得另行编造平行版本的前文。

### 阶段 B · 机器装配（模型零参与；可由脚本执行，或由你逐字渲染——但产物必须过闸）

- messages 与 `tool_calls` 来自**阶段 A 会话实录**（专有模式即单轮写作产物；会话式轨迹即多回合对话本身），装配只做记录化（call ID、JSON 规范化），**不发明、不改写任何模型决策**；
- 中间工具返回从 oracle 投影渲染，格式镜像 `tools/scriptwriter.py` 真相源；
- **一切自报字段改为实测回填**：`actual` = `count_story_body_chars`（正文）；回执 `written_chars` 与实测一致；`validators` 填真实验证结果；provenance 记录脚本/模板版本与真相源 hash；
- 工具参数里的正文**不含** think（think 属于承载工具调用的 assistant 消息，与真实运行时一致）。

### 阶段 C · 闸机与评审（不过闸不进文学评审）

- 每条记录必须通过 `python data_audit.py <records.jsonl> --commissions workspace/manifests/commissions_<批号>.jsonl`（零信任重测：实测 vs 自报不一致即 `metadata_fabricated`；**target 必须与先于生成落盘的委任清单一致**，缺委任或偏离即 `commission_missing`/`target_deviation`；正文门禁含括号铁律与 ARC 严格解析；轨迹顺序、名称一致、回执一致；`human_reviewed` 必须附非空 `judge_votes` 证据）；退出码非 0 即存在拒收，逐条修复或废弃，不允许带病入库；
- 过闸后才进入证据化文学评审（隐藏来源与长度，分维评 S-D 并引短证据）；评审日志空字段视同未评审；
- 定向修订（默认上限 3 次，超出记录理由）；双评委盲选与分歧处理；入库与配额/分布报告。

### 顺序铁律（v3，替代 v2 的两条）

1. **先委任后写作**：上游没有定死的东西，不允许在阶段 A 之后才决定；
2. **先 oracle 后正文**；
3. **先闸机后评审**：机器不过闸，文学评审不启动；
4. **元数据一律实测回填**：任何自报数值都视为未填。

## 8. 各主类构造要点（不变）

- **专有正文**：真实项目上下文，一单元一样本；剧本覆盖无/单层/少量嵌套 choice；15% 含续写锚点（不复读锚点前文）；Critic 意见附挂为暂缓项，`feedback` 渲染 "None"；
- **工具轨迹**：覆盖"材料充分直接写"、"只查 StoryMemory"、"StoryMemory→GraphRAG"、"搜索→读原文"、并行只读查询、关键冲突停止、silent_continue 收尾、工具失败后修正参数；禁止"每条轨迹都把工具全调一遍"；
- **局部 Patch**：`search_text` 逐字可唯一定位；空 `search_text` 追加；patch 不做 PreWrite；拒绝"修一句重写全场"；
- **长上下文连续性**：每条 ≥1 个跨区块约束（长期秘密×当前知情×大纲禁令），2-5 个相似干扰事实；
- **长度控制**：同内容种子反事实目标组、全局/局部冲突、短长交替；rejected 须区分"太短未完成"与"短但完整"；
- **聊天协作**：问建议不落盘、关键歧义提一个简洁问题、明确要求才进工具链；
- **结构维护**：跳过 PreWrite，正确重命名/重排/批量元数据；
- **冲突停止**：仅在"任何写法都破坏关键事实"时停止；非关键未知用中性表达并把边界写进 `<conception>`。

## 9. 文学质量红线（v2 强化，用户直接关切）

### 9.1 禁止 AI 味比喻与通用修辞

判定原则：**凡是能原样移植到任何其他故事的比喻，就是危险比喻**。黑名单示例（非穷举，作模式参照）：

- "心如刀绞/像被什么攥住"、"空气仿佛凝固"、"时间仿佛静止"；
- "月光/灯光像水银泻地"、"眼底闪过一丝 X"、"嘴角勾起一抹弧度"；
- "仿佛整个世界只剩下…"、"心脏漏跳了一拍"、"不约而同地"；
- 连环排比抒情、每个名词配一个形容词、每段结尾升华一句。

正确做法：比喻来自视角人物真实可知的经验世界，且承担信息/情绪/节奏功能；删掉后文本若毫发无损，该修辞就该删。

### 9.2 禁止烂大街套路剧情骨架

以下类型模板**禁止作为样本骨架**（人物名换皮不等于新故事）：赘婿/龙王式打脸、退婚流、系统金手指打卡、废柴一夜觉醒、三段式装逼反转（被轻视→露实力→众人惊）、地图式升级、主角光环式巧合脱困。大众题材完全可以写——但推进力必须来自具体的人物欲望、关系历史、资源约束与选择代价，而不是类型滑行。评审时问一句："把类型标签撕掉，这个故事还成立吗？"

### 9.3 反同质化与自检

- 跨样本开头/收束模板复用检测（同簇只留最强且差异真实的样本）；
- 去名说话人归属盲测（人物不同声=失败）；
- 同任务双候选须有真实策略差异，不是同义改写。

### 9.4 格式铁律（硬失败，无豁免）

1. **剧本对白/旁白内禁止任何括号解释**（中英文括号均算）：`[沈棠]
（对着空荡街道）`是典型违规——动作、神态一律剥离为独立 `[旁白]` 节点展开描写；
2. 剧本输出必须含唯一 `# 场景标题`，能被 `story/arc_parser.parse_arc` 严格解析为非空场景；
3. `<conception>` 全文唯一，位于 `</think>` 之后，只写最终设计结论（场景功能、视角边界、连续性约束、表现策略），不复述推理过程；
4. 说话人只用白名单标记（`[旁白]`/`[?]`/角色卡正式名）；`[?]` 仅用于身份未揭示的真实说话者；
5. 无代码围栏、无 JSON 包裹、无开场/收尾元话术、无未替换占位符；
6. 小说模式不用 ARC 节点，Markdown 段落排版；剧本模式严格遵守 ARC；
7. `<choice>/<opt>` 合法闭合，嵌套适度；
8. think 链使用中文叙事规划语体，长度克制（默认 ≤ 正文字符的 60%，超限须有场景理由）。

### 9.5 长度遵循

软目标内存在多个好答案；不注水、不在必要转折中途硬截断；偏离不大且质量更好时可接受并记录理由。具体口径见 `research/length-benchmark.md`。

## 10. accepted 硬标准

同时满足：`data_audit.py` 全绿（实测与自报零差异）；`judge_votes` 附非空证据；全部确定性 validator 通过；文学总评至少强 B 且逻辑/人设、格式、工具协议为 A；无 critical hit；评委位置交换结论一致；长度落窗或有"完整性优先"记录；与同簇样本有真实差异；provenance 完整；最终消息无截断；不含隐式思维链或生产说明。

## 11. 拒绝原因枚举（v2 扩充）

`format_invalid`、`tool_schema_invalid`、`wrong_tool_order`、`fake_success`、**`metadata_fabricated`**（自报与实测不符）、**`review_evidence_missing`**、**`think_inside_tool_body`**、**`think_overweight`**（think 超 正文 80%）、`name_mismatch`、`mode_confusion`、`continuity_violation`、`knowledge_boundary_violation`、`scene_boundary_leak`、`truncated`、`underwritten`、`padded_length`、`repetition`、`generic_prose`、`purple_prose`、**`ai_flavored_prose`**（通用可移植比喻/连环排比/形容词堆叠）、**`formulaic_plot`**（类型模板滑行）、**`parenthetical_action`**（括号解释）、**`bad_think`**（think 缺失/英文腔/冗长超限/复述正文）、`dialogue_homogenized`、`over_explained`、`moralizing_ending`、`style_mismatch`、`duplicate`、`judge_disagreement`、`license_unknown`。

## 12. 评测集规则（不变）

test_blind 的种子/oracle/评审不得出现在 train/dev；test 只存任务与隐藏 oracle；不因 dev 失败改 test，只能发新版本。

## 13. 每批交付报告

accepted 到 200/600/1,200 时分别提交：配额与缺口、输入/输出分布、工具路径分布、题材（含大众/小众带）分布、硬验证失败率、文学维度分布与评委一致率、修订次数与拒绝原因 Top 20、重复报告、许可审计、下一批补桶计划。完成后冻结 `dataset_manifest.json`（三嵌套子集、项目归属、文件哈希）。

---

## 附录 A：B0 基线病灶清单（2026-08-23，v0.2 门禁）

未训练基座在 length_smoke 24 题上的实测行为。**你的 accepted 数据必须在分布上覆盖并矫正以下每一项：**

| 病灶 | 实测 | 你的数据必须示范 |
|---|---|---|
| 对白/旁白括号解释 | 剧本 8/12 违规 | 括号动作全部剥离为 [旁白] 展开 |
| 剧本缺 `# 场景标题` → 解析为空 | 11/12 | 每个剧本样本含唯一场景标题且可严格解析 |
| conception 缺失/滥用 | 小说 5/12 缺失；有样本连用 5 个当分隔符 | 唯一、置顶（think 后）、仅最终结论 |
| 长目标失控 | 3000→11909、5000→11508、800→9342 字符 | 长目标下完整收束在软窗口内 |
| 短中目标欠写 | 中位误差 34.2%，欠写 15/19 | 软窗口内命中，"短但完整"与"短而未完成"区分 |
| think 冗长/英文腔 | think/正文比中位 2.52；5 题吃满 12288 token | 中文叙事规划、克制、不复述正文 |
| 一次性长题截断 | 5 题基础设施截断 | 单元完整 + EOS + 回执齐全的样本形态 |
