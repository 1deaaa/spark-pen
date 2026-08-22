# SparkPen AGENTS 指南

## 1. 项目定位

SparkPen 是 SparkArc Scriptwriter harness 的专属模型层项目。当前目标是验证 Qwen3.5-9B 经后训练后，能否在相同 SparkArc harness、推理预算和量化条件下稳定改善：

- 单个 `story_unit` 的正文质量与篇幅遵循；
- ARC/Markdown 正文格式；
- PreWrite、工具调用、落盘和回执协议；
- StoryMemory、GraphRAG、大纲和角色事实的证据使用；
- 短输出与较长输出之间的可控切换。

9B 验证有效后才迁移到 27B。不得把更大模型的能力提升冒充 SparkPen 后训练收益。

## 2. 强制语言与事实纪律

- 面向用户的回复、项目文档、代码注释和实验报告使用简体中文；技术标识符保留原文。
- 遇到最新框架版本、模型发布、量化支持或学术结论时必须查阅当前官方文档或论文，不得依赖记忆猜测。
- 推理量化、训练量化、优化器量化必须使用完整名称。GGUF `Q8_0`、BitsAndBytes `load_in_8bit=True` 和 `adamw_8bit` 不得统称为“Q8”。
- 训练 loss、单个漂亮案例或单一 LLM 评委分数都不能证明模型有效。

## 3. SparkArc 真相源

SparkPen 不复制 SparkArc 的运行协议。每个数据版本和评测版本都必须读取实际 SparkArc 代码并记录 commit/hash。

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
- `research/length-benchmark.md`：篇幅评测、统计和奖励边界。
- `instruction.md`：高质量数据合成 Agent 的执行指令。
- `workflows.md`：低成本稳定执行 Agent 的训练与迭代流程。
- `windows.md`、`autodl.md`：环境和算力运行手册。

研究结论放入 `research/`；可直接执行的流程、指令、配置和脚本放在仓库根目录或后续明确的工程子目录。不要把模型、数据和实验输出放进 `research/`。

## 6. 首轮最小验证规模

首轮目标是判断“是否存在值得继续投入的可归因增益”，不是直接生产最终数据集：

- 最多生成 1,500 个候选，严格验收 1,200 条 SFT 样本；
- 冻结项目级切分的嵌套子集：200、600、1,200 条；
- 依次训练并绘制学习曲线。200 或 600 条没有方向一致的增益时，先归因和修数据，不得机械补满 1,200 条；
- 只有 1,200 条仍持续增益且置信区间/错误分析显示数据不足，才提交扩容申请；
- 改变总配额、切分、任务桶或进入 DPO/RL 必须由研究负责人批准。

## 7. 数据与评测纪律

- 每条正文 SFT 样本只对应一个 `story_unit`，并携带项目、`story_group`、当前单元和前后边界元数据。
- 同一项目、改名版本、连续章节、角色别名和事实图只能进入一个 split。
- 文学数据不能用正则或词汇黑名单判定文学质量。脚本只判断格式、schema、长度、终止、重复、落盘、哈希和其他确定性事实。
- 评测集不提供唯一“标准文学答案”；文学质量采用长度匹配、隐藏模型身份的成对盲评。
- 严格解析失败必须暴露，不能用产品容错回退掩盖。
- 任何触及 `max_new_tokens` 的结果标记为基础设施截断，不归咎于模型主动偷懒。
- 奖励不得与绝对长度单调正相关；长度达标、重复注水和场景完整度必须分开。

## 8. 实验变更与验证

- 一次实验只改变一个主要变量，并在运行前写出成功阈值和失败阈值。
- 所有可比实验固定模型版本、chat template、harness commit、prompt hash、工具 schema、采样参数、seed 和输出上限。
- 至少分别报告高精度训练收益与最终 GGUF `Q8_0` 部署收益。
- 复杂改动必须运行对应的确定性测试、数据审计和配对评测；不能只检查脚本能启动。
- 临时脚本和输出放在 `.tmp/`，完成后清理。正式可复现实验代码才进入版本库。

## 9. 产物与安全

- 模型权重、adapter、checkpoint、训练数据、用户文本、缓存、日志、密钥和运行输出不得提交 Git。
- 不下载模型、不启动付费训练、不删除远端数据，除非用户明确授权。
- 不在日志或文档中记录令牌、密码、Cookie 或带认证参数的 URL。
- 未经用户明确要求，不执行 Git 提交、推送、强制更新或历史改写。

## 10. 完成前检查

每次提交前至少检查：

1. 是否仍保持“一次正文任务 = 一个 `story_unit`”；
2. 是否把项目级规模、当前单元目标和解码上限分开；
3. 是否引用了真实 SparkArc commit/schema；
4. 是否破坏项目级数据隔离；
5. 是否扩大了首轮数据量或计算预算；
6. 是否把缓存、权重、数据或密钥加入 Git；
7. 文档链接、Markdown 格式和测试是否通过。
