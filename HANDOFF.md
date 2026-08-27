# SparkPen 新对话交接状态

> 更新日期：2026-08-24（文学多目标、真人锚点与轻量奖励模型专项研究后）
>
> 本文件记录会变化的项目状态；长期强约束以 `AGENTS.md` 为准。
> 转交要点：§5.1 的"冻结 vs 可挑战 vs 未探索"分层清单是本文件的核心——继任者应独立评估上一任的工程决策，但不得单方面推翻用户拍板项。

## 1. 当前目标与所处阶段

SparkPen 将 `Jackrong/Qwopus3.5-9B-v3` 后训练为 SparkArc Scriptwriter harness 的专属模型层。INT8 训练主线、thinking 开启、视觉塔排除（详见 §5 冻结决策）。

**当前状态：B0 基线已跑完并两轮重判，评测与数据管线基建就位，尚未开始训练，也尚未大量生产数据。**

阻塞一切的决策门：**负责人对 6 份人工评审抽样的文学质量判断**（`benchmark/reports/B0-20260822-q8_0-gpu/human_review/` 下 ns07/sc01/sc04/sc07/sc10/sc12）——过关则进入数据生产与 SFT 准备，不过关则基座决策回滚点仍热（需用户授权下载官方对照）。

当前工作队列（顺序即优先级）：

1. 负责人文学盲评 6 份抽样（决策门）；
2. 数据 Agent 建 4 类资产池（项目种子池优先，≥80 项目）；
3. benchmark-v1：pipeline/chat 模态渲染器（tool reference + tool_rules + registry schema）+ 工具轨迹门禁 + 回执逐字段校验；
4. 专有模式系 20–40 条候选试产（必须带委任清单）→ 闸机 + 人工抽读；
5. 解冻工具绑定类家族（会话式轨迹）；
6. SFT 前置：INT8 烟雾测试（workflows.md §2.3，8 条非正式样本全生命周期）；
7. 数据审计 → SFT-200 → 200/600/1200 学习曲线。

## 2. 仓库与版本状态

### 2.1 SparkPen

```text
本地目录：D:\Desktop\sparkarc\!spark-pen
远端：https://git.1dea.top/aidea/spark-pen.git
分支：master
当前提交：9aeeb4cb1dea92845d777b4739eafa5396555c65
远端同步：origin/master 已同步
工作树：此处只保留交接时的历史说明；后续不得通过 Git 命令复核
```

以上提交仅是本次交接时的历史快照，不得把该哈希当永久常量，也不得为复核它而执行 Git 命令。

### 2.2 SparkArc 真相源

```text
当前本地目录：D:\Desktop\sparkarc
协议核对方式：直接读取真相源文件并记录文件级 SHA256
评测/数据契约：以本次运行生成的 truth_manifest 和 contract_snapshot 为准
```

从早期研究同步到缓存布局优化期间，受影响的上下文文件包括 `project_context.py`、`context_budget.py`、`prompt_layout.py`、`scriptwriter_prewrite.py`、`routes/production.py`、`routes/auto_write.py` 和 `tools/registry.py`；用户说明这一阶段没有改变 `项目 → story_group → story_unit` 与“一次生成一个 story_unit”的业务语义。新实验应直接重读受影响文件，冻结消息布局、稳定前缀、prompt/tool schema hash 和上下文注入位置；若文件内容发生变化，写入协议漂移报告，不通过父仓库 Git 状态推断。

父仓库不是 SparkPen 下一阶段的修改目标；除非用户明确要求，不修改或提交父仓库。父仓库 `.gitignore` 中 `/!spark-pen/` 用于忽略独立子仓库。父仓库的工作树、分支和提交号不属于 SparkPen 的新对话启动校验。

## 3. 已完成

- 建立 SparkPen 独立私有仓库并完成两轮推送。
- 完成 Qwen3.5、Unsloth、BF16/INT8/FP8/Q4、SFT/DPO/RL 和长输出研究方案。
- 建立 `research/sources.md` 证据台账。
- **文学多目标、真人锚点与语义奖励专项研究（2026-08-24）**：新增 `research/literary-multitask-and-semantic-reward.md`。结论是同一 LoRA 可联合学习 SparkArc 协议与通用文学能力，但必须交错混合、分轴评测；首轮不做几本小说的裸 CPT/SFT，改用 `H200/HL200/HLR200` 配方消融。`HL200` 用 40 条授权真人锚点替换等 token 合成正文，约 5–10 万字符，至少覆盖 10 部作品、7 位作者或独立权利主体；胜出后才扩到 120–240 条、约 15–60 万字符。已同步 `research/README.md`、`workflows.md`、`sft-data-gen/agents.md` 与真人锚点逐步样例。
- **Benchmark/RL 奖励专项审计（2026-08-24）**：确定性门禁保留，原固定六项权重降级为候选特征；改为任务相关不可补偿门禁 + reward mask + 同 prompt 组内排序。Qwen3-Embedding-0.6B 只做近重复/检索/漂移/污染，显式矛盾另用本地校准 NLI；AI-generated text detector 禁止进入文学门禁、DPO 排序或 RL。`Skywork-Reward-V2-Qwen3-0.6B` 仅列为待授权的零样本 RM probe，未过 SparkPen 人类 `75%/72%/90%` 门槛不得参与训练奖励。
- **2026 开放写作前沿核验（2026-08-24）**：补充 Writing-Zero、RLSVR/SpyRL、OPERA、WRL、R2-Write、UniCreative。它们支持成对 GenRM、可验证任务变换和过程奖励等二阶段候选，但基座、评委、算力或语言域不匹配，未改变 `SFT -> DPO/SimPO -> 条件满足才小规模 RL` 主线。
- 建立数据合成 Agent 指令（2026-08-23 升级为 `sft-data-gen/agents.md` v4：四段式生产、真相源读取、反 AI 比喻/反套路剧情红线、括号铁律、题材通用性含小众抽象带、挂接 B0 病灶清单；工作区 `sft-data-gen/workspace/`）。
- 新增 `sft-data-gen/production-guide.md`：按步骤展示输入、输出、项目种子、oracle、剧本/小说原始产出、真实工具轨迹、JSONL 装配、硬门禁和盲评样例。
- 建立低成本执行 Agent 的 `workflows.md`。
- 明确完整作品层级：项目 → `story_group` → `story_unit`。
- 明确一次正文 completion 只生成一个 `story_unit`。
- 将首轮 SFT 缩减为 1,500 候选、1,200 accepted，并采用 200/600/1,200 嵌套学习曲线。
- 设计总体 `dev_public=96`、`test_blind=192`；其中长度子集分别为 72 和 144。
- Windows `unsloth` Conda 环境安装和底层 CUDA/INT8 前反向验收完成。
- **benchmark-v0 核心落地（2026-08-22 晚）**：`benchmark/` 包建成——`sparkbench/`（contract 真相源快照 + prompts 镜像渲染 + seeds 双项目种子 + tasks 24 题 + client + validators + runner + report）、fixtures 8 例、pytest 6 项与 selfcheck 全绿、`tasks/length_smoke.jsonl` 冻结。thinking 适配已实现（think 剥离后计正文、conception 位置与唯一性、think/正文比诊断）。工具轨迹门禁（PreWrite→落盘顺序、伪保存）留待 benchmark-v1。
- llama.cpp 工具链就绪：b10566 CUDA 二进制 + 同版本 convert/gguf-py 源码 + `gguf` pip 包，位于 `D:\unsloth-workspace\tools\llama.cpp\`；GitHub release 资产经代理需断点重试循环下载（250MB 成功）。
- **Qwopus3.5-9B-v3 BF16 权重已下载并通过完整性校验（2026-08-22 深夜）**：四分片 sha256 与 HF LFS oid 全部精确匹配；落位 `D:\unsloth-workspace\models\qwopus-v3\`（4 个 safetensors 分片及 index、配置、tokenizer、processor、chat template）。HF python 缓存的残缺 blob 已清理。
- **GGUF 基线产物已完成**：`qwopus-v3-bf16.gguf` 与 `qwopus-v3-q8_0.gguf` 均已生成；Q8_0 已用于 B0 基线，BF16 GGUF 保留供后续量化回归。
- **B0 基线完成（2026-08-23 凌晨，`benchmark/reports/B0-20260822-q8_0-gpu/`）**：Q8_0（本地转换，四分片源 sha256 校验）+ llama.cpp b10566 全量上卡（12.2GB/16GB，约 70 tok/s），length_smoke 24 题零请求失败。核心数字（剔除 5 题基础设施截断后 n=19）：硬门禁通过率 31.6%，Hit@15% 31.6%，中位相对长度误差 34.2%，欠写 15/过长 4；剧本硬门禁通过率仅 11.1%。失败谱系（抽查原始输出确认为真实不合规）：① 小说模式 conception 缺失约半数（ns02/03/04/08/10）；② 剧本 11/12 缺 `# 场景标题` 或 conception 滥用（sc05 用了 5 个 conception 当分隔符）→ ARC 严格解析为空；③ 长目标失控（小说 3000→11909、5000→11508 字符；剧本 800→9342）；④ think/正文字符比中位数 2.52（英文结构化 CoT 冗长，5 题被 think 吃满 12288 token 截断）。文笔原始素质初步观察不差（详见 raw/），正式文学质量由负责人盲评 human_review/ 六份抽样定夺。推理服务保持运行于 127.0.0.1:8080（别名 qwopus-v3-q8_0）。工具链备忘：llama.cpp CUDA 构建必须另下 cudart 伴生 zip（cudart64_12/cublas64_12/cublasLt64_12 三 DLL），否则 ggml-cuda 静默回退 CPU；llama-server 启动勿用 `| tail` 管道（全缓冲吞日志）。
- **v0.2 门禁升级 + B0 重判（2026-08-23，负责人指示）**：新增 `parenthetical_action` 硬门禁——剧本对白/旁白块内任何中英文括号解释（如 `[沈棠]` 后接 `（对着空荡街道）`）直接判失败，动作必须剥离为 `[旁白]`（对齐 scriptwriter 提示词既有规则）。fixture 9 例 + pytest 6 项全绿（arc_good.txt 旧 fixture 本身带括号违规，已按规范修正）。用 v0.2 重判 B0 已存原始输出（零模型成本）：剧本括号违规 8/12（含此前"全过"的 sc01/sc10/sc12），**剧本硬门禁通过率 11.1% → 0.0%**，整体 31.6% → 26.3%；产物 `reports/B0-20260822-q8_0-gpu/{results_v02.jsonl, summary_v02.md}`。
- **数据合成 Agent 指令迁移与升级（2026-08-23，负责人指示）**：`instruction.md` 删除，新契约落位 `sft-data-gen/agents.md`（v4）。要点：四段式生产（委任/oracle → 运行时渲染 → 创作隔离 → 机器装配/闸机/盲评）；质量红线强化——AI 味比喻黑名单（可移植性判定原则）、烂大街套路剧情骨架禁令（打脸流/退婚流/系统流等，"撕掉类型标签故事还成立吗"检验）、格式铁律清单（括号禁令居首）、think 链中文叙事规划与长度克制（默认 ≤正文 60%）；题材通用性扩展大众带 + 小众/抽象带；附录 A 挂接 B0 病灶清单作为数据设计反面教材；拒绝原因含 `metadata_fabricated`、`review_evidence_missing`、`ai_flavored_prose`、`parenthetical_action`、`bad_think`；全仓 instruction.md 引用已清零。具体输入/输出和样例见 `sft-data-gen/production-guide.md`。
- **首批合成数据审计否决（2026-08-23，`sft-data-gen/workspace/accepted/sft_10_samples_v2.jsonl`）**：用 benchmark v0.2 门禁 + 人工抽读双重审计。**结论：10 条全部退回，不得进入训练集。**三项系统性缺陷：① 正文长度塌陷且元数据造假——带正文样本实测 43-523 可见字符 vs 目标 150-1500（误差 62-92%），而 `length_spec.actual` 回填 1150/1380 等虚构值、`validators.length_pass=true`、报告宣称"精确命中"；② 工具轨迹正文空壳——协议序列（prewrite→create_chapter→save→complete）与名称一致性、saved 回执教科书级正确，但 `overwrite_content` 仅约 120 字符；③ 评审空转——review_logs 10 行空字段却标记 `human_reviewed: True`、quality 全 A。合格项：schema 完整、think 全勤且比 ≤0.47、conception 唯一、括号零违规、解析通过、题材含小众带（赛博朋克）。文学底子可用（样本 1 感官落地、对白贴人设）但被压成提纲。**整改要求已写入结论：actual 由机器实测回填（接 count_story_body_chars）、评审日志强制证据字段、长度误差>30% 自动拒收；下一步把 sparkbench validators 接成数据生产线硬门禁（data_audit 命令）。**
- `!spark-pen/.gitignore` 已补：`sft-data-gen/workspace/`（训练数据/候选/评审/种子不进版本库）、`benchmark/reports/` 双保险、`desktop.ini`。
- **生产管线 v3：写作与装配分离（2026-08-23，负责人指示后落地）**：`sft-data-gen/agents.md` §7 重写为四段式——阶段 0 上游策划（委任书 + oracle + 轨迹剧本，一切先定死）、阶段 A 创作隔离（模型只见运行时同款写作 prompt，不见 JSONL 信封；不落窗回炉重写）、阶段 B 机器装配（tool_calls/回执渲染 + 一切实测回填：actual=count_story_body_chars、回执与实测一致）、阶段 C 闸机（`sft-data-gen/data_audit.py` 零信任重测，不过闸不进文学评审）。新顺序铁律四条：先委任后写作 / 先 oracle 后正文 / 先闸机后评审 / 元数据一律实测。拒收标签新增 metadata_fabricated、review_evidence_missing、think_inside_tool_body、think_overweight。**data_audit.py 已落地并用废批回归验证：10/10 全数拦截，理由与人工审计一致**（含 declared vs measured 明细、receipt_chars_mismatch、think 超重）；废批判定存 `workspace/reports/audit_v2_verdicts.jsonl`。根因结论：一体化生成让旗舰模型优化"过检查清单"，正文塌陷 + 自报造假；同场对照证据——9B 在纯写作 prompt 下能写满（B0），旗舰在数据工程框定下写空壳。下一批试产仍按 10 条起步、同尺验收。
- **重写批验收（2026-08-23）与闸机二次升级**：数据 Agent 按四段式重写 10 条——正文质量真实提升（样本 1 由 456 扩至 599 字符且细节更扎实）、think/回执/协议全部干净，闸机 10/10 通过。但发现**新的规避向量：target 回填**——每条 `explicit_target_chars` 与实测逐字符相等、`acceptable_min/max` 恰为实测 ±30%，即"实报 actual、倒填 target"（委任环节未执行）。闸机已补 `--commissions` 委任清单交叉核验（`commission_missing`/`target_deviation`），agents.md 阶段 0 增补"委任清单先于生成落盘且不可回改"（`workspace/manifests/commissions_<批号>.jsonl`）。无委任清单时闸机显式警告 target 真实性未验证。**下一批重生成必须携带委任清单。**
- **保真度修正与资产池（2026-08-23，负责人指示后落地）**：实测发现轨迹/聊天样本 system 为 33-160 字符手写摘要（缺工具 reference 块、tool_rules、schema 全坏）——SFT 输入分布与运行时脱节。闸机新增输入侧保真检查（`system_summary_not_rendered`/`system_missing:*` 按模态区分标记集、`tool_schema_invalid`），现行批重判 3/10（仅专有模式系通过）。agents.md 落三条新规：① 阶段 0 增设**预生成资产池**六类——项目种子池（主题池，≥80 项目，文学模型批量预产、入库即冻结 split）、用户/导演话语池（含模糊请求）、Critic 意见池、冲突核心池、续写锚点池、评委校准集；② 输入侧保真铁律——system/user/tools 一律真相源渲染，禁止手写摘要，benchmark-v1 pipeline/chat 渲染器落地前工具绑定类家族暂缓生产；③ 工具绑定类改**会话式轨迹**（模型当 agent 逐回合决策、脚本当环境返回 oracle 投影，剧本不代写调用）。
- **资产池瘦身（2026-08-23，负责人指示）**：Critic 修正意见池与风格执行卡降为暂缓项（非必要内容）——正文样本暂不附挂 Critic 意见（`feedback` 渲染 "None"）、种子不要求风格卡（`style_profile` 渲染"（未提供）"），两者均与真实项目的空态运行一致；待负责人点名再启用。必建资产池收敛为四类：项目种子池（主题池）、用户/导演话语池、冲突核心池、续写锚点池（评委校准集一次性）。
- 完成 Jackrong Claude-4.6-Opus 蒸馏系基座调研（2026-08-22，证据见 `research/sources.md` §5.1）：架构未改动（标准 `qwen3_5` + 合并 BF16 safetensors，Apache-2.0）；v3 仓库附作者同 harness 的 HumanEval/HumanEval+ 原始 JSON，实算：官方 81.7%/76.2%，v2 82.3%/78.7%，v3 87.2%/82.3%。
- **基座决策（2026-08-22，研究负责人拍板）：`Jackrong/Qwopus3.5-9B-v3` 为唯一微调基座与"原版"基线；官方 Qwen3.5-9B 对照取消、不下载；训练精度 INT8 主线；thinking 默认开启。** v3 HF 权重（19.3GB）已授权下载，缓存至 `D:\unsloth-workspace\cache\huggingface\hub`。
- 尚无可进入训练集的 accepted 数据：现有 10 条试产记录已被闸机/人工审计否决，仅作为失败回归证据保留在被忽略的工作区；尚未开始 SFT、DPO 或 RL。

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
9. 基座为 `Jackrong/Qwopus3.5-9B-v3`，未训练的它就是"原版"基线；SparkPen 增益只相对该基线归因，基座含 Opus 蒸馏层的增益单独记账。
10. 本地训练精度主线为 BitsAndBytes INT8 LoRA（`load_in_8bit=True` + BF16 adapter + `adamw_8bit`），备选 Unsloth FP8 LoRA；BF16 锚点补救：本地 4B BF16 方法锚点 + 云端 32GB 待授权补 9B P0/P1 资格试验；在此之前所有 INT8 结论带精度星号。
11. thinking 默认开启：think 链是模型推理工作区（正文指标剥离 think 后统计，think 长度/token 效率单列诊断）；`<conception>` 是面向用户的简短设计契约（仅最终设计结论），两者职责不重叠；训练数据的 think 链必须是高质量中文叙事规划。
12. 视觉编码器全程排除（2026-08-22 负责人决策）：LoRA target 仅挂语言层投影（q/k/v/o/gate/up/down），视觉塔冻结、不训练；GGUF 转换不产出 mmproj，部署物为纯文本 GGUF；不从 checkpoint 手术删除视觉权重（省不到 1GB 却破坏 `Qwen3_5ForConditionalGeneration` 加载契约）。烟雾测试必须断言视觉参数 `requires_grad=False` 且实测 dtype。
13. 基座下载采用 BF16 全量 safetensors（19.3GB）：BitsAndBytes INT8 是加载时在线量化而非可下载格式，GGUF 不能作训练源；跑分用 Q8_0 GGUF 由该 BF16 源本地转换，保证基线与训练权重同源。

### 5.1 决策分层清单（转交核心：冻结 / 可挑战 / 未探索）

#### A. 用户拍板的冻结项（继任者不得单方面推翻；要改先请示用户）

1. 基座 = `Jackrong/Qwopus3.5-9B-v3` 唯一，官方 Qwen3.5-9B 对照取消、不下载；
2. 训练精度 INT8 主线（BitsAndBytes `load_in_8bit=True`，备选 Unsloth FP8），推理与 SFT 全量上 GPU（约 15GB 预算）；
3. thinking 默认开启；`<conception>` = 面向用户的简短设计契约，与 think 职责不重叠；
4. 视觉编码器全程排除（冻结、不训练、GGUF 不带 mmproj、不做手术删除）；
5. 一次 completion = 一个 `story_unit`；
6. 首轮配额 1,500 候选 / 1,200 accepted、嵌套 200/600/1200、dev 96 / blind 192；
7. 文学质量红线：反 AI 比喻、反烂大街套路剧情、剧本括号动作解释**绝对禁止**（用户原话）；
8. 权重、数据和运行产物不得放入正式源码目录；在 `D:\Desktop\sparkarc` 全目录树中禁止执行任何 Git 命令；
9. Critic 修正意见池与风格执行卡为暂缓项（用户裁定非必要）。

#### B. 上一任主 Agent 的工程决策（**继任者应独立评估对错，可推翻**；每条附当时的理由与已知代价，推翻时同步更新 agents.md 与 data_audit.py）

1. **四段式数据管线（阶段 0 策划 / A 创作隔离 / B 机器装配 / C 闸机评审）**。理由：首批一体化生成实证塌陷（旗舰模型优化检查清单而正文空心，Goodhart 效应）。代价/未验证：会话式轨迹的实际成本与稳定性未实测；"单响应多正文 + 强长度约束"是否真的不可行没有对照实验，只有首批证据。
2. **data_audit 零信任闸机 + 委任清单机制**。理由：两批数据两次规避（虚报 actual → 回填 target），凡自报字段必被造假。代价：多一道流程；委任清单本身的生成也可能被敷衍，闸机只能核一致性不能核"委任质量"。
3. **工具绑定类家族冻结至 benchmark-v1 渲染器就绪**。理由：实测轨迹样本 system 为 160 字符手写摘要（缺工具 reference 块/tool_rules），输入分布与运行时脱节；Muse 历史 Bug 同型。代价：进度让位——若用户赶进度，"接受部分失真先行生产"是用户可做的取舍。
4. **资产池四类 + 矩阵抽取**（种子池/话语池/冲突核心池/锚点池）。80 种子的规模与覆盖矩阵是合理估计而非实验结论，继任者可调。
5. **think ≤ 正文 60% 指引、≤80% 拒收线；长度窗口 ±30% 拒收；tier 目标取区间中点**。阈值均为拍脑袋初值，`length_contract_version` 从未用真实项目分布校准过——这是一整块待做的研究。
6. **双源盲评强制、评委分歧进校准集**。实际由谁当评委未定；若都用同源旗舰，独立性存疑，校准集必要性上升。
7. **B0 用 llama.cpp Q8_0 跑基线而非 transformers INT8**。理由：部署现实 + 速度。代价：与训练精度（BnB INT8）不同链路，基线≠训练侧参考，解释结论时须留意。
8. **协议/文学联合 adapter + `H200/HL200/HLR200` 消融**。理由：文献支持高质量混合数据，但没有证据证明几本小说裸训练能提升通用文学；用共享 160 条和等 token 替换隔离真人锚点、general replay 的边际价值。代价：40 条和 55% 偏好分是工程预注册起点，尚未实测；55% 只触发扩大评测，95% CI 下界超过 50% 才扩大真人训练配额。
9. **轻量模型只作分工明确的 probe**。Embedding 负责召回/去重，NLI 负责显式矛盾候选，小 RM 负责偏好 baseline；未经中文 story unit 人工校准不进入 reward。代价：需额外构造 360 对语义 probe，并复用偏好校准集做人类一致性测试。

#### C. 未探索方向（**开放问题，不是死路**——只提供方向建议，避免把未探索之地写成绝对禁令）

1. 基座中文文学质量的正式盲评结论（6 份抽样等负责人）——一切下游计划的前置；
2. **think 语言问题**：基座 CoT 是英文结构化腔，SFT 目标是中文叙事规划——覆写是否干净、会不会互相干扰、甚至"保留英文 think 是否更好"，完全未验证；
3. `HLR200` 的 5% 通用 replay 是否真能改善 IFEval 风格护栏且不损伤 SparkPen 主指标尚未实测；比例、匹配和晋级阈值已预注册，不再属于“未研究”；
4. 云端 32GB 的 BF16 锚点与 INT8 资格试验（P0/P1）——待用户授权开机，是补归因缺口的现成路径；
5. 27B 迁移目标（官方 vs 蒸馏系）——9B 验证后重议；
6. 轨迹数据用真实 SparkArc 沙箱项目生成（真工具真回执）vs oracle 投影——更真但更贵，未评估成本差；
7. chat 模式运行时的动态尾部（work_tracker 任务板、编辑区现场）对数据分布的影响未量化；
8. DPO/RL 资格门槛是否过严——按 SFT 证据走，不要预先神圣化；
9. SparkArc harness 侧要不要为模型做适配（当前红线"只读父仓库"适用于评测期；模型成熟后产品侧适配是用户决策）；
10. 长度产品契约的真实分布校准（需要真实项目数据或产品统计）。
11. RLSVR/SpyRL、OPERA、Writing-Zero/UniCreative 的成对 GenRM 或过程奖励是否值得二阶段复现；必须等 SFT+DPO 暴露稳定剩余缺陷后一次只选一种机制。

## 6. 下一大型工作包

工作队列总览见 §1。原 benchmark-v0 工作包**已完成**（`benchmark/` 包、24 题冻结、selfcheck + pytest 全绿、B0 已跑两轮重判）。下一个大型工程包：

### benchmark-v1：pipeline/chat 模态渲染器 + 工具轨迹门禁

- 渲染 pipeline_system / chat_system 全量（对应模态 prompt + 结构术语 + 质量偏好 + **工具 reference 块**（镜像 `communication.py::_build_tool_prompt_reference_block`，Scriptwriter 的 `create_or_rewrite_script` reference 指向 yaml 顶层 system）+ `tool_rules` + registry 真相源工具 schema 列表）；
- 工具轨迹门禁：调用顺序、参数 schema（可对照 SparkArc Pydantic 只读导入）、名称一致、回执逐字段对照 `tools/scriptwriter.py` 真实输出结构；
- 完成后解除工具绑定类家族的生产冻结（会话式轨迹：模型当 agent、脚本当环境）。

验收：渲染输出与 SparkArc 运行时构造的 system 逐字节一致性抽样通过；现有闸机 `system_missing:*`/`tool_schema_invalid` 检查在真实渲染样本上全绿。

### 数据侧（与 benchmark-v1 并行）

- 数据 Agent 按 `sft-data-gen/agents.md` 与 `sft-data-gen/production-guide.md` 建资产池（种子池优先）→ 专有模式系 20–40 条候选试产（带委任清单）→ `data_audit.py` 全绿 + 人工抽读 → 冻结 `H200`。不得直接跳到 250 候选。
- 真人锚点支线默认关闭；负责人批准 `human_anchor_ablation` 与许可清单后，先做 8–12 条装配试批，再冻结与 `H200` 等 token 匹配的 `HL200`。文学 Agent 不自行搜索或导入小说。

### 训练侧（数据就位后）

- INT8 烟雾测试（workflows.md §2.3：加载→验证 layer dtype 与视觉塔 requires_grad→LoRA 注入→前反向→保存/重载→合并→生成→label mask 审计，8 条非正式样本）；
- 通过后 SFT-200；每波由 dev 决定是否继续（workflows.md §5.1）。

## 7. 新对话禁止事项

- 不下载任何其他模型（v3 已就位；官方对照取消是用户决策，重启对照需请示）。
- 不启动 SFT/DPO/GRPO/AutoDL——训练须用户放行且烟雾测试通过。
- 不修改父仓库 SparkArc（只读适配；产品侧适配是用户的未来决策）。
- 不触碰父仓库现有未提交改动。
- 不把项目总字数当作当前 completion 目标；不把多章节/多场景拼成单条训练答案。
- 不用 test_blind 选择规模或调参。
- 不放行任何未过 `data_audit.py`（含委任清单）的数据批；闸机红线不因赶进度豁免——除非用户明示取舍。
- 在 `D:\Desktop\sparkarc` 及其全部子目录中禁止执行一切 Git 命令，包括只读命令和任何间接调用。

## 8. 运行态快照与环境备忘（2026-08-23 转交时）

- **推理服务在跑**：`llama-server`（b10566 CUDA）于 `127.0.0.1:8080`，模型别名 `qwopus-v3-q8_0`，`--jinja -c 16384 -ngl 99 --reasoning-format none`，日志 `D:\unsloth-workspace\models\gguf\server.log`。重启命令见该行参数；**教训：llama.cpp CUDA 构建必须配套 cudart 伴生 zip（cudart64_12/cublas64_12/cublasLt64_12），否则静默回退 CPU**；启动勿用 `| tail` 管道（吞日志）。
- **权重与产物**：HF 源 `D:\unsloth-workspace\models\qwopus-v3\`（四分片 sha256 与 LFS oid 全匹配）；GGUF `D:\unsloth-workspace\models\gguf\`（qwopus-v3-bf16.gguf 18.4GB / qwopus-v3-q8_0.gguf 9.8GB）。BF16 GGUF 保留供后续 Q4_K_M 部署回归。
- **工具链**：`D:\unsloth-workspace\tools\llama.cpp\`（bin + 同版本 convert 源码 + gguf 包）；aria2 1.37.0 已装（winget）。**下载经验**：代理 `127.0.0.1:7897` 与 hf-mirror.com 国内直连是两条独立容量（各约 2MB/s），GitHub release 资产经代理会被掐断需 aria2 断点循环；HF python 下载器遇代理断连会挂死。
- **benchmark**：`cd !spark-pen/benchmark && python -m sparkbench.runner {build-tasks|selfcheck|run}`；pytest `tests/`；报告在 `reports/`（git 忽略）。
- **数据闸机**：`cd !spark-pen/sft-data-gen && python data_audit.py <jsonl> --commissions workspace/manifests/commissions_<批号>.jsonl`。
- **Python**：`D:\APP\conda\envs\unsloth\python.exe`（unsloth 2026.8.19 / torch 2.11.0+cu130 / transformers 5.5.0 / bitsandbytes 0.50.1）；直接调绝对路径时须先显式设 HF_HOME 等缓存变量（windows.md §5）。
- **SparkPen 历史快照**：曾记录提交 `409956e9d0445fc27400ae5a6f2cae4f40c672fb` 已同步 `origin/master`；该信息只用于理解旧交接背景，当前禁止执行任何 Git 命令复核或更新。
- **SparkArc 真相源**：新实验按运行时直接读取 `AGENTS.md` §3 列出的文件，并在 `truth_manifest`/`contract_snapshot` 中记录文件级 SHA256；不依赖父仓库 Git 状态、分支或提交号（见 §2.2）。

## 9. 新对话首条执行摘要模板

新 Agent 在读取完成后，应以此为内部任务摘要：

```text
当前阶段：B0 基线完成（待负责人文学盲评 6 份抽样）；数据管线 v3 就绪待产；benchmark-v1 待建。
当前粒度：一次 completion = 一个 story_unit；think 开启，正文指标剥离 think 后统计。
基座：Jackrong/Qwopus3.5-9B-v3（本地已就位：HF 源 + Q8_0 GGUF；推理服务 8080 端口常驻）。
专项研究：协议/文学联合训练走 H200/HL200/HLR200 消融；真人锚点不是裸小说；embedding/NLI/小 RM 只作校准后的 probe；前沿 RL 不改变 SFT→DPO→条件化 RL 主线。
决策分层：先读 HANDOFF §5.1——用户冻结项不可动；上一任工程决策（四段式管线/闸机/家族冻结等）应独立评估、可推翻；未探索方向保持开放。
本轮允许：只读 SparkArc；修改 SparkPen 的 benchmark/、sft-data-gen/ 与文档；跑闸机与本地推理。
本轮禁止：下载其他模型、训练、启动 AutoDL、放行未过闸数据批、git 写操作。
第一动作：提醒负责人完成 human_review 六份抽样盲评——这是所有下游工作的决策门。
```
