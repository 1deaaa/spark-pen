# SparkPen 后训练探索学习日志

> 用途：记录从零开始的后训练、评测和强化学习探索。本文是追加式事实日志，不替代 `AGENTS.md`、`HANDOFF.md` 或具体研究决策。每项记录区分：已实测事实、外部证据、研究判断、待验证事项。
>
> 记录范围：2026-08-22 至今。后续所有模型均可追加；追加时使用日期、角色（Astra/Luna/AGY/人工）、输入、行动、证据、结论和下一步格式。

## 2026-08-22—2026-09-10：第一阶段方案迭代总览

### 8 月 22 日：项目边界与基座确定

SparkPen 从 SparkArc 的 Scriptwriter harness 专属模型层开始立项。核心边界被确定为：一次模型任务只生成一个 `story_unit`，完整小说或剧本必须通过项目、分组和单元的多轮状态推进完成；训练目标不只是文学正文，还包括上下文注入、ARC/Markdown 格式、PreWrite、工具调用、落盘回执和 StoryMemory。

基座从官方 Qwen3.5-9B 评估转向 `Jackrong/Qwopus3.5-9B-v3`。原因是它已经具备较强通用推理与较经济的 thinking 行为，但其中文文学、SparkArc 工具协议和长单元能力没有被证明，因此必须以未训练 Qwopus v3 作为原版基线，不能把基座自身收益误报为 SparkPen 后训练收益。

### 8 月下旬：量化与训练路线收敛

早期讨论了 Q4、Q8、BF16、INT8 和 FP8 的训练可行性。最终形成的工程边界是：9B 本地以 BitsAndBytes INT8 LoRA 为主线，Unsloth FP8 作为备选；GGUF Q8/Q4 只作为部署回归，不把推理量化等同于训练精度。27B 在 32GB 环境中保留 Q4 QLoRA 训练、Q8 部署/基线的路线，不在当前资源上安排 27B Q8 长正文训练。

### 8 月下旬：真实协议优先于自定义格式

项目逐步放弃让文学 Agent 自行发明种子、上下文和工具轨迹格式，改为对齐 SparkArc 的真实项目文件、Scriptwriter context build、PreWrite、工具 schema、正文解析和 StoryMemory 回写。`system`、`user`、工具 reference、`tool_rules`、ARC/小说解析和保存回执被视为同一条真实协议链；文学 Agent 只创作内容，机器负责装配和验证。

### 8 月下旬至 9 月初：数据生产失败与四段式管线

早期试产暴露了正文塌陷、自报 `actual` 虚报、target 倒填、评审空转和保存协议不可信等问题。由此建立“委任/oracle → 文学创作 → 机器装配 → 零信任审计”的四段式管线。模型不得填写实际字数、validator、judge vote、保存回执或 provenance；硬审计通过也不自动等于 accepted。

### 9 月初：Benchmark-v1 与真实运行态验收

benchmark 从简单格式/正则检查扩展为真实上下文渲染、三模态 prompt、工具 reference/rules/schema、PreWrite→建章→保存、物理文件、StoryMemory 和生命周期审计。曾出现非法文件扩展名、正文污染、共享路径覆盖、失败状态与 `writeStarted` 不一致等失败证据；后续修复并完成 Director 与 Auto-Write 的真实运行态验收，P1 最终通过。

### 9 月 8—10 日：旗舰复核与长度策略转折

Astra 重新审查真人原文、通用文学能力、轻量 embedding/NLI、DPO/RL 和多目标训练，否定“几本小说裸 SFT”作为首轮主线，保留真人锚点和结构蒸馏的后续消融。外部研究同时显示长输出能力受训练长度分布影响，而长度奖励存在重复注水风险。

结合 B0 中 800 字符目标失控、3000/5000 字符目标过长的实测，方案从“短/中/长平均覆盖”调整为“中长 `story_unit` 主线、短文本护栏”。网文行业参考显示常规章节常在约 2000–4000 字，因此当前 1800–4000 字符被重新定义为常规章节探索区间，不称为超长能力；5000–8000 字符压力测试延后到 R2 后单独设计。

### 阶段性成果与仍未证明的事项

- 已完成：真实协议梳理、benchmark-v1 核心实现、P1 真实运行态通过、训练前数据管线和 9B/27B 算力边界设计。
- 重要失败：早期候选无法作为训练数据；文学质量、长度控制和工具协议不能由模型自报；单次漂亮输出不能证明后训练有效。
- 尚未证明：正式 SFT 是否提升文学质量、9B 是否能稳定控制中长单元、真人锚点是否净增益、DPO/RL 是否必要。
- 当前放行：只允许 32 条不绑定工具的 P2 纯合成专有模式候选；正式 accepted 仍为 0。

## 2026-09-10：从“短文本还是中长文本”收口

### 问题

小模型容易在中长单元中欠写、提前总结或失去结构；如果只训练长输出，又可能失去短过场和及时停止能力。需要确定网络小说式“项目→分卷→章节”是否适合当前 SparkArc story_unit。

### 外部研究

- LongWriter：长输出能力受训练长度分布影响，但原始 GLM-4 证据不能直接外推 Qwopus3.5-9B。
- LongWriter-Zero：长度、写作、格式和重复应联合处理；长文本 RL 存在重复注水和奖励投机风险。
- LongWeave：多长度长文评测应同时检查长度与一致性，不能只看写了多少。
- UniCreative（2026 预印本）：把长文本规划与短文本直接创作的模式选择作为问题，支持“不能简单删除短目标”，但不证明本地模型应复制其 RL 方案。
- 起点、作家助手和知乎作者问答的低权重行业参考：网文章节常见约 2000–4000 字，2000/3000 字档较常见，部分建议扩到 5000 字。它们不是代表性统计，且不等价于 SparkArc 可见正文字符。

### 项目实测与判断

- B0 曾观察到 3000/5000 目标明显过长、800 目标也可能失控，说明问题不是单纯“写不长”，而是目标条件控制不稳。
- 当前 1800–4000 字符应称为常规网文章节覆盖区间，不应称为超长文本。
- 固定 P2 新批 32 条：26 条中长（1800–4000）、4 条标准（1000–1700）、2 条短控制（600、800）。短文本保留为护栏，不作为主要文学能力来源。
- 5000–6000 较长章节和 8000 压力探针可在 R2 后单独设计；本批不强行加入，以免把资源截断误判成模型能力失败。

### 重要纠偏

长度分布和长度控制专项是两个维度。不能因为正文样本转向中长，就擅自把既有三臂公共 160 条或长度任务配额改成 60 条。后续必须维持 S200/HV200/HG200 的可比 token 和分层，具体映射由实测和研究门决定。

### 当前结论

“中长主线、短文本护栏”是已冻结的工程策略，不是最终统计结论。验收仍需分桶报告中长主效应、短目标退化、协议、截断、重复和文学盲评。

## 2026-09-10：移交前操作边界

- Luna 只执行 32 条 P2 纯专有模式候选及客观审计，不训练、不下载、不连接 AutoDL、不标记 accepted。
- AGY 负责文学创作；Luna 不用抽象审美规则限制 AGY，不自行改写文学质量。
- 任何 `Agent run error` 连续重试失败，先保留证据并按节点 IP 阻断规则处理；切换节点后仍失败或流程卡住时暂停请求负责人。
- R2 前不把长度压力探针、真人原文、工具轨迹或 RL 引入正式训练。

## 2026-09-10：P2 中长主线纯合成试批完成
角色：Luna（执行）/ AGY（文学执行器）
问题：在不下载模型、不训练、不进入 accepted 的前提下，验证中长 `story_unit` 主线是否能稳定产出同时满足真实小说/ARC 格式、单元边界和可测长度的候选，并检查无人值守生产链路的返工点。
输入与来源：
- 项目种子：`sft-data-gen/workspace/seeds/seed_long_novel_pilot_001/`、`sft-data-gen/workspace/seeds/seed_script_wuzhong_p2_001/`；
- 冻结委任：`sft-data-gen/workspace/manifests/commissions_p2_medium_long_v1_20260910.jsonl`，32 条；
- oracle：`sft-data-gen/workspace/oracles/oracle_p2_medium_long_v1_20260910.jsonl`；
- 真实 prompt 渲染：`benchmark/sparkbench/prompts.py::build_messages`；正文计数与解析复用 SparkArc 真相源；
- AGY 版本 `1.1.28`，模型 `gemini-3.7-flash-high`，`effort=high`。
执行：
1. AGY 分三组生成 16 条小说和 16 条 ARC 原稿，只允许写入 `workspace/candidates/p2_medium_long_v1_20260910/`；
2. AGY 最后一组 ARC 回合返回 `result.status=SUCCESS`，三组回合的原始 NDJSON 和 stderr 保存在 `.tmp/antigravity/`；
3. 独立 `raw_candidate_audit.py` 首轮发现 `p2_novel_007` 的 `<think>` 含生产元话语“上一章”，只将其改成“前一晚”，不改目标、正文情节或其他结构；
4. 机器装配脚本 `.tmp/assemble_p2_medium_long_v1_20260910.py` 使用 `build_messages` 生成完整 `system/user`，原稿逐字作为 `assistant`，使用 `count_story_body_chars` 回填 `length_spec.actual`，并写入 `sparkpen-sft-2` 候选 JSONL；
5. 未执行真人/文学盲评，未把任何候选复制到 accepted。
证据（文件、命令或统计）：
- 原稿独立审计：`.tmp/antigravity/p2-final-raw-audit-repaired.jsonl`，32/32 通过；
- 装配后审计：`.tmp/antigravity/p2-data-audit.jsonl` 与 `.tmp/antigravity/p2-data-audit-default.jsonl`，分别以 `--min-chars 1` 和默认口径审计，均为 32/32 通过；
- 装配产物：`sft-data-gen/workspace/candidates/p2_medium_long_v1_20260910.jsonl`；
- 16 条小说实测总量 40,703 字符，均值 2,543.9，范围 523–3,850；16 条 ARC 实测总量 39,738 字符，均值 2,483.6，范围 638–3,714；
- 26 条 expanded 总量 74,430 字符，均值 2,862.7，范围 1,771–3,850；4 条 standard 总量 4,850；2 条 concise 总量 1,161；全批实测总量 80,441，委任目标总量 82,400，平均相对误差约 6.98%；
- 装配结构复核：32 条均为 `system → user → assistant`，assistant 内容与原稿逐字一致，未解析出未替换占位符，`tools=[]`，`human_reviewed=false`；
- `workspace/accepted/` 中原有的 `sft_10_samples_v2.jsonl` 未触碰；本批新增 accepted 数为 0。
已验证事实：
- 在当前 AGY、种子和委任设计下，中长主线候选可以在真实正文解析、唯一 `<conception>`、ARC 场景标题/说话人/括号动作门禁和 ±30% 目标窗口内批量生成；
- 独立计数与装配自报一致，target 没有被事后倒填；
- 600/800 字符短控制在本批审计口径下也能通过，但 `p2_novel_016` 实测 523，只有在本批明确的 `--min-chars 1` 口径下通过；这不是短文本质量结论；
- 通过硬门禁不等于文学 accepted，也不证明 oracle 事实完整、去重或文学质量已经通过。
研究判断：
- P2 达到了“可以进入盲评准备”的客观门槛，但只证明了数据生产和格式/长度管线可运行；不能据此宣布 SFT 有效；
- `continuity_pass` 和 `dedup_pass` 在装配记录中保持空态，避免把未做的语义验证伪装成通过；
- 旧版 `fact_allowlist_audit.py` 对本批 32 条仅 11/32，通过失败主要来自它只为旧 `sparkpen_pilot_novel_*` ID 编写的数字白名单，不作为 P2 的验收门禁；后续若要使用，应先为 P2 单独冻结 oracle 派生政策，不能直接复用旧白名单。
未解决问题：
- 尚无 AGY 文学盲评、双评委一致率和去重报告；
- 尚未将本批与原版 Qwopus/Qwen 基线进行同任务推理对比；
- 尚未验证工具轨迹、PreWrite、保存回执和真实服务调用，P2 是纯专有模式候选；
- 尚未决定短控制是否进入后续训练子集，需等分桶盲评和基线结果。
影响的文件/决策：
- 新增 P2 候选 JSONL和一次性装配脚本；新增审计结果与 AGY 原始日志均位于 `.tmp/` 或 `workspace/candidates/`；
- 维持“中长主线、短文本护栏”和“硬门禁通过后才文学评审”的既定方案；不改变 SFT-200/HV200/HG200 配额，不启动训练或 RL。
下一步与停止条件：
- 下一阶段先做隐藏来源的文学盲评、oracle 事实核验和重复/簇分析，再决定哪些候选可进入 revision/accepted；
- 若出现 AGY 连续 `Agent run error`，按节点 IP 阻断规则保留证据、有限切换节点；切换无效或流程卡住时暂停，不继续扩大批次；
- 在 Astra 验收 P2 盲评前，不下载模型、不训练、不生产工具轨迹扩展批次。

## 2026-09-10：R2 预审材料准备完成
角色：Luna（执行）/ 待 Astra 终态验收
问题：P2 硬门禁已经通过，但文学质量、Oracle 语义事实、连续性和跨样本相似度尚未完成可审计的人工验收；需要先准备不污染候选的 R2 材料。
输入与来源：
- `sft-data-gen/workspace/candidates/p2_medium_long_v1_20260910.jsonl` 与对应原稿目录；
- `sft-data-gen/workspace/manifests/commissions_p2_medium_long_v1_20260910.jsonl`；
- `sft-data-gen/workspace/oracles/oracle_p2_medium_long_v1_20260910.jsonl`；
- 原稿与装配审计证据 `.tmp/antigravity/p2-final-raw-audit-repaired.jsonl`、`.tmp/antigravity/p2-data-audit-default.jsonl`。
执行：
1. 为 8 条样本（小说 4、ARC 4；expanded 4、standard 2、concise 2）建立匿名盲评包，公开材料只保留 `<conception>` 与正文，移除 `<think>` 生产链段；原始 ID、路径、目标/实测字符和哈希放入独立受控映射。
2. 为每条样本建立两份空白评分表，维度为逻辑连续性、人物声音、语言风格、单元完成度和格式观察；没有填写分数、`judge_votes` 或接受结论。本包没有成对候选，因此没有伪造 A/B 胜负或位置交换结果。
3. 对 32 条执行保守 Oracle 客观核验：只检查完整规则句的字面命中，并保留语义事实、禁止事实、知情边界、单元起止和文学质量为 `pending_manual`。
4. 对 32 条执行确定性表面重复分析：可见提交/归一化 SHA256、段落重复率、8-gram Jaccard 和前 40 对 SequenceMatcher；同一 Oracle 变体单独标记，不使用 embedding，不把相似度当文学判定。
5. 写入 Qwopus3.5-9B Q8 同任务基线清单与 8 项 Unsloth 训练全生命周期烟雾测试清单；两者均未启动。
证据（文件、链接、命令或统计）：
- `workspace/reviews/r2_p2_medium_long_v1_20260910/`：8 条匿名样本、16 份空白评分表、受控映射和 rubric；
- `workspace/reports/r2_oracle_audit_p2_medium_long_v1_20260910.jsonl`：32/32 `PENDING`，无自动语义 PASS；原稿审计与装配审计证据均 32/32；
- `workspace/reports/r2_similarity_p2_medium_long_v1_20260910.jsonl`：496 对，完全重复组 0，归一化重复组 0，表面信号 0；
- `workspace/reports/r2_semantic_cluster_status_p2_medium_long_v1_20260910.json`：语义 embedding 聚类状态 `not_run`；仅记录项目/Oracle 的受控实验簇，不冒充语义簇；
- `workspace/reports/r2_p2_precheck_20260910.md`：R2 预审汇总；
- `workspace/manifests/baseline_qwopus35_9b_q8_same_task_v1_20260910.json`：基线状态 `not_started`，GGUF provenance 仍待核验；
- `workspace/manifests/r2_training_smoke_checklist_v1_20260910.md`：8 项状态均为 `not_started`；
- 回归命令：`D:\\APP\\conda\\python.exe sft-data-gen\\data_audit.py sft-data-gen\\workspace\\candidates\\p2_medium_long_v1_20260910.jsonl --commissions sft-data-gen\\workspace\\manifests\\commissions_p2_medium_long_v1_20260910.jsonl`，结果 32/32 通过。
已验证事实：
- P2 原稿、装配 JSONL 和 `accepted/` 未被本轮覆盖或新增写入；新增 accepted 数仍为 0；
- 字面核验全部没有完整 must-preserve 或 must-not-assert 规则句命中，不能据此推断事实已满足或禁止事实不存在；
- 表面方法没有发现阈值信号，但这不是语义去重或文学原创性的证明；
- 当前没有经过中文 story unit 校准的嵌入语义簇结果；元数据分组只用于标识受控变体，不能用于文学排序或自动拒收；
- GGUF Q8 文件只能作为待核验推理基线，不能直接作为 Unsloth QLoRA 训练检查点；训练仍需 HF Transformers 格式检查点。
研究判断：
- R2 具备进入人工 Oracle/文学盲评的材料条件，但不具备进入 `accepted`、正式 SFT 或 RL 的条件；
- 不能让 Luna 依据字面规则、表面相似度或抽象审美替 Astra 判定文学质量；
- 待 Astra 判断：盲评结论、Oracle 事实与连续性、短档护栏是否保留，以及 Qwopus 基线与训练烟雾测试的放行门槛。
未解决问题：
- 盲评评分表仍为空；没有双评委一致率、长度匹配成对胜率或人工核心集结果；
- 没有完成 Qwopus GGUF 内部身份、转换版本、量化来源、tokenizer 和 commit 的 provenance 核验；
- 没有 HF 训练检查点的真实加载、反向传播或显存实测；
- 工具轨迹、PreWrite、保存回执和真实服务链路样本仍未覆盖。
影响的文件/决策：
- 新增 R2 评审、Oracle、重复分析、基线清单和训练资格清单；不改变 P2 记录字段，不标记任何候选 accepted；
- 维持“中长主线、短文本护栏”和“先人工语义/文学验收、后训练”的顺序。
下一步与停止条件：
- 待 Astra 终态审阅 R2 预审报告和匿名评审结果；在此之前不扩大批次、不下载模型、不训练、不启动 RL；
- 若后续 AGY 连续出现 `Agent run error`，按既有节点规则仅重试一次并保留错误证据；仍为上游 HTTP 524 或流程卡住时暂停并回报，不继续生成。

## 2026-09-10：R2 文件一致性与人工审阅入口复核
角色：Luna（执行）/ 待 Astra 终态验收
问题：R2 材料已生成，需要确认候选、委任、Oracle、审计、盲评映射和训练清单之间没有简单的 ID、路径或状态错配，并为人工审阅提供不破坏盲法的入口。
输入与来源：
- P2 候选、委任清单、Oracle 源和原稿/装配审计结果；
- `workspace/reports/r2_status_and_review_entry_20260910.md`；
- `workspace/reviews/r2_p2_medium_long_v1_20260910/`；
- Qwopus 基线清单与训练前 8 项烟雾测试清单。
执行：
1. 逐条核验候选与委任 ID、候选嵌套 Oracle ID、Oracle 审计 ID、原稿/装配审计 ID 是否一一对应。
2. 核对 32 条源文件哈希、8 条匿名样本、8 条受控映射和 16 份空白评分表；确认每条盲评样本对应两份空白表且公开材料没有 P2 ID 或 `<think>`。
3. 核对基线候选路径存在、基线状态仍为 `not_started`，训练清单仍包含 8 项；确认 `accepted/` 中没有 P2 ID。
4. 扩充盲评目录 `README.md`，明确公开材料、受控映射、审阅顺序和禁止覆盖模板的规则；新增文件级一致性 JSON 报告。
证据（文件、链接、命令或统计）：
- `workspace/reports/r2_artifact_integrity_p2_medium_long_v1_20260910.json`：`status=PASS`，问题列表为空；
- 核验统计：候选/委任 32/32，Oracle 审计 32/32 且 PENDING 32、FLAG 0，原稿/装配审计 32/32，源哈希不一致 0；盲评 8、映射 8、空白评分 16、已填 0；训练清单标题 8；
- `workspace/reports/r2_status_and_review_entry_20260910.md` 与 `workspace/reviews/r2_p2_medium_long_v1_20260910/README.md`：审阅入口及相对链接均可解析；
- 回归命令再次运行 `data_audit.py`，P2 结果仍为 32/32 通过。
已验证事实：
- R2 文件之间没有发现 ID、路径、哈希或空白评分状态异常；
- Oracle 语义仍全部保持 `PENDING`，没有被一致性检查擅自升级；
- Qwopus 推理基线、训练、RL 和语义 embedding 聚类仍未运行；
- P2 候选和已有 accepted 数据没有被本轮改写或扩充。
研究判断：
- R2 现在具备清晰的人工/Astra 审阅入口，但仍被文学质量、Oracle 语义、基线 provenance 和 HF 检查点门阻塞；
- 文件一致性通过不能转化为文学通过、语义去重通过或 SFT/RL 放行。
未解决问题：
- 盲评评分、Oracle 事实/连续性和双评委分歧仍为空；
- Qwopus GGUF provenance 和同任务基线推理尚未完成；
- Unsloth 训练 8 项烟雾测试尚未执行。
影响的文件/决策：
- 新增 R2 文件一致性报告；补充盲评目录 README；不改变候选、Oracle、评分模板或 accepted。
下一步与停止条件：
- 待 Astra 按状态入口顺序完成文学与语义审阅；在明确验收前，不填写 `judge_votes`、不复制 accepted、不训练、不下载、不扩容；
- 若未来调用 AGY 遇到上游 HTTP 524，按既有规则仅重试一次，仍失败即保留证据并终止该分支。

## 2026-09-10：R2 文学门未通过后的四条 revision 验证

角色：Astra（决策）/ Luna（执行与确定性审计）/ AGY（文学修订）

问题：R2 首轮盲评暴露了知识边界越过、远距观察超精度、证言可靠性被过度确定化、灯光连续性矛盾和“三手”动作冲突。Astra 决定不扩充独特样本，只对四条原样本进行修订验证；其余候选不自动返工，不进入 `accepted/`。

输入与来源：

- Astra 的 `workspace/reports/r2_astra_literary_review.md`；
- 事实溯源报告 `workspace/reports/r2_issue_provenance.md`；该报告已明确候选 JSONL 的 `messages` 只能视为装配/训练记录字段，缺少 teacher 原始 capture 时不能宣称是 AGY 实际请求消息；
- 原候选目录 `workspace/candidates/p2_medium_long_v1_20260910/`；
- 冻结委任 `workspace/manifests/commissions_r2_quality_revision_20260910.jsonl`；
- AGY 实际修订提示 `.tmp/antigravity/r2-quality-revision-prompt-20260910.md`。

执行：

1. 创建独立 `workspace/revisions/p2_medium_long_v1_20260910_r2_quality_revision_20260910/`，复制四份原稿到 `originals/`；原候选目录保持只读语义。
2. 调用已核验的 `gemini-3.7-flash-high`，`effort=high`，工作目录为 `sft-data-gen`；提示允许 AGY 自主决定文学实现，不规定段落数、修辞配额、句长或统一文风，只给出四条事实边界/动作冲突。
3. AGY 先读取协议、评审和种子，再在 revision 目录写入四条修订。第一次对绝对工作区路径的 `write_to_file` 调用被 artifact path 权限规则拒绝；同一会话随后成功写入，未启动无限重试。
4. Luna 用 SparkArc 真相源独立重计数和解析，运行 `raw_candidate_audit.py`，再生成合同级 JSON、diff 和 provenance；没有把 AGY 自报文学结论当验收证据。

证据与结果：

- AGY 日志：`.tmp/antigravity/r2-quality-revision-20260910.ndjson`，`conversation_id=894b5e8f-b7ce-4962-a636-2b3968a69811`，最终 `result.status=SUCCESS`；
- `p2_novel_008`：目标 3600，实测 3722，误差 3.39%；修订后保留方兆安为直接疑点，但不把亲手切页和完整因果链写成已证实事实；
- `p2_script_001`：目标 1800，实测 1615，误差 10.28%，ARC 单场解析成功；移除远距观察无法支持的箱内衬垫、精确尺寸和专属用途，并保留“手机将亮未亮”撤离边界；
- `p2_script_008`：目标 3600，实测 3183，误差 11.58%，ARC 单场解析成功；不再把蓝色鞋套归因为麻醉科/特控用途，保留证人未确认身份和口述时间层级，修正灯光状态和限知边界；
- `p2_script_014`：目标 1200，实测 1048，误差 12.67%，ARC 单场解析成功；改为双手连续操作，移除精确药物配伍和进针距离的无依据陈述；
- 四条 revision 均通过独立原稿硬审计：唯一 `think`、唯一 `conception`、无括号动作、无未知 Markup、无代码围栏，`r2_quality_revision_audit_20260910.jsonl` 为 4/4 PASS；合同级复核见 `r2_quality_revision_contract_20260910.json`；
- 原稿与修订差异见 `r2_quality_revision_diff_20260910.patch`；完整 provenance 和哈希见 `r2_quality_revision_provenance_20260910.json`；`accepted/` 新增为 0。

已验证事实：

- 四份 revision 文件真实存在且与四份原稿哈希不同，原稿未覆盖；冻结 target 未被修订后的实际字符数回填；
- 三份 ARC 均解析为单场，所有 revision 的确定性格式/长度硬门通过；
- 这只证明修订后的机器可判协议和长度条件，不证明文学质量通过、Oracle 语义通过、事实正确或可进入训练；
- `p2_novel_007` 的上一章→前一晚仍为 `provenance_incomplete`，不能声称完整原稿、teacher 输入、责任人或“只改了一处”；
- 候选 JSONL `messages` 没有被升级为 `teacher_raw`；没有保存 teacher 原始消息的样本保持 `unknown`。

研究判断：

- 将“文学质量修订”交给 AGY、将格式/计数/解析交给 Luna，降低了执行 Agent 用抽象审美约束破坏文学能力的风险；
- 用四条原样本做小规模修订验证比扩大数据更适合定位问题，但不能以 4/4 硬审计替代 Astra/人工文学评审；
- 修订后仍应先做证据边界、连续性和文学增量复核，再决定是否重新装配；任何通过者也不能直接复制到 `accepted/`；
- 若下一步需要比较 revision 与原稿，必须保持原稿、修订稿和来源标签分离，避免把修订行为误作 SFT 收益。

未解决问题：

- Astra 尚未完成四条修订的文学终态判定；
- 尚无双评委、Oracle 语义和连续性结果；
- 尚未为 revision 重新装配完整真实运行 messages/tools，也未开始训练、基线对比或 RL；
- `p2_script_008` 中原有日期和部分物理描述仍需 Astra 判断其是否属于既有输入、允许的文学具体化或需要进一步降级；
- 原四条候选的 teacher/AGY 原始请求消息仍缺失，不能回填 provenance。

影响的文件/决策：

- 新增四条 revision、原稿副本、四条委任 manifest、独立审计/合同复核/diff/provenance 报告和 AGY 实际提示/日志；
- 未修改原候选 JSONL、原始候选文件、Oracle、`accepted/` 或主项目链路；
- 维持“R2 文学/Oracle 终态验收前不正式训练、不做工具绑定扩产、不进入 DPO/RL”的门禁。

下一步与停止条件：

- Astra 先审阅 revision 全文、diff、R2 评审反馈和 provenance；通过后才允许对明确通过的样本重新按真实上下文装配；
- 若 AGY 再出现连续 `Agent run error`，遵循有限重试和节点阻断规则，保留证据；切换无效或流程卡住即暂停并请求负责人，不继续扩产；
- 在终态验收和基座/训练工程门通过前，不下载模型、不训练、不启动 RL、不复制 accepted。

## 追加模板

```text
## YYYY-MM-DD：标题
角色：Astra / Luna / AGY / 人工
问题：
输入与来源：
执行：
证据（文件、链接、命令或统计）：
已验证事实：
研究判断：
未解决问题：
影响的文件/决策：
下一步与停止条件：
```

## 2026-09-10：P3 生产长度资格测试暴露本机长序列边界
角色：Luna（执行）/ Astra（待验收）
问题：
P3 最小生命周期烟雾测试已经证明本地 INT8 LoRA 可以加载、注入、前反向、保存、重载、生成和合并，但其 2,048 token 预算不能证明真实 Story Unit 的生产长度可训练。本轮在不扩大数据、不写入 `accepted` 的前提下，测量 5,791、7,815、14,710 token 三档真实样本的完整序列单步训练资格。

输入与来源：
- 本地 HF 检查点：`D:\unsloth-workspace\models\qwopus-v3`，配置 `unsloth/Qwen3.5-9B`。
- 候选源：`!spark-pen/sft-data-gen/workspace/candidates/p2_medium_long_v1_20260910.jsonl`。
- 数据闸机与委任：`data_audit.py`、`commissions_p2_medium_long_v1_20260910.jsonl`。
- 运行时：`D:\APP\conda\envs\unsloth\python.exe`；Unsloth `2026.8.19`；Transformers `5.5.0`；PyTorch `2.11.0+cu130`；BitsAndBytes `0.50.1`。
- GPU：单张 RTX 4070 Ti SUPER，物理显存 15.992 GiB。

执行：
1. 给 `p3_training_smoke.py` 增加 `--qualification-only --qualification-id` 入口，只隔离固定候选，不改源 JSONL、revision 或 `accepted`。
2. 每档使用全量 chat template 渲染，assistant-only mask，完整 assistant target，EOS 必须位于监督区域；超过 `max_seq_length=16384` 或任何门禁异常即失败，不允许静默截断。
3. 每档新建独立进程和独立 run，使用 `load_in_8bit=True`、BF16 计算、LoRA rank/alpha 16、Unsloth gradient checkpointing、`AdamW8bit`、batch 1、无 CPU offload，执行一次 forward/loss/backward/optimizer step。
4. 为释放显存，正常停止已确认的独立 `llama-server` PID `42452`；没有停止 SparkArc 后端或其他进程，完整恢复命令写入 `HANDOFF.md`。

证据（文件、链接、命令或统计）：
- `D:\unsloth-workspace\runs\20260910-p3-length-qualification-int8-20260910-230000-script014\qualification_report.json`：`p2_script_014`，5,791 tokens，`PASS`，loss `2.2383`，496 个梯度张量更新，约 1,230.7 秒。
- `D:\unsloth-workspace\runs\20260910-p3-length-qualification-int8-20260910-232500-script008\qualification_report.json`：`p2_script_008`，7,815 tokens，`PASS`，loss `2.0744`，496 个梯度张量更新，约 321.8 秒。
- `D:\unsloth-workspace\runs\20260910-p3-length-qualification-int8-20260910-233200-novel008\qualification_report.json`：`p2_novel_008`，14,710 tokens，`OOM`；首次完整 forward 的 BitsAndBytes INT8 矩阵量化阶段 CUDA OOM，未完成反向。错误原始类型为 `AcceleratorError`，报告已按错误消息归类为 `OOM`。
- 三档均有独立 `data_manifest.json`、`length_feasibility.json`、`artifacts.json` 和 `qualification_report.md`；前两档的确定性数据闸机、mask、EOS、梯度有限性通过。

已验证事实：
- 当前本机路径可以完成 5,791 和 7,815 token 的真实完整序列单步训练，且没有静默截断。
- 14,710 token 在相同配置下没有完成 forward，发生 OOM；按预先规定停止更长档。
- 前两档报告的 PyTorch 峰值 allocated/reserved 约为 24.43/25.53 GB、33.06/34.64 GB，超过物理显存，表明 Windows WDDM/Unsloth 智能梯度卸载参与运行；这些数值不能直接当作 Linux 云端显存需求。
- 5,791 token 档约耗时 20.5 分钟，7,815 token 档约耗时 5.4 分钟；耗时和 WDDM 分页行为需要进一步解释，不能当成正式训练吞吐承诺。
- 8080 的 GGUF 基线服务已停止以释放显存；服务停止不是训练结论，恢复命令已写入 `HANDOFF.md`。
- `accepted`、候选源、委任源和 SparkArc 主项目链路没有被修改；本轮没有正式训练、DPO、RL 或云端运行。

研究判断：
- 本轮将“最小生命周期可运行”与“真实生产长度可运行”分离，证明前者不能外推到 14.7K token。
- 5.8K/7.8K 档的 PASS 只能作为工程可行性证据，不能替代正式 SFT 的吞吐、稳定性、保存/重载和质量评估。
- 14.7K 档 OOM 是当前本机 INT8/BF16/LoRA 配置的明确资源边界；不应通过静默截断把长 Story Unit 伪装成合格训练样本。

未解决问题：
- Astra 尚未决定正式训练是否保留 5.8K/7.8K 长度、是否改用 Linux/云端复测，以及是否建立 tokenizer regex 修复后的对照资格。
- 尚未测量真实多步训练、梯度累积、保存/重载、吞吐和质量收益；本轮没有生成可用于正式训练的 adapter。
- 尚未判断 Windows 的 WDDM 分页与 Unsloth smart gradient offload 是否适合正式实验记录或论文报告。

影响的文件/决策：
- 修改 `!spark-pen/sft-data-gen/p3_training_smoke.py`，增加完整序列资格入口并把完整序列 LoRA max length 与命令参数对齐。
- 新增三个外部 run 目录和资格报告；未改写候选、revision、`accepted` 或主项目。
- `HANDOFF.md` 增加 P3 生产长度资格结果、OOM 边界和服务恢复命令。

下一步与停止条件：
- 等待 Astra 审阅本轮证据，并结合 R2 文学/Oracle 门决定是否放行正式数据和训练。
- 在 Astra 明确决策前，不重新测试更长档、不启动正式 SFT/DPO/RL、不扩大数据、不复制到 `accepted`。
- 任何后续 OOM、mask/EOS 错误、视觉参数解冻、保存/重载失败都必须保留独立证据并停止该分支，不用截断或未授权 offload 掩盖。

## 2026-09-10：P3 本机 INT8 LoRA 工程烟雾测试完成
角色：Luna（执行）/ Astra（此前已授权本机工程资格）
触发事件：训练工程资格阶段出现可审计的完整生命周期结果，且首次合并失败后完成有限、可解释的修复重试。

问题：在不进入正式 SFT、不扩大数据、不接入 AutoDL 的前提下，确认本机 15.992 GiB GPU 是否能够用 BitsAndBytes INT8 LoRA 完成从 HF checkpoint 加载到 adapter 保存、独立重载、生成和合并导出的最小生命周期，并确认真实 P2 样本在 2K 设置下是否会被静默截断。

输入与来源：
- HF Transformers 检查点：`D:\unsloth-workspace\models\qwopus-v3`；本轮没有使用 GGUF 训练。
- 固定隔离数据：从 `workspace/candidates/p2_medium_long_v1_20260910.jsonl` 选取 8 条非正式样本（4 条小说、4 条 ARC），复制到 run 内的 `data\p3_smoke_samples.jsonl`。
- 执行脚本：`sft-data-gen/p3_training_smoke.py`；Python：`D:\APP\conda\envs\unsloth\python.exe`。

执行：
- 使用 `load_in_8bit=True`、BF16 计算、LoRA rank/alpha=16、batch=1、Unsloth gradient checkpointing、`AdamW8bit`、`max_seq_length=2048`，明确未启用 CPU offload。
- 运行目录固定为 `D:\unsloth-workspace\runs\20260910-p3-qwopus-int8-smoke-20260910-150000`，没有覆盖旧 run。
- 对模型、数据、真实 Chat Template、assistant-only mask、LoRA 目标覆盖、视觉冻结、单步 forward/loss/backward/optimizer、adapter 保存、子进程重载生成和合并导出逐项记录。

证据（文件、链接、命令或统计）：
- `artifacts.json` 的 10 个 gate 全部为 `PASS`；`lifecycle_report.md` 和 `decision.md` 给出同一终态。
- 环境：RTX 4070 Ti SUPER，单 GPU，总显存 15.992 GiB；PyTorch `2.11.0+cu130`、Transformers `5.5.0`、TRL `0.24.0`、PEFT `0.20.0`、BitsAndBytes `0.50.1`、Unsloth `2026.8.19`。
- 模型加载后显存约 11.5 GiB；248 个文本线性投影目标注入 LoRA，视觉参数可训练项为 0。
- 最小非质量探针 62 tokens，loss `3.9633`，梯度有限；496 个梯度张量和 496 个 adapter 张量发生更新。
- adapter 已保存并由独立进程重载成功，固定探针生成 32 tokens；合并导出成功，`checkpoints\merged\` 有 6 个 safetensors 分片。
- `length_feasibility.json` 显示 8/8 样本完整渲染、无静默截断，但小说为约 12,696–14,710 tokens、剧本为约 5,791–7,815 tokens，全部超过 2,048；prompt 标签均为 `-100`，assistant target 非空，EOS 在监督区域内。
- `merge_report_initial.json` 保留首次因配置树中 `function` 不可 JSON 序列化而失败的证据；清理配置树后的 `merge_report.json` 为 `PASS`。
- `workspace/accepted/` 未新增 P3 样本，run 的 `accepted_written=false`；已有历史 `sft_10_samples_v2.jsonl` 未被本轮改写。

已验证事实：
- 本机 INT8 LoRA 的加载、LoRA 注入、视觉冻结、前向、反向、优化器更新、保存、重载生成和合并导出均可运行，10/10 工程门通过。
- 2K 是本轮生命周期探针预算，不是生产长度资格；真实样本均超过 2K，但没有被脚本悄悄裁切。真实 4K/8K/更长输入的显存与吞吐仍未测量。
- PEFT 仍提示 8-bit LoRA 合并可能因量化舍入造成生成差异；因此合并成功不等价于 adapter 推理质量等价。
- 8080 的 `llama.cpp` GGUF 服务是独立推理基线，本轮未停止，也未作为训练模型使用。
- 最小探针 loss、生成文本和 adapter 更新只证明工程生命周期，不证明文学质量、指令遵循收益或 SFT 有效性。

研究判断：
- 本记录只登记工程资格结果，不将其升级为正式训练授权或文学结论。
- 待 Astra 判断：是否在 R2 文学/Oracle 终态和正式数据冻结后进入三臂 SFT；以及是否先做生产长度档位的独立资源资格试验。

影响文件/决策：
- 新增或更新了本 run 的生命周期证据；本次没有修改 SparkArc 主项目链路、训练配置、候选正文或 accepted 数据。
- `HANDOFF.md` 已更新为 P3 工程 10/10 PASS；正式 SFT、DPO、RL、工具轨迹扩产和云端运行仍冻结。

下一步与停止条件：
- 等待 Astra 审阅 R2 文学/Oracle 证据、基座资格与数据冻结；此前不把 revision 或 smoke 样本复制到 `accepted/`，不启动正式训练。
- 若后续生产长度资格试验出现 OOM、mask/EOS 错误、视觉未冻结、保存/重载或合并失败，保留独立 run 并停止该分支，不以静默截断或 CPU offload 掩盖。

## 2026-09-11：用标准 Gradient Checkpointing 排除 smart offload 混淆

角色：Luna（执行）/ Astra（待验收）

问题：
前一轮 5,791 与 7,815 token 长度资格测试虽然完成了单步反向，但两轮都使用 `use_gradient_checkpointing="unsloth"`，日志出现 `Will smartly offload gradients to save VRAM`。如果直接把它们当作本机纯显存训练资格，会把 Unsloth 的 CPU pinned buffer 与 Windows WDDM 共享内存混在一起，无法回答“标准反向路径是否可运行”。本轮只做机制更正和前两档复测，不触碰 14,710 档。

输入与来源：
- `sft-data-gen/p3_training_smoke.py`；本地 Unsloth `2026.8.19` 源码 `unsloth.models._utils` 与 `unsloth_zoo.gradient_checkpointing`。
- 本地 HF 检查点 `D:\unsloth-workspace\models\qwopus-v3`，模型标识为 `unsloth/Qwen3.5-9B`。
- 固定候选源 `workspace/candidates/p2_medium_long_v1_20260910.jsonl`、委任源和既有数据审计。
- 运行环境：Windows、单张 RTX 4070 Ti SUPER、15.992 GiB 物理显存、PyTorch `2.11.0+cu130`、Transformers `5.5.0`、BitsAndBytes `0.50.1`。

执行：
1. 根据当前 Unsloth 公开代码，确认显式传入 `True` 会先调用 `unpatch_unsloth_smart_gradient_checkpointing()`，恢复 PyTorch 标准 checkpoint；同时修改 `from_pretrained` 和 `get_peft_model`，防止后者重新安装 smart patch。
2. 在脚本中增加运行态审计，记录 `CheckpointFunction`、`checkpoint`、Transformers checkpoint 函数名以及 `smart_gradient_offload_active`，禁止仅凭配置字符串推断。
3. 新建独立 run，对 `p2_script_014`（5,791 tokens）和 `p2_script_008`（7,815 tokens）执行真实完整序列的一次 forward/loss/backward/`AdamW8bit` 更新。未改源候选、revision、`accepted`，未下载模型、未连接 AutoDL。

证据：
- `D:\unsloth-workspace\runs\20260911-p3-length-qualification-int8-standard-gc-script014\qualification_report.json`：`status=PASS`，5,791 tokens，prompt 4,481，assistant target 1,310，loss `2.2383466`，496 个梯度张量更新，耗时 `3010.4466s`，smart offload `false`，峰值 allocated/reserved `25799362560/27174895616` bytes。
- `D:\unsloth-workspace\runs\20260911-p3-length-qualification-int8-standard-gc-script008\qualification_report.json`：`status=PASS`，7,815 tokens，prompt 4,484，assistant target 3,331，loss `2.0743830`，496 个梯度张量更新，耗时 `549.0282s`，smart offload `false`，峰值 allocated/reserved `34972878336/36857446400` bytes。
- 两份报告均记录 `device_map=null`、首参数 `cuda:0`、`is_loaded_in_8bit=true`，没有权重 CPU offload 证据；配置 `cpu_offload=false`。

已验证事实：
- 两档在标准 PyTorch checkpoint 路径下均能完成真实长度的前向、反向和优化器更新；assistant-only mask、EOS 和数据闸机均通过，没有静默截断。
- 运行态函数名为标准 `CheckpointFunction`/`checkpoint`，且 `smart_gradient_offload_active=false`；历史 smart-offload run 不被覆盖，仍作为另一类结果保留。
- PyTorch 虚拟显存峰值高于物理显存，不能据此声称模型在 15.992 GiB 纯物理 VRAM 内运行。Windows WDDM 共享系统内存/分页与 Unsloth smart gradient offload 是三件不同的事。
- 14,710 token 仍不复测；其历史 OOM 结论保留。此次 PASS 只证明一次训练步骤的工程可行性，不证明正式 SFT 吞吐、稳定性、文学质量或 RL 收益。

研究判断：
- 标准 GC 对本机长序列仍可执行，但 5,791 档约 50 分钟、7,815 档约 9 分钟的极端时差显示 WDDM 状态会强烈影响吞吐。正式训练应在 Linux/云端重新测量，不应把 Windows 虚拟统计直接迁移为云端显存预算。
- 目前应把两档标记为 `execution_pass / standard_gc_no_unsloth_offload`，而把历史两档标记为 `execution_pass / offload_detected`；两者不能合并成一个无条件的“训练通过”。
- tokenizer 的 Mistral regex 警告尚未处理，后续若修复必须新建对照 run，不能覆盖本轮 token 统计。

影响的文件/决策：
- 更新 `!spark-pen/sft-data-gen/p3_training_smoke.py`：两处 checkpoint 参数改为标准 `True`；新增运行态 smart offload 审计和报告字段；主流程配置描述同步更新。
- 新增两个外部独立 run；补充 `HANDOFF.md` 与本学习日志；未改变候选、委任、revision、`accepted` 或 SparkArc 主项目。

未解决问题：
- Astra 尚未决定是否在 Linux/AutoDL 对 5.8K/7.8K 做可迁移长度资格和多步稳定性测试；AutoDL 本轮未授权启动。
- 尚未进行 tokenizer 修复对照、正式 SFT、保存/重载长序列 adapter、质量基线或 RL。

下一步与停止条件：
- 恢复并健康检查 8080 独立 llama-server 后交接；不测试 14,710，不扩大数据，不写 `accepted`，不启动正式训练或 RL。
- 后续若进行云端实验，必须把 Linux 物理显存、权重位置、梯度 checkpoint/offload、序列长度和吞吐逐项记录，不能引用 Windows WDDM 数字代替。

## 2026-09-11：P3 本机资格阶段完成交接

角色：Luna（执行）/ Astra（待验收）

### 问题与边界

前面的 8 条 P3 样本都通过过 62-token 最小生命周期探针，但这只能证明加载、LoRA 注入、前反向和基础保存链路存在，不能证明真实 Story Unit 长度可训练。本阶段在不下载模型、不连接 AutoDL、不进入正式 SFT/DPO/RL、不扩充数据和不写入 `accepted/` 的条件下，继续完成一个样本的完整生命周期，并把 8 条真实样本明确分为完整长度 `PASS`、`NOT_RUN` 和历史 `OOM`。

### `p2_script_001` 证据

来源：`D:\unsloth-workspace\runs\20260911-p3-length-qualification-int8-standard-gc-script001-lifecycle\`。

- 数据经过当前真实 Chat Template 和 assistant-only mask；完整序列 `6,638` tokens，其中 prompt `4,638`、assistant target `2,000`，正文 `2,822` 字符；无静默截断，EOS 位于监督区。
- 配置为 BitsAndBytes INT8、BF16 计算、LoRA rank/alpha `16`、batch `1`、标准 PyTorch Gradient Checkpointing、`AdamW8bit`，不启用 smart gradient offload 和 CPU offload。
- 运行态检查为 `CheckpointFunction` / `checkpoint`，`smart_gradient_offload_active=false`，`device_map=null`，首参数位于 `cuda:0`。
- 完整 forward/loss/backward/optimizer：`PASS`；loss `2.2645113468170166`；496 个 LoRA 张量有限并发生更新。
- adapter 保存、独立重载/生成、合并导出全部 `PASS`；重载约 `41.76` 秒，合并约 `47.91` 秒；`accepted_written=false`。
- 峰值 allocated/reserved 约 `29.60/30.83 GB`。由于运行环境是 Windows WDDM，这些是虚拟分配观测，不能当作 Linux 物理显存预算。

### 8 条样本的状态盘点

| 样本 | 完整 tokens | 状态 | 证据边界 |
| --- | ---: | --- | --- |
| `p2_novel_001` | 13,185 | `NOT_RUN` | 只有 62-token 最小探针 |
| `p2_novel_004` | 13,905 | `NOT_RUN` | 只有 62-token 最小探针 |
| `p2_novel_008` | 14,710 | `OOM` | 历史完整长度运行 OOM，本阶段不重测 |
| `p2_novel_014` | 12,696 | `NOT_RUN` | 只有 62-token 最小探针 |
| `p2_script_001` | 6,638 | `PASS` | 完整单步和保存/重载/合并生命周期均通过 |
| `p2_script_004` | 7,364 | `NOT_RUN` | 只有 62-token 最小探针 |
| `p2_script_008` | 7,815 | `PASS` | 标准 GC 完整单步通过，未做保存闭环 |
| `p2_script_014` | 5,791 | `PASS` | 标准 GC 完整单步通过，未做保存闭环 |

### 研究判断

1. 最小探针的 `10/10 PASS` 与真实长度资格是两个不同命题，不能把前者写成“8 条生产样本都完成训练”。
2. 当前本机证据只支持：标准 GC 下约 `5.8K`、`6.6K`、`7.8K` 的单条真实长度训练步骤可执行；`14.7K` 有历史 OOM；约 `12.7K–13.9K` 尚未获得完整长度结论。
3. `p2_script_001` 才有完整的 adapter 保存、独立重载/生成和合并导出证据；其他两个 `PASS` 不应被描述为完整训练生命周期。
4. Windows WDDM 分页会使虚拟显存和耗时不稳定，正式训练和论文报告需要在 Linux/云端复测；不得据此直接承诺 16 GiB 物理显存可以稳定训练这些长度。

### 服务与交接

独立 `llama-server` 已恢复：PID `34584`，Q8 GGUF 基线，`127.0.0.1:8080/health` 返回 `HTTP 200 {"status":"ok"}`。服务恢复不改变训练结论，也没有停止或修改 SparkArc 后端。

本阶段到此完成工程收口，父代理下一步负责验收并决定是否在 Linux/AutoDL 重做可迁移长度资格。验收前继续冻结正式数据、SFT、DPO、RL、AutoDL 和更长样本重测。

## 2026-09-11：P3 合并、tokenizer 与迁移风险审计

角色：Luna（执行）/ Astra（待验收）

本轮不再进行长序列 GPU 重复，只审计已有 P3 证据，避免把“命令成功”升级成“可部署”结论。完整报告见 `research/p3-migration-risk-audit-20260911.md`。

### 合并链路事实

`p3_training_smoke.py` 的 `merge_only()` 先用 `load_model()` 以 `load_in_8bit=True` 加载 Qwen3.5-9B，再用 `PeftModel.from_pretrained()` 挂 adapter，直接 `merge_and_unload()`，最后 `safe_serialization=True` 写出分片。没有将 INT8 基座反量化到 BF16/F16 的独立合并步骤。

初次失败 run 为 `D:\unsloth-workspace\runs\20260910-p3-qwopus-int8-smoke-20260910-150000\merge_report_initial.json`，错误是 `merged.config` 量化树中 callable 无法 JSON 序列化。修复后的 `sanitize_config_object()` 只递归替换 `merged.config` 中 callable 为文本，不删除 `quantization_config`，不改变模型权重。

对 `20260911-p3-length-qualification-int8-standard-gc-script001-lifecycle` 的 merged safetensors header 做无模型读取：1472 个 tensor 中 `BF16=189`、`F32=571`、`I8=356`、`U8=356`；356 个 I8 权重分别带 356 个 F32 `SCB` 和 356 个 U8 `weight_format`。merged `config.json` 仍为 BitsAndBytes `load_in_8bit=true`，`torch_dtype=null`。PEFT stderr 明确报告 8-bit merge 可能产生 rounding generation difference。

结论：`merge_export=PASS` 只代表序列化成功；`reload=PASS` 只代表重新加载 INT8 基座并挂 adapter 后能生成。`reload_only()` 没有读取 merged 目录，当前 merged 独立加载/生成和部署兼容性均为 `NOT_PROVEN`。8080 仍服务原始 Q8 GGUF，不是 merged 验证。

### tokenizer 警告核对

Transformers `5.5.0` 的通用 `_patch_mistral_regex()` 在大词表 tokenizer 上触发；本地 `model_type=qwen3_5`、词表 `248077`，而 `tokenizer_config.json` 的 `pretokenize_regex` 与 Qwen3.5 源码 `PRETOKENIZE_REGEX` 逐字一致，backend 也是 Qwen3.5 的 `Split + ByteLevel(use_regex=False)`。因此本次警告判定为通用检测误触发，不足以授权 Mistral 修复。没有传 `fix_mistral_regex=True`，没有修改 tokenizer 或历史 token 统计。

### 计数差异核对

`p2_script_001` 的 raw assistant content 为 `2822` 字符，其中包含 think、conception 和 ARC Markup；SparkArc 真相源 `count_story_body_chars(raw, "arc")` 只解析 intro 与对白/旁白正文并计 Unicode 字母数字，结果为 `1918`，与 `length_spec.actual` 和 P2 审计一致。其 assistant target 为 `2000` tokens。该差异是统计口径差异，不是候选被改写。

### 工程回归与迁移缺口

- 修复资格报告重复 checkpoint 行；OOM 报告现在覆盖 `CUDAOutOfMemoryError` 并写资源边界。
- 新增纯函数 P3 报告回归：`benchmark/tests/test_p3_training_smoke.py`。
- 使用 `D:\APP\conda\envs\unsloth\python.exe` 执行全 benchmark 与新增测试：`29 passed in 0.19s`；没有模型加载、GPU 重复、AutoDL、数据扩容或 accepted 写入。
- 迁移前仍必须补 merged 目录独立加载/生成、adapter 与 merged 输出差异、目标 runtime 兼容性、Linux 物理显存和 tokenizer 版本对照。

## 2026-09-11：AutoDL 首启前数据与环境预检

角色：Luna（执行与客观审计）/ Astra（后续研究验收）

### 触发事件

负责人计划在 AutoDL 开机后完成 Linux 迁移资格，并希望在无人值守前把“能做什么、不能做什么”固定下来。本轮不连接 AutoDL、不下载模型、不调用 AGY、不启动正式训练，先用本地可复现材料完成训练前预检。

### 输入与行动

1. 使用 `D:\APP\conda\envs\unsloth\python.exe` 重新运行：
   `sft-data-gen/data_audit.py`，输入 P2 原始装配 JSONL 和对应 commissions，输出 `workspace/reports/preflight_data_audit_p2_20260911.jsonl`。
2. 新增 `sft-data-gen/preflight_context_audit.py`。脚本只加载本地 HF processor/tokenizer，复用 `p3_training_smoke.py` 的 `assistant_labels()` 和真实 chat template；同时审计角色序列、工具 call/result 配对、provenance 表面字段，并调用既有 `data_audit.audit_record()`。
3. 对 P2 全部 32 条样本计算完整 rendered tokens、prompt tokens、assistant target tokens、EOS 监督位置、阈值分布和确定性正文字符数；输出 JSON/Markdown 预检报告。
4. 新增 `research/autodl-first-start-package-20260911.md`，记录基础镜像、AutoDL 学术代理、数据盘缓存、Unsloth Studio 升级、M0–M4 阶段、9B/27B 边界、镜像保存门和强制停止条件。

### 已验证事实

- `data_audit.py`：P2 原始候选 **32/32 PASS**，没有因为本轮预检而改写候选或 accepted。
- 本地 Qwopus HF tokenizer 的真实 chat template 长度范围为 **5,568–14,710 tokens**；32/32 超过 2K，32/32 超过 4K，16/32 超过 8K，0/32 超过 16K。
- 32/32 样本 prompt 区域全为 `-100`，assistant target 非空，EOS 位于 assistant 监督区；角色结构、工具配对和 provenance 表面字段为 32/32 PASS。
- Transformers 仍打印 Mistral regex 通用警告；本轮没有启用 `fix_mistral_regex=True`，没有修改 tokenizer 或历史长度统计。
- 本轮没有加载模型权重、没有 GPU forward/backward、没有修改 `workspace/accepted/`、没有连接 AutoDL，也没有调用 AGY。

### 研究判断

1. 数据和模板具备进行首条 Linux 迁移资格测试的条件：M0 环境基线、M1 tokenizer/parser 预检、M2 隔离短 fixture 生命周期可以作为 AutoDL 首启顺序。
2. 当前材料**不具备直接启动小批 SFT 的条件**。P2 仍是 candidate；32 条 Oracle 仍为 `PENDING`；R2 四条 revision 还没有 Astra/人工文学终态；正式三臂所需的 `S200/HV200/HG200` 数据尚未冻结。
3. 5.5K–14.7K 是完整上下文长度，不是“正文长度”；不能把本地模板通过写成云端显存通过，也不能把 Windows WDDM 的虚拟显存统计迁移为 Linux 物理显存结论。
4. 32GB vGPU 不能默认承诺 16K/32K 训练。云端必须从 2K/4K/6K–8K 独立资格开始，按真实峰值、吞吐、多 step 稳定性和保存/恢复结果逐档推进。
5. 镜像应保存干净环境，模型、数据、缓存、checkpoint、日志放数据盘或独立存储；`/root/autodl-tmp` 不随系统镜像保存，不能被当作备份。

### 影响文件与后续动作

- 新增：`sft-data-gen/preflight_context_audit.py`。
- 新增：`sft-data-gen/workspace/reports/preflight_data_audit_p2_20260911.jsonl`。
- 新增：`sft-data-gen/workspace/reports/preflight_context_audit_p2_20260911.json` 与 `.md`。
- 新增：`research/autodl-first-start-package-20260911.md`。
- 更新：`HANDOFF.md`，记录云端启动门和停止条件。

下一步只允许在负责人启动 AutoDL 后执行 M0–M2；任何真实 GPU、网络下载、模型训练或费用消耗均须以独立 run 保存环境和日志。若 M0/M2 任一门失败，保留证据并停止该分支，不用静默截断或 CPU offload 掩盖。

## 2026-09-11：AutoDL 命令可执行性与数据分层收口

角色：Luna（执行与客观工程审计）

### 触发与修正

上一轮首启包已经给出 M0–M4，但复核时发现：M0 只记录 CUDA 版本而未实际做矩阵乘；Studio 脚本检查在基础镜像尚未安装 Studio 时会过早失败；云端路径假设 SparkPen 根目录直接包含 `benchmark`，但 P3 脚本内部仍按主仓库父目录寻找 `!spark-pen`。这些问题会让无人值守首启在“路径/命令层”失败，不能把它们误判为模型或显存失败。

本轮完成：

1. AutoDL 首启包 M0 增加 `1024×1024` CUDA FP16 矩阵乘和有限值检查；Studio 三个维护脚本改为逐项检查，未安装时明确停在 M0。
2. M1 增加 `SPARKPEN_REPO`、`data_audit.py --commissions` 和 tokenizer-only 预检的绝对路径命令；`SPARKPEN_REPO` 明确指向包含 `benchmark` 与 `sft-data-gen` 的 SparkPen 子项目根目录。
3. M2 固定调用 `p3_training_smoke.py` 的 `minimal_probe_messages()`，使用隔离 run、HF Transformers checkpoint、batch 1、rank 16、标准 PyTorch gradient checkpointing、BF16 计算、`AdamW8bit`，执行一次 probe step、adapter 保存、独立重载和 merged 序列化。未把一次工程探针描述成多步训练或文学收益。
4. 修改 `p3_training_smoke.py`：增加 `PROJECT_ROOT = Path(__file__).resolve().parents[1]`，默认数据、commission、内审计脚本和子进程 cwd 均从 SparkPen 子项目自身定位，支持云端只复制子项目。

### 正式数据分层

新增：

- `sft-data-gen/workspace/manifests/data_strata_manifest_v1_20260911.json`；
- `sft-data-gen/workspace/manifests/data_strata_manifest_v1_20260911.md`。

清单固定四类边界：

- P2 原始 candidate：32 条；硬审计 32/32，但不等于 SFT 授权；
- R2 返修 candidate：4 条，与 P2 四个 ID 重叠；返修 think/conception 是返修规划，不得与原始 teacher trace 拼接；原始 teacher provenance 为 unknown；
- 工程 fixture：内联最小 probe 1 个、P3 smoke 选样 8 条、benchmark fixture 9 个，永远不进入训练；
- 历史混合旧批：10 条，虽位于 `workspace/accepted`，但缺当前 quality/provenance 证据，单独 quarantine，当前正式 accepted 仍为 0。

### 验证证据

- 数据分层 JSON 可解析，P2/R2 数量断言通过；
- `p3_training_smoke.py` 与 `preflight_context_audit.py` 编译通过；P3 默认根目录和数据路径在本机解析正确；
- benchmark 全量回归：`29 passed in 0.18s`；
- 未连接 AutoDL、未下载模型、未调用 AGY、未跑长序列训练、未写 `accepted`。

### 下一阶段与资源选择

唯一入口是用户明确启动 AutoDL 后执行 M0 → M1 → M2，并把独立日志交 Astra 验收。验收前不生成新 AGY 数据、不扩充 P2、不启动正式 SFT/DPO/RL。资源选择保持为用户决策：默认先用已有 32GB 做资格测试；若用户明确选择 48GB，它只增加资源余量，不能跳过 M0–M2 或自动证明 27B/长上下文可训练。

## 2026-09-11：W200 v2 首轮本机试批与真实装配

### 触发与决策

本轮按已冻结的 W200 v2 方案执行首轮小试：用文学能力较强的 AGY 负责创作，Luna 只负责执行、文件边界和确定性硬审计；不让执行模型对文学风格做逐句限制，不把硬门禁通过误写成文学通过。批次覆盖两个小说项目和两个 ARC 项目，每个项目 4 条 `story_unit`，共 16 条。该决策覆盖了旧的“先上云再做一切”的顺序：先在本机完成可复现的合成、装配和 tokenizer 资格证据，再决定文学验收和后续资源。

### 执行器改进

`run-agy-data-gen.ps1` 增加了引用文件清单与快照、动态最小长度、候选目录必须全新、越界文件禁止、委任文件存在性检查、AGY 退出码和 `result.status=SUCCESS`/模型锁定检查，以及运行 manifest、候选快照和硬审计报告。自动返工只允许反馈确定性审计错误，不把文学评语传给 AGY。对应 Pester 为 `3 passed, 0 failed`。

### 真实生成结果

固定入口为 `sparkpen-literary-author-v2`，固定模型为 `gemini-3.7-flash-high`（`effort=high`）。4 个项目均独立运行且返回 `SUCCESS`：

| 项目 | 模式 | 4 条实测正文字符 | 原稿硬审计 |
|---|---|---:|---:|
| `w200_v2_daily_rel_001` | novel | `1479, 2291, 3467, 446` | 4/4 |
| `w200_v2_fantasy_002` | novel | `1741, 2445, 3225, 712` | 4/4 |
| `w200_v2_comedy_003` | script | `1750, 2437, 3316, 1169` | 4/4 |
| `w200_v2_profession_004` | script | `2053, 2710, 3521, 1626` | 4/4 |

喜剧 `u02` 首次确定性审计发现生产元词 `原稿`，AGY 只做了定向替换为“老台本/旧台本”，没有文学重写；修订后 4/4 通过。该事件被保留为“审计能拦截、返工边界可控”的正面工程证据，不被解释成文学质量改进。

### 装配事实

新增 `sft-data-gen/assemble_w200_v2.py`。装配器读取真实项目种子文件（世界观、角色 JSON、大纲、梗概、节拍表和 story tags），调用 `benchmark.sparkbench.prompts.build_messages` 生成当前 system/user 上下文，把候选 assistant 原稿逐字接入；正文长度调用 SparkArc `count_story_body_chars` 实测，哈希由脚本计算。输出为 `sparkpen-sft-2`，16 条 JSONL，位于 `workspace/assembled/`，没有写 `accepted/`。

装配时出现并修复了两个接口级问题：第一次调用遗漏了 `build_messages` 顶层 `guidance`；首次 provenance 预检发现 `source_id` 为空。修复后 `source_id` 使用 `synthetic:<sample_id>`，但 AGY 适配器没有暴露可核验的原始 teacher request/response，因此两者继续显式记录为 `unknown`。这两项修复只改变装配元数据和调用映射，不改变任何候选正文。

`data_audit.py --commissions --allow-over-target` 最终 **16/16 PASS**：实际字符与 `length_spec.actual` 一致，目标仍来自生成前冻结的 commission；格式、唯一 conception、ARC/小说解析、括号动作和长度窗口通过。所有记录仍为 `candidate_not_accepted`，文学评分为空，人工评审为 false。

### tokenizer 结果与新认识

使用 `D:\APP\conda\envs\unsloth\python.exe` 和本地 `D:\unsloth-workspace\models\qwopus-v3`，只加载 tokenizer/processor，复用真实 `apply_chat_template`、assistant-only mask 和 EOS 检查，没有加载权重、GPU 训练或截断。

- 16 条完整序列为 `3845–7595` tokens，总计 `93834`；prompt 为 `60799`，assistant target 为 `33035`，正文实测总计 `34388` 字符。
- 16/16 超过 2K，15/16 超过 4K，0/16 超过 8K；16/16 prompt 区域全为 `-100`，assistant target 非空，EOS 均在监督区，解析器侧无静默截断。
- 小说 8 条 assistant target 总计 `14143`，ARC 8 条总计 `18892`；详细项目、模式和 concise/expanded 桶聚合写入 `w200_v2_20260911_token_summary.json/.md`。
- 加载时继续出现 Transformers 的 Mistral regex 通用警告。本轮未启用 `fix_mistral_regex=True`，没有改 tokenizer，也没有把不同 tokenizer 行为混入统计；未来修复必须单开对照 run。

### 阶段性结论与下一道门

本批证明了“真实上下文渲染 → AGY 原稿 → 确定性装配 → 机器硬审计 → chat template token 统计”这条工程链路可在本机完整运行；没有证明文学质量、Oracle 语义、连续性、训练收益或 RL 价值。当前正式 accepted 仍为 0。

下一步由 Astra/负责人进行隐藏来源文学盲评与 Oracle 语义核验。若该门未通过，保留候选和证据，按错误桶决定新 revision；不得直接复制到 accepted。若通过，也必须先冻结可接受子集和 token 配平，再进行 Linux/云端长度资格和正式 SFT；DPO/RL 仍不因本批通过而自动启动。
## 2026-09-11：W200 v2 首16条文学审阅与输入协议纠偏

主代理全文审阅16条候选并核对四份种子/Oracle。初审暂列9条可用候选、7条需返修，低于12/16扩批门，因此不扩大生产、不写accepted、不启动AutoDL。发现装配器把完整Oracle（含must_not_assert、knowledge_boundary等评测字段）注入模型用户消息，并把种子style_profile当作运行风格档案；这会造成训练输入分布偏移，不能视为真实Scriptwriter上下文。已修正`assemble_w200_v2.py`：指导只保留当前任务字段，style_profile恢复真实空态，由运行时代码fallback；Oracle仍保留在记录中供审计。另发现`raw_candidate_audit.py`把“原稿”作为全篇禁词，误伤合法戏剧对白，已移除该词。协议修正后的16条重新装配通过，硬审计16/16，仍保持candidate_not_accepted。下一步优先生成一批协议修正后的独立候选验证流程，不救旧7条、不机械扩到200；继续由Astra审阅，Luna只做确定性核验。

## 2026-09-11：W200 v3 独立试批启动前收口

角色：Luna（执行与确定性审计）；AGY（唯一文学作者）；Astra（批末文学验收）

### 触发与范围

R1 复核决定 W200 v2 首 16 条中暂列 9 条可用、7 条需返修，未达到 12/16 扩批门；正式 accepted 仍为 0。仅授权一批独立 W200 v3：四个由 AGY 全新原创的项目，两个小说、两个 ARC，每项目 4 个独立 `story_unit`，目标为 1800/2600/3600 与一个 600/800/1200/1600 控制单元，总候选 16 条，不能复用 v2 项目、旧稿或旧评语。

### 已验证的工程状态

- `assemble_w200_v2.py` 已调用真实 SparkArc 公共上下文构建器；Oracle 保留在记录元数据，不进入作者消息；作者输入和训练装配均来自冻结 Scriptwriter 输入。
- `run-agy-data-gen.ps1` 新增显式 `-AuthorEntry v2|v3`，默认仍为 v2；v3 会保存对应提示快照、入口标识和运行时边界，输入投影不复制 `seed_context.json`。
- 入口只允许 AGY 生成正文；Luna 不代拟情节、不生成 style/Muse/Critic，不执行文学关键词返修。外层最多一次确定性硬门返修，`review_flags` 不驱动返修。
- 前序工程回归为 benchmark `34 passed`、Pester `5 passed`；这些结果不等于 v3 文学质量通过。

### 执行边界与停止条件

先以完全相同的 v3 配置真实运行一个项目，确认 AGY 模型、effort、工作区投影、写入边界、原稿快照和硬审计均可用，再运行余下三个项目。所有项目的原 teacher envelope 不可见，必须记录为 `unknown`；每个项目记录 CLI 状态、耗时、重试和人工介入。出现两次相同 AGY 沙箱/权限失败时保留日志并停止，不关闭保护、不无限重试；确定性工程错误只能测试后局部修复。任何候选不得写入 `workspace/accepted/`，批末由 Astra 全读后决定下一步。

## 2026-09-11：W200 v3 四项目生产与工程终验

角色：Luna（确定性执行与证据整理）；AGY（唯一文学作者）；Astra/人工（待文学与 Oracle 终态验收）

### 已验证事实

- 四个项目的最终种子运行均为 `SUCCESS`，均生成 8 个真实协议文件；幻想项目有一次缺 `seed_index.json` 的失败尝试，职业项目有一次 `result_status=ERROR` 的失败尝试，失败证据保留。
- 四个正文运行最终均为 `SUCCESS`。喜剧和职业项目各执行一次既定确定性返修；职业项目日志记录了一次被拒绝的 `unsandboxed RunCommand`，没有关闭沙箱或请求权限绕过。
- 装配得到 16 条唯一候选；16 条 provenance 均为 `AGY:sparkpen-literary-author-v3`；批次和记录的 `accepted_written` 均为 false，正式 accepted 仍为 0。
- 冻结作者输入不含 `oracle`/`seed_context` 字段或 Oracle 实例。每行的 `builder_trace.limitations` 有审计说明“oracle 不进入 author_input”，这是字面说明，不是实例泄漏。
- 外层候选硬门最终 16/16；严格 `data_audit.py` 13/16。3 条失败均为 `parenthetical_action`，命中内容是 ARC 中的技术/规格括号。未改原稿，未放宽 validator，唯一 AGY 返修轮已耗尽。
- tokenizer 预检完整序列 `8264–11722`，16/16 超过 8K、0 条超过 16K；prompt mask、assistant target、EOS 和解析截断检查 16/16 通过。总状态因上述 3 条严格正文失败而为 `FAIL`。
- `D:\APP\conda\envs\llm\python.exe -m pytest benchmark/tests -q` 为 `38 passed`；Pester 为 `5 passed, 0 failed`。`unsloth` 环境的 2 项失败由缺 `fastapi` 导致，换用已有 `llm` 开发环境后全绿，未安装依赖。

### 研究判断与影响

本批只提供“真实上下文投影 → AGY 原稿 → 确定性装配 → 严格审计 → tokenizer 预检”的工程证据。它没有提供文学质量、Oracle 语义、跨单元连续性或训练收益证据；严格审计的 3 条失败不能通过技术括号的内容直觉自动放行。最终报告为 `sft-data-gen/workspace/reports/w200_v3_20260911_final.md`，正式训练数据和训练路线保持冻结。

### 后续待负责人判断

- 是否把技术/规格括号从 `parenthetical_action` 中拆为单独语义类别，或要求新的 AGY 候选；
- 16 条中哪些样本通过隐藏来源文学盲评与 Oracle 语义核验；
- 是否按可接受子集重新做 token 配平、项目隔离和训练前长度资格。

## 2026-09-11：Astra 拒绝 v3 扩批，转入有限调度归因

角色：Astra（全文文学验收与研究决策），Luna（配额、来源和括号事实核验）。

本节点输入为v3全部16条原稿、四项目种子、作者提示、实际运行提示及Luna只读终验。Astra已知作者和版本，属于知源诊断而非盲评。至少daily u02/u03、fantasy u02/u03的固定限知越界和profession u04的40/38毫米“分毫不差”构成五条重大缺陷，合格数上界11/16，未达12/16预注册门。其余没有全部宣判失败，也没有自动accepted。正式accepted仍0，200扩产和AutoDL继续不放行。

重要学习：工程通过与文学通过必须分开。真实公共上下文构建器、冻结同源输入和token检查解决了装配可信性，不能消除教师在正文中违背视角或内部事实的风险。只有冻结输入文件相同，也不能证明AGY的完整原始消息信封与训练完全一致；该信封仍unknown。喜剧唯一修订有扩篇幅，不能称完全没有正文变化；职业重试才产出首个有效稿。

种子大纲本身预设了详细专业论证和彻底和解等结论，问题不是简单给正文再加一句“提高文学质量”就能解决。当前作者提示并未指定那些专业参数；不能把所有限制归因于Luna，也不能凭本批判定AGY通用文学能力不足。下一步仅授权四条单会话单commission诊断，保持文学提示和完整项目上下文，检验调度粒度是否值得继续研究；这与旧批次的比较有历史和重试混杂，只能作可行性诊断。

配额错误在冻结生成器按模式固定控制目标，而非正文计数器；未来代码修复，旧样本保留600/1200真实目标，不事后改成800/1600。主项目禁止括号动作，合成规范禁止所有括号解释，两者不是同一语义；当前审计失败保留，但不得把这种检测直接当精准文学/RL动作奖励。

影响文件：`review_decision.md`、`sft-data-gen/workspace/reports/w200_v3_astra_review_20260911.md`，后续配额代码与测试。诊断限4条、最多一次确定性修订；至少3/4没有重大缺陷且无新增协议失败才考虑独立确认，否则结束该调度假设的重复尝试，回到种子/教师归因。不开云、不下载模型、不改主项目、不覆盖历史证据。

### 同日后续：单委任诊断没有获得扩批资格

Luna完成4条单ID隔离运行，报告外层3/4通过；Astra全文审阅后未放行。幻想的think/conception缺失在唯一修订后仍存在，原限知越界也未解决；日常篇幅+33.23%却raw PASS，须补严格审计归因。AGY累计usage不能替代训练样本token预检，已要求执行者补证。职业稿原先的内部数值矛盾未复现，且42mm可追溯到种子节拍表；这是局部改善，不足以推出整体调度或训练收益。

本轮再次说明审阅者也需核对来源，不能把旧稿事实当真相，不能把喜剧人物故意胡说当作者科普，不能把职业“返修”当数据生产污染。单ID工程隔离可保留，文学有效性另评。不再重复该调度实验；当前只继续审计和输入负担取证，后续生成需Astra新决策。报告：`sft-data-gen/workspace/reports/w200_v3_single_commission_astra_review_20260911.md`。

### 同日补证：任务包与评判口径的工程风险

执行记录显示部分会话反复读取约54KB的agents与约69KB的production-guide，幻想却未观察到这两份文件读取，且唯一修订因命令权限失败根本没有写入。这证明交付失败包含流程问题，不能全归于文学能力。token预检中无think候选的模板换行分词导致前缀不匹配；保留拒绝，不用假mask掩盖。ARC重复率含结构标签，不能解释成正文注水。

Astra纠正执行报告：职业单委任已明确授权保持1200目标，不能套未来1600配额追溯拒收；严格结果按实际委任仍3/4。daily的+33.23%在allow_over_target实现下通过，只是当前入口行为，不说明双向长度控制合格。授权离线构建复用真实训练system/user的专有作者输入包，减少主动发送无关流程手册，保持完整context、文学自由与历史证据；不立即生成、不改模型或正式数据标准。新入口完成后须Astra验收再作下一实验决定。

### 同日研究转折：不要把思考信封误认成作品协议

Astra核对新输入包发现，真实system只有conception要求且明确内部推理留内部，旧数据门却强制非空think。Context7与上游源码确认ms-swift的Qwen3.5例子支持非思考前缀及空思考损失屏蔽，因此不能把本地空think token前缀断言失败解释成模型必需教师思维链。人工补写think也不是教师原生推理。资料与边界已保存在 `research/thinking-envelope-vs-story-protocol-20260911.md`。

仅授权Luna离线检查三种输入的模板/监督区，修复新入口错误说明与重复读取引导，暂不改变正式数据门、训练函数、推理模式或开始生成。该节点将作品协议与模型模板分开，避免错误门禁驱动长期返工；尚未证明取消人工think监督会改善文学或保留推理能力。

### 同日模板决策：独立验证成品监督，不改旧路径

本地fixture证明Qwopus模板不读取enable_thinking，官方关闭思考参数不能直接使用。Astra授权默认关闭的final_only_v1离线配方：保留模型原模板，屏蔽空思考块及所有输入，只监督真实conception/正文/EOS；用完整渲染的一次分词offset核对边界，禁止最长公共前缀猜测和静默丢token。旧样本、旧validator默认与旧训练保持不动；配置由实验指定，不能候选自报免检。Luna先做测试和真实上下文短fixture，Astra验收后才可能允许两条新生成，不开云。该方案不等于已验证推理能力保持，也不证明文学增益。

### 同日两稿验收：工程可行与文学不通过同时成立

final_only_v1完成离线资格后，授权daily/comedy各一条真实生成。daily完整工程闭环通过，但固定限知越界在正文私人回忆段再次出现；comedy超目标38.77%，外层单向允许超长不代表可控长度合格，且标题先于conception触发新label位置限制。真实ARC示例标题在前与system起始要求存在张力，需作为协议差异处理，不让文学作者为未经澄清的格式假设反复返工。两条均非accepted，没有训练，不声称监督配方文学收益。

Astra全文记录见`workspace/reports/w200_final_only_two_sample_astra_review_20260911.md`。停止重复同一失败种子；后续转向种子内容负担的审核，保留真实格式，避免预定每句对白、精密论证与彻底和解等表现结论。Luna只补工程证据，不负责改写故事。

## 2026-09-11：单委任专有输入投影离线验收

角色：Luna（确定性执行与证据整理）；AGY 未启动；Astra/负责人待判断后续实验。

### 触发与输入

依据上一条授权，使用 `-PrepareOnly -SpecializedInputProjection` 为四条既有单委任诊断准备可审阅输入包：`w200_v3_daily_rel_001_u02`、`w200_v3_fantasy_002_u03`、`w200_v3_comedy_003_u02`、`w200_v3_profession_004_u04`。输入来源为各自旧 runner 的冻结 `scriptwriter_inputs.jsonl` 与原 commission manifest；没有启动 AGY、模型、训练或云端资源。

### 已验证事实

- 四个 run manifest 均为 `decision=prepared_only`、AGY 回合数为 0，候选目录为空；每包严格包含一条 commission 和一条冻结 `author_input`。
- `author_input` 与旧 runner 冻结输入逐对象一致；`messages` 与 `benchmark.sparkbench.prompts.build_messages` 逐字一致。输入视图未包含 `agents.md`、`production-guide.md`、Oracle、评审、旧稿、装配结果或原始 `commission.filtered.jsonl`。
- 实际旧诊断目标保持为 daily `2600`、fantasy `3600`、comedy `2600`、profession `1200`。profession `1600` 仅记录为未来配额反事实，不回写旧 commission 或候选。
- 按未修改的 `duplicate_paragraph_ratio`，comedy 为 171 段、57 次额外重复、`57/171=0.333333...`；结构标记总出现 62 次，去除纯结构标记后为 `0.0`。
- Pester 回归为 `10 passed, 0 failed`；`benchmark/tests` 全量回归为 `49 passed`。

### 影响文件与边界

影响文件：`sft-data-gen/specialized_input_projection.py`、`sft-data-gen/run-agy-data-gen.ps1`、`sft-data-gen/tests/run-agy-data-gen.Tests.ps1`、`sft-data-gen/workspace/reports/w200_v3_single_commission_diagnostic_completion_20260911.md`。本轮只新增离线输入快照和工程证据，没有写入 `workspace/accepted`，没有修改 validator、旧候选、冻结 commission 或训练配置。

### 待判断事项与停止条件

输入包是否进入下一次文学实验、是否重新生成正文、以及未来配额 revision 均待 Astra/负责人判断。在该判断前保持四包为可复核的 candidate/diagnostic 证据，不启动 AGY、训练、DPO/SimPO、RL 或付费云资源。本记录只证明输入投影、消息装配和边界校验，不证明文学质量、Oracle 语义或训练收益。

## 2026-09-11：专有 system 协议与历史 think 门禁边界诊断

角色：Luna（确定性核验）；AGY 未启动；未来监督协议由 Astra/负责人判断。

### 触发与证据

新包验收发现 runner 隔离提示把真实专有 system 错述为 `think/conception` 协议，并要求作者重复读取仅供审计的 `author_input.json`；`commission.json` 也没有输出路径。直接检查真实 `build_messages` 产出的 novel/script system、`run-agy-data-gen.ps1`、`p3_training_smoke.py::assistant_labels` 和本地 `D:\unsloth-workspace\models\qwopus-v3` tokenizer/chat template 后完成纠偏。诊断命令与原始渲染保存在 `sft-data-gen/workspace/reports/w200_v3_specialized_protocol_think_diagnostic_20260911.md`，只读脚本为 `sft-data-gen/diagnostics/diagnose_think_template.py`。

### 已验证事实

- 真实 SparkArc 专有 system 要求 `<conception>...</conception>`，不包含 `<think>`；非空 `<think>` 是 SparkPen 历史训练监督/审计门禁，不是 SparkArc 正文格式。
- 本地 `TokenizersBackend` 的 chat template 源码不读取 `enable_thinking`，默认与 `False` 的六组 fixture 渲染完全相同。非空 think fixture 为 `28/51` tokens、前缀一致、assistant target 23、EOS 在监督区；空 think 与仅 conception fixture 均为 `28/46`、token 27 断前缀，现有 `assistant_labels` 按设计抛出 ValueError。
- runner 已改为说明真实 conception 协议、区分历史 think 门禁、以运行时边界提供输出路径，并不再要求作者重复读取 `author_input.json`。新增回归断言实际 system 包含 conception 且不包含 think。
- Pester 为 `10 passed, 0 failed`；benchmark 全量为 `49 passed`。没有修改训练函数、validator、默认入口、候选或 accepted。

### 待判断与停止条件

是否在未来专有样本中取消非空 think 监督，需另行设计并验证新的 chat template、assistant mask、EOS 和训练协议；本轮不据此放宽历史数据门禁、不重写候选、不启动真实生成或训练。
### 2026-09-11：成果优先策略转折

用户指出数据生产耗时和成本效率不理想，首要目标调整为尽快取得可归因的微调结果。研究路线改为“硬协议零容忍、文学缺陷分层”：格式不可解析、上下文泄漏、伪工具/伪回执、严重长度不足、多Story Unit及明显因果或视角崩坏才拒收；轻微术语、说教、喜剧夸张和局部节奏问题仅记录`literary_flags`。首轮不再等待所有样本达到出版级审美。

训练先做最小两臂：SparkArc专有数据，对照“专有数据+约20%授权或合成通用文学Story Unit”。固定基座、token预算、训练步数、LoRA和独立评测集，比较格式、长度、上下文事实使用与隐藏身份文学盲评；先获得方向性成果，再决定200/600扩量。通用文学不得整本裸切，统一转为“前文状态/人物状态/本段目标→一个Story Unit”。暂不进入RL/DPO或27B。没有方向一致收益先归因，不机械堆数据；有收益再扩大。该决策不降低事实性协议门禁。
# 2026-09-11 恢复执行补记：输入矛盾与阶段规则漂移

- 执行角色：Astra审阅；Luna承担模型证据核验和确定性工程；AGY承担种子事实修订。
- 触发：子任务准备度审计返回，发现种子runner成功不等于真实解析通过；另有历史200三臂门槛与当前40条成果优先方案混用。
- 已验证：daily末单元缺知情前、知情后和禁止铺垫字段；daily角色/关系与大纲对赵金锁是否知道眼疾表述不一致，世界观早期与节拍中晚期病情不一致；comedy角色档案把第一单元才发生的伪装写为既成事实，梗概与大纲必需食物道具不一致。证据为两个`workspace/seeds/w200_scope_*`种子的原文件及`w200_scope_seed_validation_20260911.md`。
- 判断：这些是作者输入一致性问题，不应靠增加正文文学约束来解决；题材套路、夸张或局部说教不在此次修订范围。
- 动作：保留原种子，各允许一次AGY独立副本修订；让真实解析成为runner成功门禁；最新小SFT资格覆盖旧200三臂先决条件。
- 边界：未生成本轮正文，未新增accepted，未证明训练收益。修订后核对差异，再决定最多8条试产；不因工具返回成功自动放行。

### 同轮补证：ARC范例与YAML冲突

直接读取`server/ARC_AI_Format.arc`发现其标题在conception前，构思描述还要求“明确写出你的思路”；而`scriptwriter.yaml/base.conception_spec`要求conception置首且只写最终结论。此前仅据YAML认为标题在前完全是作者错误的判断不完整。当前不放宽mask，也不静默修改主项目或训练system，显式选择YAML顺序作为本次配方边界。该输入歧义需进入基线错误归因，不能把由提示冲突造成的错误全算作模型能力不足。

### 同轮模型证据：think是模板协议，不是作品字段

Luna完成`qwen-thinking-template-evidence-20260911.md`，Astra直接请求官方模型API及固定revision模板复核：Qwen3.5-9B与Qwen3.8-27B都原生使用think包络，关闭thinking时generation prompt仍含空think块。3.8模板另有reasoning_effort和preserve_thinking。没有加载权重或执行真实生成，不能从静态模板证明训练质量或推理能力保持。保留本地Qwopus模板与官方模板的差异，不把官方enable_thinking行为套到Qwopus；继续显式final-only验证，作者不伪造内部思考，mask只监督最终作品与EOS。

### 同轮B0诊断审阅

Astra读完历史六份待审输出，形成`b0-six-output-diagnostic-review-20260911.md`。确认明显对白循环、物件状态断裂和停止边界偏离，也承认部分任务完成。继续当前基座的小SFT试验，但该已知来源审阅不是盲评，不产生文学通过率；新配方仍须同模板/预算/量化条件的独立配对评测。当前仅消除“必须让用户再逐篇看历史样本才能推进工程”的误解，未授权正式训练。

## 2026-09-12：离线工程通过，数据生产因AGY地区限制暂停

- 角色与工作：Luna分别实现种子真实解析与安全修订入口、显式配置委任冻结、final_only训练资格路由与显式样本选择；Astra审查并提出JSON类型漏检、预检失败仍加载权重、旧ID锁定等修正。
- 已验证：Astra用unsloth解释器独立运行final_only/P3测试30项通过，用llm解释器运行种子结构边界6项通过。Luna报告benchmark全量73项通过、15项tokenizer依赖跳过，真实tokenizer已在专用环境单独验证。不加载权重、不执行GPU训练；此前生命周期证据不能自动继承为新配方通过。
- 外部失败：daily/comedy真实修订调用都收到`FAILED_PRECONDITION: User location is not supported for the API use.`。按用户授权切换日本、美国节点后的AGY探针仍同错，原新加坡选择已恢复。日志位于`.tmp/agy-probes/`，不记录凭证。此结果不能区分账号地区、实际出口或上游策略。
- 数据事实：原种子不变，revision目录为空，未新增正文和accepted。工程通过不能包装成数据产出。
- 下一步与停止：暂停AGY并请求用户恢复可用性；恢复后做一次低成本探针，继续原修订工作包，验收后冻结最多8条试产。现阶段不开AutoDL，避免用付费GPU等待外部文学服务。

## 2026-09-12：AGY恢复后的门禁统一与批量生产

- 角色：Astra负责阶段审阅；Luna负责确定性审计和生产编排；AGY负责文学写作。
- 恢复事实：此前地区限制不再作为当前阻塞。两份独立修订种子进入8条正文试产，原件保留。既有阶段审计严格通过6/8：一条超长32%，一条conception位置错误。机器通过不是文学accepted，不能宣称已取得训练收益。
- 工程转折：外层宽松检查曾给出8/8，与训练配方不一致。现由final_only_labels中的唯一conception校验供raw/data审计复用，final_only固定双侧长度窗口，preflight显式贯穿配方。Luna交付全量80通过、17跳过及Pester13/13；Astra上一执行段在真实unsloth环境独立跑45项通过。
- 文学抽查：发现部分限知视角越界等具体问题。轻微修饰、节奏和审美分歧只记flags，不再要求出版级逐篇审批。抽查已知来源，不是盲评。
- 已授权执行包：4条各最多一次独立修订；新增8个train项目、每项目4个单元，共32候选。普通失败隔离继续，批末汇报，未授权自动accepted、训练或开云。恢复上下文后实际查询子代理仍在运行，并已重申不因路线讨论暂停。
- 影响：统一门禁相关Python文件与顶部review_decision的生产授权；本日志只补记事实，不扩大生产量。若系统性协议错误、数据污染或AGY持续外部故障才中止相应流程。

## 2026-09-12：授权原文作为文学底座的路线讨论

- 触发：用户提出用已授权作品反构上下文并适配格式，减少从零合成的逻辑错误和返工。
- 研究判断：优先试验保留小说原文、反构真实上下文；小说转ARC属于合成改编，不能继承真人原文的质量标签。工具回执必须真实执行，章节知情状态与未来计划不能混淆。
- 证据与边界：本轮检索确认指令反向生成方法有公开资料，但未重新核验论文实验数值；尚无授权素材清单和SparkPen来源对照结果。详细来源、风险及8–12单元候选试批见`human-grounded-production-followup-20260912.md`。
- 后续：当前纯合成批次继续，不立即切换主线；待素材与许可就绪后再决定启动来源试验。用有效产出效率与训练后的独立评测判断是否扩大，而不是仅凭原文出自真人自动判优。

## 2026-09-12：首次生产效率复盘

- 触发：用户要求从委派与迭代历史总结最大时间消耗及下次改进方式。
- 角色与证据：Astra核对HANDOFF、review_decision、学习日志、v2审阅与单委任诊断完整报告。没有统一全程计时，不报告虚构占比。
- 判断：主要可避免循环来自真实输入、作者交付、审计与训练mask契约对齐过晚；其次是研究门过细、整批阻塞、作者反复读取工程大手册和未成功写入的修订。种子矛盾、外部服务限制与Windows分页是另外的明确成本来源，不能一概归因为文学模型弱。
- 责任与改进：研究负责人承担过度阶段化的决策成本。下次先2–4条贯穿全接口，再批产、批末抽查、小SFT；普通失败隔离，系统性错误才停批。详细证据和可复用启动顺序见`production-efficiency-retrospective-20260912.md`。
- 边界：本次只做复盘，不改当前运行配方，不承诺无人值守稳定性或训练收益。生产子代理继续，回答后主代理阻塞等待其阶段结果。

## 2026-09-12：网络中断恢复及32条批末收尾

- 触发：用户报告子代理运行至最后项目时网络中断。恢复时live agents只剩主代理，重新明确委派gpt-5.6-luna/max接续同批，不重复生产已完成项目。
- 已交付：最后script_scifi_008_u04落盘1176/1200；32条最终选稿raw/data/template检查通过，完整序列8114–13434 tokens。accepted仍0，未训练、未上云。实际8K阈值为8192，不是8000。
- 审计修正：32/32不是首次或一次修订内产率。historical007_u01存在2次generation和2次repair，mystery001_u02/u04也须跨run计数；scope四条修订只有三条实际完成，一条no-op。保留失败证据，不把runner成功等同文件变化。
- Astra读完八项目分层样本及两条补充，发现限知越界、明确算术错误和技术因果解释未闭合；技术题材与术语本身不拒收，专业未经核实的项仅标风险。记录见`w200-batch-literary-review-20260912.md`，不是盲评或全批通过率。
- 决策：保留整批工程成果，异常单条挂起，不重写整批；继续核对输入来源和可用子集。B0继续当前基座的小SFT决策早已完成，不重新要求用户审B0。length_smoke与训练项目无ID交集，但尚缺拟用于正式比较的冻结评测安排。

## 2026-09-13：W200 预启动冻结 v2 排除局部空间自洽性问题

- 执行角色：Luna（确定性冻结、审计和 tokenizer/context 预检）；排除理由来自 Astra 批末文学诊断。
- 触发与证据：`research/w200-batch-literary-review-20260912.md:20` 明确记录 `w200_train_script_profession_005_u01` 同时写板厚 30mm、缺陷深度 28.2mm，却称信号位于截面“正中央”；该局部空间表述不自洽，测深参考面仍待核。
- 已验证：在保留 v1 的同一预启动目录中生成独立 v2；候选由 28 条变为 27 条，新增唯一排除代码为 `spatial_self_inconsistency`。v1 未覆盖，正文和 assembled 来源未改写，未写入 `workspace/accepted/`。
- 工程结果：v2 `data_audit.py` 为 27/27 PASS；真实 `qwopus-v3` tokenizer/context 预检为 27/27 PASS，prompt 全 mask、assistant target 非空、EOS 受监督、无 parser 截断均通过。5 个原有带旗标样本全部保留，duplicate paragraph ratio 仍仅为诊断旗标，不作文学判分。
- 影响文件：`.tmp/w200-v3-prelaunch-20260913/` 下全部 v2 candidate、commissions、data audit、decisions、preflight、manifest 和中文审计报告；复现脚本为 `sft-data-gen/freeze_w200_prelaunch_v2.py`。
- 边界与后续：v2 仍为 `candidate_frozen_not_accepted`，不代表文学 accepted 或正式训练授权；独立 `dev/blind` 评测和负责人后续放行仍未替代。未启动 AutoDL、未加载权重、未训练。

## 2026-09-13：AutoDL 连续执行入口达到开机资格

- 执行角色：Luna 完成确定性实现；Astra 负责入口审阅与阶段放行判断。
- 触发：用户要求在付费云实例开机后直接连续完成基线、首轮 SFT、保存/重载/合并和评测，避免云端等待数据或现场修脚本。
- 已验证：`autodl/run_once.sh` 已切换到 W200 v2 的 27 条冻结候选，启动前逐项校验 manifest 状态、候选/委任/审计/决策/预检哈希和行数；独立评测固定为 8 条 dev + 8 条 blind，合并后不可变保存。formal runner 固定 `final_only_v1`、INT8 LoRA、batch 1、标准 gradient checkpointing、无 CPU/smart offload、16,384 context、2 epoch/56 steps、每 28 steps checkpoint，并在同一模型生命周期内生成 baseline 与 SFT 原始结果。
- 关键修正：移除预启动 HTTP endpoint 依赖；硬 validator 失败作为实验结果而非训练中止条件；评测生成按首个 EOS 截止、跳过特殊 token并记录有效 context 上限；训练后自动执行确定性离线比较和匿名成对盲评包。
- 证据：本机真实 HF checkpoint prelaunch `READY`（27 条数据审计 PASS、16 条评测隔离 PASS）；不依赖 SparkArc 服务的核心测试 `71 passed`；bash 语法、Python 编译、入口 dry-run 和 v2 冻结门禁均通过。未加载权重、未训练、未连接 AutoDL。
- 研究判断：当前已达到“可以开机执行”的工程资格，但 v2 仍不是文学 accepted，训练收益和主观质量必须由运行后 `comparison.json` 与匿名盲评决定；不得因机器门通过预先宣称 SparkPen 有效。
- 后续动作与停止条件：用户把 HF checkpoint 和 v2 冻结文件放到 AutoDL 数据盘后，先执行 `bash autodl/run_once.sh --dry-run`，看到 `v2 冻结门禁 PASS`、`27 train / 16 eval`、`56 steps` 才执行 `--execute`。M0 硬件/依赖/首 batch、SFT 非有限值/OOM、保存重载合并失败或输入哈希漂移时立即停止并保留 run；硬格式失败和文学盲评分歧不在云端现场改数据。

## 2026-09-14：首轮云端探索性 SFT 完成及评测成本边界

- 执行角色：Astra 负责资源与评测决策，正式 runner 执行确定性训练。
- 触发事件：用户授权在 AutoDL 32 GiB vGPU 上运行首轮 27 条候选，并要求按真实
  显存与计费效率重新划分本地/云端职责。
- 输入与证据：训练报告和两个 adapter 已下载到
  `D:\unsloth-workspace\runs\autodl-20260914-train-only-b1\`；最终 adapter
  SHA256 为 `3a4df738a1af93186e7455a419c1074b225810244757cd6d239a3123938fd774`，
  step-28 adapter SHA256 为
  `8bd7624ef2412b7f951088e448ffa274572a3446acd6ff7da822384647b5d585`，
  均与远端逐字一致。
- 已验证事实：单张云端 GPU 为 `NVIDIA GeForce RTX 4080 SUPER`，物理显存
  32,760 MiB。batch 1、16,384 context 的训练完成 56/56 steps；训练本体
  543.93 秒、558,972 tokens、1,027.65 tokens/s，单批全程最大
  `peak_allocated=27,288,907,776` bytes（25.415 GiB），
  `peak_reserved=32,933,675,008` bytes（30.672 GiB）。adapter reload 为 PASS，
  耗时 102.43 秒；merge 为 PASS，耗时 125.08 秒；完整 runner 为 881.25 秒。
- 产物体积：单个 `adapter_model.safetensors` 为 173,188,512 bytes（约
  165.2 MiB），连 tokenizer 与配置约 185 MiB。两个 checkpoint 和报告本次约
  370 MiB，实际 SCP 用时约 21 秒。仅为推理或本地合并时不需要下载约
  10–12 GiB 的 merged；继续训练时才另取约 84.5 MiB 的 optimizer state。
- 评测成本判断：当前冻结 dev prompt 为 11,734–20,341 tokens，blind prompt
  为 15,586–23,388 tokens，每题另允许最多 6,144 个生成 token。此前错误复用
  16K 上限的云端 baseline 在第三题前失败，前两题已累计约 23 分钟；因此不能
  预设当前 Transformers + BitsAndBytes INT8 的 8 题完整评测低于 10 分钟。
- 决策：baseline 使用本地同模型、同模板、同解码配置完整生成一次并冻结；不在
  每次云训练前重复。下一次云训练结束后，先以共享权重 batch 2 运行最终
  checkpoint 的 8 题 dev，并记录模型加载显存、单请求/整轮峰值、wall time 与
  tokens/s。若该轮不超过 10 分钟，允许继续在云端评测候选；超过阈值则只下载
  adapter，关闭云端并转本地。两个独立 Python 进程会重复模型权重，不作为所谓
  “双线程”方案。`test_blind` 不用于 checkpoint 选择。
- 工程影响：`formal_sft_runner.py` 已补充训练峰值对应 batch，以及单请求生成的
  allocated/reserved 峰值记录。batch 2 的独立 checkpoint 评测入口仍需在下次
  开云前完成和本地 dry-run，不在本轮已关机实例上临时调试。
- 停止与后续：两个 adapter 与报告下载并校验后执行 `shutdown -h now`，SSH 已
  关闭；平台计费状态以 AutoDL 控制台为准。当前不启动云端或本地长生成，先完成
  评测入口、基线冻结与本地可复现准备。

## 2026-09-14：从零到首次上云阶段复盘

角色：Astra 负责研究方向、文学质量与阶段门；Luna 负责确定性工程、审计和长时间
执行；AGY 负责文学种子与正文创作；用户负责资源授权和产品目标。

### 阶段目标与最终落点

本阶段始于 2026-08-22。最初问题并不是“能否让 loss 下降”，而是要把一个通用
9B 基座变成 SparkArc Scriptwriter harness 的专属模型层：一次只生成一个
`story_unit`，能消费真实项目上下文，遵守小说/ARC 格式，理解目标篇幅，并在工具
模式下正确建章、保存和返回真实回执。文学能力、协议遵循和长度控制是并列目标，
但必须用不同证据判定，不能用格式通过替代文学质量，也不能用单个漂亮样本替代
训练收益。

截至本记录，本阶段已经完成首轮 27 条探索性 INT8 LoRA SFT 和 adapter 重载，
证明“数据能够进入训练、32 GiB 单卡能够完成训练生命周期、adapter 能够独立恢复”。
当时报告为 PASS 的 INT8 基座 merge 后续被证实是伪整模，不能作为部署证据；冻结
dev 的三臂对照也只证明协议学习阳性，未证明完整性、长度和文学质量收益。因此
**尚不能声称 SparkPen 已经有效**。这一边界是本阶段最重要的科研纪律。

### 关键路径与转折

1. **先定义产品单元，而不是先找数据。** 完整小说/剧本被明确拆成项目、
   `story_group` 和 `story_unit`；训练答案只对应一个单元。由此否定“一次输出整本”
   和“把整部长篇直接切块 SFT”的早期直觉。
2. **从量化名词争论转向真实生命周期。** Q4/Q8/FP8 的讨论最终落到可测配方：
   9B 使用 HF Transformers + BitsAndBytes INT8 基座、BF16 计算、LoRA；GGUF Q8/Q4
   留作部署。通过前向、反向、参数更新、保存、独立重载和合并逐项实测，取代仅按
   权重位宽估算显存。
3. **从手写相似 prompt 转向真实 harness 真相源。** Scriptwriter 的 system/user、
   项目上下文、PreWrite、工具 reference、`tool_rules`、解析器、正文计数和 StoryMemory
   被纳入同一协议。由真实构建器渲染训练输入，机器装配保存回执，文学 Agent 不再
   伪造运行态字段。
4. **从“作者自报质量”转向四段式数据生产。** 建立“委任/oracle → 文学创作 →
   机器装配 → 零信任审计”。`actual`、validator、回执、provenance 和 judge 结果
   不允许由作者模型填写。硬门通过只产生候选，不自动产生 `accepted`。
5. **从短中长平均分配转向中长单元主线。** 结合 B0 和长输出研究，把
   1,800–4,000 可见正文字符作为当前常规章节探索区间；600/800 只保留为停止能力
   护栏。长度奖励必须与重复、格式和事实边界联动，避免靠注水拿分。
6. **从逐篇出版级审查转向分层质量门。** 格式不可解析、严重欠写、多单元、明显
   因果/视角崩坏才拒收；轻微措辞和节奏问题记录为 flag。Astra 只在抽样和关键门
   介入，Luna 不用细碎文学配额限制 AGY 的创作。
7. **从大批量承诺回到最小可归因实验。** 原计划的 200/600/1,200 学习曲线没有被
   当成立即配额。先用 27 条冻结候选取得一个可加载 checkpoint，再用独立 dev 判断
   是否值得扩量；没有方向一致收益时先归因，不继续堆数据或进入 RL。
8. **从云端全包转向本地/云端职责分离。** 本地完成数据生产、审计、冻结、baseline
   和入口调试；付费 32 GiB 云端只做本地无法高效完成的训练，并在产物落盘后立即
   下载 adapter 和关机。此前把长 baseline 放在云端造成空耗，已明确列为反例。

### 已验证的成果

- P1 真实运行态通过：Director 与 Auto-Write 均走真实 PreWrite、建章、保存、物理
  文件和 StoryMemory，失败后的合法重试也纳入审计。
- 数据工程通过：32 条 W200 候选完成批产；基于文学/事实复核冻结 27 条训练子集，
  `data_audit` 和真实 tokenizer/context preflight 为 27/27 PASS，完整序列
  8,114–13,434 tokens，无静默截断，prompt 全 mask，assistant target 与 EOS 受监督。
- 本机资格通过：9B INT8 LoRA 的最小前向、反向、更新、adapter 保存和独立重载均有
  实测证据；历史 INT8 merge 只证明能够序列化，后续被导出门判定无效。长序列资格
  测试还暴露并区分了标准 gradient checkpointing 与 Unsloth smart gradient offload。
- 云端训练与 adapter 生命周期通过：单张 32,760 MiB GPU 完成 56 steps，训练峰值 allocated
  25.415 GiB、reserved 30.672 GiB；训练 543.93 秒，558,972 tokens，平均
  1,027.65 tokens/s；adapter reload PASS。历史 `merge_report.status=PASS` 已被证明
  仍含 BitsAndBytes INT8/UINT8 tensor，不再算作整模导出通过。
- 产物可移交：step-28 与 step-56 adapter 已下载并逐文件校验，单个完整 checkpoint
  约 185 MiB；本地已有同一 HF 基座时无需下载 10–12 GiB merged。

### 最大时间消耗与踩坑

1. **契约对齐过晚。** 作者输入、真实 system、训练 mask、审计器和运行工具规则曾
   各自成立但彼此不闭合，引发重复修订。下一项目应先用 2–4 条样本贯穿全部接口，
   再扩批。
2. **把机器硬门和文学门混在一起。** 逐篇高强度审美返修令吞吐趋近于零，也让
   执行 Agent 可能过度限制文学 Agent。下一项目必须先批量硬审计，再隐藏来源抽样
   文学评审；系统性错误停批，局部失败隔离。
3. **来源与责任记录不足。** 部分历史 `messages` 只能证明装配结果，不能证明是
   teacher 原始请求；某些修订虽成功但缺少完整 capture。下一项目从第一条开始保存
   原始委任、作者请求/响应、机器装配、哈希和拒收原因。
4. **外部文学服务不稳定。** AGY 曾受地区限制、网络中断和路径权限影响。有效做法是
   每批先做低成本探针、有限重试、单项目落盘、断点恢复；切换节点无效时请求用户，
   不让同一错误无限消耗时间。
5. **Windows 与 Linux 后端差异被低估。** 本地训练的 WDDM 共享显存、分页和可用
   kernel 与 AutoDL Linux 不同；“都为 Ada 显卡”不代表依赖可直接等价。训练资格
   与推理速度必须分别在目标环境测，不能只按零售卡型号推断。
6. **云端先跑 baseline 是资源分配错误。** 冻结 baseline 只需在模型、任务、模板、
   量化后端和解码参数不变时本地生成一次。云端应直接训练并评测新 checkpoint；
   baseline 不应在每轮付费实例重复。
7. **上下文上限和 batch 不能凭保守直觉设置。** 16K 训练上下文来自训练样本最大
   13.4K 的证据；64K 是独立评测 prompt+generation 的容量上限。二者不是同一个
   参数。batch 应通过真实峰值逐级试探，reserved 接近物理上限时停止，而不是把
   梯度累积误当成降低单样本显存的方法。

### 下一个后训练项目的最短可复用流程

1. 冻结任务单元、成功定义、不可泄漏的 dev/test 和未训练基线身份。
2. 用 2–4 条样本打通真实 prompt → teacher → 装配 → tokenizer/mask → 单步训练 →
   保存/重载 → 同题评测；任何契约漂移先在这里解决。
3. 将硬门、文学门、事实门分开：机器全量审计，研究模型抽样，人工只看盲评核心集。
4. 生产 20–40 条最小有效候选，小 SFT 先回答“方向是否可测”；没有效果先查数据
   梯度、任务覆盖和解码，不直接扩大到数百条。
5. 本地冻结数据、baseline 和云端入口；云端开机后只运行预检、训练、checkpoint
   评测、产物同步和关机，不现场设计实验。
6. SFT 在独立 dev 上饱和后才讨论 DPO/RL；奖励必须由已校准的确定性指标和独立
   质量评估组成，test blind 永不参与选 checkpoint 或补数据。

### 当前交接门

下一步只回答一个问题：同一冻结 dev、同一 HF INT8 后端、同一模板与 greedy 解码
下，最终 adapter 相比未训练基座是否在格式、目标篇幅和隐藏身份文学质量上出现
方向一致的改善。先看 dev；只有候选选择冻结后才触碰 blind。若确定性指标和文学
盲评都没有改善，本轮 27 条训练应记为有效的负结果，回到数据覆盖/监督目标归因，
而不是用更多训练或 RL 掩盖问题。

## 2026-09-14：首轮 dev 完成、GGUF 转换事故与 merge 假阳性

角色：Astra 负责实验有效性、文学诊断与阶段决策；本轮未调用 AGY，未启动 AutoDL，
冻结 blind 未读取或生成。

### 触发事件与输入证据

首轮 27 条云端 INT8 LoRA 已产生 step-28 与 step-56 adapter，需要在本地冻结 dev
上回答“是否存在可归因价值”。基座为本地 Qwopus v3 GGUF `Q8_0`，三组均使用
llama.cpp 64K context、`-ngl 99 -fa on -np 1 --jinja --reasoning-format none`，
greedy 解码与 12,288 token 上限。完整输入 hash、adapter hash、逐题数据和无效目录
见 `research/first-sft-dev-evaluation-20260914.md`。

### 已验证事实

- baseline 为 `hard_pass=3/8, complete=7/8, length_fit_30=4/8, usable=1/8,
  truncated=1/8`；总生成 26,215 tokens，416.500 秒。
- clean step-28 为 `0/8, 1/8, 0/8, 0/8, 7/8`；除第一题外均出现问号循环并
  触及 12,288 token，总生成 88,751 tokens，1,548.388 秒。
- clean final 为 `6/8, 5/8, 2/8, 2/8, 3/8`；剧本严格 ARC 为 4/4，但两题
  明显欠写、一题高重复触顶；两个小说项目中一个完整但普遍欠写，另一个两题循环。
- 默认 lazy 转换的两个 LoRA GGUF 各有 36 个 `Inf`，但 llama-server 仍能加载。
  原始 safetensors 全部有限；使用 `--no-lazy` 后 GGUF 的 22,831,104 个浮点 storage
  值全部有限。旧 `sft-final-dev`/`sft-step28-dev` 结果因此作废。
- 新增 `validate_gguf_finite.py` 在真实 clean final 上 PASS，并在真实旧 final 上稳定
  报告 36 个非有限值；单元测试覆盖有限值与 NaN/Inf。
- 已知身份的完整样本诊断没有发现方向一致的文学胜出：SFT 修复 ARC 的同时，仍出现
  尸体位置冲突、原句对白重复、信息结论先行和模板化表达。该诊断不是正式盲评。
- 现有 `merge_only` 在 INT8 基座上 merge 后，输出仍含 356 个 INT8 与 356 个 UINT8
  tensor，配置保留 bitsandbytes；llama.cpp 拒绝转换。因此历史 merge PASS 是假
  阳性，adapter 保存/重载仍有效，但普通 HF merged 证据作废。
- 本机 `flash-linear-attention==0.5.2` 可被 Transformers 发现；缺少
  `causal-conv1d` 时 Qwen3.5 仍提示完整 fast path 不可用。Windows 当前没有与
  Python 3.12/Torch 2.11 组合相匹配的已核验 wheel，不强行源码安装。

### 研究判断与动作

本轮判为“协议学习阳性、完整性/长度/文学/部署归因未通过”。不能用 `hard_pass 3→6`
包装整体成功，也不能用 loss 选择 checkpoint。step-28 淘汰；最终 checkpoint 只保留
为协议阳性诊断产物。冻结 blind、200 条扩产、DPO/RL 和 27B 继续锁定。

工程上新增四项门禁：评测汇总分离 `hard_pass/complete/length_fit_30/usable`；LoRA
转 GGUF 强制 `--no-lazy`；转换后扫描 GGUF 浮点 storage；真正 merged 导出必须以
BF16 基座加载 adapter，并拒绝量化配置、INT8/UINT8 tensor 与非有限值。Windows 与
正式 runner 手册已同步。

### 影响文件、下一动作与停止条件

影响文件：`benchmark/independent_eval/run_eval.py`、
`benchmark/independent_eval/validate_gguf_finite.py`、对应三份测试、
`sft-data-gen/p3_training_smoke.py`、`windows.md`、
`sft-data-gen/formal_sft_runner_guide.zh-CN.md`、`HANDOFF.md` 和本日志。

下一次 AutoDL 开机先做最终 HF adapter 的一好一坏短诊断，再执行 BF16 merge、整模
GGUF 转换与 finite gate；下载后在本地对 true merged GGUF 重跑同一 dev。若 HF 与
true merged 同样循环，才把故障归到训练并设计第二轮受控小 SFT；若它们正常，则修
独立 LoRA GGUF 部署链。任何一侧尚未归因前，不新增训练数据或训练步数。

### 加速依赖决策

本地已安装 `flash-linear-attention==0.5.2`，Transformers 能发现该包；但 Qwen3.5 的
完整快路径还依赖 `causal-conv1d`。当前 Windows / Python 3.12 / Torch 2.11 没有已
核验 wheel，源码编译的时间和 ABI 风险高于本地试验收益，因此不继续强装。下一次
AutoDL Linux 启动后允许在训练前安装 `flash-linear-attention==0.5.2` 与
`causal-conv1d==1.7.0`，但只通过“同一样本、同一配方”的短 A/B 决定是否保留：
同时记录 wall time、tokens/s、峰值显存、loss/梯度有限性。仅导入成功不能作为提速
证据；编译或导入失败时立即回退已验证训练路径，不能让付费实例长期消耗在依赖调试。

### 2026-09-14 开云前门禁复核发现精度开关放反

在把下一次部署归因改成可执行脚本时，逐行检查 `reload_only` 与 `merge_only` 的真实
调用，发现上一轮未完成修改把 `load_in_16bit=True` 放在了 reload，而 merge 仍沿用
默认 INT8。这意味着文档虽已写成“BF16 merge”，代码实际上仍会复现假整模；原有
测试只覆盖导出后拒绝量化残留，没有覆盖两个入口传给加载器的精度参数。

修正后，reload 明确 `load_in_16bit=False`，保持训练同源的 INT8 基座 + adapter；
merge 明确 `load_in_16bit=True`，以 BF16 基座加载同一 adapter 后再合并。新增 AST
回归锁定两个布尔参数，并把 AutoDL 完成门抽成可单测模块：只有训练报告、adapter、
merged 目录和 `merge_report.export_gate` 同时通过，且量化配置、INT8/UINT8 tensor、
非有限值均为零时，才允许报告完成。这个问题说明“检查器正确”不能替代“调用路径
确实进入检查器预期的数据精度”；后续所有精度切换都必须同时测入口参数和产物 dtype。

同时新增 `autodl/diagnose_adapter_once.sh`，把下一次付费实例的动作冻结为：两题 HF
adapter 诊断 → BF16 merge → BF16 GGUF finite gate → Q8_0 量化 → Q8 GGUF finite
gate。入口默认 dry-run，不训练、不跑 baseline、不读取 blind、不自动关机。

时间效率复核后将该入口改为条件决策树：两道 HF 哨兵中任一道在 4,096 token 上限
触顶，即判定训练产物路径已复现稳定终止问题，保存诊断后提前结束；不再无条件执行
BF16 merge、GGUF 转换和约 10GB 产物传输。只有两题均自然终止时，才支付后续部署
归因成本。该调整优先获得能改变下一步的证据，避免为了流程完整而运行不会改变决策
的昂贵步骤。

## 2026-09-14：首轮训练收益与消融资格判定

角色：Astra（证据解释与下一阶段决策）。本节点只解释已经冻结的 dev 结果，没有
重新生成、训练、读取 blind 或启动付费资源。

### 问题

首轮最终 checkpoint 相比 baseline 是否已经证明训练有效；严格 ARC 从 `0/4` 到
`4/4` 为什么能够视为协议学习；现有 step-28、step-56 和 baseline 是否已经足以
开展或宣称消融实验。

### 输入与证据

- baseline：`hard_pass=3/8`、`complete=7/8`、`length_fit_30=4/8`、`usable=1/8`、
  `truncated=1/8`。
- clean final：`hard_pass=6/8`、`complete=5/8`、`length_fit_30=2/8`、
  `usable=2/8`、`truncated=3/8`；四道剧本题严格 ARC 为 `4/4`。
- clean step-28：`usable=0/8`、`truncated=7/8`，多数输出出现问号循环。
- 三臂使用同一冻结 dev、同一 prompt 与解码配置；clean LoRA GGUF 已通过有限值门。
  尚缺 HF adapter 与 true BF16 merged Q8_0 的同题对照。

### 判断

1. **存在训练效果，但只在专有协议维度形成阳性证据。** 四道剧本题严格 ARC 从
   `0/4` 同向提升到 `4/4`，变化与训练监督中的 SparkArc ARC schema 直接对应。在
   输入、基座、后端和解码冻结且 clean 产物有限的条件下，这是比笼统 hard pass 更
   具体的协议学习信号。由于只有四题且部署路径归因尚未闭合，表述必须限定为“强阳性
   信号”，不能写成统计学充分证明。
2. **整体写作产品价值尚未通过。** 最终模型虽然修复 ARC，却同时降低自然终止率和
   长度命中率并增加截断；文学诊断也未方向一致胜出。因此不能用 `hard_pass 3→6`
   或 `usable 1→2` 宣称整体训练成功，更不能进入正式发布或 200 条扩产。
3. **当前可立即做部署路径消融。** 固定最终 adapter 和相同 dev，依次比较
   HF INT8+adapter、clean LoRA GGUF、BF16 merged、merged Q8_0。该实验隔离的是
   adapter 运行、LoRA 转换、整模 merge 和 Q8 量化路径，不重新训练。
4. **step-28 与 step-56 不是严格消融。** 它们是训练剂量不同的 checkpoint 学习
   曲线，而且表现非单调；只能用于暴露训练不稳定性，不能回答某类数据或某项监督的
   独立贡献。
5. **数据成分消融尚不具备。** 当前只有一份 27 条混合数据，没有等 token、等步数、
   等超参数的独立训练臂。不能事后把当前 checkpoint 包装成“协议/长度/文学”消融。

### 下一阶段顺序

1. 先完成部署路径消融，判断问号循环和终止退化是否存在于原始 HF adapter。
2. 若 HF adapter 与 true merged 同样失败，将问题归入训练/数据配方；若只有 LoRA
   GGUF 失败，先修转换或挂载链，不重训。
3. 只有确认属于训练问题后，才预注册第二轮小规模数据消融：至少隔离“协议监督”与
   “长度/终止监督”，并保持训练 token、步数、随机种子、基座和评测完全一致。
4. 第二轮小消融必须同时守住 ARC、完整终止、长度、重复和文学抽评；只有方向一致
   改善才允许扩到 200 条。部署归因前继续冻结 blind、扩产、DPO/RL 和 27B。

### 可复用经验

“模型学会一个显眼格式”与“模型整体更好用”是两个结论。后训练评估必须把协议、
完整性、长度、重复和文学质量分列，任何单项上升都不能覆盖其他关键指标退化。同时，
checkpoint 对比只有在单一变量受控时才叫消融；训练步数不同的两个 checkpoint 只是
学习曲线，不能替代独立数据臂。

## 2026-09-14：从“流程完整”转向“结果优先”的关键转折

角色：用户明确产品与成本优先级；Astra 负责流程审计、阶段门重构和工程验收。

### 触发事件

首轮小 SFT 已经产生协议阳性信号，但一天级数据生产、逐篇文学审阅、云端 baseline、
无条件完整评测和提前展开终局实验使时间/费用效率明显偏低。用户用“先完成 30% 级跃迁，
再做 5% 级精修”说明目标，同时明确不能把这一原则极端化为放弃质量：低成本、低耗时、
不阻塞主链的预防性校验仍应保留。

### 输入和证据

- baseline/final 的 8 题 dev 表明严格 ARC `0/4 -> 4/4`，但自然完成 `7/8 -> 5/8`、
  长度命中 `4/8 -> 2/8`、触顶 `1/8 -> 3/8`；
- lazy LoRA GGUF 曾含 36 个 `Inf`，历史 INT8 merge 含 356 INT8 与 356 UINT8 tensor；
- 首轮训练本体仅约 9 分钟，而契约返修、逐篇文学审核、重复 baseline 和转换归因消耗了
  更大比例的日历时间；
- 现有本地 16GB 环境能够运行 HF INT8 adapter 推理，BF16 merge 才需要 32GB 云端。

### 决定

1. 把门禁按决策价值分成 L0--L3。L0 数据泄漏、parser、mask/EOS、零截断、finite、
   adapter 身份、真 merge 和真实回执始终全量阻塞；不会改变当前决定的精修后置。
2. 当前先在本地跑已知循环题 1,024-token 哨兵；只有自然 EOS 才跑正对照 3,072-token
   哨兵。任一失败即停止云端部署归因，直接进入训练/数据配方修复。
3. 只有两题通过才开 AutoDL。云端核对本地决定、模型和 adapter 指纹后，用 BF16 基座
   merge，并由 llama.cpp 直接 `q8_0 --no-lazy`；不重复 baseline、不重训、不生成额外
   BF16 GGUF。
4. true merged Q8 仍先两题、再 8 题。首个候选需同时守住 ARC、自然终止、长度、
   usable 和文学快评，不能把单项协议增益包装成整体成功。
5. 暂停无目标 200/600/1,200、来源三臂、四格超参、三种子、360 对语义校准、完整
   2x2、DPO/RL 和 27B。它们保留为候选通过后的论文/发布证据。
6. 文学生产改为 AGY 批量创作、机器硬门全量、Astra 分层抽样和异常审查。单篇轻微
   审美问题不返工；跨样本系统性崩坏才停批。

### 工程落点

- 新增 `research/results-first-workflow-audit-20260914.md`；
- 重写 `execution-plan.md` 与 `workflows.md`，将当前入口收敛为结果阶梯；
- 新增 `benchmark/independent_eval/adapter_diagnostic_gate.py`、
  `diagnose_hf_adapter.ps1` 及其测试；
- 将 `autodl/diagnose_adapter_once.sh` 改为只有本地决定通过后才做云端 merge/Q8；
- 同步 `AGENTS.md`、`review_decision.md`、`sft-data-gen/agents.md`、`HANDOFF.md` 和
  AutoDL 手册。

### 可复用经验与停止条件

早期每项工作都应先问：失败会不会使本轮证据失效，或者结果会不会改变下一步？如果两者
都不会，就不应阻塞首个结果。速度优化本身也要受硬门约束；删除 mask、finite 或数据
隔离不是提效，而是在更快地产生无法使用的证据。

下一节点只运行本地 A1。A1 未得到 `PROCEED_CLOUD_MERGE` 时不启动 AutoDL；得到后才
允许 A2。冻结 blind、扩产、DPO/RL 和 27B 保持关闭。

## 2026-09-14：A1 预算假阳性纠正与 HF adapter 两题放行

角色：Astra 负责评测效度复核、Windows 长上下文诊断、代码修正和阶段放行。

### 触发事件

用户释放本机显存后执行 HF INT8 + final adapter 已知循环题。默认 SDPA 在
19,178-token prefill 申请额外 22 GiB 并 OOM；修复注意力后，首个 1,024-token run
虽然成功执行，却在连贯正文中段触顶并被门禁写成训练路径失败。

### 输入和证据

- 模型：`D:\unsloth-workspace\models\qwopus-v3`；adapter：首轮 final，tree SHA256
  `879545e1b2c315698fbd494a8f607d7bfba351c958d23127628239b244e57f6c`；
- 冻结 dev SHA256：`0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9`；
- 同题 baseline 在 llama.cpp 中自然完成需要 1,904 completion tokens；首轮训练样本的
  assistant target 分布为 947--4,752 tokens；
- 1,024-token HF 输出包含正常 thinking、唯一 conception 和正文开头，截断点位于正文
  中部，没有出现旧 clean LoRA GGUF 的问号循环；
- 有效 run：`D:\unsloth-workspace\runs\adapter-diagnostic-20260914-160749`。循环题
  prompt/completion 为 19,178/2,446，正对照为 12,556/1,125；两题均真实 EOS。

### 工程与验证

1. 新增显式 `--eval-attention-backend efficient-expanded-gqa`。它只对无显式 mask、
   CUDA、BF16/FP16、Q/K 等长且多 query heads 的 prefill 展开 KV heads，并强制
   `SDPBackend.EFFICIENT_ATTENTION`；逐 token decode 和其他调用转回原
   Transformers/Unsloth 路由。
2. 与 PyTorch math GQA 做 128-token 数值对照：`allclose=true`，最大绝对差
   0.015625、平均绝对差约 0.000218。19,178-token 等形合成张量峰值约 0.879 GiB，
   输出有限；两次真实 run 各命中 8 个 Qwen3.5 full-attention prefill。
3. 循环题真实峰值 allocated 约 14.41 GiB，生成 0.73 token/s；正对照峰值约
   13.21 GiB，生成 4.70 token/s。无 OOM、无 CPU offload、64K 配置未下调。
4. 定向无 GPU回归 `13 passed`，Python 编译、PowerShell/Bash 语法和本地
   `verify-cloud-input` 全部通过。

### 研究判断与后续动作

1,024-token STOP 被正式作废：哨兵预算也必须允许目标任务物理完成，否则只测到预算，
测不到模型终止能力。3,072-token 两题表明旧 LoRA GGUF 问号循环没有在 HF adapter
路径复现，部署转换仍是竞争解释。A2 现已放行：AutoDL 只做 BF16 真 merge、export
gate、直接 Q8_0 与 finite gate；不重训、不重跑 baseline。Q8 同步本地后先两题、再
完整 8 题 dev。只有最终 dev 未过产品价值门时才进入第二轮小 SFT。

## 2026-09-14：A2/A3 真 merge 归因完成，协议阳性但产品门拒绝

角色：Astra 负责导出事故归因、完整 dev 与文学快评验收、第二轮研究决策。

### 触发事件与证据

云端完成 BF16 merge 和直接 Q8_0 转换。首份 Q8 数值有限，却因 merged HF checkpoint
漏掉冻结基座的 15 个 `mtp.*` tensor 而无法加载。补回同一基座的 `blk.32.*` 后，最终
GGUF SHA256 为 `fd2993207551d9dae7454bdc0edab6a72fd4ee8daae83cad7a741996a34c78a1`，
共 442 tensors、33 blocks，integrity v2 与 llama.cpp build 10566 加载均 PASS。

完整 dev 结果：hard pass `6/8`、ARC `2/4`、小说格式 `4/4`、自然完成 `7/8`、触顶
`1/8`、长度命中 `4/8`、usable `2/8`。baseline 对应为 hard pass `3/8`、ARC `0/4`、
小说格式 `3/4`、长度命中 `4/8`、触顶 `1/8`。四对分层隐藏身份快评为 SFT 2 胜、2 负。

### 已验证事实与工程变化

1. 27 条小 SFT 已经产生可归因的 SparkArc 协议收益，但长度没有净提升，ARC 和 usable
   未过产品价值门，文学也没有方向一致的净变化。
2. 仅扫描 NaN/Inf 不能证明 GGUF 可部署。Qwen3.5 的 MTP 可能不在 Transformers 主模型
   state dict 中，却是 llama.cpp 按元数据加载时的必需张量。
3. `p3_training_smoke.py` 已在 BF16 merge 后保留冻结 MTP；GGUF 门升级为 integrity v2；
   云端入口增加真实 `llama-server /health` 加载烟雾测试。
4. 比较器已能直接读取 `run_eval` 目录，从 `raw/*.json` 取完整正文，避免误把只含摘要的
   `results.jsonl` 当成文学比较输入。

### 算力与后续决定

首轮训练峰值 allocated/reserved 为 `25.415/30.672 GiB`，32GB vGPU、16K、batch 1、
无 CPU offload 已完整完成。因此当前 9B 不扩容，B1/B2/B3 在本地完成前保持 AutoDL
关机。未来 27B INT8/FP8 LoRA 的最低申请档为 48GB，较长上下文实际优先 64GB；这不是
当前支出。

下一轮只改变数据主变量：新增 24--48 条“长度/停止稳定性（含复读）”定向样本并保留
协议 replay。首轮 1,200/1,800/2,600/3,600 分布已均衡，不能用“缺长样本”解释失败；
也不通过多训原 27 条、改学习率/rank 或进入 DPO/RL 同时下注。
## 2026-09-15：拒绝“只训长再截短”，冻结 B1 条件响应路线

角色：Astra 负责论文核对、本地数据复算和研究决策；Luna 独立检索并提供原始证据，不
替 Astra 签署决定。

### 触发事件

用户提出：如果 9B 自回归模型在原理上很难把开放式文学正文控制到指定区间，是否应删除
中间长度档，只训练尽可能长的正文，并在推理时统一截短。该假设会直接改变 B1 数据分布、
评测定义和后续 DPO/RL 奖励，因此在启动付费 AutoDL 前触发研究门。

### 输入和证据

- 核对 LongWriter、LIFEBench、LIFT-DPO、Hansel、Precise Length Control、CAPEL、
  LongWriter-Zero 与 Writing-RL；原始 PDF/文本保存在
  `research/raw/length-control-20260915/`。
- 论文共同表明：朴素提示的精确计数较弱，但长度并非不可训练；长输出 SFT 可提高上限，
  显式约束、偏好增强、位置/倒计时信号可提高控制。有效方法普遍区分约束类型并避免突然
  截断，且长输出优化存在复读、模板化和长度偏好投机风险。
- 复算 B1 冻结 32 条：四档实际均值 `1228/1847.5/2753.7/3770.7`，目标/实际 Pearson
  `0.9150`，MAPE `12.86%`，Hit@15% `20/32`、Hit@30% `32/32`；条件信号清晰。

### 决定

1. B1 不重做，保留 `1200/1800/2600/3600`，中长为主、短/中档作切换护栏。
2. 训练目标表述为长度条件响应、单元完整、自然 EOS、不复读和不跨单元；不要求逐字符
   精确计数。
3. `max_new_tokens` 只作安全上限；触顶一律是基础设施截断，禁止裁剪后记成成品。
4. 训练后分列 Hit@30%、MAPE、过短/过长、单调响应、EOS、触顶、重复、单元边界、格式、
   usable 和文学快评；平均长度增长不算成功。
5. 若 SFT 仍无法控制，再研究长度匹配的 DPO/LIFT 分支；Hansel/LDPE/CAPEL 等改变
   生成协议的方案只作为未来独立实验，不污染当前单变量 B1。

### 影响与下一步

更新 `AGENTS.md`、`review_decision.md`、`HANDOFF.md`、`execution-plan.md`、
`workflows.md` 和 B1 说明；新增专项研究报告。冻结数据内容和 hash 不变。AutoDL 继续
关机，先在本地完成 B1 云端入口与 dry-run，随后直接训练单个候选，不重复 baseline。

## 2026-09-15：B1 开机前门完成，云端改为 adapter 结果优先

角色：Astra 负责训练入口设计、冻结证据复核、测试与开机放行。

### 触发事件

B1 数据已经冻结，但旧 `autodl/run_once.sh` 仍硬编码首轮 27 条 W200 v2、旧 decisions、
dev+blind 合并和历史 baseline/SFT 联合流程。直接复用会重复无价值计算，并可能在选择
checkpoint 的阶段打开 blind。需要在启动按分钟计费的 AutoDL 前建立 B1 独立入口。

### 输入与已验证事实

- 冻结 manifest：`.tmp/b1-20260914/retries/attempt-011/sparkpen-b1-freeze-v1.json`；
- 训练数据 32 条，其中 24 条定向新样本、8 条协议 replay；小说/剧本各 16 条；目标档
  分布为 `1200:4 / 1800:8 / 2600:10 / 3600:10`；
- 计划快照实际位于 `.tmp/b1-20260914/plan.json`，SHA256 为
  `f9b9aa4b1e9713aedbe4890bdfceda12c5e8a98e805722c08213ba26a4574331`。它与
  `sft-data-gen/b1/b1_batch.json` 职责不同，不能用后者替代计划 hash；
- 计划及 8 个直接冻结产物 hash 全匹配；data/audit/commission ID 与顺序闭合；
  32/32 audit PASS；preflight 32/32 PASS；完整序列 7,934--11,847 tokens；
- 公开 dev SHA256 为
  `0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9`，8 条且与 train
  项目零重叠。启动检查器报告 `blind_file_read=false`；
- Shell 语法、真实冻结 dry-run 与 Python 编译通过。无 GPU 回归按依赖拆分执行：
  `unsloth` 环境 136 项通过，`llm` 环境补跑 SparkArc/FastAPI 20 项通过，Torch/merge
  专项 4 项通过；没有安装新依赖。

### 工程决定

1. 新增 `autodl/check_b1_freeze.py`，显式校验冻结 manifest、全部直接产物 hash、数量、
   replay、四档分布、mask/EOS/preflight 和公开 dev 隔离；代码路径不读取 blind 文件。
2. 新增唯一 B1 入口 `autodl/run_b1_once.sh`：固定 64 steps、2 epoch、batch 1、
   `1e-4`、16,384 context、step-32 与 final；不调用 AGY、不下载模型、不跑 baseline。
3. `formal_sft_runner.py` 增加显式 `--skip-merge`。训练后仍强制独立重载 final adapter，
   但候选过门前不支付 BF16 merge/Q8 的时间和磁盘成本。
4. final adapter 在独立进程中评 8 条公开 dev。`offline_compare.py --score-only` 分列
   strict ARC、小说格式、自然 EOS、触顶、Hit@30%、usable、MAPE、过短/过长、
   目标相关性、同项目两档单调响应、重复与显式越界探针；文学和语义边界仍由 Astra 复核。

### 后续动作与停止条件

当前 B3 已通过，可以启动 32GB AutoDL。开机后只传输 Git 忽略的 B1 冻结包与
`plan.json`，先同机 dry-run，PASS 后立即执行 B1。final 未过第一产品价值门时停止
merge/Q8 和扩数据，先判断错误桶；通过后才进入 true merged Q8 与扩大证据阶段。

## 2026-09-15：前端三预设与训练数值锚点解耦，B1 改为中长专项

角色：用户指出产品语义和训练目标偏差；Astra 复核 SparkArc 真相源、真实 tokenizer
预算并修订训练决策。

### 触发事件

旧 B1 把 `1200/1800/2600/3600` 称为“四档”，同时把 1,200 字符作为训练护栏、把
3,600 作为最高目标。用户指出 SparkArc 前端只有三个档位，并再次明确本轮不想把训练
预算花在短文本上；这会影响数据身份和付费训练效度，因此在 AutoDL 开机前重新验收。

### 输入和已验证事实

- `SceneLengthControl.vue` 真实类型只有 `concise/standard/expanded`，同时提供
  `sceneTargetChars` 数值输入，范围 100--100,000；
- `project_context.py` 在没有具体目标时，小说三档分别注入 600--1,000、1,000--1,800、
  1,800--3,000 中文字符；剧本三档注入 12--20、20--35、35--55 个有效叙事单元；
- 一旦存在 `scene_target_chars`，三档只表达密度/节奏，不再注入竞争性字数区间；
  `scriptwriter.yaml` 规定本轮明确字数 > 项目具体字数 > 档位区间；
- B1 每条 commission 都把 `target_chars` 写入真实 `scene_target_chars`，因此四个数字是
  数值条件锚点，而不是四个产品档位；
- 现有 preflight 的最大 prompt 为 8,062 tokens，剧本最大观测比为 1.22 token/可见
  字符。4,800 字符按 +30% 浮动估算总长约 15,675 tokens；5,000 只剩约 390-token
  余量，6,000 约为 17,578，超过 16,384；
- 首轮 16K 训练 reserved 峰值为 30.672/32.760 GiB，本轮不能同时扩大训练窗口。

### 决定

1. 旧 B1 冻结包保持不可变，作为历史证据；撤销其 AutoDL 训练放行。
2. B1-r2 仍保持 32 条，分布改为
   `1800:8 / 2600:10 / 3600:10 / 4800:4`。旧包复用 28 条，只补 4 条 4,800。
3. 1,200 不再进入训练，只留在公开 dev 检查中长专项是否造成短输出回归。
4. 4,800 是当前 16K 的边界探针，不是第四个前端档位或永久上限。未来 6,000+ 需要
   单独改变训练窗口/上下文预算并重新测显存。
5. “不只训最长、不推理硬截短、自然 EOS、重复独立计分”的既有研究原则继续有效。

### 影响文件与后续动作

已更新 `AGENTS.md`、`HANDOFF.md`、`review_decision.md`、`execution-plan.md`、
`workflows.md`、`sft-data-gen/b1/README.md` 和长度研究报告。下一步由执行 Agent 生成
4 条 4,800 样本，在新目录完成 data audit、tokenizer/context preflight、split 隔离、
新 hash 与入口 dry-run；全部通过后才重新授权 AutoDL。

## 2026-09-15：结果优先纠偏，恢复原 B1 单候选放行

角色：用户重新明确“先让已经能跑的实验跑起来”；Astra 复核冻结事实与前一决策的边际
收益，停止 Luna 的 B1-r2 改造任务。

### 纠偏原因与事实

- “未来需要更长训练覆盖”被错误地提升成了“当前候选开跑前必须补 4,800”，二者没有
  逻辑必然关系；4,800 的 token 数只是跨样本极值估算，不是新样本实测；
- 原 B1 已投入完成数据生产、审计、真实 tokenizer preflight 和云端入口。1,200 仅有
  4/32；为删除它重做数据与冻结，会推迟最重要的训练有效性证据；
- 再次运行 `autodl/check_b1_freeze.py` 得到 `status=PASS`：全部 hash 匹配，32 train / 8
  dev，最大完整序列 11,847 < 16,384，项目零重叠，`blind_file_read=false`；
- Luna 在中断前没有生成 4,800 数据、没有启动 AGY、训练或 AutoDL。旧冻结包未被覆盖。

### 新决定

恢复原 B1 单候选放行，按 `1200:4 / 1800:8 / 2600:10 / 3600:10` 原样训练。结果中把
短输出回归与中长端收益分开报告；不把四个数称为前端四档。开机后只做同机 dry-run、
64 步 adapter 训练和 8 条公开 dev；不重跑 baseline、不读 blind、不自动 merge/Q8。
4,800+、训练窗口与更大显存仅在本轮长端结果证明必要后再讨论。

## 2026-09-15：B1 无人值守训练完成，评测信封假失败被纠正

角色：Luna max 负责低频监控、同步、校验和关机；Astra 负责评测器归因、文学审阅与阶段
决策。Astra 在长任务期间使用团队等待机制阻塞，没有持续轮询。

### 触发事件

B1 云端任务以 `exit_code=0` 完成，但第一份机器报告显示 hard pass `0/8`、strict ARC
`0/4`、usable `0/8`，且 8 条同时出现 `thinking_missing` 和
`markup_tag_forbidden:think`。这种全量同型失败与 adapter 独立重载 PASS、输出中实际存在
`</think>` 不一致，触发评测信封归因，而不是立即判定训练失败或重训。

### 输入与已验证事实

- 训练使用 32 条冻结数据、64 steps、2 epoch、INT8 LoRA、BF16 compute、rank/alpha
  16、16,384 context；训练本体 587.06 秒，总吞吐 1,062.90 tokens/s；
- 远端总墙钟约 86.2 分钟；HF 单线程 8 题生成 24,383 completion tokens，用时
  4,272.27 秒、仅 5.71 tokens/s，整个评测进程 4,359.89 秒，约占总墙钟 84%；
- 峰值 allocated/reserved 为 26,868,431,872 / 31,706,841,088 bytes；final adapter
  独立重载 PASS；
- Qwopus chat template 的 generation prompt 已包含
  `<|im_start|>assistant\n<think>\n`，HF `generate()` 仅返回其后的 continuation；
- 原 runner 保存的正文缺开头 `<think>`，却保留结尾 `</think>`，因此被解析器系统性误判；
- 原始 JSONL SHA256 为
  `28a2fe203505bdf9546cb9995077b1f7468f17727ae58c06ed686c179644eb83`；派生规范化
  JSONL SHA256 为
  `a5de595a74fd2aa084da5d8678a1de981d95655b3b835bf77fec783b79401b53`；
- 规范化评分为 hard pass `8/8`、ARC `4/4`、小说 `4/4`、自然结束 `7/8`、触顶
  `1/8`、长度 `6/8`、usable `6/8`、MAPE `12.9171%`、Pearson `0.941828`、同项目
  单调响应 `3/3`；
- `dev_real_02_l3600` 仍是灾难样本：6,080 字符、6,144 completion tokens 触顶，
  `ngram_repeat=0.7827`、`dup_para_ratio=0.836`。

### 工程修复与验证原则

`formal_sft_runner.py` 现在从真实 chat template 恢复已消费的 assistant 前缀，同时保留
`raw_continuation`；历史输出通过独立 normalizer 生成新文件，不覆盖原始证据。未知模板
直接拒绝。由此形成新的回归原则：跨 HF、llama.cpp 或 OpenAI 风格后端比较前，必须验证
保存对象是完整 assistant message，不能假设各 API 的 continuation 边界相同。

### Astra 判断与下一步

B1 已过预注册机器门。文学初审为“无明确净退化，但未证明通用文学能力提升”；7 条自然
结束输出整体可读，仍有模板化、套语、解释性过强、伪专业推理和局部事实矛盾。A3 使用
GGUF Q8_0 + llama.cpp，B1 当前使用 HF INT8+adapter，不能把数值差异直接归因于新数据。

下一步只支付 B1 BF16 true merge、MTP 完整性门、Q8_0 `--no-lazy`、有限值与 llama.cpp
加载成本。Q8 同步后立即关机，同任务复评回到免费本地 llama.cpp；不再把耗时 72.7 分钟
的 HF 单线程 8 题评测绑定到付费训练尾部。匹配后端仍过门前，不扩数据、不进 DPO/RL、
不启动 27B。远端证据同步完成后已执行 `shutdown -h now`；SSH 拒绝连接，平台计费终态
仍以 AutoDL 控制台为准。

本节点确认无人值守模式有效：今后 Astra 需要监控训练、转换或长评测时，固定委派 Luna
max 低频检查，自己阻塞；Luna 只在终态或真正阻塞时唤醒 Astra，并负责同步、校验和关机。

## 2026-09-15：在线/离线不是“真实/模拟”，识别分批适应的候选增益路线

角色：Astra 进行 harness-native 后训练专项检索，并对 SparkPen 当前数据链做代码核验。

### 触发事件

用户提出“在线训练是否等于 harness 实时真实数据、离线是否等于模拟数据”，并询问 B1
小阶段是否已经完成。该问题会决定后续是继续扩大固定 AGY 数据、建设真实 harness rollout，
还是直接进入在线 RL，属于训练路线转折节点。

### 输入与证据

- 本地 `assemble_w200_v2.py` 明确把来源记录为 `synthetic_harness_native`：训练消息复用
  SparkArc 真实 context builder 与 renderer，但 AGY 标签和 32 条 B1 数据在训练前冻结；
- B1 final adapter 独立重载 PASS；规范化 dev 为 hard pass 8/8、ARC 4/4、自然结束 7/8、
  长度命中 6/8、usable 6/8；B1 尚未完成与 baseline/A3 同后端的 merged Q8 复评；
- Ross et al. (2011) 说明序列模仿中学生动作改变后续状态，固定专家数据存在 covariate
  shift；KALM 展示离线合成 rollout 的可行性；AgentGym、WebRL 展示模拟/可控环境中的
  在线交互学习；
- Agent Lightning v1.0（arXiv:2608.17528）把 harnessed agentic RL 定义为由部署时同一
  harness 拥有 context、工具和环境循环；LEGO-RL（arXiv:2608.17393）进一步指出历史改写、
  retokenization、sandbox 故障和奖励污染会破坏策略梯度。

### 已验证事实与判断

在线/离线是“数据是否随当前策略更新而重新采样”的轴，真实/合成是另一条轴。SparkPen
当前属于离线、合成、harness-faithful SFT，不是随意伪造上下文，也不是 online training。
公开 dev 生成没有回流训练，故只是评测推理。

B1 adapter 方向验证有条件通过，但完整小阶段仍处于 B5：只有 BF16 true merge、Q8_0
转换和同 llama.cpp 后端复评通过，才称首轮可部署验证闭环。

### 理论判断与当前边界

1. 先闭合 B5，不直接扩数据或进入 RL。
2. B5 后仅在扩证据表明离线数据存在明显 student-state 盲区时，才小试真实 harness shadow
   rollout；在隔离 SparkArc 项目里固定权重并记录
   exact prompt/token、工具、回执、文件状态和终止原因。
3. 把学生真实失败状态冻结后，由 AGY/人工给修复标签；先做 rejection-sampling SFT 或
   DPO，形成批次式 DAgger-like 循环。
4. 只有硬奖励充分、两轮 SFT/DPO 饱和时，才在 sandbox 对协议、工具和终止行为试 online
RL；文学质量不直接压成单一奖励。
5. 真实用户数据只在 opt-in、脱敏和授权后周期性离线回灌，不做即时生产权重更新。

### 影响文件与停止条件

新增 `research/online-vs-offline-harness-native-training-20260915.md` 和对应 `research/raw/`；
该研究不修改当前 B5 及既定扩证据顺序。B5 同后端回退则停止扩产；shadow rollout 没有新
错误桶则不建设 RL 基建；无法保存精确 rollout token 与 harness 版本时禁止
policy-gradient；硬奖励损害盲评文学质量时
立即停用。

## 2026-09-15：R2-380 候选批次完成装配，保留并发污染证据

角色：执行 Agent 负责确定性装配、审计、证据整理和日志更新；本条不作文学验收或训练放行决定。

### 触发事件

R2-380 已完成 16 个项目、64 个专有模式候选的最终装配。需要把 AGY 运行吞吐、失败与
重试、并发修正、真实 harness 轨迹和抽样文学观察写入可追溯记录，然后决定是否允许进入
后续人工评审；当前仍禁止写入 `accepted`。

### 输入与已验证事实

- 使用冻结计划 `sft-data-gen/workspace/manifests/r2_380_20260915.json`，选择规则为每个
  候选只收 `hard_gate_pass` 的最终成功 run；旧失败/空目录没有删除，进入隔离证据。
- R2 专属运行 manifest 共 83 个：65 个 `hard_gate_pass`，覆盖 64 个唯一 ID；18 个
  非通过证据（`blocked=10`、`not_started=7`、`prepared_only=1`）均保留。
- 13 个唯一 ID 先出现非通过后在后续尝试恢复；另有 1 个 ID 有两份成功 manifest，
  因此成功 manifest 数为 65 而唯一候选仍为 64。按全部尝试计算，非通过运行占
  `18/83=21.7%`，成功 manifest 占 `65/83=78.3%`；这不是模型质量指标。
- 运行 ID 从 `20260915-105902404` 到 `20260915-150843384-28848-eb357102`，墙钟跨度约
  249.7 分钟，83 次尝试折算约 19.95 次/小时；该吞吐受并发失败、重试和队列间隔影响，
  不能外推为稳定单进程吞吐。
- 初始三 worker 并发出现共享 `commission.filtered.jsonl` 文件锁；后续双 worker retry
  又出现跨样本新增候选的边界污染证据。相关 `worker-*`、`retry-*` 状态和控制台日志
  保留在 `.tmp/r2-380-production/`，未把这些 run 纳入候选。
- 收口后改为串行队列：`serial-02` 完成 26 条，`serial-03` 完成前序失败队列 2 条；
  唯一候选最终 64/64 具备可用成功 run。`run-agy-data-gen.ps1` 的运行 ID 已加入进程号
  和短 GUID，避免毫秒时间戳碰撞；该修改保留在工作区。
- 机器装配结果为 64 条、16 个项目，`data_audit.py` 返回码 0 且 64/64 通过；真实
  tokenizer/context preflight 返回码 0，64/64 通过；完整序列最大 12,954 token，低于
  16,384，未发现静默截断。
- 全批精确重复和近重复均为 0；train/dev 与 train/blind 的项目交集均为空。最终 manifest
  收录 75 个文件条目，逐项 SHA-256 新鲜复核为 0 缺失、0 不匹配。
- 真实 harness 复用 `D:\Desktop\sparkarc\.tmp\posttraining-resume-20260909` 中 7 个
  capture，确定性审计为 `PASS=4 / REJECT=3`；由原始 tool_calls 拆出 14 条可定位片段，
  其中 `pass_evidence=6`、`reject_diagnostic=8`，没有生成新轨迹或伪造训练样本。
- 固定种子抽取 8 条分层样本并完成阅读记录，见
  `.tmp/r2-380-production/final/r2_380_20260915_literary_spotcheck.md`。观察到的主要
  风险是技术/历史/法律断言需专业复核、部分文本解释性和口号化偏强、个别限知视角可能
  外溢；未把这些观察自动升级为文学通过。
- 收口脚本首次执行因直接脚本运行时未导入项目 benchmark 路径而在 harness 审计阶段
  失败；已按现有 `assemble_w200_v2.py` 的路径约定修正为导入 `sparkbench.real_audit`。
  首次部分产物保留在 `.tmp/r2-380-production/final-import-failure-20260915/`，修正后
  新鲜重跑返回码为 0。

### 研究判断与边界

1. 本批证明候选来源、运行隔离后的装配资格、格式/长度机器门和真实 capture 证据可追溯，
   不证明文学质量、训练收益或 SparkPen 已获得 accepted 数据。
2. 并发污染不是单篇文学失败：被污染的 run 必须继续隔离，后续生产默认维持串行或实现
   已验证的进程级临时目录隔离后再重新评估并发；不得仅靠文件名观察推断并发安全。
3. 真实 capture 的 REJECT 片段保留作协议诊断，不得因为被拆成 trace 就混入 SFT；文学
   抽样意见需经人工/专业评审后才可能影响入库决定。

### 影响文件

- `sft-data-gen/r2_380_finalize.py`：补齐 benchmark 导入路径，保留 candidate-only 口径。
- `sft-data-gen/run-agy-data-gen.ps1`：保留唯一运行 ID 修正。
- `.tmp/r2-380-production/final/`：最终装配、审计、preflight、统计、去重、泄漏、抽样、
  harness trace、manifest 和 report。
- `.tmp/r2-380-production/final-import-failure-20260915/`：首次导入失败的部分产物证据。
- `.tmp/r2-380-production/final/r2_380_20260915_literary_spotcheck.md`：8 条抽样阅读记录。

### 后续动作与停止条件

- 待人工/专业文学复核和阶段负责人决定前，保持 `candidate_not_accepted`，不训练、不上传
  AutoDL、不写入 `accepted`。
- 若继续生产，必须先解决或明确接受共享临时文件隔离问题；再次出现跨样本新增文件、
  manifest 与候选目录不一致或 capture 无法定位时立即停止该批并保留原始日志。
- 只有机器审计、项目隔离、真实运行证据和文学复核分别满足冻结门后，才讨论训练数据入库；
  本条本身不构成放行。

## 2026-09-15：R2-380 runner 并发隔离修正与三路回归

角色：Luna 负责 runner 根因核验、确定性测试和证据记录；本条不作文学验收、accepted 或训练放行决定。

### 根因与修正

- 复查确认 Scriptwriter 上下文适配器的 `isolated_userdata_root` 使用 runner 传入的每 run
  `context-temp`；`build_frozen_inputs` 使用 runner 传入的 `output`；本轮没有发现遗留的共享
  `.tmp/sparkarc-context-adapter` 写入路径。
- 旧 runner 的运行 ID、`commission.filtered.jsonl`、冻结输入、canonical projection、input-view、
  audit report、repair log 和 candidate snapshot 已按 run 分开；运行 ID 继续包含毫秒时间、进程号和
  短 GUID，避免并发命名碰撞。
- 新发现的并发边界是共享 `workspace` 快照：每个进程只排除自己的候选目录，另一个并发进程在
  `workspace/candidates` 正常落盘时会被误判为“原工作区新增文件”。`run-agy-data-gen.ps1` 现在
  支持多个快照排除根；标准 `workspace/candidates` 被作为并发管理输出区排除，共享快照仍覆盖
  workspace 其余路径；每个 run 自己的候选目录继续由精确文件白名单、`Assert-SparkPenNoUnexpectedFiles`
  和最终文件检查独立校验。

### 本地验证

- `run-agy-data-gen.Tests.ps1` 全套 **14/14 PASS、0 FAIL**。新增测试从三个不同
  `CommissionId` 启动三个独立 PowerShell worker，并使用每 worker 独立 fake AGY、audit capture、
  candidate 目录和 result 文件；fake AGY 的 2 秒窗口实际重叠。
- 三路并发回归为 **3/3 成功、0/3 失败**；该用例墙钟约 9.2 秒，包含真实上下文投影和 runner
  编排，不是生产 AGY 模型吞吐指标。三个 manifest 的 `run_id`、`candidate_directory`、
  `effective_commissions`、`scriptwriter_inputs_source` 和 `input_view_directory` 均唯一。
- 每路的 effective commission、input-view commission、Scriptwriter source/view 输入和 audit 捕获
  均严格只有本路一条；候选目录严格只有本路预期文件；fake AGY 返回 `SUCCESS`，没有文件锁或
  跨样本污染。原有“候选目录外 workspace 写入阻断”用例仍通过。
- 使用 `D:\APP\conda\envs\llm\python.exe`，临时设置 `PYTHONPATH=benchmark` 后运行真实审计、
  原始候选审计和数据审计回归，共 **35 passed**。

### 数据边界与后续阻塞

- R2-380 当前仍为 **64 条、16 个项目、`candidate_not_accepted`**；`data_audit=64/64 PASS`、
  context preflight `64/64 PASS`、去重和项目泄漏检查通过，`accepted_written=false`、
  `training_authorization=false`。
- 现有真实 harness 仍只有 7 个独立 capture（capture-level `PASS=4 / REJECT=3`），拆出的 14 条
  trace 仍是 6 条 `pass_evidence` 与 8 条 `reject_diagnostic`；不能把切片当作 12 条独立训练轨迹。
- 后续组合口径暂记为 **64 条 R2 candidate + 12 条独立真实 capture + 32 条 B1（24 条新样本、
  8 条 verbatim replay）= 108 条**。4 个全新项目、16 条中长专有正文和缺少的独立 capture 尚未
  在本轮生成，不计入当前数据；任何新增样本仍需真实 AGY、capture-level PASS、机器审计和人工/专业
  复核后才能讨论入库。
- 本轮没有启动真实 AGY 扩产、训练或 AutoDL；在 Astra/阶段负责人完成文学与语义终验前，继续保持
  `candidate_not_accepted`，不写入 `accepted`。

### 影响文件

- `sft-data-gen/run-agy-data-gen.ps1`：并发管理输出区的多根快照排除与保留工作区边界检查。
- `sft-data-gen/tests/run-agy-data-gen.Tests.ps1`：三路真实子进程 fake-AGY 并发回归及路径/清单断言。
- `sft-data-gen/.tmp/pester-run-agy-final.xml`：本轮最终 14/14 Pester 结果快照。

## 2026-09-15：冻结 README 级 benchmark 可视化证据要求

角色：Astra 负责证据边界与最终展示设计；本节点不改变训练数据、模型或当前 R2 生产配额。

### 决定

- 当前 benchmark 已能提供真实 SparkArc prompt、格式/长度/终止验证、工具轨迹审计和盲评包
  基础，但实际结果仍主要证明“小 SFT 能学习专有协议”，不足以证明完整的 harness-native
  协同或通用文学能力提升。
- 仓库首页最终不使用单个 ARC 通过率或少量漂亮案例作为主证据。发布图必须由冻结结果自动
  生成，对比原版 Qwen 与 SparkPen，并覆盖协议、真实工具闭环、上下文遵循、长度/停止、
  文学成对盲评和端到端可用率。
- 必须补齐 `模型 × harness` 2x2；只有正交互效应得到支持，才使用“harness + model 达到
  1+1>2”的表述。工具/格式/落盘失败在 end-to-end 指标中直接计负，同时另报双方均成功时的
  conditional literary quality，避免格式收益掩盖文学退化或反之。
- 主图标注样本量、项目级 95% 置信区间、评测版本和可复现生成命令。当前 8 题 dev 及后端不
  匹配结果继续标为 pilot/diagnostic，不包装成最终发布结论。

### AGY 503 故障边界

- `r3_380_novel_coastal_019` 的三次种子尝试虽均写出 8 个文件且 parser gate 通过，但 AGY
  最终信封为 `result_status=ERROR`，最近一次明确返回 Gemini 服务端 503 容量不足，因此三个
  manifest 继续保持 `blocked`，不得因为物理文件完整而偷收。
- 用户恢复 AGY 后由新的 Luna 从断点重新执行。以后同因有限重试仍失败时停止阶段并请求用户
  处理账号、节点或上游服务；禁止把 AgentMatchBox 当作 AGY 故障的替代调查方向。

## 2026-09-15：Gemini 3.7 单路恢复、独立 capture 修正与 96 条中期候选

### 生产恢复

- `gemini-3.8-flash-high` 在多次完整种子任务中均写完文件后返回 503 容量不足。负责人明确
  授权临时改用 `gemini-3.7-flash-high` / `effort=high`，并从三路并发降为单路串行；该
  变更仅作用于 SparkPen 数据生产，没有修改 SparkArc 主工程或 AgentMatchBox。
- R3 最终得到 4 个新项目、16 条中长 Story Unit。parser gate 4/4、raw audit 16/16 PASS；
  旧 ERROR/REJECT run 均原样保留，没有因为物理文件完整而偷收。

### 独立性纠错

- 第一版 capture 选择虽有 12 个不同 capture id，但旧 PASS 中 3 条来自同一项目和同一保存
  目标，不能冒充 3 条独立训练轨迹。Astra 拦截后，审计选择门增加项目名与保存绝对/相对目标
  唯一性约束，并补 1 个全新项目 PASS。
- 最终真实 capture 为 25 条、14 PASS/11 REJECT；选择的 12 条拥有 12 个不同项目和 12 个
  不同保存目标，capture id/path/hash 也无重复。回归测试 4/4 PASS。

### 组合口径与文学门

- 历史“64 + 16 + 32 + 12”看似会得到 124，根因是旧 64 条 R2 中含 16 条短控制。实际主线
  选择是 R2 中长 48 + R3 中长 16 = 64 条中长正文，再加 B1 32 条，得到 96 条 SFT；短控制
  16 条隔离。12 条 capture 尚未转换成 SFT，故总称 108 项候选资产。
- 96 条 data audit 与 context preflight 均全通过，最大序列 12,954 tokens，跨批去重及
  train/dev/blind 项目隔离 PASS。
- Astra 分层阅读 8/16 个 R3 样本并核对全部首尾，决定其达到中期协议/长度 SFT 底线；同时
  记录伪精确工程参数、说明书化、煽情模板和个别现实性疑问。基于结果优先原则，放行 96 条
  进入中期训练工程准备，但不宣称文学增强，不进入正式大规模训练、DPO/RL 或 27B。

## 2026-09-16：96 条正式 AutoDL 训练通过，BF16 true merge 因磁盘门失败

角色：Luna（低成本执行）。

### 输入与行动

- 使用冻结入口 `autodl/run_r2_r3_b1_96_once.sh --execute`，远端为单张 RTX 4080 SUPER
  32760 MiB；固定 96 条、2 epoch、192 steps、batch 1、16,384 context、BitsAndBytes
  INT8 LoRA、BF16 compute、learning rate `1e-4`、checkpoint `96`、`final_only_v1`。
- 训练完成后，以本轮 `training_report.status=PASS` 与 `reload_report.status=PASS` 为唯一
  后处理前置，直接调用 `sft-data-gen/p3_training_smoke.py --merge-only` 执行 BF16 true
  merge；未读取或伪造旧 `PROCEED_CLOUD_MERGE` 决定，未运行 baseline/dev/blind。

### 已验证事实与证据

- 训练报告 `status=PASS`、`effective_steps=192`、`effective_epochs=2.0`；训练本体耗时
  `1626.637s`，总 runner elapsed `1797.156s`，处理 `1,971,344` tokens，训练吞吐
  `1211.914 tokens/s`，assistant target 吞吐 `299.736 tokens/s`。
- 训练峰值 `peak_allocated=28,325,429,760` bytes、`peak_reserved=33,179,041,792` bytes；
  `step-000096` 与 final adapter 均生成，final adapter tree SHA256 为
  `6012522450d19d5fdabe5915d533a0ca21be824d60958c7ec590ed6d36ca2a40`。
- final adapter 独立重载 `status=PASS`、有限哨兵生成 `32` tokens；训练结束 runner
  `exit_code=0`。final adapter 文件 SHA256 为
  `16225832160d39fea52a1c4176fd46717a1d8a33649ba9b6eca0afd8d6e7f547`，step-96 adapter
  文件 SHA256 为 `58d4ff0b5231e5a94fba67db6f751103227ada1be7d5f3e7a28bbf46fc0ac022`。
- BF16 merge 报告 `deployment/bf16-merge/merge_report.json` 为 `status=FAIL`，异常为
  `SafetensorError: I/O error: No space left on device (os error 28)`；失败发生在写出
  10 个 merged safetensors shard 的第 4 个后。`/root/autodl-tmp` 为 50G，失败时剩余约
  868M；未继续 Q8 转换、GGUF finite gate 或 llama.cpp `/health`。

### 停止条件与待处理事实

- 未下载任何产物、未写 completion manifest、未执行 shutdown；远端训练/merge 日志与
  部分 merged 文件保留，未删除既有远端数据或旧输出。
- 待 Astra/负责人判断：在用户明确授权清理或更换远端存储后，是否恢复本轮后处理；当前
  训练变量与训练证据不因该 I/O 失败改写，Q8/health 与本机同步状态仍未验证。

## 2026-09-16：授权清理后完成 96 条部署链与本机同步

角色：Luna（低成本执行）。

### 已验证事实

- Astra 核验旧 Q8 与旧 B1 adapter 已在本机留存后，授权删除三个精确远端目录；执行前
  `realpath` 均与目标完全相等且位于 `/root/autodl-tmp/unsloth/outputs/`。删除后磁盘从
  剩余 `868M` 恢复为 `30G`，本轮 `sft` 与基座模型保护检查仍为 PRESENT。
- 复用本轮 final adapter 重新执行 BF16 true merge，`merge_report.status=PASS`；
  `export_gate.status=PASS`、`quantization_config_present=false`、
  `quantized_tensor_count=0`、`nonfinite_values=0`。
- 直接执行 `convert_hf_to_gguf.py --outtype q8_0 --no-lazy`，Q8 转换退出码 0；GGUF
  `q8-gguf-integrity.status=PASS`、`finite_status=PASS`、`nonfinite_value_count=0`、
  Qwen35 结构与 MTP 层检查 PASS。Q8 SHA256 为
  `7fa56bc288c6e463c7cde961c04ab1a207dee8d931e173d6232914b887f80020`。
- llama.cpp `/health` 使用 `ctx-size=1024`、`parallel=1`、`n-gpu-layers=99`、
  `flash-attn=on` 返回 200，`q8-llama-load-smoke.status=PASS`，模型 SHA256 与 finite
  报告一致。
- 远端 `deployment/SHA256SUMS` 共 36 条；本机
  `artifacts/r2-r3-b1-96-20260916-official` 对应 36/36 条复算一致，包含 Q8、final
  adapter、step-000096 adapter、训练/reload/freeze/merge/finite/health 报告和日志。
- 远端 completion manifest 已写入并同步；随后执行 `shutdown -h now`，SSH 命令退出码 0。
  平台计费状态未由 SSH 证明，仍以 AutoDL 控制台为准。

## 2026-09-16：96 条 final 同后端评测暴露长端系统性回归

角色：Luna 完成本地确定性评测与比较；Astra 负责隐藏身份文学抽样和阶段决策。

### 本地评测事实

- 使用本轮 true-merged Q8_0、llama.cpp build 10566、`ctx-size=65536`、全 GPU layers、
  Jinja、`reasoning-format=none`、Flash Attention、greedy 和 12,288 completion-token
  上限，在本地 RTX 4070 Ti SUPER 跑完冻结公开 dev 8 题；请求错误 0，blind 未读取。
- final 为 hard pass `8/8`、ARC `4/4`、小说 `4/4`、自然结束 `6/8`、长度 +/-30%
  `2/8`、usable `2/8`、触顶 `2/8`。相对原版的 hard pass `3/8`、ARC `0/4`，专有
  协议学习明确阳性；相对原版和旧 B1 的长度 `4/8`，长度控制回退。
- 1,200 档两题实际 1,104/996 字符且自然结束；1,800/2,600 档四题实际
  1,021/1,185/1,447/1,739 字符，均自然结束但普遍欠写；3,600 档两题实际
  11,970/14,074 字符，均在 12,288 tokens 触顶。
- 两个最长档 n-gram 重复率为 `0.9532/0.8522`，段落重复率为 `0.954/0.894`。跨 ARC
  与小说同时出现同类错误，不能按单题偶然波动处理。

### 文学观察与决策

- Astra 在揭盲前阅读了与旧 B1 配对的六组代表性输出。1,200 档有局部结构与聚焦改善；
  ARC 1,800 未见明确优势；小说 2,600 出现重复台词、无必要角色扩展和说明书化。
- ARC 3,600 反复循环同三段“测量夹角”，小说 3,600 将“刻痕—铁门—回廊”循环约
  28 次。最长档是停止、逻辑推进与文学质量共同退化，不是单纯字数误差。
- 阶段结论为“协议学习有效，整体产品门失败”。不得单独宣传 `8/8 hard pass`，也不得
  声称通用文学能力提升。正式扩产、DPO/RL、27B 与 README 成果图继续冻结。
- 下一最小实验改为现有 `step-000096` checkpoint 诊断。它只改变训练步数，能以最低成本
  检验第二 epoch 过训；若同样循环，再转向长条件/正文分布与 EOS 收束形态审计。

### 本轮得到的工程经验

1. 中期训练不应只看格式总分。协议、自然 EOS、长度、重复和文学可用性必须并列报告，
   否则 `hard_pass=8/8` 会掩盖不可交付的循环正文。
2. checkpoint 必须保留一个信息明确的中点。本轮 step-96 使“是否过训”可以不重训就回答。
3. 云端 true merge 需要在启动前预算基座、BF16 merged、Q8、adapter 与日志的同时占用；
   50 GiB 数据盘在保留旧产物时不足。以后开机前先做精确磁盘 preflight，不能等 merge 写盘
   中途才发现空间不足。
4. 匹配部署后端是必要的。上一阶段 HF INT8+adapter 的 `6/8 usable` 没有在本轮
   true-merged Q8 final 上复现；没有同后端对照就会把推理信封、量化与训练收益混在一起。

完整报告见 `research/r2-r3-b1-96-mid-sft-evaluation-20260916.md`。

## 2026-09-16：B6 step-96 HF adapter 公开 dev 诊断执行记录

### 输入与边界

- 本轮只读取冻结公开源 `benchmark/tasks/independent_eval_v1/dev.jsonl`，源 SHA256 为
  `0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9`；
  `freeze_eval.py validate --split dev` 校验 `8/8 PASS`。没有读取 blind、没有训练、没有
  启动 AutoDL，也没有执行 merge 或 Q8 转换。
- 基座为 `D:\unsloth-workspace\models\qwopus-v3`，adapter 为
  `artifacts/r2-r3-b1-96-20260916-official/sft/checkpoints/step-000096`。三次 HF 运行共用
  adapter tree SHA256 `d714cc252e545957ee3d9a0b6a34f1b29319324db6d72d50cd6bbe215cf13604`，
  model config SHA256 `a5897339262b7c6a0bc3a98f3f048bceff701c59ea2900c5bf593bd4f5f243e4`。
- 运行配置为 `load_in_8bit=true`、BF16 compute、`eval_max_seq_length=65536`、
  `eval_max_new_tokens=3072`、`efficient-expanded-gqa`、greedy、seed `3407`、单并发；
  `training_performed=false`。环境为 Python 3.12、Torch `2.11.0+cu130`、Transformers
  `5.5.0`、PEFT `0.20.0`、BitsAndBytes `0.50.1`、Unsloth `2026.8.19`，GPU 为
  NVIDIA GeForce RTX 4070 Ti SUPER。

### 公开 dev 结果

| 任务 | completion / 字符 | EOS / 截断 | n-gram / 段落重复 | validator / gate |
|---|---:|---|---:|---|
| `dev_real_02_l3600` | `3072` / `1412` | `false` / `true` | `0.5256` / `0.5634` | `PASS` / `STOP_TRAINING_PATH_REPRODUCED` |
| `dev_real_07_l3600` | `2965` / `2507` | `true` / `false` | `0.0061` / `0.0476` | `PASS` / `PROCEED_POSITIVE_CONTROL` |
| `dev_real_01_l1200` 正对照 | `1753` / `675` | `true` / `false` | `0.0000` / `0.3725` | `PASS` / `PROCEED_CLOUD_MERGE` |

- `dev_real_02_l3600` 的 `finish_reason=length`，`mechanical_loop=true`；其 wall time 为
  `2968.639s`，generation time 为 `2928.883s`，峰值 allocated/reserved 为
  `15690291712/17767071744` bytes。
- `dev_real_07_l3600` 的 wall time 为 `698.361s`，generation time 为 `648.371s`，峰值
  allocated/reserved 为 `15473346560/16997416960` bytes。
- 正对照的 wall time 为 `471.699s`，generation time 为 `432.098s`，峰值
  allocated/reserved 为 `14183167488/15248392192` bytes。
- 长题汇总文件 `00-long-sentinels-summary.json` 在正对照启动前写入，因此其中
  `positive_control` 保留为 `PENDING`；正对照最终结果另存于
  `02-positive-control-decision.json` 和 `03-positive-control-summary.json`，两者内容一致。

### 代码验证与环境限制

- `D:\APP\conda\envs\unsloth\python.exe -m pytest benchmark\tests\test_adapter_diagnostic_gate.py benchmark\tests\test_freeze_eval.py -q`：`7 passed`。
- `D:\APP\conda\envs\unsloth\python.exe -m compileall -q benchmark\independent_eval`：退出码 `0`。
- 完整 `benchmark\\tests` 未在单一现有解释器中完成收集：3.12 的 `unsloth` 环境缺少
  `fastapi`，3.13 的项目 `base` 环境缺少 `torch`；把两个环境的 site-packages 混用会触发
  NumPy C 扩展版本不兼容，因此没有安装依赖或继续混用。

### 待 Astra 判断的事实问题

- 同一 step-96 HF INT8+adapter 在两道 `l3600` 公开题上分别出现机械循环和自然 EOS；该差异
  是否足以支持“训练步数”归因，还是需要按任务条件、正文分布与 EOS 形态继续审计，尚未判断。
- gate 文件出现 `PROCEED_CLOUD_MERGE` 仅是本地诊断输出；本节点没有获得或执行云端
  BF16 merge/Q8 操作，HF 结果也没有被当作 true-merged Q8 同后端结果。
- 完整 benchmark suite 的统一可运行解释器仍未确认；当前可复现验证范围是上述 7 个相关测试
  与 `compileall`。

### Astra 验收与授权边界修正

- B6 不是严格的 checkpoint 消融：step-96 使用 HF INT8+adapter 与 3,072-token 上限，final
  使用 true-merged Q8 与 12,288-token 上限。一个长题改善、一个长题仍循环，只能排除
  “step-96 整体健康、final 单纯过训”这一强假设，不能把剩余差异归因于第二 epoch。
- 正对照单题沿用旧 A1 gate 得到 `PROCEED_CLOUD_MERGE`，与多长题诊断的整体失败冲突。
  这是机器授权语义缺陷，不能靠日志中的“不授权”文字规避。gate 已增加 local-only 状态和
  `cloud_merge_authorized` 布尔字段；多长题模式默认 local-only，云端校验同时要求显式授权。
- 最终决定：step-96 不转换、不继续完整 dev。下一步 B7 只读审计 96 条冻结数据的长度标签、
  真实正文、EOS 监督与收束形态，再选择一个主要修正变量。

## 2026-09-16：B7 只读审计 96 条冻结数据的长度、EOS 与结束形态

角色：Luna 完成本地确定性审计；Astra 负责后续归因判断与修正变量选择。

### 输入与边界

- 使用冻结目录 `.tmp/r2-380-production/final/combined-108-20260915/` 下的 96 条
  `r2_r3_b1_20260915_96.jsonl`、委任、`source_map`、`data_audit` 和真实 tokenizer/context
  preflight。审计命令为
  `D:\APP\conda\python.exe benchmark\independent_eval\b7_length_eos_audit.py`，使用脚本默认输入
  与输出路径。
- 输入 SHA256：data=`e4f8e4f48cc6c0d9c1f0b07b27b635118fca75af6c585716a92612b756bbaea8`；
  commissions=`f012073194813fa7631e612659ba5dcc7f80c66e4281db0935d91576bf810ce6`；
  source map=`123a7553088599905db547a35e900654a4dc5a7b7b62121b62aaa6bf43436ed0`；
  data audit=`c38f78d031caa2f086f1219672b98ed4b49d236c34773f505a5c467317cbaf28`；
  context preflight=`443340f51fb703a6f531412eff0d6696c68743b28599a800775770c81f591526`。
- 本轮未读取 blind，未加载模型、训练、调用 AGY、启动 AutoDL、执行 merge/Q8，也未修改
  训练 JSONL。报告只做确定性计数、字段核对和重复诊断，不做文学质量裁决。

### 已验证事实

- 共 `96` 条、`29` 个项目；来源为 R2 `48`、R3 `16`、B1 `32`，模式为 novel `52`、
  script `44`。target 分布为 `1200:4`、`1800:28`、`2600:30`、`3600:30`、`4800:4`；
  3,600 与 4,800 条件均真实存在。
- SparkArc 正文计数、data audit、assembly 回执、length_spec、commission 和 source map
  全部一致。完整序列为 `7,851--12,954` tokens，`0/96` 超过 `16,384`；prompt 全 mask、
  assistant target 非空、EOS 在 assistant target 内受监督、parser 截断均为 `96/96` 通过。
- 长条件（target >= 3,600）共 `34` 条，没有 `<70% target` 的偏短样本，`34/34` 在
  `+/-30%` 范围内。全体结束段 exact fingerprint 重复为 `0`，最后 300 字 n-gram 重复
  最大值为 `0.003534`，跨样本结束段最大 8-gram Jaccard 为 `0.010676`。
- 同项目严格递增 target 的长度 inversion 共 `3` 个项目：
  `r3_380_novel_coastal_019`（2600 实际 `3242` > 3600 实际 `3122`）、
  `r3_380_script_orbit_022`（3600 实际 `4042` > 4800 实际 `3885`）、
  `w200_train_script_profession_001`（2600 实际 `3054` > 3600 实际 `2944`）。
- 长条件按来源的完整正文 n-gram 最大值为 R2 `0.015815`、B1 `0.001653`、R3
  `0.000966`；这些是确定性重复指标，不作文学结论。
- EOS 为最后有效 label 目前只能依据 `final_only_v1` 契约推断 `96/96`；冻结 preflight
  没有保存 label 数组或 EOS index，因此原始 index 直接观测为 `0/96`，不能把推断写成
  直接观测。

### 产物、验证与风险

- 产物为 `.tmp/r2-380-production/final/combined-108-20260915/b7-length-eos-audit/` 下的
  `b7-length-eos-audit.json` 与 `b7-length-eos-audit.md`。SHA256 分别为
  `607F834E5E71422F9984D2D550D38E7F16F6248FA178D19C8D5039C16982A05F` 与
  `65F45279F3E4904F5F461A3C14299B3E71C97B722C9DB897D7B451935D2C25CF`。
- B7 聚焦联合测试为 `11 passed`，审计脚本 `compileall` 通过。完整 benchmark 测试套件
  尚未在单一环境中完成；本条记录不把局部验证扩写成全套通过。
- 主要风险是 EOS 最后 label 缺少原始 index 级证据；若要补证，应单独扩充 preflight
  schema，不在本轮改写训练数据。结束段和 n-gram 指标也只能作为数据诊断信号，不能替代
  step-96 与 final 的严格同后端生成对照或 Astra 的文学判断。

### 待 Astra 判断的事实问题

- 长条件的长度分布、3 个同项目 inversion、结束段相似度及 EOS 监督现状，是否足以支持
  数据条件/EOS 归因，仍需结合 step-96 与 final 的严格同后端对照判断。
- 本轮只完成审计，没有选择后续修正变量；正式扩产、DPO/RL、27B 和 README 成果图继续
  维持既有冻结状态。

## 2026-09-16：B8 低训练强度对照冻结完成，AutoDL SSH 端点阻塞

角色：Astra 冻结实验与验收入口；Luna Max 负责低频连接等待和无人值守执行。

### 决定与工程准备

- B7 未发现足以解释长端循环的简单数据/EOS 故障。为了以最低成本区分训练强度假设，
  B8 复用同一 96 条冻结数据、Qwopus3.5-9B-v3、INT8 LoRA/BF16 compute、16,384
  context、batch 1、rank/alpha 16、seed 3407 与 `lr=1e-4`，唯一主要变量为
  `max_steps: 192 -> 48`；checkpoint 为 24，effective epoch 为 0.5。
- 新增 B8 独立冻结检查器、独立 runner 和聚焦测试，避免覆盖或误调用旧 192-step 入口。
  runner 默认 dry-run，adapter-only，禁止云端 baseline/dev、merge/Q8 与 blind。
- 新鲜验证：B8 与既有 96 条冻结门联合测试 `4 passed`；检查器 `compileall`、Shell
  `bash -n`、完整 dry-run 和 `git diff --check` 均退出 0。dry-run 实际打印 48-step、
  checkpoint-24 命令和 B8 配方。

### 外部阻塞事实

- 用户提供 `ssh -p 27104 root@connect.nmb1.seetacloud.com` 并表示实例已开机。第一名
  Luna 低频等待约 45 分钟，第二名 Luna 从 05:00:11 至 09:00:36 再探测 118 次、间隔
  约 120 秒；全部在 SSH banner 阶段返回 `Connection refused`，从未到达密钥认证。
- 因端点不可达，本轮未上传文件、未启动训练、未生成远端产物、未读取或覆盖远端数据，
  也无法执行 `shutdown -h now`。普通 AutoDL 实例没有官方公开的状态/开关机 API，不能
  靠稳定官方接口发现新的 SSH 端口。
- 下一动作只需从 AutoDL 控制台取得当前完整 SSH 命令后继续 B8。这个阻塞不改变实验设计，
  也不能被误写成训练失败。

## 2026-09-16：B8 48-step 训练完成，并明确本地两种 8-bit 推理边界

角色：Luna Max 执行云端训练、同步、哈希与关机；Astra 核验报告并冻结评测资源分工。

### B8 云端训练事实

- AutoDL 恢复后使用 `/root/.unsloth/studio/unsloth_studio/bin/python` 执行同一 96 条的
  48-step 对照：requested epochs 2、effective epochs 0.5、batch 1、16,384 context、
  INT8 LoRA/BF16、`lr=1e-4`、seed 3407、checkpoint 24、`final_only_v1`。
- runner exit 0，training/reload 为 PASS，merge 为 SKIPPED，eval 为 NOT_RUN。训练耗时
  `501.992s`，处理 `494,799` tokens，吞吐 `985.672 tokens/s`；峰值 allocated/reserved
  为 `28,146,298,368/32,067,551,232` bytes。
- 本地 `artifacts/b8-96-step48-20260916-official` 对远端 SHA256 清单复算
  `1,656/1,656` 一致。远端执行 `shutdown -h now` 返回 0，随后 SSH 拒绝连接。

### Windows 推理资源边界

- 本地 true-merged GGUF `Q8_0` + llama.cpp 已用 65,536 context 跑完公开 dev，可作为
  15GB 左右可用显存上的常规 64K 推理与最终 benchmark 路径。
- 同机 HF Transformers + BitsAndBytes INT8 + LoRA 并不具有相同显存曲线。B6 长题诊断
  基座加载约 allocated/reserved `11.54/11.58` GB，挂 adapter 后约 `11.71/11.93` GB，
  生成峰值约 `15.69/17.77` GB；B8 final 同信封运行时，`nvidia-smi` 现场达到
  `16,038/16,376 MiB` 和 100% 利用率，进程 private memory 约 22.2GB。
- 这不是“INT8 等于 BF16”或量化失效的证据。HF 路径额外持有量化元数据、非量化层、
  adapter、CUDA/PyTorch 运行时、KV cache 和 attention workspace；Windows WDDM 会在物理
  显存耗尽时借用共享系统内存，使任务能继续但吞吐显著降低。

### 后续操作结论

- 本地 64K 完整回归优先使用 true-merged GGUF `Q8_0` + llama.cpp。
- HF INT8 + adapter 在本地仅用于少量串行哨兵；多题长评测或对吞吐有要求时使用 32GB
  Linux GPU。两条路径必须分别记录，不能因为都叫“8 bit/Q8”而互换显存和性能结论。
- B8 final 的三题 HF 诊断结果见下一节；本节只记录资源现场。

## 2026-09-16：B8 final HF INT8 三题评测完成但后端门失败

角色：Luna Max 执行 AutoDL 公开 dev 哨兵、证据同步、哈希复核与关机；本条只记录已验证事实，不替 Astra 做文学或路线判断。

### 输入与执行事实

- 远端 GPU 为 `NVIDIA GeForce RTX 4080 SUPER`，显存 `32760 MiB`；启动前未发现同类训练或评测进程。系统盘可用约 `3.6G`，数据盘可用约 `1.5G`。
- 模型为 `/root/autodl-tmp/unsloth/models/qwopus-v3`，adapter 为
  `/root/sparkpen-b8-96-step48-20260916-official/sft/checkpoints/adapter`；模型
  `model_type=qwen3_5`、架构为 `Qwen3_5ForConditionalGeneration`。评测报告记录了模型配置、
  分片、tokenizer 与 processor 的逐文件 SHA256；adapter tree SHA256 为
  `97acc72b1d1054eef8ce585243694d975ed0a49eb93d44b9fd98abe41b7fa21c`。
- 入口为 `autodl/run_b8_hf_sentinels_once.sh`。远端 `bash -n` 与 dry-run 均 PASS，三题顺序为
  `dev_real_02_l3600`、`dev_real_07_l3600`、`dev_real_01_l1200`；固定 `65536` 总窗口、
  每题 `3072` completion tokens、greedy、seed `3407`、`efficient-expanded-gqa`，单次加载、
  不训练、不读 blind、不跑 baseline、不 merge/Q8。
- formal runner 与 offline scorer 的本地/远端 SHA256 一致；远端旧版 `freeze_eval.py` 先备份为
  `freeze_eval.py.bak.7d098af48775a40018d7237d885c88226c7aa617f9fe974d9e5369144129c9bf`，
  再上传本地安全修订。公开 dev SHA256 为
  `0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9`。

### 已验证结果

- 模型加载成功，`training_performed=false`、`load_in_8bit=true`、adapter 只读加载；三题实际
  均完成 `3072` tokens，生成总耗时 `1863.350069s`，吞吐 `4.9459305 tokens/s`，峰值 allocated/
  reserved 为 `15638765056/15967715328` bytes。
- 三题生成均为 `eos_token_found=false`、`generation_limit_hit=true`、`finish_reason=length`：
  `dev_real_02_l3600` 正文 `2464` 字符、`ngram_repeat=0.6856`、`dup_para_ratio=0.7987`；
  `dev_real_07_l3600` 正文 `2423` 字符、`ngram_repeat=0.2269`、`dup_para_ratio=0.2258`；
  `dev_real_01_l1200` 正文 `1887` 字符、`ngram_repeat=0.3724`、`dup_para_ratio=0.6811`。
  三题离线 score 的 `hard_pass`、`format_pass`、`length_fit_30` 均为 false；score-only 本身
  status 为 PASS，未读取 blind。
- runner 顶层 `eval_report.status=FAIL`，唯一错误为请求的
  `efficient-expanded-gqa` 已安装但 `engaged_prefill_calls=0`，未命中任何 GQA prefill；
  没有 OOM、训练或重复生成。该硬门失败使本轮不能登记为通过的评测结果。

### 证据与边界

- 外部总日志与退出码已复制到远端输出 `evidence/`；实际 runner exit code 为 `1`。远端输出
  `SHA256SUMS` 覆盖 `669` 个普通文件（不含清单自身），远端 `sha256sum -c` 全部通过。
- 已同步至本地 `artifacts/b8-hf-sentinels-20260916-failure/`；本机复核结果为
  `listed=checked=actual_files=669`，`extras=missing=bad=0`，清单 SHA256 为
  `e1996aa86de0147894ab2b7cfc29212d2508d80189dbc41e5fb547f5edafc517`。
- 本轮未修改模型或 adapter，未训练、未读取 blind、未跑 baseline、未 merge/Q8，未因触顶重跑。
- 已执行 `shutdown -h now`；PowerShell 记录该 SSH 调用退出码为 `-1`（远端主动关闭连接），随后唯一一次确认以 SSH 退出码 `255` 返回 `Connection refused`。AutoDL 平台计费状态仍以控制台为准。

## 2026-09-16：推理围栏复核与 B9 低学习率实验冻结

角色：Astra 复核 B8 证据、推理资源边界与下一实验；本节不改写 B8 原始产物。

- B8 三题的重复证据与停止证据必须分开解释。`dev_real_02_l3600` 和
  `dev_real_01_l1200` 在可见的 3,072-token continuation 内已出现高段落重复，足以判定
  机械循环；三题均未 EOS 则受人为生成上限污染，只能表述为“在 3,072 预算内未结束”。
- 3,072 来自本地 HF fail-fast 诊断，不是 32GB 云端的显存边界。云端 B8 HF 推理峰值仅为
  allocated/reserved `15.64/15.97 GB`；继续沿用本地围栏会制造停止能力假阴性。
- 当前资源分工冻结为三档：本地 GGUF Q8_0 使用 65,536 总上下文；HF INT8+adapter 长题
  评测放 32GB 云端；INT8 LoRA 训练继续使用已实测峰值约 30GB 的 16K/batch 1 配方。
- 活跃 HF 评测默认值统一为 `65,536 context / 12,288 max_new_tokens`；12,288 只防无限循环，
  触顶仍登记为基础设施截断。离线评分器默认上下文同步为 65,536。32-token reload、
  1,024-context load health 和 AGY 30 分钟卡死保护不承担质量评测，继续保留。
- B8 只覆盖半个 epoch，连 1,200 字符正对照也循环；96-step 与 192-step 又显示训练强度升高
  后长端回归。下一实验 B9 固定同一 96 条及其余训练变量，使用
  `96 steps / 1 epoch / lr=5e-5`。B5 step-96 属于 192-step 调度中点，故 B9 比较只能称
  高价值配方对照，不能称严格单因素学习率消融。
- B9 训练入口、冻结检查器、三题云端 HF 入口和回归测试已建立；不授权 baseline 重跑、
  blind、扩数据、DPO/RL 或 27B。

## 2026-09-16：B9 final 正式 HF 评测失败，建立单实例 batch 诊断路径

角色：Luna Max 执行训练、评测、同步与关机；Astra 复核文学/单元边界并决定下一分支。

### B9 已验证结果

- B9 使用同一 96 条、`96 steps / 1 epoch / lr=5e-5`、INT8 LoRA + BF16 compute、16K、
  batch 1、seed 3407 与 `final_only_v1`。训练耗时 `1103.40s`，吞吐 `1103.32 tokens/s`，
  峰值 allocated/reserved 为 `28,325,428,736/31,744,589,824` bytes；step-48、final 与
  adapter 独立重载均通过，本地同步清单 `42/42 MATCH`。
- final 三题使用 HF INT8+LoRA、65,536 总上下文、12,288 completion-token、greedy。
  `dev_real_02_l3600` 与 `dev_real_01_l1200` 均生成满 12,288 tokens，正文分别为
  `11,915/11,173` 字符，n-gram/段落重复分别为 `0.8738/0.9214` 和 `0.9339/0.9503`；
  两者均为明显 ARC 块机械复制。
- `dev_real_07_l3600` 在 3,766 tokens 自然 EOS，正文 3,671 字符，重复率仅
  `0.0206/0.0152`；但人工阅读发现它越过当前 Story Unit 写到 Level 1，违反停止边界。
  因此机器 `hard=3/3、format=3/3、usable=1/3` 不能代表产品可用，真实可用接近 `0/3`。
- HF 生成耗时 `5232.11s`、总计 28,342 completion tokens、吞吐 `5.4169 tokens/s`；
  单路峰值 allocated/reserved 为约 `15.64/15.97 GB`。final 已淘汰，不支付完整 8 题、
  merge 或 Q8 成本。

### 为什么 checkpoint 诊断使用 HF INT8，而最终门使用 Q8

- 中间 checkpoint 是 LoRA adapter。HF INT8 可以直接在同一基座上切换 adapter，适合低成本
  判断“问题是否已经存在于训练产物”；若每个 checkpoint 都做 true merge + GGUF Q8，会重复
  支付合并、转换、磁盘和整模传输成本，并把训练差异与量化/后端差异混在一起。
- GGUF Q8_0 + llama.cpp 是实际部署形态，所以只有候选通过 HF 快速门后，才用 true-merged
  Q8 做最终同后端价值判断。两者不是谁更高级，而是分别承担训练归因和部署验收。

### 并发提速与下一节点

- `formal_sft_runner.py` 新增 `--eval-batch-size`。实现为单模型实例、左填充、EOS 作为 padding、
  attention mask 屏蔽 padding，并按每条结果的首个 EOS 独立截止；报告新增 requested/effective
  batch、每批 task IDs、批耗时、completion tokens/s 与批峰值显存。
- 无 GPU/CPU 假模型回归覆盖三条不同 prompt 长度、单次 generate、独立 EOS 和触顶语义；
  相关聚焦测试 `18 passed`，Python 编译与 B9 Bash 语法检查通过。
- 下一步使用 B9 `step-000048` 跑同三题，`SPARKPEN_EVAL_BATCH_SIZE=3`。只有三题通过且
  峰值留有余量，完整 8 题才真正使用 batch=4；三题设置 4 只能得到 effective batch=3，
  不能宣称“四路已验证”。若 step-48 仍失败，停止纯超参路线，转数据/损失单变量修正。

## 2026-09-16：B9 step-48 串行失败，batch=3 只形成性能证据

### 两次运行必须分开解释

- 第一次运行实际使用 `checkpoint-eval-int8-lora-v1`、`inference_concurrency=1`，是权威串行
  质量结果，不是 batch=3。三题总生成 16,002 completion tokens，耗时 `2931.66s`，吞吐
  `5.4583 tok/s`，峰值 allocated/reserved 为 `15.64/15.97 GB`。
- 串行 step-48 的结果为：`dev_real_02_l3600` 生成满 12,288 tokens、正文 10,081 字符并
  严重循环；`dev_real_07_l3600` 自然 EOS，但正文仅 1,502/3,600 字符且写到 Level 1；
  `dev_real_01_l1200` 自然 EOS，但正文仅 347 字符且 ARC 解析为空。汇总为
  `format=1/3、length=0/3、usable=0/3`。这已经足以淘汰 step-48。
- 第二次才使用 runner v2、requested/effective batch=3。峰值 allocated/reserved 为
  `23.56/24.57 GB`，现场约余 8.5GB；三条有效 completion 共 17,875 tokens，耗时
  `2891.25s`，有效吞吐 `6.1825 tok/s`。

### batch 输出漂移与效率结论

- batch=3 相比串行在相同 greedy/seed 下发生了不可忽略的输出漂移。两个较短序列在一段完整
  正文之后再次输出 `</think><conception>...` 并从头重启，最终评分 `format=0/3`；这不是
  可接受的逐题数值微差。当前 Qwen3.5 + HF INT8 + 左填充 batch 路径不能当作权威质量后端。
- 有效 completion 吞吐仅提升约 13.3%，wall time 仅缩短约 1.4%。原因是三题长度差异大且
  一道循环题始终跑满 12,288，整个 batch 受最长序列支配；较短序列 EOS 后仍伴随整批解码，
  所以 batch 并未带来接近三倍的计费效率。
- 从基座+adapter reserved `11.90GB` 到 batch=3 峰值 `24.57GB` 的增量粗略外推，batch=4
  可能约 28--29GB，batch=5 接近 33GB。该估算未覆盖题长变化、allocator 碎片和瞬时 workspace，
  因而“现场还剩 8.5GB”不等于 batch=5 稳定可用。候选已失败，本轮没有继续压测价值。

### 路线决定

- step-48 表现为协议未学稳、欠写和局部循环；final 表现为协议学会但长 ARC 严重循环，小说
  越过当前 Story Unit。停止继续只调学习率/步数，不跑完整 8 题或 batch=4/5。
- 下一阶段进入 B10 设计门。优先补充少量短 ARC 自然终止锚点与明确 Story Unit 停止边界，
  再在数据增量、短样本 oversampling、EOS/收束段 loss 加权中只选择一个主要变量。
- 本轮产物位于 `artifacts/b9-step48-hf-batch3-20260916-official-20260916/`（串行）和
  `artifacts/b9-step48-hf-batch3-20260916-official-rerun-20260916/`（batch=3）。远端已执行
  关机；未读取 blind、未训练、未 merge/Q8、未启动 27B。
## 2026-09-16：从单变量洁癖转为 B10 成功率优先终止锚点配方

角色：Astra 负责证据复核、假设冻结和实验设计；本节点没有调用 AGY、训练、启动 AutoDL、
读取 blind、merge/Q8 或进入 DPO/RL/27B。

### 触发事件与路线转折

- B9 step-48 与 final 在同一 96 条上没有出现可用甜点：弱 checkpoint 协议未稳且已有长端
  循环，final 学会格式后两个 ARC 严重循环，小说越过当前 Story Unit。继续只调步数或学习率
  的信息增益已经很低。
- 用户明确项目首先服务面试、简历和后续应用论文，应先以最高成功率获得首个大致有效路线，
  再做严格消融和小幅精修。研究流程因此从“每轮只改极窄单变量”调整为“探索阶段允许同一
  机制链的低风险组合配方；候选成功后再拆变量”。

### 新发现与输入证据

- 原组合目录保留了 `excluded_short_control_r2_16.jsonl`。逐行核验确认其不是失败样本，而是
  因中长专项被隔离的 16 条合规 `u04`：16 个既有项目、小说/剧本各 8 条、目标
  `900 x 8 + 1200 x 8`，格式、长度与单 Story Unit 硬门全部通过。
- 将其与原 96 条机械组合后共 112 个唯一 ID，项目集合仍为原 29 个；目标分布为
  `900:8 / 1200:12 / 1800:28 / 2600:30 / 3600:30 / 4800:4`，模式为小说 60、剧本 52。
- 新鲜全量门：data audit `112/112 PASS`；真实 chat template 下 deterministic/structure、
  prompt mask、非空 assistant target、EOS 监督均 `112/112 PASS`；最大完整序列
  `12,954 < 16,384`；正文精确重复和 8-gram Jaccard >=0.85 的高近重复均为 0。
- formal runner 本地 prelaunch 为 `READY`，准确识别 112 rows、112 steps、1 epoch、
  checkpoint 56、`lr=5e-5`，`model_load_performed=false`、eval `NOT_RUN`。

### 研究决定

- B10 固定为 `96 replay + 16 unique stop anchors`，训练配方为 112 steps、1 epoch、
  `lr=5e-5`、batch 1、16K、INT8 LoRA/BF16。禁止 oversampling 和自定义 loss，以免同时
  引入第二种高风险机制。
- 主假设是提高合规短单元自然终止 step 的曝光率，可以保留协议能力并改善自然 EOS、长度响应
  与单元停止。因为 16 条全部是 `u04`，该设计直接检验自然 EOS/短输出切换，对任意中间
  Story Unit 边界只提供间接证据。
- B10 是候选搜索，不是严格消融：样本增加同时带来 16 个 optimizer steps，成功后只能先将
  收益归于“终止锚点配方”。首个候选过门后再拆锚点位置、唯一增量、oversampling 与 loss。

### 影响文件与下一动作

- 新增冻结构建器、冻结检查器、训练 runner、串行三题 runner、对应测试和
  `research/b10-stop-anchor-rescue-design-20260916.md`；更新执行计划、决策、交接与 Agent 入口。
- 下一动作是在 32GB AutoDL 同步 B10 冻结包后先 dry-run，再执行训练。final 只先跑三个公开
  哨兵，全部自然 EOS、格式通过、零严重重复、零跨单元且至少 2/3 长度命中才扩完整 8 题。
  任一长题复现历史同型机械循环即淘汰并关机，不为失败候选支付 merge/Q8 成本。

## 2026-09-17：B10 工程成功但假设失败，短组尾锚点不足以修复长端停止

角色：Luna Max 负责低频监控、确定性核验与离线评分；Astra 负责原始输出复核、假设判定与
下一阶段收口。

### 输入与运行事实

- B10 使用 96 条 replay 加 16 条唯一短 `u04` 锚点，固定 112 steps、1 epoch、`lr=5e-5`、
  batch 1、16K、INT8 LoRA/BF16。训练 `PASS`，step-56/final adapter 与 final 重载均通过。
- 训练耗时 `986.03s`、吞吐 `1152.53 tokens/s`；峰值 allocated/reserved 为
  `28,323,202,560/32,954,646,528` bytes。32GB 单 vGPU 配方继续证明可行且接近显存上限。
- final 两个 3,600 字符长题在 65K/12K、greedy、batch 1 下均触顶且无 EOS；正文
  `13,062/15,361` 字符，n-gram/段落重复为 `0.9218/0.9119` 与 `0.8056/0.8574`。
  原始文本确认是段落/句块机械复制，不是合理的超长展开。

### 中断与证据处理

- 三题包装进程在第三题前退出，没有 traceback、OOM、`eval_report.json` 或原定总评分。已完成
  的前两题各自有完整 12,288-token 结果；补做两题 score-only，得到自然 EOS `0/2`、长度命中
  `0/2`、usable `0/2`。由于门槛规定任一长题同型循环即淘汰，未为第三题重复支付推理成本。
- final 相比 B9 final 有强度回归，触发预注册的 step-56 诊断。step-56 前已实际看过 10/16
  条新增锚点，但最难 ARC 题仍触顶、无 EOS、严格解析为空，正文 13,615 字符，重复率
  `0.8124/0.8232`。因此没有补跑其余 checkpoint 题。

### 研究判断与影响

- 拒绝强命题：“当前普通 mean CE 下，加入 16 条短组尾 `u04` 锚点足以修复长端停止。”
  训练基础设施通过而模型行为失败，使这次失败具有研究价值，不是一次无效跑批。
- B10 没有检验中间单元边界数据，也没有改变 loss，不能声称所有边界正例或 SFT 均无效。
  下一阶段不继续堆短文或搜索步数，转 B11 本地 loss 设计门，区分 EOS 单点监督稀释与完整
  收束段监督不足，并设置过早 EOS/短输出退化护栏。
- 本地产物位于 `artifacts/b10-stop-anchor-112-20260916-official/`，关键 adapter 与原始生成已
  对照远端 SHA256。完整报告见 `research/b10-stop-anchor-rescue-result-20260917.md`。

## 2026-09-20：B11 EOS×16 本地设计门完成

### 设计冻结

- B11 复用 B10 完全相同的 112 条数据和顺序，固定 `112 steps / 1 epoch / lr=5e-5 / batch 1 /
  16K / INT8 LoRA + BF16 / seed 3407`，保存 step-56 与 final；唯一变量是受监督 EOS token
  的 loss 权重 `16`。
- causal loss 在 shift 后使用 `w(EOS)=16、w(other)=1、w(ignore)=0`，以有效 target 权重和
  归一化。uniform 仍走模型内置 mean CE。研究设计、H0/H1 和解释边界见
  `research/b11-eos16-loss-design-20260920.md`。

### 本地证据

- 真实模板 audit：112 个 EOS / `263,294` assistant target tokens，target 范围 `843–4,533`；
  普通 EOS token 池占比 `0.042538%`，EOS×16 加权后约 `0.676293%`。
- `test_b11_loss.py` 在 Torch 环境为 `6 passed`，新增测试确认最后 EOS label 在 causal shift
  后实际权重为 16、uniform 权重和 loss 路径不变；B11 sentinel/audit/runner 聚焦测试为
  `9 passed`。
- `autodl/run_b11_eos16_once.sh` 与 `autodl/run_b11_hf_sentinels_once.sh` 的 shell 语法、
  Python 编译、`git diff --check` 和 dry-run 均通过；云端实际训练与哨兵结果见本日志下一节。

### 研究边界

- 哨兵固定三题串行 `65K/12K` greedy，逐题离线评分；无 EOS/触顶、严格格式失败、重复率
  `>=0.30` 或短题正文 `<840` 即 EARLY_STOP。该护栏用于排除“靠过早结束换表面成功”，
  不能替代后续人工边界与文学复核。
- B11 只检验 EOS 单点监督稀释，不能证明收束段、Story Unit 中间边界或通用文学质量已经改善。

## 2026-09-20：B11 EOS×16 云端训练通过，首题哨兵早停失败

### 云端训练与修复

- 首次正式训练因 `sft-data-gen/b11_loss.py` 在完整 `logits.float()` 上计算普通交叉熵，额外申请约
  `9.86 GiB` 显存并 OOM。修复为 CUDA 路径使用 Unsloth `Fast_CrossEntropyLoss`，保留普通
  PyTorch CE 回退；EOS×16 的权重定义未改变。
- 修复后正式训练目录为
  `/root/autodl-tmp/unsloth/outputs/sparkpen-b11-eos16-112-20260920-agent2-fused/`。
  `training_report.status=PASS`：112/112 steps、112/112 samples、batch 1、`EOS×16`，
  `eval=NOT_RUN`、`merge=SKIPPED`、reload `PASS`；step-56 与 final adapter 均存在。
- 峰值显存为 allocated `28,322,525,696` bytes、reserved `31,566,331,904` bytes。run 内无
  merged 目录和 blind 文件，GPU 进程已退出。

### 哨兵结果与决定

- 三题串行哨兵只生成首题 `dev_real_02_l3600` 即触发 `EARLY_STOP`，quality gate 为 `FAIL`：
  生成触顶 `12,288` tokens 且无 EOS，严格格式失败原因为 `parenthetical_action`，
  `ngram_repeat=0.7792`、`duplicate_paragraph_ratio=0.8307`。后两题未继续生成。
- gate 证据位于
  `/root/autodl-tmp/unsloth/outputs/sparkpen-b11-eos16-112-20260920-agent2-fused/hf-sentinels/sentinel_gate.json`。
  该结果拒绝“EOS 单点×16 已修复长端自然终止”的命题；不能据此外推收束段监督、Story Unit
  中间边界或通用文学质量。

### 复核

- Unsloth 环境聚焦测试 `10 passed`；sentinel/audit 聚焦测试 `5 passed`；Python 编译、
  `git diff --check`、真实 CUDA fused CE 前向/反向及 EOS×16 梯度验证均通过。
- 由于首题已满足预注册早停条件，没有继续完整 dev、score-only、merge/Q8、blind、AGY、DPO/RL、
  27B 或关机流程。正式训练工程门通过，但候选行为门失败，B11 在本节点停止并保留证据。

## 2026-09-20：B11-D1 部署相似采样解码诊断仍失败

### 诊断设计与实现

- B11 greedy `FAIL` 保持不变。为区分训练故障与解码循环吸引子，`formal_sft_runner.py evaluate`
  新增 `--temperature`（默认 `0`）和 `--top-p`（默认 `1`）；temperature=0 使用
  `do_sample=false`，正值使用 `do_sample=true` 并透传 `temperature/top_p`。温度 `[0,2]`、
  top-p `(0,1]`，NaN/无穷值拒绝；配置、模式和实际数值写入 run/eval 报告。
- 新增 `autodl/run_b11_d1_decode_once.sh`，每次只运行一个公开题并生成独立配置、原始生成、
  sentinel 评分、score-only 和 gate，禁止训练、blind、merge/Q8。相关聚焦测试、Python 编译
  与差异检查均在本地 `unsloth` 环境执行。

### seed=3407 结果

- 固定 B11 final adapter、`dev_real_02_l3600`、65K/12K、batch 1、seed `3407`、
  `temperature=0.6`、`top_p=0.95`。远端输出为
  `/root/autodl-tmp/unsloth/outputs/sparkpen-b11-d1-decode-t06p095-seed3407-20260920-agent2/`，
  本地证据为 `artifacts/b11-d1-decode-t06p095-seed3407-20260920-agent2/`。
- 生成自然 EOS，未触顶，严格格式通过；正文 `1,497/3,600` 字符，
  `ngram_repeat=0.0063`，但 `duplicate_paragraph_ratio=0.4444`，超过 `0.30` 门限，
  因此 gate=`EARLY_STOP`、quality=`FAIL`、`usable=0`。score-only 的基础文件为 `PASS`，
  但 `length_fit_30=0`，不能抵消质量门失败。
- D1 说明采样改变了 B11 greedy 的无 EOS/高 ngram 复读形态，但仍出现欠写与段落重复；这既
  不能覆盖 greedy 基准 FAIL，也不能证明部署或产品质量通过。首题失败后未运行 seed 3408/3409
  或其它题。

### 资源收口

- 已拉回 run config、eval report、原始生成、sentinel scores、score-only 和 gate；随后执行
  `shutdown -h now`，SSH 复核得到连接关闭。没有读取 blind、训练、merge/Q8、AGY、DPO/RL 或
  27B。

## 2026-09-20：长生成论文复核纠正了 B11 失败归因

### 为什么回到论文与原始指标

B10、B11 greedy 都在 12,288 tokens 触顶并复读，B11-D1 sampling 却自然 EOS、只写 1,497
字符。旧 gate 又报告 `duplicate_paragraph_ratio=0.4444`。三种现象被笼统写成“长度与重复都
失败”，无法回答下一次应改数据、loss 还是解码。Astra 因此读取 13 篇全文，并直接检查 validator
与原始生成，而不是继续搜索 EOS 权重。

### 关键纠偏

- validator 对整份 ARC 源码计算段落重复；44 次 `[旁白]` 被当成重复段落。对解析后可见正文
  重算，B11-D1 的精确段落重复是 `0.0222`，8-char n-gram 是 `0.0063`。旧 `0.4444` 是评测
  缺陷，不是文学事实。
- B11-D1 仍失败：`1,497/3,600`，相对误差 `58.42%`。采样解决了表层循环，却暴露 EOS×16
  下的早停和叙事展开不足。
- B10 不是同一种误报。其两题可见正文段落重复约 `0.9157/0.8637`，n-gram
  `0.9218/0.8056`，属于真实机械循环。

### 论文提供的解释

- Holtzman/Welleck：开放生成的 greedy/beam 容易进入重复吸引子；sampling 是产品解码，
  unlikelihood 是 sampling 后仍复读时的训练候选。
- Repetition In Repetition Out：训练数据重复会被模型放大；必须审计 target，不能只调推理参数。
- LongWriter：有效输出上限主要随 SFT target 长度分布建立；长数据消融对长度分影响巨大。
- EOS weighting：B11 的 loss 有直接先例，但原论文只控制摘要上限；高权重会缩短并可能损伤质量。
- LongDPO/Writing-RL：长篇偏好或 RL 应建立在强 SFT 上，使用成对或分步信号，不用一个绝对文学分。
- WritingBench/VOLTBench：质量 rubric 应随任务变化；长度稳定必须多 seed，而不是单次成功。

### 流程改进与下一步

- 修复 validator，使 n-gram 和段落重复都只统计可见正文；先红后绿的两个回归测试覆盖结构标签
  与真实复读。
- 产品主评测改为部署一致 sampling；greedy 保留为退化压力诊断。单 seed 只快筛，晋级候选至少
  三 seed。
- 暂停 EOS×4/×8。下一步只跑 B10-D2：同一 B10 EOS×1 adapter、同一长题、
  `temperature=0.6/top_p=0.95/seed=3407`。这一题能最高效地区分解码循环与训练/数据问题。
- 正式综述：`research/long-generation-repetition-strategy-review-20260920.md`。13 篇引用核验为
  `13 verified / 0 mismatched / 0 not_found / 0 retracted`。

### 可迁移经验

训练失败前先验证指标是否测了声称的对象；同一表面症状要按“模型、解码、数据、评测器”四层
拆因。便宜且能改变路线的对照应早于新训练，否则单变量实验也可能围绕错误指标连续优化。

## 2026-09-20：B10-D2 解除解码循环假设，暴露长题内容容量混淆

角色：Luna 完成远端确定性运行和证据拉回；Astra 复核原始文本、门禁语义与下一实验设计。

### 输入与事实

- B10 EOS×1 final、`dev_real_02_l3600`、`temperature=0.6/top_p=0.95/seed=3407`，
  65K/12K、HF INT8+LoRA、batch 1；不训练、不读 blind、不 merge/Q8。
- 结果自然 EOS、严格 ARC 通过，正文 `1,250/3,600`，`ngram_repeat=0.0045`，可见正文
  段落重复 `0.0`，`usable=0`。生成耗时 `390.36s`，峰值 allocated/reserved 为
  `15,638,758,400 / 15,967,715,328` bytes。
- 原始文本完成三处涂改检查、三度偏差推断、镜中暗码确认、带走密卷和离场。B11-D1 同题
  `1,497` 字，多出的约 247 字没有带来相称的新剧情推进。

### 纠偏与工程动作

- B10 greedy 的机械循环具有解码依赖，不能再写成部署 sampling 下必然复读。
- 该题是单人、低张力、静态发现链。自然结束后的 1,250--1,497 字既可能来自模型欠写，也可能
  来自题目内容容量不足；当前证据不能区分两者。
- 旧 sentinel 只检查自然 EOS、格式、严重重复和短题最低字数，因此把本题写成
  `candidate_quality_gate=PASS`，与正式 score 的 `length_fit_30=0/usable=0` 冲突。现已拆分
  `anti_degeneration_status`、`length_fit_30` 与 `product_quality_status`，并同步三个云端 runner。
  聚焦 sentinel 测试 3 项通过；sentinel、formal runner、validator 与 offline compare 共 28 项
  通过；三个 shell 均通过 `bash -n`。完整 benchmark 因本地 unsloth 环境缺少非本轮依赖
  `fastapi` 在收集阶段中止，未据此修改训练环境。

### 下一动作与停止条件

保留 `dev_real_02_l3600` 作为低容量自然收束和防注水诊断题，不再作为 3,600 字主门。下一轮
只比较 B10/B11 在公开 `dev_real_07_l3600` 上的部署一致 sampling；该场含坠落、污染、自检、
计时锚定和纪律建立，事件容量更高。双 adapter 路径身份、单 seed runner 与四项产品门已冻结，
相关 30 项测试、Python 编译、shell 语法和差异检查通过，现可启动 AutoDL。开机后只做秒级路径
dry-run，随即进入双候选推理。任一候选只有自然 EOS、格式、反退化与 Hit@30% 同时通过，才补
seed 3408/3409。暂停新训练、EOS 搜参、扩数据、blind、merge/Q8、DPO/RL 与 27B。

## 2026-09-21：高容量长题单 seed 快筛完成，EOS×16 路线淘汰

角色：Luna Max 负责远端终态监控、JSON 核验与关机；Astra 负责机器证据验收与研究边界。

### 运行与机器事实

- 公开题 `dev_real_07_l3600`，固定 `temperature=0.6/top_p=0.95/seed=3407`、65K/12K、
  batch 1，依次运行 B10 EOS×1 与 B11 EOS×16。入口 `exit_code=0`，
  `comparison.status=COMPLETE`，`three_seed_authorized=[]`。
- B10：自然 EOS，正文 `2,204/3,600`，相对误差 `38.78%`，格式与反退化通过；
  `ngram_repeat=0.0041`、可见正文段落重复 `0.0833`、`usable=0`。生成 `2,647` tokens，
  单批 `619.53s`，峰值 allocated/reserved 为 `15,414,872,064/15,862,857,728` bytes。
- B11：生成满 `12,288` tokens、无 EOS，正文 `14,955` 字符，相对误差 `315.42%`；
  `ngram_repeat=0.8320`、段落重复 `0.8738`，反退化/长度/产品门全部失败。单批
  `2,649.77s`，峰值 allocated/reserved 为 `15,415,064,064/15,862,857,728` bytes。
- 两侧均未读 blind、未训练、未 merge/Q8。执行完 GPU 为 `0% / 1 MiB`，随后执行关机并复核
  SSH 已断开。

### 决策与证据边界

- B11 EOS×16 在低容量题表现为自然结束但严重欠写，在高容量题又回到触顶机械循环，未产生稳定
  长度控制；该路线淘汰，不搜索 EOS×4/×8/×16。
- B10 是当前行为最稳定的候选，但 `2,204` 未达到预注册 Hit@30% 下界 `2,520`。不能因只差
  316 字事后放宽阈值，也不能授权三 seed。
- 该历史监控节点当时只核验了 comparison、gate、score 与 eval report，尚未读取或拉回原始正文；
  因此当时的语义完整性、第二人称质量、事实遵循和软重复保持 `unknown`，不能回溯改写为文学
  结论。随后原文已在本日志新增节点中完成拉回与验收。

### 后续动作

远端原始证据保留在
`/root/autodl-tmp/unsloth/outputs/sparkpen-b10-b11-capacity-probe-seed3407-20260920/`。
当时的计划是不为几 MB 文件单独重启付费实例，必要开机后先拉回两份生成再做原文验收；该计划
已在本日志随后新增的 2026-09-21 节点完成。新训练、扩数据、三 seed、blind、merge/Q8、DPO/RL
与 27B 仍保持冻结。

## 2026-09-21：B10/B11 原始正文验收完成，转向上下文归因

角色：Astra。输入为已拉回的 B10/B11 完整 `sft_generations.jsonl`、真实 `data-dev-subset.jsonl`
和机器评分报告。

### 新增原文证据

- B10 在 `<think>` 中正确识别当前单元禁止提前出现实体；正文完成坠入、机械表、痛觉自检、
  环境参数、指南针、杏仁水和探索纪律，最终自然 EOS，正文实测 2,204 字符。主要缺陷是杏仁水
  “半瓶”与“1/3 瓶”矛盾、物理结论过度绝对化和说明式模板语言。它是完整可审草稿，不是产品
  质量通过。
- B11 在 `<think>` 阶段主动规划笑脸实体，违反当前 Story Unit 的禁止提前约束；正文约 2,377
  字符处引入笑脸，随后把同一避险段落复制约 13 次，`“滴答。”`出现 123 次，触顶 12,288
  tokens、无 EOS，且未兑现杏仁水和探索纪律。故障发生在场景边界决策之后，不是单独的 EOS
  数值不足。

### 研究判断

完整 harness context 同时注入全局世界观、全量角色和后续 beat，而当前单元要求只写主角并
禁止未来实体。该冲突是真实协议压力，不能凭机器长度分数忽略；但 B10/B11 是不同 adapter，
尚不能把 B11 的泄漏唯一归因于 context。B10 在高事件容量题约 2,204 字自然结束，也不能
证明它缺少 3,600 字展开能力，因为本场可能已完成自然事件链。

### 下一步与停止条件

不再搜索 EOS×4/×8/×16，不启动新训练、DPO/RL 或 27B。先用同一 B10 adapter、任务、seed、
sampling、预算做 A（真实完整 context）/B（保留当前事实的场景投影 context）对照，可选 C（仅
增加当前契约优先级声明）诊断。比较事件覆盖、未来实体泄漏、自然 EOS、正文长度和重复指标。
若投影显著改善边界遵循，下一批训练数据加入“完整 context 下当前单元优先”的正例；若无差异，
先重做高容量 dev 题或长事件链数据分布，再选单一训练变量。完整实验设计见
`research/b10-b11-raw-text-acceptance-20260921.md`。

### 当前方法计数（限定本问题）

已实际执行 8 类方法、7 个可区分 SFT 候选：数据规模/长度分布、训练强度/学习率、短终止锚点、
EOS×16、sampling 对照、生成预算/上下文扩展、低/高事件容量题、可见正文重复统计纠偏。fused CE、
sampling runner 和 validator 修复是工程证据修复，另行计数；unlikelihood、DPO/SimPO、GRPO/RL、
LDPE/Hansel/GLoBo 尚未真正尝试。
