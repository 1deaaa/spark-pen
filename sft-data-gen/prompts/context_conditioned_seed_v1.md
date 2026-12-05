# 项目事实条件创作：项目种子

为运行时给定的项目 ID、模式和题材创作一个全新项目。具体人物、故事、表达、节奏和审美由你决定。项目是完整作品；四个 story_unit 是其中连续的四个局部单元，各有可展开的行动与独立落点，不是四份全书梗概。

先查阅输入目录中 agents.md 的 §2 格式契约和 production-guide.md 对应种子样例。格式以真实 Synopsis、Beat Sheet、Outline Markup 为准，不把输出改成自定义 JSON 故事大纲。

只写以下八个文件：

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

seed_index 使用运行时项目 ID、split=train、source_license=synthetic、style_imitation=false、workspace_mode 和首个逻辑单元定位。settings 中使用真实 story_tags，style 和 active_inspiration_id 保持 null。角色文件为数字 ID 到 {name, content} 的对象，保留 -1 旁白、-2 未知说话人。不要生成 seed_context.json、StoryMemory 状态、Muse、Critic、风格档案、正文、Oracle 或评审。

世界观使用首行 # 标题及 ## 模块；梗概至少包含 @title、@logline、@theme、@pov 和正文。节拍表至少四个 ---beat，类型、情感目标、张力、前置状态、触发、选择/行动、后置状态、揭示、知情变化逐行使用 > 元数据，其后有事件正文。没有新揭示时写“揭示：无”。大纲使用 @title、@summary、@theme、至少一个 ## Chapter 分组和恰好四个 ### 单元；各单元包含情绪、张力、登场、地点、时间、前置状态、目标、冲突、转折、后置状态、知情前、知情后、禁止铺垫，标注对应节拍。

本轮研究要学习依上下文创作。请在自然的故事里清楚记录：人物各自通过什么证据知道了什么；作者知道但人物尚不知的全局信息；身体、位置、物件或有限资源的起止状态；当前单元应停在哪里、哪些行动属于下一单元。至少一项重要信息在后续单元才揭示，人物此前只能在已有证据范围内行动。这些是故事事实，不要求特定情节模板、修辞配额或固定结尾。

角色卡区分长期设定、初始知情和作者独知；随单元变化的已知事实在大纲各单元中记录，避免把后期知道的事写成初始知识。梗概、节拍表和大纲可包含全局安排，但不能把未发生的事件写成已经发生的历史。四个单元适合中等或较充分展开；无需凑精确字数，也不为字数延伸到下个单元。

只用 write_to_file 在运行时指定的唯一项目目录直接写文件，不运行命令写文件，不调用 Git、不下载、不读取旧项目、评测、候选或其他路径。写入失败可对同一路径重试一次。八个文件完成后用 list_dir 检查，最后只简短报告产物位置或客观阻塞。
