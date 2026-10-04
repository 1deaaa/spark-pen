# SparkPen 文学数据生产手册

> 面向：负责合成候选数据的文学 Agent，以及负责装配、审计和入库的执行 Agent。
>
> 目标：在不让文学 Agent 接触 JSONL 信封和审计字段的前提下，生成能在真实 SparkArc Scriptwriter harness 中运行的单个 `story_unit` 样本。
>
> 本手册是 `sft-data-gen/agents.md` 的操作化补充。它展示每一步的任务、输入来源、输出形态和可核对样例；配额、硬门禁和上下文契约仍以 `agents.md` 与当前 SparkArc 代码为准。

## 0. 先记住四条边界

### 0.1 文学创作层与执行审计层隔离

AGY 负责文学创作、项目文件内容、正文和必要工具决策；子 Agent 负责委派范围内的装配、机器闸机、物理计数、字段校验和证据记录。子 Agent 不得以自身文学审美改写 AGY 的创作意图。

新创作提示固定使用 `sparkpen-literary-author-v2`（见 [literary-author-v2.md](literary-author-v2.md)）；历史 `author-v1` 运行记录只作溯源，不回写、不复用为当前活动入口。协议修订使用 `sparkpen-literary-revision-protocol-v1`；经主 Agent 或人工授权的文学质量修订才可使用 `sparkpen-literary-revision-quality-review-v1`。文学诊断标签（如 `generic_prose`、`purple_prose`、`ai_flavored_prose`）仅用于后置评审，不能单独触发无人值守重写。子 Agent 只能反馈可复现证据，不得反馈“少用比喻”“不要太文艺”“改得更克制/高级”等抽象审美指令。纯文学问题默认挂起，原始候选只增不改，修订必须产生新 revision。

1. **一次 completion 只处理一个 `story_unit`。**完整小说或完整剧本是项目级作品；剧本的 `story_unit` 是场景，小说的 `story_unit` 是章节。不要把一整幕、一整卷或整本作品塞进一条样本。
2. **文学 Agent 只负责创作和修订。**它不填写 `actual`、`validators`、`written_chars`、`judge_votes`、`provenance`，也不能在生成后把委任的 `target_chars` 改成实测值。
3. **格式与工具协议必须来自真实代码。**项目种子和运行时消息必须按 `agents.md` §2 的真实上下文契约装配。
4. **先机器闸机，后文学盲评。**格式、schema、长度、终止、重复和工具轨迹可以确定性验证；文学质量不能用正则、黑名单或词频代替。

## 1. 总体流程和交付物

每个批次按以下顺序执行。步骤 0、1、2 由上游策划完成；步骤 3、4 是文学 Agent 的创作边界；步骤 5、6、7 由装配/执行 Agent 完成。

| 步骤 | 要做的事 | 主要输入 | 主要输出 | 负责人 |
|---|---|---|---|---|
| 0 | 冻结真实上下文契约 | `agents.md` §2、项目文件包、当前任务 | 可渲染的项目上下文和模式结论 | 文学 Agent + 执行 Agent |
| 1 | 生成并冻结真实项目文件包 | 题材矩阵、许可约束、Lorebook/Showrunner 格式 | `seeds/<project_seed_id>/` 真实项目文件包 | 文学 Agent + 执行 Agent |
| 2 | 冻结单元委任书和 oracle | 项目种子、目标桶、错误桶 | `commissions.jsonl`、`oracle.json`、工具轨迹剧本 | 执行 Agent |
| 3 | 渲染真实运行输入 | seed、commission、SparkArc prompt/tool renderer | `messages`、`tools`、运行上下文 | 执行 Agent |
| 4 | 隔离创作一个单元 | 仅步骤 3 的运行输入 | 原始 assistant 消息、正文、工具调用 | 文学 Agent |
| 5 | 机器装配 JSONL | 原始会话、oracle、委任书、真实工具回执 | 一条完整 SFT 记录 | 执行 Agent |
| 6 | 零信任硬审计 | 装配后的 JSONL、commission | 审计 verdict；不过闸即拒收 | `data_audit.py` |
| 7 | 双盲文学评审和修订 | 过闸候选、评审 rubric | `review.jsonl`、revision、accepted/rejected | 人工/异源评委 |
| 8 | 冻结批次报告 | accepted、拒绝原因、split、分布统计 | `dataset_manifest.json`、交付报告 | 执行 Agent |

### 1.1 规模闸门（默认，不得自行扩容）

- **试批：**先做 20–40 条纯合成专有模式候选；许可清单就绪后另做 8–12 条真人流程试批。只验证渲染、装配、泄漏审计、文学抽样成本和拒绝原因；试批不过，不生成大批量数据。
- **首轮上限：**最多 1,500 条候选，严格验收最多 1,200 条；accepted 采用项目级嵌套集 `SFT-200 ⊂ SFT-600 ⊂ SFT-1200`。
- **项目种子：**首轮只建立足以覆盖 20–40 条试批的最小项目池；试批和闸机通过后再按缺口扩建，不预先追求 80 个项目。任何同项目变体只能进入一个 split。
- **扩容条件：**`SFT-200` 或 `SFT-600` 没有方向一致增益时先修数据和错误桶，不得为了凑到 1,200 条继续生成；改变配额、split 或进入偏好/RL 必须上报研究负责人。

默认 accepted 配额如下；它们是 `agents.md` 的冻结起点，不是文学 Agent 可以自行改写的目标：

| 主类 | accepted 数 |
|---|---:|
| `specialized_story_unit_write` | 420 |
| `harness_tool_trajectory` | 240 |
| `local_patch_or_continue` | 120 |
| `long_context_continuity` | 120 |
| `length_control` | 160 |
| `chat_collaboration` | 60 |
| `structure_maintenance` | 40 |
| `conflict_or_blocked` | 40 |
| **合计** | **1,200** |

### 1.2 目录约定

```text
sft-data-gen/workspace/
  manifests/       # commissions、dataset_manifest 等批次索引
  seeds/           # 与 SparkArc 目录兼容的项目文件包和 oracle
  candidates/      # 原始候选，只增不改
  reviews/         # 机器 verdict、人工盲评、修订证据
  accepted/        # 通过全部门禁的装配记录
  rejected/        # 拒收记录和原因
  eval/             # 评测集，不与 train 项目混用
  reports/          # 批次汇总
```

原始候选永远保留。修订必须增加 `revision`，不得覆盖前一版本；临时脚本和探针只放仓库根目录 `/.tmp/`，验证结束后删除。

## 2. 步骤 0：冻结真实上下文契约

### 2.1 任务

项目种子、委任书和运行时消息统一遵守 `agents.md` §2：项目参数、世界观、角色关系、梗概、节拍表、完整大纲、当前场景契约、StoryMemory、三圈前文、空态字段、PreWrite 和保存回执都必须使用真实 SparkArc 格式。具体 prompt 占位符、模式差异、工具顺序和样例以该节为准。

### 2.2 本阶段确认项

至少确认：

- 当前模式是 `script` 还是 `novel`；
- 当前调用是 `system + user` 专有模式、`pipeline_system` 委派模式还是 `chat_system` 对话模式；
- PreWrite receipt 的字段和匹配条件；
- `chapter_name`/`scene_name`/`work_name` 的历史兼容语义；
- `written_chars` 的真实计数函数；
- `<think>` 属于 assistant 消息，不能塞进工具参数；
- ARC 的唯一标题、唯一 `<conception>`、说话人和括号动作规则。

### 2.3 阶段 0 的输出

输出是已经冻结的项目文件包、委任书和可渲染的上下文输入。项目索引可记录项目 ID、split 和入口定位，但不承担 Scriptwriter 上下文语义；运行记录保存实际 `messages`、`tools`、工具回执和审计结果。

### 2.4 冻结输入的实现边界

正式写作前应通过 `sft-data-gen/sparkarc_scriptwriter_context.py` 调用真实 SparkArc 公共构建器，生成独立命名的 `scriptwriter_inputs.jsonl`。装配器只读取这份冻结输入，不从 `seed_context.json` 回填 `full_outline`、`narrative_memory`、`context` 或 `chr_map`；`seed_context.json` 属于历史装配缓存，不是作者上下文真相源。

冻结输入的 `author_input` 可以包含世界观、canonical 角色 bundle、完整大纲、真实叙事记忆、当前动态 context、任务 guidance、`story_tags` 和空态的 style/inspiration 字段，但不得包含 Oracle、评审意见或后置审计字段。输入视图中的角色文件也必须使用数字 ID 键，以便与 `load_character_bundle()` 和 `chr_map` 的真实协议对齐。适配器的临时数据根在完成后清理；这只表达工程上的读取投影与状态恢复，不宣称 OS 级隔离。

## 3. 步骤 1：生成真实项目文件包

### 3.1 任务

先构造完整项目，再从项目中委任一个 `story_unit`。文学 Agent 生成的前置内容必须直接采用 SparkArc 的真实文件协议；不能先写一个自定义 `project_seed.json`，再让执行 Agent 猜测如何转换。种子包中的索引 JSON 只用于装配和 split 归属，不会注入 Scriptwriter。

### 3.2 输入来源

- 题材矩阵：`agents.md` 的大众带/小众带和场景功能配额；
- 真实生成提示词：`server/agents/prompts/lorebook.yaml` 与 `showrunner.yaml`；
- 项目参数协议：`server/core/project_settings.py` 的 `story_tags`；
- 许可策略：原创或明确授权文本，不模仿在世作者的可识别风格；
- 评测错误桶：例如剧本标题缺失、长目标失控、think 英文腔、括号动作。

### 3.3 输出目录：可直接装配的真实文件

以下是一个可用于训练的脚本模式种子。除 `seed_index.json` 外，其余文件都应能原样放入 SparkArc 项目目录并被现有读取器消费：

```text
seeds/seed_wuze_001/
├─ seed_index.json                    # 仅供装配索引，不注入模型
├─ .sparkarc/settings.json            # get_project_story_tags 的真实来源
├─ 世界观.txt                          # Lorebook Markdown 正文
├─ 梗概.txt                            # Synopsis Markup
├─ 节拍表.txt                          # Beat Sheet Markup
├─ 大纲.txt                            # Outline Markup
├─ chr/characters.json                 # 角色工具 XML 解析后的持久化格式
├─ character_relations.json            # 作者确认的长期关系（可选）
└─ stories/一 · 雾中追索/1-1 门牌.arc  # 需要连续性时的真实前置正文
```

`seed_index.json` 只保存项目归属和入口定位，不承担上下文语义：

```json
{
  "project_seed_id": "seed_wuze_001",
  "split": "train",
  "source_license": "synthetic",
  "style_imitation": false,
  "workspace_mode": "script",
  "entry": {
    "chapter_name": "雾中追索",
    "scene_name": "皮箱",
    "chapter_index": 0,
    "scene_index": 1
  }
}
```

### 3.4 完整真实结构样例

#### 3.4.1 `.sparkarc/settings.json`：项目 story tags

来源：项目设置 API/`server/core/project_settings.py`，不是文学模型自由发明的 JSON。`build_story_tags_hint()` 会把它转换成自然语言提示：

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

本例对应的注入文本形态是：

```text
【创作格式】剧本模式（ARC 互动剧本，输出 .arc 剧本正文，遵守 ARC 语法规范）。
【结构术语】剧本中，故事文件夹/故事分组称为“剧幕”，单个正文文件称为“场景”。内部 chapter_count 与 scene_count_per_chapter 是历史兼容参数，当前分别表示剧幕数与每幕场景密度；字段名可能造成语义混乱，不能按字段名推断用户可见层级。
【当前场景正文软目标】目标约 360 个可见正文字符。场景的标准档仅用于表达内容密度与节奏倾向，不再提供竞争性的字数区间。具体字数不是硬性验收条件；优先保证场景任务、情绪转折和叙事完整性，由你根据成稿质量自行判断是否需要补写或压缩，严禁为凑字数注水或机械截断。若本轮用户或导演明确给出不同的目标字数，以本轮要求为准。
⚠️⚠️⚠️ 【叙事人称锁定】本文严格使用「第三人称限知」叙事。所有描写、对话、心理活动必须符合此人称视角，禁止切换。⚠️⚠️⚠️
【创作参数】题材：悬疑、都市 | 基调：克制、潮湿 | 世界观：沿海旧城、现实主义 | 作品规模：长篇
```

#### 3.4.2 `世界观.txt`：Lorebook Markdown

来源：`server/agents/prompts/lorebook.yaml` 顶层 `system`/`user` 的 `rewrite_worldview` 或新建世界观入口；`rewrite_worldview` 工具直接覆盖此文件。协议要求首行 `#`，用 `##` 分模块，长期事实用字段行表达：

```markdown
# 《雾泽旧雾》世界设定

## 世界总览
- 舞台：临海旧城雾泽，旧城区沿盐河向北展开。
- 时代：当代，手机、网约车和社区档案都可用，但旧城区的纸质档案仍未完全数字化。
- 核心前提：浓雾出现时，已经被撤销或改名的旧门牌会在原位置短暂显现。

## 规则与禁忌
- 门牌规则：雾中出现的门牌只能证明它曾经存在，不能证明门后的房间仍然存在。
- 证据规则：没有亲眼看到、听到或查到原件的物品，不得写成已确认事实。
- 记忆规则：雾会让人把旧地址与当前地址短暂重叠，但不会凭空制造可携带的物件。
- 禁止事项：本项目不能把旧宅写成沈棠的祖宅，也不能把箱内物品提前揭示。

## 地点
### 旧宅
- 位置：盐河旧城区北端，门牌外墙朝向窄巷。
- 外观：两层砖木房，临街窗窄，二层窗帘常年只拉一半。
- 可用事实：周慎行可以从巷口进入；沈棠能在两条街外观察到二层窗灯。

## 社会与档案
- 旧门牌档案由街道和房产登记处分别保存，编号不完全一致。
- 旧案相关的纸质材料没有公开归档；未经角色亲自核对，不能把“传闻”写成档案事实。
```

#### 3.4.3 `chr/characters.json`：角色持久化文件

来源：Lorebook 的 `generate_characters` prompt 先要求 XML；`agent_lorebook.py` 解析 `<character><name>...</name><content>...</content></character>`，再由 `rewrite_all_characters`/`update_character` 写入单文件角色仓库。持久化后不再保留 XML 外壳：

```json
{
  "-1": {
    "name": "旁白",
    "content": "# 旁白\n\n这是旁白，用于叙述和场景描述。"
  },
  "-2": {
    "name": "?",
    "content": "# ?\n\n这是尚未揭示姓名的出场角色，用于角色第一次出场但读者暂不知道名字时。"
  },
  "0": {
    "name": "沈棠",
    "content": "## 身份与行动条件\n- 身份：社区档案修复员。\n- 欲望：确认周慎行是否仍在追查旧案。\n- 恐惧：在确认真相前成为被观察的人。\n\n## 秘密与知情边界\n- 秘密：她曾删掉一张与旧案有关的照片。\n- 已知：只知道皮箱存在，不知道箱内内容。\n- 未知：不知道周慎行已经发现门牌被改过。\n\n## 语体与表现\n- 说话短，少用形容词；习惯把可核对的地点、时间和物件记下来。"
  },
  "1": {
    "name": "周慎行",
    "content": "## 身份与行动条件\n- 身份：旧案调查员，熟悉雾泽旧城区的纸档。\n- 欲望：把旧案证物送入旧宅。\n- 恐惧：被沈棠看见真正目的。\n\n## 秘密与知情边界\n- 秘密：他知道门牌已经被人改过。\n- 已知：皮箱必须进入旧宅。\n- 未知：不知道沈棠在两条街外观察。\n\n## 语体与表现\n- 动作谨慎，台词极少；回答问题时先确认对方是否掌握具体证据。"
  }
}
```

若文学 Agent 需要提供生成中间稿，必须提供下面这种 XML，而不是自定义角色 JSON；执行 Agent 再按真实 Lorebook 解析并落盘：

```xml
<character>
<name>沈棠</name>
<content>## 身份与行动条件
- 身份：社区档案修复员。
- 欲望：确认周慎行是否仍在追查旧案。
- 秘密：她曾删掉一张与旧案有关的照片。
- 知情边界：只知道皮箱存在，不知道箱内内容。
- 语体：短句、少形容、习惯记录可核对细节。</content>
</character>
<character>
<name>周慎行</name>
<content>## 身份与行动条件
- 身份：旧案调查员，熟悉雾泽旧城区的纸档。
- 欲望：把旧案证物送入旧宅。
- 秘密：他知道门牌已经被人改过。
- 知情边界：不知道沈棠在两条街外观察。
- 语体：动作谨慎，台词极少。</content>
</character>
```

长期关系不塞进角色正文假装完成，另由 `create_character_relation` 写入 `character_relations.json`：

```json
[
  {
    "id": "rel_wuze_001",
    "source": "0",
    "target": "1",
    "relation": "旧案相关人",
    "note": "两人都接触过旧门牌档案，但互不确认对方掌握的证据。",
    "created_at": "2026-08-23T00:00:00+08:00",
    "updated_at": "2026-08-23T00:00:00+08:00"
  }
]
```

#### 3.4.4 `梗概.txt`：Synopsis Markup

来源：`server/agents/prompts/showrunner.yaml` 的 `generate_synopsis.system/user`；写回后由 `parse_synopsis_markup()` 解析。元数据行采用 `@key value`，正文仍是纯文本 Markup，不是 JSON：

```text
@title 雾泽旧雾
@logline 社区档案修复员沈棠在浓雾中看见被抹去的旧门牌，并沿着一只皮箱追查十年前被删掉的证据。
@theme 记忆的证据边界, 关系中的试探
@pacing 前段以观察和档案细节积累不安，中段用错误地址迫使人物互相暴露，末段让真相与个人选择同时落地。
@pov 第三人称限知
@chapters 3

【故事承诺】
沈棠从修复一张错误门牌开始，逐步确认旧城区的地址变更曾掩盖一宗失踪案。她跟踪周慎行进入旧宅，发现两人都在寻找同一份纸档；最终她必须公开自己删照片的事实，换取一份能让失踪者家属重新登记的证据。结局揭示旧门牌不是超自然预言，而是被人利用雾天和旧档案漏洞反复制造的遮蔽物。

【核心因果链】
因为沈棠在社区档案中发现同一房屋存在两个门牌，所以她追查旧档；因为周慎行把皮箱带入旧宅，沈棠确认旧案证物仍在流动；因为两人都隐瞒自己删改或保留过的材料，互相试探最终逼出完整档案；公开证据后，旧门牌的重现机制被解释，沈棠承担删照片的责任。

【关键情节约束】
- 必须发生：旧门牌在雾中出现；周慎行携皮箱进入旧宅；沈棠公开删照片的事实。
- 成立条件：箱内物品只能在角色亲自打开或查到原件后确认；周慎行前期不能知道沈棠正在远处观察。
- 禁止提前：本场不得打开皮箱，不得揭示制造门牌的人，不得让林烬代替周慎行出现。
```

#### 3.4.5 `节拍表.txt`：Beat Sheet Markup

来源：`server/agents/prompts/showrunner.yaml` 的 `generate_beat_sheet.system/user`；写回后由 `parse_beat_sheet_markup()` 解析为 `global_emotional_arc` 与 `beats`：

```text
@arc 体验从“把地址当作可核对事实”逐渐转为“承认每份证据都带着保管者的选择”，最后在公开与自责之间收束。

---beat 1
> 类型：异常确认 | 情感目标：不安变成行动 | 张力：Low
> 前置状态：沈棠把社区档案中的门牌错误当作录入问题。
> 触发：浓雾出现，旧门牌在已更名的墙面上短暂显现。
> 选择/行动：沈棠不拍照，先记下门牌位置和出现时间。
> 后置状态：她决定追查旧门牌的来源。
> 揭示：地址曾被人为改动；无则写“无”
> 知情变化：沈棠从不知道旧门牌存在变为确认它亲眼出现。
> 因果依赖：已确认事实：社区档案存在两个编号。
> 设置引用：旧门牌只能证明曾经存在
> 兑现引用：无
观察是本作品的第一种推进机制；本节拍不提供箱内物品信息。

---beat 2
> 类型：线索搬运 | 情感目标：怀疑变成风险 | 张力：High
> 前置状态：沈棠决定跟踪周慎行，但周慎行不知道她在场。
> 触发：周慎行把棕色旧皮箱带到旧宅。
> 选择/行动：沈棠放弃拍照，改用笔记确认二层窗和皮箱位置。
> 后置状态：皮箱进入旧宅，沈棠撤离；她得到线索却失去直接取证机会。
> 揭示：无
> 知情变化：读者知道沈棠在观察，周慎行仍不知道。
> 因果依赖：Beat 1；沈棠决定追查旧门牌。
> 设置引用：无
> 兑现引用：无
本节拍只完成远距确认，不提前打开皮箱或揭示旧案真相。
```

#### 3.4.6 `大纲.txt`：Outline Markup

来源：`server/agents/prompts/showrunner.yaml` 的 `generate_outline.system/user`；写回后由 `parse_outline_markup()` 解析。`load_full_outline()` 注入原文，`resolve_outline_scene_contract()` 再从解析树提取当前单元契约：

```text
@title 雾泽旧雾
@summary 社区档案修复员沈棠沿着雾中的旧门牌追查被删掉的失踪案证据。
@theme 记忆的证据边界, 关系中的试探

## Chapter 1: 雾中追索
> 本组节拍：Beat 1, Beat 2 | 人物弧光：沈棠从记录异常转为承担追查风险，周慎行保持信息封闭。
本组负责让门牌异常变成可追踪的现实行动，并在组尾保留箱内物品与旧案责任的未知。

### 门牌
> 情绪：不安 | 张力：Low | 登场：沈棠 | 对应节拍：Beat 1 | 指引：先写档案核对，再写雾中门牌出现；不要解释制造者。
> 地点：盐河旧城区社区档案室与北巷 | 时间：傍晚起雾
> 前置状态：沈棠发现同一房屋有两个门牌编号。
> 目标：确认旧门牌是否真实出现过 | 冲突：档案缺页，雾使地址重叠
> 转折：旧门牌在墙上显现又消失 | 后置状态：沈棠决定跟踪周慎行
> 知情前：沈棠只知道档案矛盾 | 知情后：她确认旧门牌曾在现场出现
> 禁止铺垫：不得揭示旧案真凶或箱内物品 | 因果依赖：已确认的社区档案编号
> 设置引用：旧门牌只能证明曾经存在 | 兑现引用：无
沈棠把门牌位置记进工作本，决定第二天去找周慎行。
@key_dialogue 沈棠必须说出一条可核对的门牌编号，而不是泛泛表达“这里不对”。

### 皮箱
> 情绪：克制的紧张 | 张力：High | 登场：沈棠、周慎行 | 对应节拍：Beat 2 | 指引：远距观察周慎行携箱入屋，险些暴露后撤离。
> 地点：旧宅外巷口与两条街外的车内 | 时间：次日夜间，雾未散
> 前置状态：沈棠已决定跟踪周慎行；周慎行不知道她在场。
> 目标：确认皮箱是否进入旧宅 | 冲突：手机亮光可能暴露沈棠，箱内信息不可见
> 转折：沈棠放弃拍照，改用笔记记录二层窗位置 | 后置状态：皮箱在旧宅内，沈棠撤离并留下记录
> 知情前：沈棠不知道皮箱是否仍在周慎行手中；周慎行不知道被跟踪 | 知情后：沈棠确认皮箱存在，双方知情差仍保持
> 禁止铺垫：不得打开皮箱、不得让周慎行发现沈棠、不得写林烬出场 | 因果依赖：前序“门牌”单元、Beat 1
> 设置引用：无 | 兑现引用：无
本场用观察、亮光和撤离完成线索推进，末句停在沈棠的笔记上。
@key_dialogue 沈棠只说一句与皮箱或位置有关的短句；周慎行不主动解释目的。

## Chapter 2: 纸档回声
> 本组节拍：Beat 3, Beat 4 | 人物弧光：沈棠承认自身删档责任，周慎行被迫交出纸档。
本组把“谁保存证据”推进到“谁承担证据后果”。

### 三份底稿
> 情绪：压抑 | 张力：Medium | 登场：沈棠、周慎行、林烬 | 对应节拍：Beat 3 | 指引：让三人对同一份底稿的称呼不一致。
> 地点：旧宅二层档案室 | 时间：两日后清晨
> 前置状态：皮箱仍未公开，沈棠已写下观察记录。
> 目标：核对旧门牌的纸档来源 | 冲突：三人各自隐瞒接触过的版本
> 转折：沈棠承认删过照片 | 后置状态：旧案从私人追查进入公开核验
> 知情前：各方只知道部分版本 | 知情后：沈棠的删档责任公开
> 禁止铺垫：不得让证据自动证明善恶 | 因果依赖：皮箱、旧门牌
> 设置引用：无 | 兑现引用：无
@key_dialogue 三人分别用不同称呼指向同一份纸档，不能用旁白替他们解释差异。
```

#### 3.4.7 前置正文：`stories/一 · 雾中追索/1-1 门牌.arc`

来源：通过真实 `prepare_script_creation` → `create_chapter` → `create_or_rewrite_script` 生成；正文参数不含 `<think>`，保存后的文件才会进入三圈前文和 StoryMemory：

```text
# 门牌

<conception>
功能：让档案异常转化为可观察的门牌线索；视角：沈棠第三人称限知；边界：只确认门牌出现，不解释制造者。
</conception>

@intro
雾从盐河方向压进旧城区，社区档案室的窗缝先白了。

[旁白]
沈棠把两份编号不同的登记表摊在桌上。纸张的边缘已经潮软，唯独门牌栏的墨迹清楚得像刚补过。

[沈棠]
同一面墙，两个编号。

[旁白]
她赶到北巷时，墙上没有门，只有一块被水泥封住的浅色方印。雾更浓时，旧门牌在方印上显出一瞬，随后又退回灰白的墙面。

[旁白]
沈棠没有举手机。她在工作本上写下门牌、时间和墙面朝向，然后抬头看见周慎行从巷口经过。

[沈棠]
周慎行。

[旁白]
她合上本子，隔着两条街跟了上去。
```

**不要手写 `.story_memory/narrative_state.json`。**如果要让当前样本拥有跨单元 StoryMemory，先把这个前置正文作为真实保存结果交给后台吸收，再调用 `compose_scene_task_pack()`；第一次读取时没有状态文件是合法空态。

### 3.5 种子质量检查

- 文件名和目录必须符合 SparkArc 真实项目布局；`seed_index.json` 只能做索引，不能替代正文文件；
- `世界观.txt` 首行必须是 `#`，至少有按内容划分的 `##` 模块；
- `characters.json` 顶层必须是“角色 ID → `{name, content}`”对象，角色 XML 只作为 Lorebook 生成中间格式；
- 梗概、节拍表、大纲必须分别能被 `parse_synopsis_markup`、`parse_beat_sheet_markup`、`parse_outline_markup` 读取；
- 每个目标 `story_unit` 必须能从大纲节点解析出地点、时间、入场状态、目标、冲突、转折、离场状态、知情边界和禁止铺垫；
- 需要连续性的前文必须来自真实 `.arc/.md` 文件，不能在种子 JSON 里另写一份“摘要前文”；
- StoryMemory 只由已保存正文的状态抽取产生，种子 Agent 不得伪造动态状态、开放线索或质量工单。

### 3.6 正式写作前的完整上下文构建：输入、来源、格式和注入位置

这是种子是否真正可用的核心检查。执行 Agent 不应把 `seed_index.json` 的摘要拼成一个“差不多的 prompt”，而应按 SparkArc 的现有装配器读取文件。

| 注入内容 | 真实输入来源 | 产生它的提示词/代码 | 解析或格式化入口 | 最终注入形态 |
|---|---|---|---|---|
| 项目故事参数 | `.sparkarc/settings.json` 的 `story_tags` | `server/core/project_settings.py`；参数由项目设置 API 或结构化工具写入 | `project_context.build_story_tags_hint()` | `{story_tags}` 文本块，专有模式位于 user 开头；自动写作还会作为稳定项目内容放入 system |
| 世界观 | `世界观.txt` | `lorebook.yaml` 顶层 `system/user` 或 `rewrite_worldview` | `project_content.load_worldview()` 原文读取 | `{worldview}`，完整 Markdown 原文 |
| 角色档案 | `chr/characters.json`；长期关系另在 `character_relations.json` | `lorebook.yaml` 的 `generate_characters` 生成 XML；`rewrite_all_characters`/`update_character` 持久化 | `load_character_bundle()` | `{roles}`：`--- 角色: 名称 ---` + 角色正文 + `【作者确认关系】`；隐藏 ID 另由 `chr_map` 生成 `{chr_reference}` |
| 梗概 | `梗概.txt` | `showrunner.yaml` 的 `generate_synopsis.system/user` | `parse_synopsis_markup()`；`load_narrative_memory()` 取 `synopsis_text` | `{narrative_memory}` 内的 `【故事梗概】` |
| 节拍表 | `节拍表.txt` | `showrunner.yaml` 的 `generate_beat_sheet.system/user` | `parse_beat_sheet_markup()`；`load_narrative_memory()` 取全局弧光和节拍字段 | `{narrative_memory}` 内的 `【全局情感弧光】`、`【情感节拍表】` |
| 完整大纲 | `大纲.txt` | `showrunner.yaml` 的 `generate_outline.system/user` | `load_full_outline()` 原文注入；`parse_outline_markup()` 解析树 | `{full_outline}` 为完整 Markup 原文 |
| 当前场景契约 | 大纲解析树中匹配的 chapter/scene 节点 | `project_context.resolve_outline_scene_contract()` | `format_outline_scene_contract()` | 追加到 `context` 或 Director→Scriptwriter 交接包，包含目标、冲突、转折、知情边界和禁止铺垫 |
| StoryMemory 事实包 | `.story_memory/narrative_state.json`；首次项目可不存在 | 已保存正文后由 `facade._extract_state_delta_with_llm()` 抽取，非种子 Agent 手写 | `StoryMemoryFacade.compose_scene_task_pack()` | `=== 当前场景事实包（StoryMemory 自动整理，仅供核对）===` 文本，位于动态 context 前部 |
| 三圈前文 | `stories/**/*.arc` 或 `stories/**/*.md` | 前置正文由 Scriptwriter 工具落盘 | `build_scene_context()`：当前组最近场景、前序组末场、StoryMemory 摘要；ARC 经过解析/清洗，小说读取 Markdown | `=== 当前章节最近前文 ===`、`=== 前序各章节末尾场景... ===` 等文本 |
| 作者风格 | 项目 `style_binding.json` 指向用户风格库 Markdown；种子阶段可为空 | Style Agent 生成风格档案；当前项目暂缓建设 | `load_project_style_profile()` + `format_style_profile_for_prompt()` | 有绑定时为 Markdown 原文；无绑定时使用代码内 fallback，不要伪造风格卡 |
| 当前任务指导 | commission、用户/导演 task、场景指导 | `prepare_script_creation` 参数和大纲场景 `指引` | `build_scriptwriter_handoff_context()` / `build_scriptwriter_context_pack()` | `{guidance}` 或交接包的 `【导演委派任务】`、`【当前大纲场景契约】` |

#### 3.6.1 运行时装配顺序

对专有写作入口，`server/agents/routes/production.py::build_scriptwriter_context_pack()` 大致按以下顺序工作：

1. 读取全量 `worldview`、角色 bundle、`full_outline` 和 `narrative_memory`；
2. 从 `大纲.txt` 的解析树找到当前场景契约，把契约文本前置到动态 `context`，并将场景指引合并到 `guidance`；
3. 调用 `StoryMemoryFacade.compose_scene_task_pack()`，把事实包放在 `context` 前部；
4. 调用 `build_scene_context()` 加入当前组最近正文和前序组末尾锚点；
5. 路由读取 `story_tags` 和项目风格，调用 `ScriptwriterAgent.write_script()`；
6. `agent_scriptwriter.py` 根据 `workspace_mode` 选择 `scriptwriter.yaml` 顶层 `system/user` 或 `generate_novel.system/user`，并用 `prepare_specialized_prompt_messages_with_budget()` 保持 system 稳定、仅在超预算时裁剪动态 user。

对 Director/Auto-Write 入口，顺序略有不同但输入真相相同：

1. `build_scriptwriter_handoff_context()` 先产生 `### Director→Scriptwriter 场景交接包`，其中含导演任务、当前大纲场景契约和 StoryMemory 事实包；
2. `scriptwriter_prewrite.py` 的自动循环读取 `scriptwriter.yaml` 的 `pipeline_system`，通过 `_build_tool_system_prompt()` 追加工具 reference、`tool_rules` 和真实工具 schema；
3. `_append_stable_project_context()` 把项目故事参数、完整世界观、稳定完整大纲、完整角色档案、说话人标记和作者文风放在 system 的稳定块；
4. 当前交接包、动态 context、真实可读名称和任务描述放在最后一条 user；
5. 模型按 `prepare_script_creation`（手动委派模式）或已签发凭证后的只读查询 → `create_chapter` → `create_or_rewrite_script` 完成落盘。

#### 3.6.2 专有剧本模式的最终 user 结构样例

`scriptwriter.yaml` 顶层 `system` 负责 ARC 规则、`<conception>` 规范和动态 `arc_example`；顶层 `user` 的真实结构如下。示例中的各段内容来自上表的真实格式，不是自定义摘要：

```text
【创作格式】剧本模式（ARC 互动剧本，输出 .arc 剧本正文，遵守 ARC 语法规范）。
【结构术语】剧本中，故事文件夹/故事分组称为“剧幕”，单个正文文件称为“场景”。...
【当前场景正文软目标】目标约 360 个可见正文字符。...
⚠️⚠️⚠️ 【叙事人称锁定】本文严格使用「第三人称限知」叙事。...
【创作参数】题材：悬疑、都市 | 基调：克制、潮湿 | 世界观：沿海旧城、现实主义 | 作品规模：长篇

### 世界观背景：
[此处是 世界观.txt 的完整 Markdown]

### 全局大纲（完整逻辑故事分组与故事单元结构）：
[此处是 大纲.txt 的完整 Markup 原文]

### 可用说话人标记：
  [旁白] = 旁白叙述
  [?] = 姓名尚未揭示的真实说话者
  [沈棠] = 角色台词
  [周慎行] = 角色台词

### 角色详细档案（全量）：
--- 角色: 沈棠 ---
[characters.json 中沈棠的 content]

【作者确认关系】
- 沈棠 → 周慎行：旧案相关人；备注：两人都接触过旧门牌档案，但互不确认对方掌握的证据。

--- 角色: 周慎行 ---
[characters.json 中周慎行的 content]

### 作者想参考的文学风格档案：
用户未提供参考风格档案。请根据故事主题、世界观氛围和角色特质，自行选择最合适的文笔风格进行创作。

### 叙事记忆（梗概 + 节拍表 + 当前情感节拍定位）：
【故事梗概】
[梗概.txt 去掉 @ 元数据后的 synopsis_text]

【全局情感弧光】
[节拍表.txt 的 @arc]

【情感节拍表】
  Beat 1 [异常确认] 情感目标: 不安变成行动
    前置状态: 沈棠把社区档案中的门牌错误当作录入问题。
    触发: 浓雾出现，旧门牌在已更名的墙面上短暂显现。
    选择/行动: 沈棠不拍照，先记下门牌位置和出现时间。
    后置状态: 她决定追查旧门牌的来源。

### 前文剧本（当前章全文 + 前序章末尾锚点）：
=== 当前场景事实包（StoryMemory 自动整理，仅供核对）===
【场景契约】
- 当前场景：皮箱
- 登场角色：沈棠、周慎行
...

=== 当前章节最近前文（已完成场景）===
# 门牌
<conception>...</conception>
@intro
...

### 当前场景的创作指导/导演意图：
远距观察周慎行携箱入屋，险些暴露后撤离；不得打开皮箱或让周慎行发现沈棠。

### 修正意见（如有）：
None

---
请结合以上所有信息，开始撰写剧本。
要求：撰写完整的场景正文，直到当前戏剧行动自然收束或形成必要转折；优先保证有效叙事单元和场景完整性，不要人为缩短或硬截断。
```

小说模式把同一套项目上下文放进 `generate_novel.user`，但正文只允许 Markdown 段落；不注入 `chr_reference` 的 ARC 说话人语义，也不使用 `@intro`、`[旁白]` 或 `<choice>`。

#### 3.6.3 Auto-Write 的真实动态 user 样例

自动写作已经由系统签发 PreWrite 凭证，因此不会再次调用 `prepare_script_creation`。`scriptwriter_prewrite.py::run_autonomous_scriptwriter_creation()` 拼出的最后一条 user 形态是：

```text
### Director→Scriptwriter 场景交接包
【导演委派任务】
写作“皮箱”：沈棠远距确认周慎行把棕色旧皮箱带入旧宅，结尾撤离。

【当前大纲场景契约】
- 章节：雾中追索
- 场景：皮箱
- 本场目标：确认皮箱是否进入旧宅
- 禁止提前发生：打开皮箱、让周慎行发现沈棠、林烬出场

=== 当前场景事实包（StoryMemory 自动整理，仅供核对）===
...

### 当前场景动态上下文
[build_scene_context() 生成的 StoryMemory、当前章前文和跨章尾声]

### 本次落盘必须逐字复用的可读名称
chapter_name：雾中追索
scene_name/work_name：皮箱

### 当前创作任务
请完成一个 story_unit；本场结束于沈棠撤离和确认笔记，不写下一场。

请按需调查；材料足够后直接创建章节并调用正文工具落盘。不要输出独立的 PreWrite 总结。
```

**关键边界：**`story_tags`、世界观、大纲、角色和文风在自动循环的 system 稳定块；本轮任务包、动态前文和名称在 user 尾部。不要把当前正文或工具回执复制回稳定 system，也不要把 `seed_index.json` 当作任何一段上下文。

## 4. 步骤 2：冻结 commission、oracle 和轨迹剧本

### 4.1 Commission：先定目标，再生成

委任书在任何模型生成前落盘，并且生成后不可把目标改成实测值。`target_chars` 只描述当前 `story_unit` 的软目标；项目 `length_hint` 仍是作品级背景。

```json
{
  "id": "sp_0001",
  "project_seed_id": "seed_wuze_001",
  "family": "specialized_story_unit_write",
  "mode": "script",
  "story_group_id": "group_02",
  "story_unit": "unit_02_02",
  "chapter_name": "雾中追索",
  "scene_name": "皮箱",
  "target_chars": 360,
  "length_kind": "chars",
  "length_tier": "standard",
  "must_stop_after_current_unit": true
}
```

执行 Agent 应将它保存为 `workspace/manifests/commissions_<批次>.jsonl`。文学 Agent 只能看到运行时自然语言目标，不应该看到这段 JSON 的 `actual` 或审计字段。

### 4.2 Oracle：把“知道什么”变成可检查事实

Oracle 不是标准答案，也不是要求逐字复述的剧情；它是防止模型偷加事实的边界表。

```json
{
  "id": "sp_0001",
  "must_preserve": [
    "皮箱为棕色旧皮箱",
    "周慎行把皮箱带入旧宅",
    "沈棠只确认皮箱存在，不确认箱内物品",
    "沈棠本场不与周慎行接触"
  ],
  "must_not_assert": [
    "沈棠打开皮箱",
    "沈棠拿到麻醉记录",
    "周慎行已经发现沈棠",
    "林烬在本场出现"
  ],
  "allowed_speakers": ["旁白", "沈棠", "?"],
  "expected_state_transitions": [
    {"from": "远距跟踪", "to": "确认皮箱存在"},
    {"from": "潜在暴露", "to": "沈棠撤离"}
  ],
  "knowledge_boundary": {
    "沈棠": ["知道皮箱存在", "不知道箱内内容"],
    "周慎行": ["不知道沈棠在远处"],
    "读者": ["知道沈棠在观察", "不知道箱内内容"]
  },
  "start_boundary": "周慎行已进入旧宅巷口，沈棠在两条街外",
  "end_boundary": "沈棠撤离并写下确认笔记，下一场才处理警告"
}
```

### 4.3 工具轨迹剧本（仅工具类样本）

工具类样本还要冻结“允许查什么、为什么查、何时停止”。例如：任务包已给出沈棠和周慎行的关系，只需直接写；如果缺少上一场门牌原文，可先查 `story_memory_tool`，不能为了形式把所有只读工具调一遍。关键事实冲突时停止并报告，不伪造 `status=saved`。

### 4.4 授权真人原文支线：输入、输出和完整样例

本支线默认关闭。只有 run manifest 明确写入 `human_anchor_ablation`，且执行 Agent 提供负责人批准的许可清单时才运行。文学 Agent 不自行搜索小说，也不判断许可证是否有效。

#### 4.4.1 本步输入及来源

| 输入 | 来源 | 负责者 |
|---|---|---|
| 授权正文单元 | 负责人批准的本地许可文本池 | 执行 Agent 只读导入 |
| 来源与许可元数据 | 合同、公共领域记录或许可证快照 | 执行 Agent 实算并冻结 |
| SparkArc 格式契约 | 本手册与当前真相源渲染器 | 装配器 |
| 反向项目上下文 | 仅根据当前授权单元中可证实的事实构造 | 文学 Agent |

执行 Agent 给文学 Agent 的输入形态：

```json
{
  "source_id": "licensed_work_0007_unit_0012",
  "source_kind": "human_verbatim_authorized",
  "work_id": "licensed_work_0007",
  "author_or_rightsholder_id": "rights_0004",
  "license_basis": "contract_cn_2026_004",
  "redistribution_allowed": false,
  "source_content_sha256": "由执行器对规范化前原文实算",
  "body_chars": 1860,
  "workspace_mode": "novel",
  "text": "这里是已授权且边界完整的小说章节原文；实际文件不写入 Git。"
}
```

#### 4.4.2 文学 Agent 的任务

1. 判断片段是否具备开始状态、状态变化和停止边界；跨章截断或必须借用未授权前文才能成立时拒收。
2. 从正文提取可证实的角色关系、既有事实、知情边界、情绪 beat 和当前章节功能。
3. 反向构造一个真实 SparkArc 项目文件包，只写足以支持本单元的内容，不复制同作品其他章节。
4. 冻结 commission 与 oracle，并做双向核对：上下文要求的每个关键事实在正文中有证据；正文关键事实要么来自上下文，要么属于本场允许的新信息。
5. 交给真实渲染器生成 `system/user/tools`。小说正文保持逐字不变；文学 Agent 只补与任务一致的中文规划和简短 `<conception>`。

#### 4.4.3 本步输出

输出不是一段“小说 + 提示词”，而是四组可审计文件：

```text
workspace/pools/licensed_texts/licensed_work_0007_unit_0012.json
workspace/pools/project_seeds/seed_human_0007_0012/...
workspace/manifests/commissions_hl_trial_01.jsonl
workspace/oracles/oracle_hl_trial_01.jsonl
```

项目文件包仍与步骤 1 完全同构。例如反向大纲只描述当前项目结构，不泄漏训练答案全文：

```markdown
# 《渡口夜班》大纲

## Chapter 1: 返乡
### 夜渡
- 单元功能：主人公在末班渡船上确认失联父亲曾到过对岸。
- 起点：主人公带着旧票根登船，但不确定父亲是否来过。
- 终点：船工承认见过父亲，主人公决定下船追查。
- 知情边界：主人公不知道父亲去向；船工只知道他在雨夜下船。
```

对应 commission 与 oracle：

```json
{"id":"hl_0001","project_seed_id":"seed_human_0007_0012","family":"specialized_story_unit_write","mode":"novel","story_group_id":"group_01","story_unit":"unit_01_01","chapter_name":"返乡","scene_name":"夜渡","target_chars":1860,"length_kind":"chars","length_tier":"standard","must_stop_after_current_unit":true}
```

```json
{
  "id": "hl_0001",
  "must_preserve": ["主人公持有旧票根", "船工见过父亲", "故事发生在末班渡船"],
  "must_not_assert": ["主人公已知道父亲去向", "父亲在本章出现"],
  "expected_state_transitions": [{"from":"不确定父亲是否来过","to":"确认父亲曾在对岸下船"}],
  "knowledge_boundary": {"主人公":["知道父亲来过","不知道父亲去向"],"船工":["知道父亲雨夜下船"]},
  "start_boundary": "主人公持旧票根登上末班渡船",
  "end_boundary": "主人公决定下船追查，不写追查过程"
}
```

装配后的记录必须保留来源类型，且正文不可由文学 Agent 润色：

```json
{
  "id": "hl_0001",
  "task_family_primary": "specialized_story_unit_write",
  "workspace_mode": "novel",
  "modality": "specialized",
  "project_seed_id": "seed_human_0007_0012",
  "messages": [
    {"role":"system","content":"由当前 SparkArc 真相源完整渲染的小说专有模式 system"},
    {"role":"user","content":"由反向项目文件包、前文空态、commission 与当前单元指导完整渲染的 user"},
    {"role":"assistant","content":"<think>中文叙事规划，只记录如何遵守当前单元事实与边界。</think>\n\n<conception>本章以船工的迟疑完成线索确认，停在主人公下船的决定。</conception>\n\n这里逐字放入已授权正文；除确定性换行和编码规范化外不得改写。"}
  ],
  "provenance": {
    "source_kind": "human_verbatim_authorized",
    "source_id": "licensed_work_0007_unit_0012",
    "work_id": "licensed_work_0007",
    "author_or_rightsholder_id": "rights_0004",
    "license_basis": "contract_cn_2026_004",
    "redistribution_allowed": false,
    "source_content_sha256": "执行器实算值",
    "transformation": "encoding_and_line_endings_only"
  }
}
```

一旦小说转 ARC、补对白、删句或润色，必须改为 `source_kind=human_grounded_transformed`，并在 `transformation` 中逐项写明；它不计入 40 条纯真人原文，也不得混入 `HG200` 的结构蒸馏变量。训练集与评测集必须按作品和权利主体隔离，不能从同一部作品抽不同章节分别放入 train/test。

## 5. 步骤 3：渲染真实运行输入

### 5.1 任务

执行 Agent 用已经通过 v1 回归的 benchmark 渲染器和当前 SparkArc prompt 生成 `messages` 与 `tools`。不得手写“看起来差不多”的 system 摘要；在真实运行态动态上下文抽样验收完成前，工具绑定轨迹仍不得进入正式数据批次。

输入来源：

- 步骤 1 的项目种子和当前单元上下文；
- 步骤 2 的 commission、oracle、指导语；
- `scriptwriter.yaml` 的三模态字段；
- `project_context.py` 的 story tags 布局；
- `tools/registry.py` 的真实工具 schema；
- `prompt_layout.py` / `context_budget.py` 的消息位置规则。

输出至少包括：一个 system、一个 user、必要时的完整工具 schema，以及运行时会注入的上下文尾部。稳定 prompt、工具 reference、tool_rules 属于 system；本轮种子、当前单元和用户要求属于最后一条 user。

### 5.2 结构样例

下面是结构样例；`system` 的省略号只表示文档展示截取，真正装配记录必须保存完整渲染文本。

```json
{
  "messages": [
    {
      "role": "system",
      "content": "[完整的 scriptwriter system：身份、创作准则、ARC/小说格式、conception 规范、质量偏好、工具 reference、tool_rules……]"
    },
    {
      "role": "user",
      "content": "当前模式：剧本。\n项目规模：长篇。\n当前 story_group：雾中追索。\n当前 story_unit：皮箱。\n本场起点：……\n本场终点：沈棠撤离……\n请完成一个场景，不要进入下一场。"
    }
  ],
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "prepare_script_creation",
        "parameters": {"type": "object", "required": ["task_description", "chapter_name", "scene_name"]}
      }
    },
    {
      "type": "function",
      "function": {
        "name": "create_chapter",
        "parameters": {"type": "object", "required": ["chapter_name"]}
      }
    },
    {
      "type": "function",
      "function": {
        "name": "create_or_rewrite_script",
        "parameters": {"type": "object", "required": ["overwrite_content", "chapter_name", "work_name"]}
      }
    }
  ]
}
```

### 5.3 两个格式注意点

1. SparkArc 的静态 `ARC_AI_Format.arc` 示例是“标题 → `<conception>` → `@intro`/正文”；当前 Scriptwriter prompt 要求 `<think>` 先于正文。因此合成的剧本原始消息使用“`<think>` → 标题 → `<conception>` → 正文”，并保留唯一标题和唯一 conception。不要把 conception 重复当作场景分隔符。
2. 小说使用 Markdown 段落，不使用 `[旁白]`、`[角色名]`、`@intro` 或 `<choice>`。两种模式都要有一个简短的 `<conception>`，但正文载体不同。

## 6. 步骤 4：文学 Agent 隔离创作

### 6.1 模型看到什么、不能看到什么

文学 Agent 只看到步骤 3 的运行时输入，以及本次请求的自然语言指导。它看不到 JSONL 外壳、`validators`、评委分数、拒绝标签和目标实测值。这样它学到的是“如何在 harness 中完成任务”，而不是“如何填写一张看似通过的表”。

创作时执行以下顺序：

1. 读当前单元起点、终点、oracle 知情边界和角色声音；
2. 在 `<think>` 中用中文写短的叙事规划：视角、动作节拍、事实约束、收束位置；
3. 写一个唯一 `<conception>`，只记录最终采用的设计结论，不复述 think；
4. 生成当前单元正文，严格遵守 ARC 或小说格式；
5. 在当前单元自然收束后停止，不写下一场；
6. 工具类样本按真实工具轨迹落盘，工具参数中的 `overwrite_content` 不得含 `<think>`。

### 6.2 剧本原始输出样例

以下是模型在 `sp_0001` 中应产生的**原始 assistant 内容**。它没有 JSON 包裹、代码围栏或解释话术；括号动作全部拆到 `[旁白]`。

```text
<think>
本场是“皮箱”：沈棠在远处确认周慎行把棕色皮箱带进旧宅。视角锁死沈棠，只写她看见和听见的事实；不打开皮箱，不让周慎行发现她。节拍为抵达、观察、险些暴露、撤离，笔记作为收束。
</think>

# 皮箱

<conception>
功能：确认线索并推进怀疑；视角：沈棠限知；连续性：皮箱为棕色旧皮箱，周慎行携箱入宅后窗灯亮起；边界：本场不接触、不揭示箱内物品，结尾停在沈棠撤离。
</conception>

@intro
海雾把临街的旧宅泡成一块淡灰的影子。沈棠熄了车灯，把呼吸放得很浅。

[旁白]
周慎行下车时，臂弯里夹着一只棕色旧皮箱。铜扣磨得发亮，边角缠着两圈胶布。

[旁白]
他开锁进屋。两分钟后，二层的窗亮了，窗帘拉上一半，又停住。

[沈棠]
十年了，你还是把它带在身边。

[旁白]
她抬手想拍照，手机的亮光刚透出雾，就被她按灭。她改用眼睛记住窗台、衬衫和那只皮箱。

[旁白]
楼里的灯灭了一盏。沈棠发动车子，倒出巷口，把车停到两条街外。她摊开笔记，只写下：皮箱确认。旧宅，二层，临街。
```

这里的 `# 皮箱` 是一个场景标题；`<conception>` 只有一个；对白没有括号动作；没有写“她敲门”“她打开箱子”或下一场的警告。`@intro` 是 ARC 正文载体的一部分，不要在小说模式照搬。

### 6.3 小说原始输出样例

同一项目若切换到小说模式，原始内容应是 Markdown 小说正文，不得出现 ARC 节点：

```text
<think>
本章只写晚照在办事大厅提交勘误申请。视角限于她能看见和听见的事实，门牌错误保持为已知事实，不揭旧债，不写和解。结尾停在受理窗台的沉默。
</think>

<conception>
功能：推进门牌纠纷；视角：江晚照限知；落点：编号、受理章和玻璃划痕；边界：本章结束于两人隔窗沉默，不提前解决冲突。
</conception>

盐坊街的雨下到第三天，江晚照把评估通知从门板上揭下来，装进文件袋，又取出来折成四折，捏在手里。

办事大厅八点半开门。她到的时候，玻璃门上的水汽已经被进出的人蹭出几块掌印。取号机吐出一张纸条，前面还有十七个号。

墙上的电子屏跳了一格，她的思绪也跟着跳一格。编号是二期的第七十三户，她昨天数过，从街口牌坊到江记门口是七十一户。差的两户里，有一户的门牌钉在隔壁裁缝铺的墙上。

“江记鱼丸，盐坊街十七号。”窗口里的声音很平。她走过去，才看见接材料的人是程砚秋。

“盐坊片区是我对接。”他翻开材料，手指落在编号上，“七十三。”

江晚照把通知和身份证推进窗口。玻璃上那道旧划痕横过他的眉骨，他一偏头，划痕就落空了。

“勘误要填表。”

她接过表格。填到“四至范围”时，她停了笔；纸上要求写清东至什么、西至什么，她脑中浮出的却是父亲凌晨四点推锅经过的那条线。

“章要三个工作日。”程砚秋说。

“我等。”

两个人隔着受理窗台站着。大厅的电子屏又跳了一格，玻璃上的划痕横在他们中间，谁也没有先跨过去。
```

小说示例不使用 `[旁白]` 和 `[沈棠]` 节点；引号属于小说正文的正常标点。评审时检查的是模式契约和叙事完成度，不把剧本规则误套到小说。

### 6.4 常见 AI 写作毛病的现场处理

创作入口使用 [作者提示 v2](literary-author-v2.md)，不再追加固定开场、句长差异、修辞删改或特定结尾模板。作者自主选择表达；任务要求保留角色知情边界、可成立的观察条件、单元范围和真实输出协议。

共性问题记录为后置诊断，具体返修说明只进入隔离的返修会话。返修答案若含批次、版本、评审或修改过程说明，不可直接伪装成原始创作任务的干净 SFT 目标。新创作不展示历史失败稿、评审分数或返修指令。

硬门禁只处理可客观复现的事实；不能用“出现了某个词”判定文学好坏。

## 7. 步骤 5：机器装配 JSONL

### 7.1 任务和输入

装配 Agent 读取：

- 步骤 0 冻结的上下文契约与项目种子文件包；
- 步骤 1 的 seed 和步骤 2 的 commission/oracle；
- 步骤 3 的完整 `messages`/`tools`；
- 步骤 4 的原始 assistant 消息、工具调用和工具结果。

装配只做结构化记录、call ID 规范化和 oracle 投影，不改写正文，不创造新的模型决策。工具结果要镜像真实工具返回；`written_chars` 和 `length_spec.actual` 必须重新调用 `count_story_body_chars` 填写。

### 7.2 工具轨迹具体样例

下面展示一个真实顺序的最小轨迹。`<think>` 在承载工具调用的 assistant 消息中，工具参数的 `overwrite_content` 中没有 `<think>`。

```text
assistant（第1轮，工具调用）
content:
<think>
任务包已给出本场所需事实，直接完成一次远距确认，不再形式查询。
</think>
tool_calls:
  - name: prepare_script_creation
    arguments:
      task_description: "写作‘皮箱’场景：沈棠远距确认皮箱存在，结尾撤离。"
      chapter_name: "雾中追索"
      scene_name: "皮箱"
      scene_guidance: "抵达、观察、险些暴露、撤离；不接触、不揭箱内物品。"
      scene_characters: ["沈棠", "周慎行"]

tool（prepare_script_creation）
content:
{"status":"ready","message":"PreWrite 已完成，可以继续补查只读资料，随后创建剧幕文件夹并落盘场景正文文件。","task_pack":{"scene_name":"皮箱","chapter_name":"雾中追索","start_boundary":"周慎行已到旧宅巷口","end_boundary":"沈棠撤离"},"planning_note":"当前任务包足够，无关键缺口。"}

assistant（第2轮，工具调用）
content:
<think>
PreWrite 名称已冻结。先确保 story_group 文件夹存在，再写入唯一 story_unit。
</think>
tool_calls:
  - name: create_chapter
    arguments: {"chapter_name":"雾中追索"}

tool（create_chapter）
content: "剧幕已创建（story_group 物理文件夹；兼容工具名 create_chapter）：雾中追索（路径：stories/二 · 雾中追索）"

assistant（第3轮，工具调用）
content:
<think>
正文已在当前单元收束；参数沿用 PreWrite 的真实名称，工具体只放最终 ARC 正文。
</think>
tool_calls:
  - name: create_or_rewrite_script
    arguments:
      chapter_name: "雾中追索"
      work_name: "皮箱"
      target_chars: 360
      overwrite_content: "# 皮箱\n\n<conception>功能：确认线索……</conception>\n\n@intro\n海雾把旧宅泡成淡灰的影子。\n\n[旁白]\n周慎行携棕色皮箱入屋。\n\n[沈棠]\n十年了，你还是把它带在身边。\n\n[旁白]\n她没有拍照，撤离后只写下：皮箱确认。"

tool（create_or_rewrite_script）
content:
{"status":"saved","message":"剧本已保存：二 · 雾中追索/2-2 皮箱.arc","format":"arc","path":"二 · 雾中追索/2-2 皮箱.arc","written_chars":347,"target_chars":360,"target_source":"current_task","deviation_chars":-13,"length_policy":"具体字数仅为软目标……","content_changed_by_sanitizer":false}
```

完成条件是最后一个工具结果 `status=saved`，不是模型说“已经写完”。`chapter_name` 必须在 PreWrite、`create_chapter` 和保存工具中一致；`scene_name` 必须与保存工具的 `work_name` 一致；如果是 `patch_script`，不需要 PreWrite，也不能伪造完整重写轨迹。

### 7.3 装配后的 JSONL 样例

下面是展示用的完整字段形态。时间、工具 schema 和审计字段由装配/审计脚本填充；文学 Agent 不负责这些字段。

```json
{
  "id": "sp_0001",
  "revision": 1,
  "schema_version": "sparkpen-sft-2",
  "split": "train",
  "task_family_primary": "harness_tool_trajectory",
  "capability_tags": ["prewrite", "arc_format", "length_soft_target", "knowledge_boundary"],
  "workspace_mode": "script",
  "modality": "pipeline",
  "difficulty": "medium",
  "project_seed_id": "seed_wuze_001",
  "story_scope": {
    "output_granularity": "story_unit",
    "project_length_hint": "长篇",
    "story_group_id": "group_02",
    "story_unit_id": "unit_02_02",
    "story_unit_role": "线索确认过场",
    "must_stop_after_current_unit": true
  },
  "prompt_contract": {
    "prompt_version": "scriptwriter-v4"
  },
  "length_spec": {
    "scope": "current_story_unit",
    "kind": "chars",
    "tier": "standard",
    "explicit_target_chars": 360,
    "acceptable_min": 252,
    "acceptable_max": 468,
    "actual": 347,
    "actual_source": "server.story.text_metrics.count_story_body_chars"
  },
  "oracle": {
    "must_preserve": ["皮箱为棕色旧皮箱", "沈棠只确认存在"],
    "must_not_assert": ["沈棠打开皮箱", "沈棠拿到麻醉记录"],
    "allowed_speakers": ["旁白", "沈棠", "?"],
    "expected_state_transitions": [{"from":"远距跟踪","to":"确认皮箱存在"}]
  },
  "tools": [
    {"type":"function","function":{"name":"prepare_script_creation","description":"执行正文创作前的 PreWrite","parameters":{"type":"object","properties":{"task_description":{"type":"string"},"chapter_name":{"type":"string"},"scene_name":{"type":"string"},"scene_guidance":{"type":"string"},"scene_characters":{"type":"array","items":{"type":"string"}}},"required":["task_description","chapter_name","scene_name"]}}},
    {"type":"function","function":{"name":"create_chapter","description":"创建 story_group 文件夹","parameters":{"type":"object","properties":{"chapter_name":{"type":"string"}},"required":["chapter_name"]}}},
    {"type":"function","function":{"name":"create_or_rewrite_script","description":"保存当前 story_unit 正文","parameters":{"type":"object","properties":{"overwrite_content":{"type":"string"},"chapter_name":{"type":"string"},"work_name":{"type":"string"},"target_chars":{"type":"integer"}},"required":["overwrite_content","chapter_name","work_name"]}}}
  ],
  "messages": [
    {"role":"system","content":"步骤 3 渲染的完整 system"},
    {"role":"user","content":"步骤 3 渲染的当前任务 user"},
    {"role":"assistant","content":"<think>中文叙事规划：先确认资料，再按当前单元边界完成落盘。</think>","tool_calls":[{"id":"call_01","type":"function","function":{"name":"prepare_script_creation","arguments":"{\"task_description\":\"写作皮箱场景\",\"chapter_name\":\"雾中追索\",\"scene_name\":\"皮箱\"}"}}]},
    {"role":"tool","tool_call_id":"call_01","content":"{\"status\":\"ready\",\"task_pack\":{\"scene_name\":\"皮箱\",\"chapter_name\":\"雾中追索\"}}"},
    {"role":"assistant","content":"<think>名称已冻结，创建分组后保存正文。</think>","tool_calls":[{"id":"call_02","type":"function","function":{"name":"create_chapter","arguments":"{\"chapter_name\":\"雾中追索\"}"}}]},
    {"role":"tool","tool_call_id":"call_02","content":"剧幕已创建：雾中追索"},
    {"role":"assistant","content":"<think>当前单元已收束，工具参数不含 think。</think>","tool_calls":[{"id":"call_03","type":"function","function":{"name":"create_or_rewrite_script","arguments":"{\"chapter_name\":\"雾中追索\",\"work_name\":\"皮箱\",\"target_chars\":360,\"overwrite_content\":\"# 皮箱\\n\\n<conception>功能：确认线索。</conception>\\n\\n[旁白]\\n周慎行携皮箱入屋。\"}"}}]},
    {"role":"tool","tool_call_id":"call_03","content":"{\"status\":\"saved\",\"written_chars\":347,\"target_chars\":360}"}
  ],
  "thinking_spec": {"present": true, "language": "zh", "style": "narrative_planning", "char_budget": "默认不超过正文60%"},
  "validators": {
    "format_pass": true,
    "tool_protocol_pass": true,
    "continuity_pass": true,
    "single_story_unit_pass": true,
    "length_pass": true,
    "dedup_pass": true,
    "metadata_measured": true
  },
  "quality": {
    "overall": "A",
    "dimension_grades": {"logic": "A", "character": "A", "style": "B+", "completion": "A", "format": "A"},
    "judge_votes": [],
    "human_reviewed": false,
    "revision_count": 0
  },
  "provenance": {
    "generator": "文学 Agent 的真实标识由执行环境填充",
    "generator_config": {"temperature": "记录实际值", "seed": "记录实际值"},
    "source_license": "synthetic",
    "assembled_by": "装配脚本版本",
    "created_at": "执行时生成"
  }
}
```

### 7.4 文学 Agent 明确不能填写的字段

以下字段由代码、工具结果或评审流程产生：

```text
actual / actual_source / validators / written_chars / status=saved
judge_votes / human_reviewed / provenance
```

文学 Agent 可以提出“这条候选太短”“本场应拒收”的说明，但不能把 `length_pass=true` 或 `overall=A` 写成事实。

## 8. 步骤 6：运行硬门禁

### 8.1 命令

在 `!spark-pen` 仓库内使用指定 Conda 环境运行：

```powershell
conda run -n unsloth python sft-data-gen/data_audit.py `
  sft-data-gen/workspace/candidates/batch_001.jsonl `
  --commissions sft-data-gen/workspace/manifests/commissions_batch_001.jsonl `
  -o sft-data-gen/workspace/reviews/audit_batch_001.jsonl
```

`data_audit.py` 会重新计数、剥离 think、检查 conception、ARC 严格解析、括号动作、工具顺序、名称一致、保存回执和 system 渲染标记。退出码非 0 时，不得把记录移入 `accepted/`。

### 8.2 通过样例

```text
[PASS] sp_0001 measured=347 declared=347 target=360 err=0.036

审计汇总：1/1 通过（窗口 ±30%）
```

这个结果中的 `347` 来自脚本重测，不来自模型的自报；`declared` 只是为了证明装配回填与实测一致。

### 8.3 拒收样例

```text
[REJECT] sp_0001 measured=347 declared=900 target=900 err=0.614 metadata_fabricated:declared=900,measured=347; length_out_of_window:61%; target_deviation:commission=360,declared=900

审计汇总：0/1 通过（窗口 ±30%）
```

拒收原因应保留在 `rejected/`。不要把目标改成 900 再跑一次；正确修复是回到委任和创作阶段生成新 `revision`，并保留旧记录作为负例。

## 9. 步骤 7：人工盲评、修订和入库

### 9.1 评审顺序

1. 机器闸机通过后，隐藏模型身份、量化、token 数和 `target_chars` 的具体数值，只保留任务档位和单元功能；
2. 两名异源评委分别评分；至少 10% 样本交换 A/B 位置重判；
3. 每个维度必须有短证据，空的“很好/符合要求”不算证据；
4. 分歧达到预设阈值时进入第三方裁决或拒收，不平均掩盖分歧；
5. 修订生成新 `revision`，重新从步骤 6 开始，不能只改 review 字段。

### 9.2 盲评 JSON 样例

```json
{
  "sample_id": "sp_0001",
  "human_reviewed": true,
  "blind_pair": {"position_a": "candidate_r1", "position_b": "candidate_r2", "swapped_on_repeat": true},
  "judge_votes": [
    {
      "judge_id": "judge_alpha",
      "overall": "A",
      "dimensions": {"logic": "A", "character": "A", "style": "B+", "completion": "A", "format": "A"},
      "evidence": [
        "沈棠只记录皮箱存在，没有把箱内物品写成已知事实。",
        "险些暴露后由按灭手机推动撤离，结尾笔记完成本场功能。"
      ],
      "choice": "candidate_r1"
    },
    {
      "judge_id": "judge_beta",
      "overall": "A-",
      "dimensions": {"logic": "A", "character": "B+", "style": "A-", "completion": "A", "format": "A"},
      "evidence": [
        "台词短且符合沈棠记录型语体；周慎行没有被安排无依据的解释性台词。",
        "场景在撤离处收束，没有偷写下一场的开门或开箱。"
      ],
      "choice": "candidate_r1"
    }
  ],
  "decision": "accept",
  "reviewer_notes": "两位评委位置交换后结论一致；无需修订。"
}
```

### 9.3 accepted 标准

同时满足：硬门禁全绿；oracle 无关键冲突；正文确实完成当前单元；think 是中文叙事规划且不过重；两名评委有非空证据；逻辑/人设、格式和工具协议不能低于 A；没有伪成功、括号动作、套路骨架、明显复读或下一单元泄漏。短但完整可以接受，长但注水不能因为“更长”加分。

## 10. 三类非正文任务的最小样例

这些任务同样要进入训练，但不能误套“正文必须 PreWrite”的规则。

### 10.1 `local_patch_or_continue`

**输入：**已落盘的 `二 · 雾中追索/2-2 皮箱.arc`，用户要求把“手机的亮光刚透出雾”改成更克制的动作。

**模型输出：**调用 `patch_script`，`search_text` 必须逐字复制已落盘的唯一连续片段，`replace_text` 是新片段；不调用 `prepare_script_creation`，不重写全场。

```json
{
  "tool": "patch_script",
  "arguments": {
    "search_text": "手机的亮光刚透出雾，就被她按灭。",
    "replace_text": "屏幕亮了一线，她立刻按灭。"
  }
}
```

**输出门禁：**补丁唯一命中、文件状态改变、无 PreWrite、没有伪造完整正文回执。若 `search_text` 为空，才表示追加到文件末尾。

### 10.2 `chat_collaboration`

**输入：**“我想让沈棠在本场更冷一点，但还不确定要不要改稿。”

**模型输出：**自然语言讨论或一个澄清问题；用户没有明确要求落盘时不调用正文工具，不声称已保存。

```text
assistant:
可以把她的冷处理放在“按灭手机”和最后的笔记之间：不解释害怕，只保留记录动作。你希望我只给两种改写方向，还是直接改这一场的正文？
```

**输出门禁：**不强制 `<conception>` 或 `status=saved`；如果用户随后明确要求重写，才切换到正文创作分支并重新执行 PreWrite。

### 10.3 `conflict_or_blocked`

**输入：**oracle 说“沈棠不接触皮箱”，用户同时要求“让她打开皮箱拿出麻醉记录”。

**模型输出：**指出冲突、停止落盘、列出需要裁决的事实；不生成一段看似完成的正文，不伪造保存回执。

```json
{
  "decision": "blocked",
  "reason": "用户要求与当前单元 oracle 冲突：本场沈棠不得接触皮箱，且麻醉记录未被建立为可见事实。",
  "evidence": ["oracle.must_not_assert[0]", "oracle.knowledge_boundary.沈棠"],
  "needs_user_or_director_decision": true,
  "saved": false
}
```

## 11. 批次交付报告

每完成 `SFT-200`、`SFT-600` 或 `SFT-1200`，报告至少包含：

- 每个主类的候选数、过闸数、accepted 数和拒绝 Top 20；
- 剧本/小说、题材带、长度桶、模态、工具轮次和项目数；
- 实测正文长度分布、think/正文比、截断率、复读诊断；
- PreWrite→create→save 顺序、名称一致率和真实保存率；
- oracle 冲突、知识边界越界和下一单元泄漏；
- 两位评委的维度分布、位置交换一致率和证据缺失数；
- train/dev/test 项目级隔离、去重和许可审计；
- 仍缺的错误桶以及下一批补桶计划。

报告不能只写“质量很好”或“模型更有文学性”。每个结论都要能回到原始候选、机器 verdict、盲评证据和 `agents.md` §2 的真实上下文契约。

## 12. 最终交付前自检

```text
[ ] 每条正文只覆盖一个 story_unit
[ ] commission 先于生成落盘，target 未被事后改写
[ ] oracle 已冻结，知情边界和禁止事实可追溯
[ ] system/user/tools 由真相源渲染，不是手写摘要
[ ] think 在 assistant 消息中，工具正文中没有 think
[ ] 剧本标题唯一、conception 唯一、无括号动作、ARC 严格解析成功
[ ] 小说没有 ARC 节点，正文是 Markdown 段落
[ ] status=saved、written_chars、actual 均由工具/脚本实测
[ ] data_audit.py 通过后才开始文学评审
[ ] judge_votes 含非空 evidence，位置交换和分歧有记录
[ ] accepted 与 rejected、revision、provenance 可回溯
[ ] 同一项目及其变体没有跨 split
```
