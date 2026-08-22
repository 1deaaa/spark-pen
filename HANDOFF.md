# SparkPen 新对话交接状态

> 更新日期：2026-08-22
>
> 本文件记录会变化的项目状态；长期强约束以 `AGENTS.md` 为准。

## 1. 当前目标

SparkPen 将 Qwen3.5-9B 后训练为 SparkArc Scriptwriter harness 的专属模型层。当前尚未开始模型训练，下一项大型工作是：

**把篇幅、格式、工具协议和单 `story_unit` 边界的评测方案工程化，形成无需模型即可验证的 benchmark schema、严格 validator、fixture、测试和运行报告骨架。**

这项工作完成并冻结后，才允许在用户明确授权下下载 Qwen3.5-9B，运行原版基线，再开始 20-40 条合成试批和 `SFT-200`。

## 2. 仓库与版本状态

### 2.1 SparkPen

```text
本地目录：D:\Desktop\sparkarc\!spark-pen
远端：https://git.1dea.top/aidea/spark-pen.git
分支：master
交接前基线提交：4881546306903732000875b9e770229216713eeb
```

本交接文件和 AGENTS 增强完成后，以上提交会被新提交替代。新对话必须以实际 `git log -1` 为准，不得把该哈希当永久常量。

### 2.2 SparkArc 真相源

```text
当前本地目录：D:\Desktop\sparkarc
当前分支：main
本轮同步 HEAD：9372b4b7fbca0474e5a8eabe078c320c3a600e66
旧研究快照：af109a40f563c978a806d579edce7ef38fb5f18a
```

旧快照到当前 HEAD 之间，Scriptwriter 的上下文实现发生变化：新增 `server/agents/project_context.py`，并修改 `context_budget.py`、`prompt_layout.py`、`scriptwriter_prewrite.py`、`routes/production.py`、`routes/auto_write.py` 和 `tools/registry.py`。用户已明确说明近期工作的主旨是优化缓存命中，没有大改内容结构；`项目 → story_group → story_unit` 和“一次生成一个 story_unit”的业务语义仍然成立。新对话不需要预设发生了业务协议重构，但必须以当前 HEAD 重新冻结消息布局、稳定前缀、prompt/tool schema hash 和上下文注入位置，避免评测基线引用旧实现。

父仓库当前存在用户未提交改动：

```text
.gitignore
client/src/components/dlg-editor/StoryMemoryPanel.vue
client/src/components/lorebook/WorldviewMarkdownEditor.vue
client/src/views/ScriptWriter/ScriptWriterDesktop.vue
```

这些改动不是 SparkPen 下一阶段的修改目标。不得还原、覆盖、暂存或提交它们。父仓库 `.gitignore` 中 `/!spark-pen/` 是为了忽略独立子仓库；除非用户明确要求，不提交父仓库。

## 3. 已完成

- 建立 SparkPen 独立私有仓库并完成两轮推送。
- 完成 Qwen3.5、Unsloth、BF16/INT8/FP8/Q4、SFT/DPO/RL 和长输出研究方案。
- 建立 `research/sources.md` 证据台账。
- 建立数据合成 Agent 的 `instruction.md`。
- 建立低成本执行 Agent 的 `workflows.md`。
- 明确完整作品层级：项目 → `story_group` → `story_unit`。
- 明确一次正文 completion 只生成一个 `story_unit`。
- 将首轮 SFT 缩减为 1,500 候选、1,200 accepted，并采用 200/600/1,200 嵌套学习曲线。
- 设计总体 `dev_public=96`、`test_blind=192`；其中长度子集分别为 72 和 144。
- Windows `unsloth` Conda 环境安装和底层 CUDA/INT8 前反向验收完成。
- 未下载 Qwen 模型，未生成训练数据，未开始 SFT/DPO/RL。

## 4. 已核验本地环境

```text
GPU：NVIDIA GeForce RTX 4070 Ti SUPER
PyTorch 可见显存：15.992 GiB
Conda 环境：unsloth
Python：D:\APP\conda\envs\unsloth\python.exe
Unsloth：2026.8.19
PyTorch：2.11.0+cu130
CUDA：可用
```

缓存必须位于 `D:\unsloth-workspace\cache`。直接调用绝对 Python 时，Conda 持久化变量不会自动加载；遵守 `windows.md` 的显式环境变量规则，避免在仓库生成 `unsloth_compiled_cache`。

AutoDL 单 32GB vGPU 当前关机，不是下一阶段依赖。不要尝试 SSH 或启动付费实例，除非用户重新授权并提供当前连接信息。

## 5. 已冻结的核心决策

1. 完整小说或剧本是整个项目，不是单次模型输出。
2. 剧本：`story_group=剧幕`、`story_unit=场景`；小说：`story_group=分卷`、`story_unit=章节`。
3. 一次正文任务只生产、重写或续写一个 `story_unit`，完成后停止。
4. `length_hint` 是项目级规模；`scene_length_hint/scene_target_chars/target_chars` 是当前单元目标；`max_new_tokens` 是资源上限。
5. 本地确定性脚本不判文学质量，只判格式、schema、长度、终止、重复、工具、落盘和边界等客观事实。
6. 文学质量使用长度匹配的盲评；不能用正则、词汇黑名单、BLEU/ROUGE 或单一 LLM 评委冒充文学真值。
7. 首轮先 SFT；偏好优化需由 SFT 错误归因支持；RL 不是默认步骤。
8. GGUF `Q8_0`、BitsAndBytes INT8 LoRA、`adamw_8bit` 必须分开记录。

## 6. 下一大型工作包

### 6.1 工作包名称

`benchmark-v0：SparkPen 单 story_unit 确定性评测基础设施`

### 6.2 原子步骤

1. 读取当前 SparkArc 真相源并生成 `contract_snapshot.json` 与简洁的 `contract_drift_report.md`；重点核对缓存稳定前缀、动态尾部、消息顺序和 hash，不重复争论已确认未变的故事层级。
2. 冻结 benchmark JSONL schema：项目身份、split、workspace mode、story group/unit、当前目标、oracle、消息、工具、终止和期望 validator。
3. 定义版本化 `length_contract_version`，只描述当前 `story_unit` 的目标；项目规模作为条件字段，不能进入本轮长度 reward。
4. 设计 `length_smoke=24` 的任务清单，但先不调用模型生成结果。
5. 实现严格格式门禁：ARC 正式解析、小说正文非空、唯一 conception、禁止跨单元输出。
6. 实现工具门禁：schema、PreWrite → create group → save 顺序、参数一致、真实保存回执。
7. 复用 `server/story/text_metrics.py::count_story_body_chars` 计算产品字数；严格解析失败时不得 fallback。
8. 实现长度、EOS/finish reason、技术截断、段落/窗口重复、膨胀比、哈希、耗时和显存记录。
9. 用人工 fixture 覆盖合法、格式坏、工具顺序错、伪保存、过短、过长、触顶截断、重复注水和跨 story_unit 九类结果。
10. 编写单元测试与一条本地 benchmark 命令，输出机器可读 JSON 和中文摘要。
11. 更新 `research/length-benchmark.md` 的实际 schema 与命令，冻结 `benchmark-v0` manifest/hash。
12. 完成后只报告评测器结果和剩余风险，不自动下载模型。

### 6.3 建议目录

```text
benchmark/
  README.md
  schemas/
  fixtures/
  validators/
  metrics/
  reports/
  tests/
configs/
scripts/
```

具体模块边界应在读取 SparkArc 解析器和工具 schema 后确定。若可通过适配层直接复用 SparkArc，不复制解析器或 Pydantic 模型。

### 6.4 验收标准

- 所有 fixture 的预期通过/失败原因与实际完全一致。
- ARC 与小说使用不同的严格格式路径。
- 一个样本可以同时报告多个诊断，但硬门禁结果确定且可复现。
- `infrastructure_censored` 不进入模型长度误差均值。
- 项目级 split 泄漏检查以项目为最小组。
- 不含文学词汇黑名单或伪文学总分。
- 不复制 SparkArc 的文本计数、ARC 解析或工具 schema 实现。
- 测试不下载模型，GPU 显存需求为 0；可选 embedding 诊断不属于 benchmark-v0 必需项。
- `git diff --check`、Markdown 链接、schema fixture 校验和正式测试全部通过。

## 7. 新对话禁止事项

- 不要先下载 Qwen3.5-9B。
- 不要先合成 1,200 条数据。
- 不要启动 SFT、DPO、GRPO 或 AutoDL。
- 不要修改父仓库来迁就评测器，先使用只读适配。
- 不要把项目总字数当作当前 completion 的目标。
- 不要把多章节/多场景拼成单个训练答案。
- 不要用测试盲集选择 200/600/1,200 规模。
- 不要触碰父仓库现有未提交改动。

## 8. 新对话首条执行摘要模板

新 Agent 在读取完成后，应以此为内部任务摘要：

```text
当前阶段：benchmark-v0，无模型评测基础设施。
当前粒度：一次 completion = 一个 story_unit。
SparkArc 基线：先核对 HANDOFF 记录与当前 HEAD，并审计真相源漂移。
本轮允许：只读 SparkArc；修改 SparkPen 的 benchmark/、测试和相关文档。
本轮禁止：下载模型、生成大批数据、训练、启动 AutoDL、修改父仓库。
完成条件：schema + validators + fixtures + tests + manifest 全部通过。
```
