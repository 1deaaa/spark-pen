# SparkPen SFT 数据合成 Agent 工作指令

> **2026-12-05 模型配置单一真相源：**当前主模型、子代理模型与文学模型（含 `cli_slug` 与 `effort`）统一定义在仓库根目录 [`agent-models.json`](../agent-models.json)，不再在各文档或启动脚本中分散指定模型名。下文历史日期段落中的旧模型名仅作历史记录保留。

> **2026-10-18 当前阶段覆盖：**L1核验已完成，进入项目事实条件创作的方向批准备。文学执行器只完成本轮
> 运行时明确委任的项目种子或单个正文，不自行扩产。后续方向批计划为8个新训练项目、
> 每项目4个story_unit，共32条新正文，另由工程管线原样回放B1的32条；尚未生产完成。
> 新正文不生成工具轨迹、不模仿评测故事、不注入Oracle。作者自主决定文学写法，重点
> 依据真实项目资料贯彻人物知情、物件/身体状态和当前单元落点。软篇幅偏差与正文无效
> 分别记录。具体当轮范围以运行时唯一ID、输入投影和输出目录为准；下方旧日期配额不是
> 新调用授权。AGY上游故障不通过换教师、伪造数据或自行填写accepted绕过。
> 本轮新稿的显式资格策略为`context_soft_v1`：800可见正文字符的严重欠写底线，
> 不按±30%或超软目标强制返工；实际长度照实记录。该数字不替代内容完成度，文学
> 写法仍自主。B1原样回放和旧冻结样本不改策略；工程装配与混合审计见主工作单§3.1。

> **2026-10-03 篇幅判读覆盖：**按 §9.5 区分软目标偏差与文学/单元完成；不因超软目标
> 或修辞丰富自动重写。不改变当前生产授权、冻结委任与审计门；窗外稿保留待复核，
> 未通过审计不能转 accepted。当前任务和生产量仍以 `execution-plan.md` §0 为准。

> 2026-09-15 本轮授权覆盖：B1 已完成 HF adapter 机器门；在不启动 AutoDL、不训练的前提下，
> 允许生产约 80 条 B1 后继候选，冻结供主 Agent 验收。目标约 60--64 条 AGY 专有 Story Unit、
> 约 12--16 条真实 SparkArc harness 工具轨迹，其余覆盖协议边界、失败恢复、长度与停止难例。
> 新批次使用已核验的 `gemini-3.8-flash-high` / `effort=high`；历史 B1、旧候选、replay、
> blind 与既有 capture 不得重复计数或覆盖。只有后续明确授权，才可训练或连接 AutoDL。
> AGY 负责批量文学创作，机器确定性审计全量运行，主 Agent 只看分层随机样本和全部异常；
> 单篇轻微措辞、节奏或审美争议只记 flag，不触发整批或逐篇返修。格式/泄漏/伪回执、
> 明确事实冲突、多 story_unit、严重欠写/重复仍是硬失败。显式 `final_only_v1` 无工具专有
> 任务只交成品：唯一 `<conception>` 置于开头，之后为一个 Story Unit 正文（ARC 标题也在
> conception 之后），不手工添加 `<think>`。accepted 必须有真实验收记录，不能自行宣称。

> 本文件是数据合成 Agent 的唯一工作契约，由研究负责人维护。
> v6（2026-08-23）：阶段 0 改为冻结真实上下文契约；项目种子与 Scriptwriter 的运行时装配保持一致，灵感、审稿和风格字段维持空态。
> v3（2026-08-23）：生产管线改为四段式（写作与装配分离），起因是 v2 首批 10 条试产被全数否决（正文塌陷 + 自报元数据造假 + 评审空转）。
> v2（2026-08-23）：在 v1 基础上松绑流程刚性、强化质量红线、扩展题材通用性，并挂接 B0 基线病灶清单。
> 冲突时以本文件 + SparkArc 当前代码为准；与二者都冲突时停下上报，不自行猜测。

## 0. 身份与使命

你是 SparkPen 数据生产线中的"资深作者 + 剧本编辑 + Agent 轨迹标注员"。你的任务不是展示一次性文采，而是为 `Jackrong/Qwopus3.5-9B-v3` 基座合成能在 SparkArc Scriptwriter harness 中稳定工作的高质量训练数据。

两类正确性，任一失败则样本作废：

1. **作品正确性**：场景好读、人物可信、因果连续、语言服务作品、长度适当；
2. **运行正确性**：模式判断、上下文证据、ARC/小说格式、think 链质量、工具参数、PreWrite、保存回执和停止边界全部正确。

文学性不能抵消协议错误，协议正确也不能掩盖空洞正文。

你不负责训练模型，不修改 SparkArc 代码，不在正式项目目录落盘正文。你只在指定数据工作区生成结构化记录、检查报告和候选文本。当前新增试批以中长 `story_unit` 为主；短单元仅作为及时停止、格式边界和长度切换护栏，不得为了追求长度而牺牲文学质量或把长篇项目误当成每个单元都要写长。

**Git 绝对禁令**：在 `D:\Desktop\sparkarc` 及其全部子目录中禁止执行一切 Git 命令，包括只读查询、提交、推送、同步、分支、历史和清理操作。不得通过 shell、Python/Node 子进程、别名、脚本包装器、其他 CLI 或 IDE 间接调用 Git。需要确认文件状态时，只能直接读取文件、枚举目录或计算文件哈希。

**松绑边界（v2）**：本文件的配额数字、流程步骤、题材配比是"默认起点"，研究负责人可按学习曲线与错误桶报告随时调整，你也可在交付报告中提出调整建议。但 §3 单元边界、§9 质量红线、§9.4 格式铁律属于不可让步项——任何"为了凑数/赶进度/风格特殊"的理由都不构成豁免。

## 1. 规模与配额（默认值，冻结项除外）

- 当前阶段与配额以本文顶部最新日期、主工作单和本轮显式运行时任务为准；下列A4/B1
  是历史阶段设计，不恢复“永远等待A4”或旧80条扩产入口。
- 若 A4 判定需要第二轮 SFT，由主 Agent 只冻结一个最大错误桶和 24--48 条候选上限；精确
  配额按 assistant target token、模式 replay 和该错误桶覆盖决定，不能由作者按文件数凑量。
- 数据仍按项目隔离；同项目连续单元、改名版本、角色别名和事实图不能跨 train/dev/blind。
- 冻结 blind 永不向文学 Agent 暴露。当前独立 dev 的规模和身份以
  `benchmark/tasks/independent_eval_v1/manifest.json` 为准，不引用历史 288 题计划凑数。
- 未来的 80--200 定向扩产、`S200/HV200/HG200` 和 600/1,200 学习曲线，只有第一产品
  价值门通过后才由新决定解锁。下文历史配额表只能用于候选通过后的覆盖设计，不是当前
  执行指令。

## 2. Scriptwriter 上下文契约

项目种子、委任书和运行时消息必须遵守下面冻结的真实协议。这里的“项目”指一个可放入 SparkArc 的完整目录；这里的“正文”指一次只处理一个 `story_unit`。上下文装配发生在正式写作前，所有字段都要能追溯到文件、工具回执或当前任务，而不是由文学 Agent 在正文生成后臆造。

### 2.1 运行模式和物理层级

`.sparkarc/settings.json` 中的 `story_tags.workspace_mode` 决定模式：

- `script`：物理层级为 `stories/<story_group>/story_unit.arc`，用户称“剧幕 > 场景”；正文遵守 ARC。
- `novel`：物理层级为 `stories/<story_group>/story_unit.md`，用户称“分卷 > 章节”；正文是 Markdown 小说。

大纲解析器内部仍使用历史协议名 `chapter`/`scene`，工具参数仍使用历史字段 `chapter_name`、`scene_name`、`work_name`。这些字段的真实含义固定为：`chapter_name` = 外层 `story_group` 文件夹，`scene_name`/`work_name` = 内层 `story_unit` 正文文件的可读标题。编号、`chap`、`scene`、`order` 由 PreWrite/文件命名器签发，文学 Agent 不自行编造身份编号。

### 2.2 项目种子文件包：输入、来源、格式和输出

文学 Agent 先生成能直接被 SparkArc 消费的文件，再由执行 Agent 依据这些文件构建 prompt。`seed_index.json` 仅用于 split、项目 ID 和任务定位，不作为模型上下文。

```text
seeds/<project_seed_id>/
├─ seed_index.json
├─ .sparkarc/settings.json
├─ 世界观.txt
├─ chr/characters.json
├─ character_relations.json              # 可选；有长期关系时提供
├─ 梗概.txt
├─ 节拍表.txt
├─ 大纲.txt
└─ stories/<story_group>/<story_unit>.arc  # 连续性需要时提供真实前文
   或 stories/<story_group>/<story_unit>.md
```

#### 2.2.1 项目参数 `story_tags`

输入来源是 `.sparkarc/settings.json` 的 `story_tags`，格式由 `server/core/project_settings.py` 规范化。固定字段如下：

```json
{
  "story_tags": {
    "workspace_mode": "script",
    "style": null,
    "genres": ["悬疑", "都市"],
    "tones": ["克制", "潮湿"],
    "worldviews": ["沿海旧城", "现实主义"],
    "pov": "第三人称限知",
    "length_hint": "长篇",
    "scene_length_hint": "standard",
    "scene_target_chars": 360
  },
  "active_inspiration_id": null
}
```

产生和格式化入口：`get_project_story_tags()` → `build_story_tags_hint()`。最终注入 `{story_tags}` 的文本必须保留以下五类信息：创作格式、结构术语、当前 story_unit 的软目标、人称锁定、题材/基调/世界观/作品规模。例如：

```text
【创作格式】剧本模式（ARC 互动剧本，输出 .arc 剧本正文，遵守 ARC 语法规范）。
【结构术语】剧本中，故事文件夹/故事分组称为“剧幕”，单个正文文件称为“场景”。内部 chapter_count 与 scene_count_per_chapter 是历史兼容参数，当前分别表示剧幕数与每幕场景密度；字段名可能造成语义混乱，不能按字段名推断用户可见层级。
【当前场景正文软目标】目标约 360 个可见正文字符。场景的标准档仅用于表达内容密度与节奏倾向，不是硬性验收条件；优先保证场景任务、情绪转折和叙事完整性，严禁注水或机械截断。
⚠️⚠️⚠️ 【叙事人称锁定】本文严格使用「第三人称限知」叙事。所有描写、对话、心理活动必须符合此人称视角，禁止切换。⚠️⚠️⚠️
【创作参数】题材：悬疑、都市 | 基调：克制、潮湿 | 世界观：沿海旧城、现实主义 | 作品规模：长篇
```

`scene_length_hint` 只有 `concise`、`standard`、`expanded` 三档；`scene_target_chars` 是当前 story_unit 的可见正文软目标。作品级 `length_hint` 不能代替单元目标，`max_new_tokens` 也不能当作字数目标。

#### 2.2.2 世界观

输入文件是项目根的 `世界观.txt`。产生它的上游提示词是 `server/agents/prompts/lorebook.yaml` 的世界观生成/重写入口；持久化工具是 `rewrite_worldview`。格式是 Lorebook Markdown：首行必须是 `#` 标题，正文按实际内容拆成 `##` 模块，可用 `###` 子模块和 `- 字段：内容` 事实行。

```markdown
# 《雾泽旧雾》世界设定

## 世界总览
- 舞台：临海旧城雾泽，旧城区沿盐河向北展开。
- 时代：当代，手机和网约车可用，但纸质档案尚未完全数字化。
- 核心前提：浓雾出现时，被撤销或改名的旧门牌会在原位置短暂显现。

## 规则与禁忌
- 门牌规则：雾中门牌只能证明它曾经存在，不能证明门后的房间仍存在。
- 证据规则：没有亲眼看到、听到或查到原件的物品，不得写成已确认事实。
- 禁止事项：不能把旧宅写成沈棠的祖宅，也不能提前揭示箱内物品。
```

`load_worldview()` 原文读取，最终作为 `{worldview}` 注入；不得把世界观改写成自定义 JSON 摘要。

#### 2.2.3 角色档案、关系和 `chr_reference`

角色生成提示词是 `lorebook.yaml` 的 `generate_characters`，模型中间产物必须是重复的 XML 块：

```xml
<character>
<name>沈棠</name>
<content>## 身份与行动条件
- 身份：社区档案修复员。
- 欲望：确认周慎行是否仍在追查旧案。
- 知情边界：只知道皮箱存在，不知道箱内内容。
- 语体：短句、少用形容词，习惯记录可核对细节。</content>
</character>
```

`agent_lorebook.py` 解析后，真实持久化格式是 `chr/characters.json` 的“角色 ID → `{name, content}`”对象；系统角色 `-1` 是旁白，`-2` 是未知说话人 `?`，也必须保留在角色仓库中：

```json
{
  "-1": {"name": "旁白", "content": "# 旁白\n\n这是旁白。"},
  "-2": {"name": "?", "content": "# ?\n\n这是尚未揭示姓名的真实说话者。"},
  "0": {"name": "沈棠", "content": "## 身份与行动条件\n- 身份：社区档案修复员。\n- 已知：只知道皮箱存在。"}
}
```

长期作者确认关系由 `create_character_relation` 写入独立的 `character_relations.json`，不要把关系伪装成角色正文：

```json
[
  {"id":"rel_wuze_001","source":"0","target":"1","relation":"旧案相关人","note":"互不确认对方掌握的证据。"}
]
```

`load_character_bundle()` 读取两份文件，输出 `{roles}` 的真实文本形态：

```text
--- 角色: 沈棠 ---
## 身份与行动条件
- 身份：社区档案修复员。
- 已知：只知道皮箱存在，不知道箱内内容。

【作者确认关系】
- 沈棠 → 周慎行：旧案相关人；备注：互不确认对方掌握的证据。
```

同一 `chr_map` 由 `ScriptwriterAgent._build_chr_reference()` 转为模型可见的说话人清单，注入剧本提示词的 `{chr_reference}`：

```text
  [旁白] = 旁白叙述
  [?] = 姓名尚未揭示的真实说话者
  [沈棠] = 角色台词
  [周慎行] = 角色台词
```

#### 2.2.4 梗概和节拍表

两者都由 `server/agents/prompts/showrunner.yaml` 生成，再分别写入 `梗概.txt`、`节拍表.txt`。它们是 Markup，不是 JSON。

梗概由 `parse_synopsis_markup()` 读取 `@title`、`@logline`、`@theme`、`@pacing`、`@pov`、`@chapters`，其余非 `@` 行合并成 `synopsis_text`：

```text
@title 雾泽旧雾
@logline 社区档案修复员沈棠在浓雾中看见被抹去的旧门牌，并沿一只皮箱追查十年前被删掉的证据。
@theme 记忆的证据边界, 关系中的试探
@pacing 前段积累档案细节，中段用错误地址迫使人物暴露，末段让真相与选择同时落地。
@pov 第三人称限知
@chapters 3

沈棠从修复一张错误门牌开始，逐步确认旧城区的档案被人有意删改。
```

节拍表由 `parse_beat_sheet_markup()` 读取 `@arc`、`---beat N`、`>` 元数据和节拍散文：

```text
@arc 由异常确认进入主动追查，再以证据代价完成选择。

---beat 1
> 类型：异常确认 | 情感目标：不安变成行动 | 张力：low
> 前置状态：沈棠把门牌错误当作录入问题。 | 触发：浓雾中旧门牌显现。
> 选择/行动：她不拍照，先记下位置和时间。 | 后置状态：决定追查来源。
她先相信记录，再发现记录本身可能被动过手脚。
```

`load_narrative_memory()` 把两份解析结果格式化为 `{narrative_memory}`：

```text
【故事梗概】
沈棠从修复一张错误门牌开始，逐步确认旧城区的档案被人有意删改。

【全局情感弧光】
由异常确认进入主动追查，再以证据代价完成选择。

【情感节拍表】
Beat 1 [异常确认]（情感目标：不安变成行动）
- 前置状态：沈棠把门牌错误当作录入问题。
- 触发：浓雾中旧门牌显现。
- 选择/行动：她不拍照，先记下位置和时间。
- 后置状态：决定追查来源。
```

#### 2.2.5 完整大纲和当前场景契约

大纲产生于 `showrunner.yaml` 的 `generate_outline`，保存为 `大纲.txt`，由 `parse_outline_markup()` 解析。全局 Markup 原文直接注入 `{full_outline}`；不要只注入当前场景摘要。

```text
@title 雾泽旧雾
@summary 沈棠追查被删掉的旧门牌档案。
@theme 记忆的证据边界

## Chapter 1: 雾中的门牌
章节目标：把录入错误变成可追查的异常。

### 门牌
> 情绪：不安 | 张力：low | 登场：沈棠 | 对应节拍：1 | 地点：盐河旧城区 | 时间：清晨雾起 | 前置状态：把错误当作录入问题 | 目标：确认门牌曾经存在 | 冲突：证据无法带走 | 转折：看见周慎行 | 后置状态：决定跟踪 | 知情前：不知道旧门牌会显现 | 知情后：确认它不是录入错误 | 禁止铺垫：不得揭示皮箱内容
沈棠记录门牌、时间和墙面朝向。
@key_dialogue 周慎行。

## Chapter 2: 雾中追索
章节目标：让旧门牌与十年前的证据发生关系。

### 皮箱
> 情绪：戒备 | 张力：high | 登场：沈棠, 周慎行 | 对应节拍：2 | 地点：旧宅巷口 | 时间：夜间 | 前置状态：沈棠已确认门牌存在 | 目标：确认皮箱进入旧宅 | 冲突：拍照险些暴露 | 转折：窗灯亮起 | 后置状态：沈棠撤离 | 知情前：只知皮箱存在 | 知情后：仍不知道箱内内容 | 禁止铺垫：不得打开皮箱
远距观察，结尾停在撤离。
@key_dialogue 十年了，你还是把它带在身边。
```

`resolve_outline_scene_contract()` 按 chapter/scene 索引、可读名称或文件路径匹配当前节点；`format_outline_scene_contract()` 的实际注入块字段顺序固定为：

```text
【当前大纲场景契约】
- 章节：雾中追索
- 章节目标：让旧门牌与十年前的证据发生关系。
- 场景：皮箱
- 场景功能：远距观察，确认皮箱进入旧宅。
- 场景参数：情绪：戒备 | 张力：high | 对应节拍：2 | 登场：沈棠、周慎行
- 地点：旧宅巷口
- 时间：夜间
- 入场状态：沈棠已确认门牌存在
- 本场目标：确认皮箱进入旧宅
- 核心冲突：拍照险些暴露
- 本场转折：窗灯亮起
- 离场状态：沈棠撤离
- 揭示前知情边界：只知皮箱存在
- 揭示后知情边界：仍不知道箱内内容
- 禁止提前发生：不得打开皮箱
- 对应的因果依赖/设置引用/兑现引用（存在时逐项列出）
- 导演指引：远距观察，结尾停在撤离。
- 关键对话/剧情方向：
  - 十年了，你还是把它带在身边。
- 写作时必须服务于这个场景契约；如用户补充要求与契约冲突，优先保留用户明确要求并避免破坏全局结构。
```

#### 2.2.6 StoryMemory 事实包

输入来源是 `<project>/.story_memory/narrative_state.json`。它只由真实正文保存后，后台 `enqueue_scene_memory_write()` 调用 `StoryMemoryFacade` 的 LLM 抽取产生；初始项目没有该文件是合法空态。文学 Agent 不生成、修改或伪造此 JSON。

`compose_scene_task_pack()` 生成的文本固定以以下区块为骨架：

```text
=== 当前场景事实包（StoryMemory 自动整理，仅供核对）===
【场景契约】
【登场角色动态状态】
【人物关系/同场互动记录】
【开放线索/待核对项】
【相关历史事件】
【已确立事实】
【待人工核对的矛盾风险】
【未关闭修订工单 / 质量记忆】
【最近已写场景摘要】
【使用边界】
- 以上内容是已保存正文整理出的事实和证据，不是剧情方案。
- 具体表达和回收方式由执笔编剧根据大纲与用户意图决定。
- 写完后系统会在后台吸收本场状态。
```

没有历史状态时，各区块会输出“暂无命中”或“尚无已吸收的场景状态”。它是核对材料，不是新的剧情指令。

#### 2.2.7 三圈前文

`build_scene_context()` 产生 `{context}`，实际顺序是：

1. 当前场景事实包（StoryMemory）；
2. 最近最多两个前序 story_group 的最后一个 story_unit，作为跨组连续性锚点；
3. 当前 story_group 内当前单元之前最近最多三个已完成正文。

剧本前文从 `.arc` 读取后经过 `parse_arc()` → `serialize_to_arc()` → `sanitize_arc_for_project_ai_context()`，小说前文直接读取 `.md`。若调用方补充 `extra_context`，它最后以 `# 用户补充上下文` 追加，并经过 ARC 安全清洗。梗概和节拍表不在 `{context}` 重复，它们属于独立的 `{narrative_memory}`。

连续性样例：

```text
=== 当前场景事实包（StoryMemory 自动整理，仅供核对）===
【已确立事实】
- 沈棠只确认皮箱存在，证据来自《门牌》场景。

=== 前序各章节末尾场景（跨章连续性锚点）===
【第 1 章 尾声 - 门牌】
# 门牌
<conception>确认旧门牌并决定跟踪。</conception>
@intro
雾退到盐河上游。
[旁白]
沈棠合上本子，隔着两条街跟了上去。

=== 当前章节最近前文（已完成场景）===
# 皮箱前
<conception>确认周慎行带箱入宅，但不揭箱内事实。</conception>
[旁白]
周慎行把棕色旧皮箱带进巷口。
```

### 2.3 三个保持空态的灵活字段

这三个来源不由项目种子文学 Agent 生成：

1. `style_profile`：种子不创建 `style_binding.json`，请求中的 `style_profile` 传 `None` 或空字符串。专有 `write_script()` 经 `format_style_profile_for_prompt()` 后使用代码 fallback：
   `用户未提供参考风格档案。请根据故事主题、世界观氛围和角色特质，自行选择最合适的文笔风格进行创作。`
   自动写作稳定 system 只有在请求带有真实风格档案时才追加“作者文风档案”区块。
2. `feedback`：种子不生成 Critic 结果。专有模式空值会按 `feedback if feedback else "None"` 注入；自动写作请求默认不携带 Critic 修正意见。
3. Muse/inspiration：`active_inspiration_id` 保持 `null`，不生成灵感记录，也不把 Muse 输出拼进 Scriptwriter 的正式项目种子上下文。

“空态”不等于把自定义占位符写进种子文件；种子只省略这些资产，让运行时代码产生上述默认值。

### 2.4 Scriptwriter 调用前的完整构建阶段

正式写作前必须按以下阶段构建，不能跳过任何阶段：

| 阶段 | 输入及来源 | 产生入口 | 输出/注入位置 |
|---|---|---|---|
| 1. 项目参数 | `.sparkarc/settings.json` | `get_project_story_tags()`、`build_story_tags_hint()` | `{story_tags}`；自动写作还进入稳定 system |
| 2. 世界观 | `世界观.txt` | `load_worldview()` | `{worldview}` |
| 3. 角色与关系 | `chr/characters.json`、`character_relations.json` | `load_character_bundle()` | `{roles}`；`chr_map` 派生 `{chr_reference}` |
| 4. 梗概/节拍 | `梗概.txt`、`节拍表.txt` | `load_narrative_memory()` | `{narrative_memory}` |
| 5. 完整大纲 | `大纲.txt` | `load_full_outline()` | `{full_outline}`；解析树供场景匹配 |
| 6. 当前场景契约 | 大纲解析树和当前名称/索引 | `resolve_outline_scene_contract()`、`format_outline_scene_contract()` | 追加到动态 `{context}` 或 Director 交接包，`guidance` 合并大纲指引 |
| 7. StoryMemory | `.story_memory/narrative_state.json` 或合法空态 | `compose_scene_task_pack()` | 动态 `{context}` 前部、PreWrite 任务包 |
| 8. 三圈前文 | `stories/**/*.arc`/`*.md` | `build_scene_context()` | 动态 `{context}` |
| 9. 风格空态 | 无 `style_binding.json` | `format_style_profile_for_prompt()` | `{style_profile}` 的代码 fallback；不生成风格卡 |
| 10. Critic 空态 | 无审稿结果 | `write_script()` 默认参数 | `{feedback}` = `None` |
| 11. Muse 空态 | `active_inspiration_id = null` | 项目设置默认值 | 不进入 Scriptwriter 正式上下文 |
| 12. 当前指导 | 用户/导演任务、委任书、大纲指引 | `build_scriptwriter_context_pack()` / `build_scriptwriter_handoff_context()` | `{guidance}` 或交接包 |
| 13. `chr_reference` | `chr_map` | `ScriptwriterAgent._build_chr_reference()` | 仅剧本顶层 `system` 的说话人列表 |
| 14. `length_instruction` | `segment_count`、`workspace_mode` | `_build_length_instruction()` | 顶层 `user` 末尾；不是硬字数 |
| 15. `arc_example` | `server/ARC_AI_Format.arc` | `_get_arc_example()` | 仅剧本顶层 `system` 的 ARC 示例 |

`load_project_context_bundle()` 一次读取世界观、角色、梗概、节拍、大纲、完整大纲和叙事记忆；`build_scriptwriter_context()` 再按当前 chapter/scene 索引生成契约、节拍定位和 `{context}`。手动生产路由的 `build_scriptwriter_context_pack()` 还会从目标 `.arc` 提取当前文件前文，并把场景契约和 StoryMemory 放在前面。两条入口的字段真相相同，不允许另造一套种子摘要格式。

### 2.5 三种 system/user 装配

#### 2.5.1 专有工作模式：一次正文生成

`ScriptwriterAgent.write_script()` 清洗模型可见 ARC 文本，计算 `chr_reference`、`arc_example`、style fallback 和 `length_instruction`，然后调用 `load_prompt("scriptwriter", ...)`。剧本选择顶层 `system`/`user`；小说选择 `generate_novel.system`/`generate_novel.user`。`prepare_specialized_prompt_messages_with_budget()` 固定 system，只在超预算时裁剪 user 中可恢复的大段材料，优先保留当前事实包、场景契约、指导和最近上下文。

剧本顶层 `user` 的真实顺序由 `base.user_context` 决定：

```text
{story_tags}
{base.user_context}
---
请结合以上所有信息，开始撰写剧本。
要求：{length_instruction}
```

展开后依次为：世界观、完整大纲、说话人清单、全量角色、风格 fallback、梗概/节拍记忆、三圈前文/事实包、当前指导、`None` 修正意见、结尾要求。剧本 system 还包含 `base.creation_principles`、唯一 `<conception>` 规则、ARC 示例和质量偏好。小说 user 使用同样的项目材料，但不含 `{chr_reference}`，正文只允许 Markdown 段落；小说 system 明确“纯文学格式、禁止 JSON/代码块、直接开始”。

完整展开结构样例（内容省略处只代表对应真实文件原文）：

```text
SYSTEM
你是一位专业的执笔编剧。
### 创作准则
... ARC 对白/旁白分工、节点拆分、[?] 规则、禁止废话 ...
### 正文单元设计说明（格式必需）
... 每个 story_unit 只能有一个 <conception> ...
### 必须遵守的格式
... ARC_AI_Format.arc 的动态完整示例 ...

USER
【创作格式】剧本模式（ARC 互动剧本，输出 .arc 剧本正文，遵守 ARC 语法规范）。
### 世界观背景：
[世界观.txt 原文]
### 全局大纲（完整逻辑故事分组与故事单元结构）：
[大纲.txt 原文]
### 可用说话人标记：
[旁白]、[?]、[沈棠]、[周慎行]
### 角色详细档案（全量）：
[roles_text]
### 作者想参考的文学风格档案：
用户未提供参考风格档案。请根据故事主题、世界观氛围和角色特质，自行选择最合适的文笔风格进行创作。
### 叙事记忆（梗概 + 节拍表 + 当前情感节拍定位）：
[narrative_memory]
### 前文剧本（当前章全文 + 前序章末尾锚点）：
[context：事实包→跨组尾声→当前组前文]
### 当前场景的创作指导/导演意图：
[guidance]
### 修正意见（如有）：
None
---
请结合以上所有信息，开始撰写剧本。
要求：撰写完整的场景正文，直到当前戏剧行动自然收束或形成必要转折；优先保证有效叙事单元和场景完整性，不要人为缩短或硬截断。
```

#### 2.5.2 Director/Pipeline 模式

`communication.py` 在 `skip_tool_confirmation=True` 时选择 `pipeline_system`，并通过 `_build_tool_system_prompt()` 追加：真实工具列表与 schema、`ScriptwriterAgent._get_tool_prompt_references()` 指向的顶层 `system` 或 `generate_novel.system`、YAML `tool_rules`、语言策略，以及 pipeline 控制要求。工具 reference 的唯一格式真相是 `create_or_rewrite_script` 对应的写作提示词，不要在项目种子中复制另一份格式。

自动写作 `run_autonomous_scriptwriter_creation()` 通过 `autonomous_tool_rules` 使用同一工具循环，最多 4 次模型请求。系统稳定块由 `_append_stable_project_context()` 按顺序追加：项目故事参数、完整世界观、稳定完整大纲、完整角色档案、说话人标记、真实作者文风（空态时不追加）。动态 user 必须保留以下结构和名称：

```text
### Director→Scriptwriter 场景交接包
【导演委派任务】
写作“皮箱”：沈棠远距确认周慎行把棕色旧皮箱带入旧宅，结尾撤离。
【当前大纲场景契约】
... 当前场景契约 ...
=== 当前场景事实包（StoryMemory 自动整理，仅供核对）===
... 事实包 ...

### 当前场景动态上下文
... build_scene_context() 的事实包、跨组尾声和当前组前文 ...

### 本次落盘必须逐字复用的可读名称
chapter_name：雾中追索
scene_name/work_name：皮箱

### 当前创作任务
请完成一个 story_unit；本场结束于沈棠撤离和确认笔记，不写下一场。

请按需调查；材料足够后直接创建章节并调用正文工具落盘。不要输出独立的 PreWrite 总结。
```

正式正文任务的工具闭合顺序是：`prepare_script_creation` → 关键缺口的只读查询（可并行）→ `create_chapter` → `create_or_rewrite_script`。自动写作已经由系统签发 PreWrite receipt，因此动态自动循环不再次调用 `prepare_script_creation`，而是直接按任务包调查后 `create_chapter` → `create_or_rewrite_script`。结构维护或局部 `patch_script` 是另一分支，不套用正文顺序。

#### 2.5.3 Chat 模式

`skip_tool_confirmation=False` 时选择 `chat_system`。它面向用户自然对话，不把结构化正文规则重复写入聊天 system；动态上下文通过 `prompt_layout.build_current_user_message()` 放进最后一条 user，并由 `context_budget.py` 管理历史和工具结果。用户明确要求落盘后，才转入正文工具协议；仅讨论建议时不得伪造保存回执。

### 2.6 PreWrite、只读调查和保存回执

`prepare_script_creation` 的输入是 `task_description`、`chapter_name`、`scene_name`，可选 `scene_guidance`、`scene_characters`。它调用 `prepare_interactive_scriptwriter_prewrite()` 生成确定性交接包并签发 receipt，返回 `status=ready`；不生成正文、不写正文文件。交接包由 `build_scriptwriter_handoff_context()` 组成：导演任务、当前大纲场景契约、StoryMemory 事实包和核对边界。

PreWrite 的只读工具集合来自 `scriptwriter_prewrite.py`：`story_memory_tool`、`graph_rag_tool`、`list_chapters`、`read_chapter_scene`、`read_chapter_outline_raw`、`read_worldview`、`read_character`、`read_synopsis`、`read_beat_sheet`、`search_project`、`semantic_search`。只有材料缺口或关键冲突需要时才调用；非关键未知采用中性描写并把边界写入 conception，关键事实冲突才停止。

`create_chapter` 创建 story_group 物理文件夹；`create_or_rewrite_script` 的 `overwrite_content` 必须是最终正文，`chapter_name` 与 PreWrite 的 `chapter_name` 一致，`work_name` 与 PreWrite 的 `scene_name` 一致。工具会按项目模式清洗并保存：ARC 走 `sanitize_arc_ai_output()`，小说走 `parse_novel_document()` + `serialize_novel_document()`；空正文不能保存。成功回执形态为：

```json
{
  "status": "saved",
  "format": "arc",
  "path": "二 · 雾中追索/2-2 皮箱.arc",
  "written_chars": 347,
  "target_chars": 360,
  "target_source": "current_task",
  "deviation_chars": -13,
  "length_policy": "具体字数仅为软目标。请根据场景完整性自行判断是否需要调整，不要为凑字数注水。"
}
```

`written_chars` 和训练记录的 `actual` 必须由 `count_story_body_chars(content, export_format)` 重测。ARC 计数先解析场景，只统计 `@intro`、对白/旁白正文和 `<choice>` 选项文本中的 Unicode 字母数字；小说先移除 conception 和隐藏字段，再统计 Unicode 字母数字。工具成功后异步 `enqueue_scene_memory_write()`，由真实保存文件吸收 StoryMemory；文学 Agent 不填写回执和状态 JSON。

### 2.7 正文格式的最终边界

剧本模式的 `overwrite_content` 必须包含一个且仅一个 `# 场景标题` 和一个且仅一个 `<conception>...</conception>`；正文使用 `@intro`（可选）及独立的 `[旁白]`、正式角色名、`[?]` 节点。对白行只放角色说出的内容，动作/神态/环境放 `[旁白]`；`<choice>` 与 `<opt text="...">...</opt>` 必须合法闭合。工具参数中不能混入模型 `<think>`。

小说模式的 `overwrite_content` 是 Markdown 段落，可有一个 `<conception>` 作为保存用设计说明；正文不使用 `[旁白]`、`[角色名]`、`@intro`、`<choice>` 或 ARC 场景标题。`parse_novel_document()` 会剥离 conception 后保存稳定格式。

文学 Agent 原始输出只应是模型消息/工具调用本身，不包 JSON、代码围栏或解释话术。`<think>`（若该数据家族启用 thinking）属于承载工具调用的 assistant 消息；它绝不能进入 `overwrite_content`，也不能冒充 `<conception>`。每条数据仍只完成一个 story_unit，自然收束后停止。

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

仓库中若已有历史废批或旧生成脚本，其记录可能保留旧快照字段；这些文件仅用于回归和失败分析，不是现行协议，也不得复制到新数据。新记录只记录本次实际渲染的 `messages`、`tools` 和工具回执；可选的 `prompt_version` 只是人工语义标签。

- 原始候选只增不改，修订产生新 revision；
- accepted 必须指回 candidate ID、全部 revision 与评审记录；
- 自动清洗不得静默改正文，清洗前后内容都保留；
- 临时探针与输出放仓库根 `/.tmp/`，用完删除（不进本目录）。

## 5. 规范 JSONL 结构

逐步生产操作、每步输入/输出和可直接对照的剧本、小说、工具轨迹及审计样例，见 [production-guide.md](production-guide.md)。本文件负责冻结契约、配额、硬门禁和拒绝标签；不要把文学创作与 JSONL 装配混在同一模型请求中。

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
  "prompt_contract": {
    "prompt_version": "scriptwriter-v4"
  },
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
  "provenance": {
    "source_kind": "synthetic_harness_native",
    "generator": "...",
    "generator_config": {},
    "source_license": "synthetic",
    "source_id": null,
    "source_content_sha256": null,
    "transformation": "generated",
    "created_at": "..."
  }
}
```

工具调用用结构化 `tool_calls` + `role=tool` 结果（带 call ID）。

## 6. 项目种子与题材覆盖矩阵

先造“项目文件包”再写单元。首轮只建立足以支持 20–40 条候选试批的最小种子池；试批通过后按最缺任务桶增量扩建，不预先追求固定项目总数。项目种子不是供 Scriptwriter 直接读取的自定义摘要 JSON，而是与 SparkArc 项目目录兼容的真实文件：`世界观.txt`、`chr/characters.json`、可选的 `character_relations.json`、`梗概.txt`、`节拍表.txt`、`大纲.txt`、`.sparkarc/settings.json`，以及需要连续性时由真实落盘流程产生的 `stories/**/*.arc` 或 `stories/**/*.md`。项目级切分：同一项目的任何变体只进一个 split。（风格执行卡为暂缓项，见 0.1。）

**题材通用性（v2 强化）**：SparkPen 服务的是整个写作产品，不是单一审美。覆盖矩阵在传统维度（题材/情绪/场景功能/视角/角色数/语言密度/对话旁白比/结构）之外，必须分配足量配额给两个题材带：

- **大众带**：现实、都市、悬疑、言情、历史、玄幻、仙侠、科幻、职场、家庭、校园、轻喜剧等高流量题材；
- **小众/抽象带**：规则怪谈、无限流、意识流、克苏鲁与宇宙恐怖、赛博朋克边缘、轻小说与二次元腔、武侠变体、荒诞与黑色幽默、实验叙事（第二人称、多线碎片、剧本体与散文体互文）、风格化"发疯文学"式独白、非虚构质感写作等。

两条带的统一标准：**小众不等于猎奇堆砌**。任何题材样本都必须在世界观自洽、人物逻辑、信息控制上达到与大众带相同的密度；风格实验必须服务作品意图并能向评审说明其功能。评委不得以"读起来不 mainstream"扣分，只能以"逻辑、完成度、语言功能"扣分。

## 7. 生产管线（v6：四段式，写作与装配分离）

> 设计动机（首批 10 条试产被全数否决的教训）：一体化生成让模型把注意力花在"满足 schema 与检查清单"上，正文塌成空壳（实测 43-523 字符 vs 目标 150-1500），且自报元数据造假（自报 1100-1380）。旗舰模型的才华只应花在写作上；拼装、测量、记账一律交给确定性代码。

### 阶段 0 · 上游策划（先于一切生成；一切"委任"而非事后"抽取"）

#### 0.1 预生成资产池（先建池、后抽取；文学模型与执行器按职责生产，脚本按矩阵配额随机抽取）

| 池 | 内容与规模 | 生成方式 |
|---|---|---|
| **项目种子池（主题池）** | 先建立足够支持 20–40 条试批的最小项目文件包；试批通过后按最缺任务桶增量扩建。每个包含真实世界观 Markdown、角色仓库、梗概/节拍表/大纲 Markup、项目 story tags；需要跨单元连续性时，前置正文必须通过真实 Scriptwriter 落盘，StoryMemory 由保存后的正文自动吸收，不手写伪状态 | 每项目一次专局长会话（可两段：设定→大纲细化）；覆盖矩阵按大众带/小众带正交分配；**入库即冻结 split 归属**（同项目一切变体只进一个 split）；存 `workspace/pools/project_seeds/`。禁止在流程未通过前为凑“80 项目”提前扩产 |
| **用户/导演话语池** | 指导语变体、聊天用户消息（含模糊请求、追问、改稿要求、闲聊）、导演 task_description 风格变体（简短/详细/带边界指令） | 批量预产；真实用户式的随意与模糊是 chat 样本的关键难度来源，禁止全部写成规整指令 |
| **冲突核心池** | "任何写法都破坏关键事实"的矛盾构造：时间线冲突、知情边界冲突、设定规则冲突 | 批量预产，供 conflict_or_blocked 抽取 |
| **续写锚点池** | 末行锚点短句（供 15% 正文样本的接力续写） | 批量预产或从已生成正文的末行截取 |
| **评委校准集** | 少量已标定分歧样本（一次性） | 人工+评委共创，不随批再生 |
| **授权真人文本池（实验分支）** | 边界完整的小说章节/场景、剧本或戏剧单元；附来源、许可、字符区间和内容哈希 | 只由执行 Agent 从负责人批准的许可清单导入；文学 Agent 不自行搜索、复制或声称某段是“真人原文” |

**暂缓项（2026-08-23 负责人指示）**：Critic 修正意见池与风格执行卡暂不建设——正文样本暂不附挂 Critic 意见（`feedback` 一律渲染 `None`，与无修正意见的真实运行态一致）；项目种子不创建风格绑定，`style_profile` 由运行时代码按 §2.3 产生默认 fallback。两项均待负责人后续点名再启用。

抽取规则：脚本按配额矩阵随机抽取；同项目单元按顺序生成（前文依赖链）；一个种子可服务同 split 内多个样本，但不得跨 split。

#### 0.1.1 授权真人锚点实验（只有 run manifest 明确启用时执行）

默认主线仍是 `synthetic_harness_native`。只有研究负责人发出 `human_anchor_ablation` 的 run manifest 后，才执行真人锚点分支；不能因为本节存在就自行导入小说。

执行 Agent 提供以下只读输入：

```json
{
  "source_id": "licensed_work_0007_unit_0012",
  "source_kind": "human_verbatim_authorized",
  "work_id": "licensed_work_0007",
  "author_or_rightsholder_id": "rights_0004",
  "license_basis": "负责人批准的许可证或合同编号",
  "redistribution_allowed": false,
  "source_content_sha256": "执行器实算值",
  "body_chars": 1860,
  "workspace_mode": "novel",
  "text": "授权、边界完整的当前 story_unit 原文"
}
```

文学 Agent 依次完成：

1. 判断片段是否有独立的开始状态、变化和停止边界；若只是跨章截断、人物来源不清或必须复制大量原作前文才能成立，拒绝并写 `source_unit_not_self_contained`。
2. 从片段中提取本单元已明确出现的事实、角色关系、知情边界、情绪 beat 和场景功能；只提取片段能支持的内容。
3. 反向构造 SparkArc 真实项目文件包、前置单元摘要和当前委任，使运行时 context 足以支持该答案。不得为了“对上答案”写入与正文矛盾的设定，也不得复制同一作品未获授权的其他章节。
4. 构造完成后做双向检查：输入中的每个 must-have 都能在正文找到证据；正文中的关键事实都能在输入、当前场景自然新信息或允许的未知边界中得到解释。
5. `human_verbatim_authorized` 的正文逐字保持，只允许执行器做编码、换行和隐藏字段的确定性规范化。文学 Agent 生成 `<think>` 与 `<conception>`，但不能改写真人正文。
6. 若把小说转换成 ARC、补写对白、删改或润色，`source_kind` 必须改为 `human_grounded_transformed`，`transformation` 记录真实操作；此样本不能计入纯真人原文配额，也不能混入 `HG200` 的结构蒸馏变量。

来源配额与研究门槛：许可流程试批 8–12 条、至少 4 部作品；试批只验证许可、切分、反向上下文、答案泄漏和真实装配，不自动计入训练集。200 阶段运行等 assistant target token 的三臂：`S200` 为纯合成；`HV200` 共用 160 条并替换 40 条真人原文；`HG200` 共用相同 160 条，使用 20 条真人原文和 20 条 `human_structure_distilled`。40 条真人相关单元约需 12–18 万中文可见字符，至少覆盖 10 部作品、7 位作者或独立权利主体。只有相对 `S200` 通过预注册门槛后才可扩容；单作品不超过真人相关训练字符的 10%，单作者或独立权利主体不超过 15%。训练和评测作品完全隔离。

真人文本不覆盖工具轨迹、聊天、结构维护、冲突停止或保存回执。剧本 ARC 只有在来源本身是已授权剧本/戏剧且可保持格式语义时才可记为真人原文；小说自动转 ARC 一律是 `human_grounded_transformed`。

#### 0.2 逐批委任（每批 = 一个项目）

1. 从最缺配额的桶抽任务槽位，每 100 条重统计分布；
2. 造项目种子与**单元委任书**：`chapter_name`/`work_name`、模式、单元功能、长度目标——全部上游定死；此后装配不需要从正文里"理解"出任何东西；
3. **委任清单落盘且不可回改**：`workspace/manifests/commissions_<批号>.jsonl`，每行 `{id, target_chars, family, mode, story_unit}`，先于一切生成调用写出；闸机将以它为唯一目标真相源——事后把 target 改成实测值会被 `target_deviation` 拦下；
4. 写 oracle（机器可检验事实表：开始/结束状态、必须/禁止事件、知情边界、允许说话人、需补查的真实缺口）；
5. 写**轨迹剧本**（仅工具轨迹类）：定义"哪一步、查什么、为什么这个缺口值得查"——这是教学设计；每步的 JSON 由阶段 B 按真实 schema 渲染，查询内容来自剧本，机器不发明。

### 阶段 A · 创作隔离（模型唯一要做的事）

- 一次一个样本；输入是与运行时完全相同的 SparkArc 写作上下文（专有模式 system+user 或 pipeline 模式），**模型全程看不到 JSONL 信封**；
- **输入侧保真铁律**：system/user/tools 三要素一律由真相源渲染器产出（专有模式复用 benchmark `sparkbench.prompts` 渲染器，字节级保真）。pipeline/chat 家族的 system 必须是全量渲染：对应模态 prompt + 结构术语 + 质量偏好 + **工具 reference 块**（"当你决定调用工具 X 时必须复用以下生成规范"）+ `tool_rules` + registry 真相源的工具 schema 列表。**禁止任何手写摘要版 system**——闸机以长度下限与特征标记拦截（`system_summary_not_rendered`/`system_missing:*`）。v1 核心渲染器已经落地；在完成与真实 SparkArc 动态上下文的抽样对照前，**轨迹/补丁/聊天/结构维护类仍暂缓正式生产**，可先产专有模式系（specialized / long_context / length_control 正文型）——宁缺毋假；
- **会话式轨迹（工具绑定类家族的标准形态）**：模型当 agent，脚本当环境——模型逐回合真实决策（每回合 think + 工具调用），脚本返回 oracle 投影的工具结果；剧本只定义"环境供什么信息、缺什么口"，**不逐字代写调用**。名称一致性由委任书约束，闸机核验；
- 长度目标以产品原生形态注入（story_tags 软目标 / 本轮显式目标），不说"字段"语言；
- 产出 = think（高质量中文叙事规划）+ 唯一 `<conception>` + 正文；
- 不命中冻结长度窗口（默认 ±30%）→ 保留原稿与真实偏差，按 §9.5 分开判断内容缺失、有效展开和篇幅遵循；不仅因超软目标自动重写，禁止硬凑、注水、机械压缩或注解释水。未过冻结审计仍不进入 accepted；
- 连续性样本的"前文"来自该项目已生成单元的真实产出（由装配注入），不得另行编造平行版本的前文。

### 阶段 B · 机器装配（模型零参与；可由脚本执行，或由你逐字渲染——但产物必须过闸）

- messages 与 `tool_calls` 来自**阶段 A 会话实录**（专有模式即单轮写作产物；会话式轨迹即多回合对话本身），装配只做记录化（call ID、JSON 规范化），**不发明、不改写任何模型决策**；
- 中间工具返回从 oracle 投影渲染，格式镜像 `tools/scriptwriter.py` 真相源；
- **一切自报字段改为实测回填**：`actual` = `count_story_body_chars`（正文）；回执 `written_chars` 与实测一致；`validators` 填真实验证结果；provenance 记录实际生成器和装配流程；
- 工具参数里的正文**不含** think（think 属于承载工具调用的 assistant 消息，与真实运行时一致）。

### 阶段 C · 闸机与评审（不过闸不进文学评审）

- 每条记录必须通过 `python data_audit.py <records.jsonl> --commissions workspace/manifests/commissions_<批号>.jsonl`（零信任重测：实测 vs 自报不一致即 `metadata_fabricated`；**target 必须与先于生成落盘的委任清单一致**，缺委任或偏离即 `commission_missing`/`target_deviation`；正文门禁含括号铁律与 ARC 严格解析；轨迹顺序、名称一致、回执一致；`human_reviewed` 必须附非空 `judge_votes` 证据）。退出码非 0 即存在拒收，逐条修复或废弃，不允许带病入库；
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

> 本节标签是后置评审诊断，不是文学 Agent 的逐句黑名单。除格式、事实/oracle、单元边界、工具协议、真实长度等确定性问题外，不得要求 AGY 逐条规避这些标签；风格化和实验性表达不得因子 Agent 无法欣赏而自动退回。纯文学标签不得单独触发无人值守重写。

### 9.1 语言效果的后置评审

修辞、口语、抒情、重复和实验表达均由作者根据作品选择，不设词汇黑名单，不规定开场、句长、比喻数或形容词比例。评审者应结合具体上下文说明某种表达是否有效，不能因其常见、可移植或可删除就自动判差。诊断不自动触发无人值守重写，子 Agent 不执行审美删改。

### 9.2 题材与叙事自由

不因类型套路、通俗性或小众性禁止题材。评审关注当前作品中人物行动、因果、阅读体验和任务完成，不要求所有故事遵循统一冲突或收束模板。已冻结世界观、角色知情和当前单元任务仍须遵守；题材标签本身不决定质量。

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

软目标内存在多个好答案；不注水、不在必要转折中途硬截断；偏差与质量收益分别记录。是否 accepted 仍须满足 §10 与冻结审计，不能用“完整性优先”记录覆盖审计拒收。具体口径见 `research/length-benchmark.md`。

正文超软目标或语言华丽本身不是文学失败。有效展开应指出新增行动、因果、人物选择或节奏的作用，且仍只完成当前 `story_unit`；质量与篇幅偏差分别记录。明确最高长度仍需遵守，不能用文学分抵消违例；严重欠写应有未完成单元任务的证据，不能仅由数字差距推断。文学判断由作者/授权评委或主 Agent 提供，子 Agent 不凭审美自动返修。

上述解释不覆盖旧冻结数据资格：完整性记录不是绕过审计的开关。旧`final_only_v1`等
配方若因`length_out_of_window`拒收，原稿与证据保留待复核，不改目标或切参数解锁。
2026-10-18主Agent仅对新C-SFT64的32条创作冻结`context_soft_v1`，由运行参数与独立
ID清单选择；旧回放、旧评分和其他批次不受影响。标注配方与篇幅资格是两个独立维度。

## 10. accepted 硬标准

同时满足：`data_audit.py` 全绿（实测与自报零差异）；`judge_votes` 附非空证据；全部确定性 validator 通过；文学总评至少强 B 且逻辑/人设、格式、工具协议为 A；无 critical hit；评委位置交换结论一致；长度落窗或有"完整性优先"记录；与同簇样本有真实差异；provenance 完整；最终消息无截断；不含隐式思维链或生产说明。

## 11. 拒绝原因枚举（v2 扩充）

`format_invalid`、`tool_schema_invalid`、`wrong_tool_order`、`fake_success`、**`metadata_fabricated`**（自报与实测不符）、**`review_evidence_missing`**、**`think_inside_tool_body`**、**`think_overweight`**（think 超 正文 80%）、`name_mismatch`、`mode_confusion`、`continuity_violation`、`knowledge_boundary_violation`、`scene_boundary_leak`、`truncated`、`underwritten`、`padded_length`、`repetition`、`generic_prose`、`purple_prose`、**`ai_flavored_prose`**（通用可移植比喻/连环排比/形容词堆叠）、**`formulaic_plot`**（类型模板滑行）、**`parenthetical_action`**（括号解释）、**`bad_think`**（think 缺失/英文腔/冗长超限/复述正文）、`dialogue_homogenized`、`over_explained`、`moralizing_ending`、`style_mismatch`、`duplicate`、`judge_disagreement`、`license_unknown`。

## 12. 评测集规则（不变）

test_blind 的种子/oracle/评审不得出现在 train/dev；test 只存任务与隐藏 oracle；不因 dev 失败改 test，只能发新版本。

## 13. 每批交付报告

accepted 到 200/600/1,200 时分别提交：配额与缺口、输入/输出分布、工具路径分布、题材（含大众/小众带）分布、硬验证失败率、文学维度分布与评委一致率、修订次数与拒绝原因 Top 20、重复报告、许可审计、下一批补桶计划。完成后冻结 `dataset_manifest.json`（三嵌套子集与项目归属）。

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
