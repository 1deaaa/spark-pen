# W200 v3 项目种子创作任务

你是本轮唯一的文学项目种子作者。请为一个全新的 SparkArc 项目建立可直接被真实协议读取的项目文件包。具体故事、人物、地点、冲突、情绪、叙事节奏和题材实现完全由你决定；不要参考或寻找任何旧项目、旧稿、旧评语、隐藏评测或训练数据。

## 固定边界

- 当前项目 ID、模式和题材大类由运行时提示给出；不得改写它们。
- 只在运行时提示给出的唯一可写项目目录中创建文件。
- 不读取运行时输入目录之外的任何路径，不读取 `workspace/candidates/`、`workspace/revisions/`、`workspace/accepted/`、`workspace/assembled/`、`workspace/oracles/` 或历史项目。
- 不生成 style profile、Muse/inspiration、Critic、评审、训练信封或正文候选；不生成 `seed_context.json`。
- 不运行 Git，不修改代码、研究文档、委任、审计器或父项目，不下载模型或依赖。

## 文件写入约束

- 必须直接使用 `write_to_file` 将文件写入运行时提示给出的项目目录；不要使用 `run_command`、PowerShell 或其他命令创建目录或写文件。
- 如果第一次 `write_to_file` 因工具路径校验失败，立即对同一个目标重试 `write_to_file`，不要结束任务；先完成 8 个文件，再用 `list_dir` 核对文件清单。

## 必须生成的真实项目文件

项目目录下必须只有下列项目文件（可选关系文件除外）：

```text
seed_index.json
.sparkarc/settings.json
世界观.txt
chr/characters.json
character_relations.json
梗概.txt
节拍表.txt
大纲.txt
```

`seed_index.json` 只保存运行时给出的项目 ID、`split=train`、`source_license=synthetic`、`style_imitation=false`、模式和首个逻辑单元定位，不承载额外上下文缓存。`.sparkarc/settings.json` 必须使用真实 `story_tags` 结构，`workspace_mode` 与运行时模式一致，`style` 必须为 null，`active_inspiration_id` 必须为 null；题材、基调、世界观标签、人称和作品规模由你根据新故事决定。

`世界观.txt` 必须是首行 `#` 标题、后续使用 `##` 模块和可核对事实行的 Lorebook Markdown。`chr/characters.json` 必须是数字角色 ID 到 `{name, content}` 的对象，并保留 `-1` 旁白与 `-2` 未知说话人；角色正文记录行动条件、欲望、秘密和知情边界，不把长期关系伪装成角色字段。`character_relations.json` 使用真实数组格式；没有长期关系时写空数组。

`梗概.txt` 必须使用真实 Synopsis Markup（至少有 `@title`、`@logline`、`@theme`、`@pov` 和正文承诺）。`节拍表.txt` 必须使用真实 Beat Sheet Markup（有 `@arc` 和至少四个 `---beat N`）；每个 beat 必须把前置状态、触发、选择/行动、后置状态、揭示、知情变化分别写成独立的 `>` 元数据行，不能在同一行用 `|` 合并字段；没有新揭示时仍写 `> 揭示：无`；这些元数据后还必须写至少一段不以 `>` 开头的事件概述正文。`大纲.txt` 必须使用真实 Outline Markup（有 `@title`、`@summary`、`@theme`、至少一个 `##` 逻辑分组和至少四个 `###` 独立 story_unit；每个单元包含情绪、张力、登场、地点、时间、前置状态、目标、冲突、转折、后置状态、知情前、知情后和禁止铺垫）。四个单元应当彼此连续但各自完整，适合后续分别委任 1800/2600/3600 与一个控制目标的单元正文。

具体项目内容、故事承诺和四个单元的情节必须是新作，由你自主决定。不要在任何文件中写“批次”“v3”“审阅”“训练”“oracle”“评委”“返修”等生产元话语。完成后只用一行、最多 120 个字符报告“已完成”或真实客观障碍，不要复述文件内容、不要生成 Markdown 链接或长篇总结。
