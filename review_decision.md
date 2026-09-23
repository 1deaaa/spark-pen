# R1 旗舰研究复核决策

## 2026-09-21 高容量题机器验收：淘汰 B11，B10 暂不晋级

1. B10/B11 在相同公开小说题、prompt、sampling、seed 与预算下完成单 seed 快筛。本轮评测阶段未
   训练、未读 blind、未 merge/Q8；比较的是两个已训练 adapter/loss 配方。
2. B10 自然 EOS、格式与反退化通过，正文 `2,204/3,600`，相对误差 `38.78%`；距 Hit@30%
   下界仅 316 字，但门槛是预先冻结的，不能事后放宽。B10 保留为当前最优候选，不晋级三 seed。
3. B11 触及 12,288-token 上限、无 EOS并严重复读，正文 `14,955` 字，n-gram/段落重复
   `0.8320/0.8738`。结合 B11 greedy 在另一题的同型失败与 sampling 低容量题的欠写，EOS×16
   没有形成稳定长度控制，路线淘汰。
4. 原始正文已从云端拉回并完成核对。B10 的正文走完本场主要事件链后自然收束，但有杏仁水
   数量矛盾和说明式表达；B11 的 `<think>` 已计划引入当前场景禁止的笑脸实体，正文随后重复
   同一段块约 13 次。两者都不能替代多 seed 或文学盲评。

决定：当前不启动新训练或三 seed。先做已有 B10 adapter 的完整 context 与当前场景投影 context
单变量对照，区分上下文冲突和内容容量；在此之前不扩数据、不做 DPO/RL。
机器结果报告：`research/b10-b11-capacity-probe-result-20260921.md`。

原文验收与实验设计：`research/b10-b11-raw-text-acceptance-20260921.md`。

## 2026-09-20 B10-D2 验收：解码循环解除，但原长题内容容量不足

1. B10 EOS×1 final 在 `dev_real_02_l3600`、`temperature=0.6/top_p=0.95/seed=3407` 下
   自然 EOS、严格 ARC 通过，正文 `1,250/3,600`，`ngram_repeat=0.0045`，可见正文段落重复
   `0.0`。这推翻了“B10 在部署解码下必然机械循环”，但没有通过产品长度门。
2. 原始输出已完整完成三处涂改检查、暗码确认与带走密卷；B11 多出的约 247 字主要是解释和
   动作复述。`dev_real_02_l3600` 的单人静态发现链不足以单独证明 3,600 字展开能力。
3. 旧 gate 将反退化 `PASS` 写成 `candidate_quality_gate=PASS`，与 `usable=0` 冲突。后续评分
   明确拆为 `anti_degeneration_status`、`length_fit_30`、`product_quality_status`；早停控制流
   仍看反退化门，候选晋级必须看产品质量门。
4. 决定：暂停 EOS×4/×8/×16、新训练与扩数据。下一次付费运行只比较 B10/B11 在公开高容量题
   `dev_real_07_l3600` 上的同 seed sampling；先单 seed，四项门全过才补三 seed。

决定：双候选 runner、adapter 路径身份、公开任务和停止条件已在本地冻结并通过测试；该次
AutoDL 单 seed 快筛授权已于 2026-09-21 执行完毕。结果见本文顶部最新决策与
`research/b10-b11-capacity-probe-result-20260921.md`。

## 2026-09-20 长生成路线复核：保留总方向，纠正故障归因

1. 13 篇核心论文已读全文并完成引用核验。LongWriter 支持“长 target 分布 SFT 建立长输出”；
   Holtzman/Welleck 支持“开放生成用 sampling 诊断并缓解最大概率循环”；LongDPO/Writing-RL
   支持“SFT 稳定后再用成对偏好或 RL 改善长篇质量”；WritingBench 支持任务特定 rubric。
2. EOS×16 有 Stergiadis et al. 2025 的直接 loss 先例，但该论文只控制摘要长度上限，使用
   10k–100k 样本、最长 512 tokens、主权重 10。B11 的 112 条长 Story Unit 与权重 16 是
   明显外推，不能据此期待精确定长、反重复或文学增强。
3. validator 已纠正 ARC 结构标签污染。B11-D1 的可见正文段落重复为 `0.0222`，旧
   `0.4444` 不得再引用为正文重复证据；该题仍因 `1,497/3,600` 严重欠写而失败。
4. 决定：暂停新的 EOS 权重训练；先跑 B10-D2 单题、同 seed 的部署一致 sampling。若 B10
   sampling 接近目标而 B11 欠写，拒绝 EOS×16；若两者都约 1,500，转向训练数据长度/结尾
   分布；若 B10 sampling 仍复读，再申请 unlikelihood 或反重复偏好实验。
5. 方法模块与既有论文约有 `60–75%` 概念先例，但完整任务定义与系统实现重合不高于约
   `25%`：真实 SparkArc context、Story Unit 状态、ARC/小说双格式、工具调用与真实落盘仍是
   主要应用创新。该区间是逐层工程映射，不是论文查重率。

决定：总路线继续，但产品评测以 sampling 多 seed 为主，greedy 只作压力诊断。B10-D2 已完成；
当前仍不启动新训练、DPO/RL、merge/Q8 或 27B。

## 2026-09-20 历史决策：B11-D1 原始 gate（重复率解释已被上方纠偏）

1. formal runner 的独立 `evaluate` 增加显式 `--temperature` 与 `--top-p`，默认分别为
   `0` 和 `1`；`temperature=0` 保持 greedy，正值才调用 `do_sample=true` 并透传两个参数。
   参数范围、模式和数值均落盘；训练入口及 B11 greedy 历史结果不变。
2. 使用 B11 final adapter、公开 `dev_real_02_l3600`、65K/12K、batch 1、seed `3407`、
   `temperature=0.6/top_p=0.95` 进行部署相似解码诊断。结果自然 EOS、格式通过，
   `ngram_repeat=0.0063`，但正文仅 `1,497/3,600` 字符，
   `duplicate_paragraph_ratio=0.4444`，命中重复门，`usable=0`，质量 gate 为 `FAIL`。
3. 该结果表明 greedy 的无 EOS/高 ngram 复读形态具有解码依赖性，但采样仍然欠写并有段落
   重复，不能把 D1 写成模型可用或部署通过；B11 greedy `FAIL` 保持不变。
4. 按首题失败规则不运行 seed `3408/3409`、其它题或更大评测；不读取 blind、不训练、不
   merge/Q8、不进入 AGY、DPO/RL 或 27B。D1 是部署相似解码诊断，不是严格产品证明。
5. 证据已拉回 `artifacts/b11-d1-decode-t06p095-seed3407-20260920-agent2/`；远端执行
   `shutdown -h now` 后 SSH 复核为连接关闭。

决定：D1 不支持产品质量通过，也不覆盖 B11 greedy 结论；后续若继续，必须提出新的、可验证的
单变量研究设计。

## 2026-09-20 B11 验收：训练基础设施通过，EOS×16 未通过首题质量门

1. 远端 B11 训练严格复用 B10 的 112 条冻结数据与顺序，配置为 `112 steps / 1 epoch /
   lr=5e-5 / batch=1 / 16K / INT8 LoRA + BF16 / seed=3407`，唯一变量为 EOS loss 权重 16。
   训练、step-56、final adapter、独立重载和显存证据均为 `PASS`；训练入口未跑 eval，merge/Q8
   为 `SKIPPED`。
2. 首题 `dev_real_02_l3600` 在固定 65K/12K greedy 信封下触顶、无 EOS、严格格式失败，
   n-gram 重复 `0.7792`、段落重复 `0.8307`，命中预注册 `EARLY_STOP`。因此候选质量门为
   `FAIL`，不能把训练基础设施成功误写成模型质量成功。
3. 首次执行暴露自定义 loss 的显存实现缺陷：完整 FP32 logits CE 额外申请约 9.86 GiB；改为
   Unsloth fused CE 后在不改变实验数学定义的前提下完整训练通过。该工程修复不构成新的研究
   变量，但应保留在运行记录中。
4. 决定：B11 不支持 H1；不运行后两题、完整 dev、score-only、merge/Q8、blind、AGY、DPO/RL
   或 27B。若继续研究，先重新提出一个单变量设计并重新通过本地质量护栏。

## 2026-09-20 B11 配置冻结：只执行 EOS×16

1. B10 的 112 条数据、顺序、训练步数、学习率、seed、LoRA/BF16、16K 上下文和 checkpoint 56
   全部保持不变；B11 唯一改变是 causal shift 后受监督 EOS token 的 loss 权重为 16。
2. 本地审计显示 112 个 EOS 分布在 `263,294` 个 assistant target tokens 中，普通 token 池占比
   `0.042538%`；加权 mean 后 EOS×16 占比约 `0.676293%`。该量级足以检验稀释解释，又没有
   把 EOS 变成主要训练信号。
3. 训练默认 uniform 路径保持模型内置 mean CE；自定义路径明确使用有效 causal target 的加权
   mean，并由回归测试确认最后 EOS label 在 shift 后仍为权重 16。
4. 训练入口强制不跑 baseline/dev、blind、merge/Q8；训练后只跑三题公开哨兵。逐题离线评分
   命中无 EOS/触顶、严格格式失败、`ngram_repeat >= 0.30`、`duplicate_paragraph_ratio >= 0.30`
   或短题正文 `<840` 即早停，不把失败包装成基础设施故障。
5. H1 只有在两道长题自然结束且短题护栏通过时才算支持；任何早停、严重欠写或格式/复读退化
   都保留为 H0/反证证据。即便通过，也不直接授权完整 dev、merge/Q8、blind、DPO/RL 或 27B。

决定：B11 EOS×16 本地设计与门禁通过；云端执行已完成但首题质量门失败，不能声称 H1 成立。
完整设计与执行证据见 `research/b11-eos16-loss-design-20260920.md` 及 `HANDOFF.md`。

## 2026-09-17 B10 验收：拒绝短 u04 锚点强假设，转 B11 loss 设计

1. B10 训练工程有效：112/112 数据门、112 steps、step-56/final 保存、final 重载与显存证据
   均通过。失败发生在模型行为而非训练基础设施。
2. final 的两个预注册长题都生成满 12,288 tokens、无 EOS并严重复读。两题确定性评分的
   n-gram 重复为 `0.9218/0.8056`，段落重复为 `0.9119/0.8574`，usable 为 `0/2`。
   第三题未完成且原三题包装报告缺失，但预注册门规定任一长题同型循环即淘汰，所以不补跑。
3. final 相比 B9 final 有明确强度回归，满足预注册的 step-56 诊断条件。step-56 已看过
   10/16 条新增短锚点，最难 ARC 题仍触顶、无 EOS、严格解析为空且严重重复。因此拒绝强
   假设：“在当前普通 token-level mean CE 下，仅加入 16 条短 `u04` 锚点足以修复长端停止。”
4. 该结果不能外推为“边界数据无效”。B10 的锚点全是组尾 `u04`，没有中间单元边界对照；
   同时每条长 target 的 EOS 仍只有一个 token。可竞争的解释仍包括 EOS 梯度被序列均值稀释、
   收束段信号不足、长生成动力学，以及模型基座的长端循环吸引子。
5. 不授权完整 8 题、step-56 其余题、merge/Q8、更多短锚点、AGY 扩产、DPO/RL、27B 或
   云端盲试。下一步只在本地做 B11 loss 设计门；优先比较末段收束区加权与 EOS 单点加权，
   并用短输出退化门约束提前结束投机。配置冻结和本地测试通过后再申请一次云端训练。

决定：B10 候选淘汰；保留训练成功、假设失败的完整证据。结果报告：
`research/b10-stop-anchor-rescue-result-20260917.md`。

## 2026-09-16 B10 决定：先用既有唯一终止锚点寻找首个过门候选

1. B9 已证明 ARC 格式可学，但 48--96 steps 没有可用甜点。当前最大未决机制不是“是否再降
   一点学习率”，而是每轮训练中自然终止与短输出切换的监督曝光是否过低。
2. 原 96 条仅有 4 条 1,200 字符样本，其中 ARC 仅 2 条。此前隔离的 R2 短控制恰有 16 条：
   小说/剧本各 8 条、目标 900/1,200、格式/长度/单 Story Unit 硬门全部通过，且与原 96 条
   ID 不重叠。使用它们比重新调用 AGY 或直接修改 loss 成本更低、风险更小。
3. 授权 B10 使用 `96 replay + 16 unique stop anchors`。配方为 112 steps、1 epoch、
   `lr=5e-5`、batch 1、16K、INT8 LoRA/BF16，其余沿用 B9；禁止 oversampling、自定义 loss、
   baseline 重跑、blind、DPO/RL 和 27B。
4. 这是一轮成功率优先的组合配方探索，不包装成论文级单因素因果结论。增加数据同时增加了
   16 个 optimizer steps；16 条又都是 `u04`。若成功，只能先声称“终止锚点配方有效”；
   之后再拆唯一锚点、位置分布、oversampling 和 loss 做严格消融。
5. final 先过三题串行 HF 门，再扩完整 8 题和 true-merged Q8。batch>1 已发生输出漂移，
   不允许用于质量晋级。若 B10 只改善 EOS 而不改善跨单元，下一实验补全新项目的中间单元
   边界正例；若 EOS 仍不改善，再单独进入收束段/EOS loss 设计。

决定：B10 本地冻结包、检查器、训练入口和评测入口全部通过后可启动 AutoDL。完整设计见
`research/b10-stop-anchor-rescue-design-20260916.md`。

## 2026-09-16 B9 step-48 验收：超参路线停止，batch 只保留为性能实验

1. 同一 step-48 实际留下两组结果。先完成的权威串行结果使用 runner v1、
   `inference_concurrency=1`：三题中一题触及 12,288 tokens 并机械循环，两题自然 EOS；但
   两道 ARC 都无法严格解析，小说仅 1,502/3,600 字符且越过当前 Story Unit，最终
   `format=1/3、length=0/3、usable=0/3`。因此 step-48 本身没有晋级价值。
2. 随后的 batch=3 性能实验使用同一基座、adapter、题目与 greedy seed，却出现大幅输出漂移：
   `format=0/3、usable=0/3`，两个较短序列在正文后再次生成 `</think><conception>...` 并
   重启整段输出。贪心结果发生这种级别变化，说明 HF INT8/Qwen3.5 当前 batch 路径不能作为
   严格模型质量对比的等价后端；该结果只能用于显存和吞吐测量。
3. batch=3 峰值 allocated/reserved 为 `23.56/24.57 GB`，现场约余 8.5GB；相比串行
   `15.64/15.97 GB`，显存增量明显。有效 completion 吞吐从 `5.458` 提升到 `6.182 tok/s`，
   仅约 `13.3%`，wall time 从 `2931.66s` 到 `2891.25s`，仅约 `1.4%`。最长循环题支配了
   整批结束时间，较短序列结束后仍随 batch 解码，三路没有带来接近三倍的付费效率收益。
4. 以 reserved 的实测增量粗略外推，batch=4 可能落在约 28--29GB；batch=5 接近 33GB，
   会逼近 32.76GiB 物理上限，且尚未包含不同题长/allocator 碎片波动。剩余 8.5GB 不能据此
   宣称 batch=5 安全。更重要的是当前候选已失败，不应为无产品价值的完整集支付并发压测。
5. step-48 表现为协议/格式尚未学稳且偏短，final 表现为协议学会但两道 ARC 严重循环、小说
   越过 Story Unit。当前 48--96 step 之间不存在已经观测到的可用甜点；继续只调步数或学习率
   的信息增益已低于修正监督分布。

决定：停止 B9 纯超参路线，不跑 batch=4/5、完整 8 题、merge/Q8 或 blind。下一阶段设计
一次主要变量的数据/损失修正，优先补充短 ARC 自然终止锚点和明确 Story Unit 边界对照；
是否进一步采用 EOS/收束段加权或短样本 oversampling，需先做可验证配方设计，不能同时全改。

## 2026-09-16 B9 final 验收：低学习率未解决循环，转 step-48 诊断

1. B9 按冻结配方完成 `96 steps / 1 epoch / lr=5e-5`；训练与 adapter 重载通过，产物哈希
   `42/42 MATCH`。训练峰值约 `28.33/31.74 GB allocated/reserved`，不存在训练 OOM 或
   adapter 身份不明的问题。
2. final 在 HF INT8+adapter、65,536 context、12,288 max-new-tokens 下三题格式硬门均通过，
   但两道 ARC 题分别以正文 `11,915/11,173` 字符触顶，重复指标高达
   `0.8738/0.9214` 与 `0.9339/0.9503`；这是明确机械循环，不是围栏过小造成的假阴性。
3. 小说题自然 EOS、正文 3,671 字符且低重复，但越过当前 Story Unit 写到 Level 1，违反
   `must_stop_after_current_unit`。离线 `usable=1/3` 未覆盖这项语义边界，不能据此放行；
   经人工边界复核，三题均不具备产品可用性。
4. HF INT8 不是最终部署格式的替代品，而是 checkpoint 诊断格式：它能直接挂载 LoRA，避免
   对每个中间 checkpoint 反复 BF16 merge、GGUF Q8 转换和整模传输。候选晋级后仍需
   true-merged Q8_0 + llama.cpp 同后端验证。
5. 已将评测 runner 扩展为单模型实例左填充 batch，并逐样本按首个 EOS 截止。下一次仅评
   B9 step-48 三题，requested/effective batch=3；只有通过后进入 8 题时才真实试 batch=4。

决定：淘汰 B9 final；不跑其完整 8 题、不 merge/Q8、不读 blind、不进入 DPO/RL/27B。
先用现成 step-48 做零训练成本方向诊断。若仍失败，停止纯超参路线，转向数据停止锚点、
Story Unit 边界对照或 EOS/短样本损失权重中的单变量修正。

## 2026-09-16 B8 验收与 B9 决定：完整覆盖一轮并降低学习率

1. B8 完成 `48 steps / 0.5 epoch / lr=1e-4`。三道公开哨兵均在 3,072 completion-token
   诊断上限处截断；其中 `dev_real_02_l3600` 与 `dev_real_01_l1200` 已在可见输出中出现
   明确段落循环。重复退化是有效观察，但三题未自然 EOS 受人为上限污染，不能据此断言
   模型在正式预算下仍不会结束。
2. B8 只覆盖半个 epoch，连 1,200 字符正对照也不稳定，不能作为可部署候选。既有
   step-96 为一个长题循环、一个自然 EOS；192-step final 则两个长题严重循环。现有曲线
   同时包含欠训练和高强度回归，不支持继续单纯增减步数。
3. B7 已排除训练正文普遍偏短、16K 静默截断、EOS 未监督和训练正文机械复读等简单故障。
   下一最小修正 B9 固定同一 96 条、基座、LoRA、batch、16K、seed 与监督配方，完整覆盖
   `96 steps / 1 epoch`，把学习率从 `1e-4` 降为 `5e-5`，保存 step-48 与 final。
4. B5 step-96 是 192-step 调度的中点，B9 是独立 96-step 调度；两者可作高价值配方比较，
   但不能包装成严格的单因素学习率消融。
5. 云端 HF INT8 评测固定为 `65,536` 总上下文、`12,288 max_new_tokens`、greedy；12,288
   只防止无限循环。不得再把本地 `3,072` fail-fast 围栏用于云端模型价值判断。

决定：授权 B9 96-step 低学习率实验及其三题公开 dev 云端 HF 哨兵；不授权 baseline 重跑、
blind、扩数据、DPO/RL、27B 或成果宣传。三题通过后才决定是否跑完整 8 题及 true merge/Q8。

## 2026-09-16 B7 验收与 B8 决定：先降低训练强度

1. B7 确认 96 条数据中 34 条 `target>=3600` 样本全部位于目标 +/-30%，全体完整序列
   不超过 16,384 tokens，prompt mask、非空 assistant target、EOS 监督与 parser 截断门
   均为 96/96 通过；结束段 exact duplicate 为 0，正文重复指标也未见系统性异常。
2. 因此当前没有证据支持先改数据标签、补 EOS 或扩数据。step-96 已出现一题循环，final
   又比 step-96 更差，训练强度是信息增益最高的单变量，但尚未被证明是唯一根因。
3. B8 固定同一 96 条、基座、LoRA、batch、16K、seed 与 `lr=1e-4`，只将 optimizer
   steps 从 192 降至 48，并保存 step-24/final。这是 0.5 effective epoch 的低强度对照。
4. B8 先只训练 adapter；回传后本地做两个 3,600 故障题和一个 1,200 正对照。通过哨兵
   才支付 merge/Q8 与完整 dev 成本，不通过则停止训练强度分支并重新审视目标条件/损失。

决定：授权 B8 48-step 单变量实验，不授权扩数据、DPO/RL、blind、27B 或成果宣传。
当前 AutoDL SSH 端点 `27104` 持续拒绝连接，训练尚未发生；需以控制台当前 SSH 命令恢复。

## 2026-09-16 B6 验收：step-96 仍失败，不支付转换成本

1. step-96 在 HF INT8+adapter、65,536 总窗口与 3,072 completion-token 预算下完成两个
   3,600 公开题和一个 1,200 正对照；未读取 blind、未训练、未启动 AutoDL。
2. `dev_real_02_l3600` 在 3,072 tokens 触顶并机械循环；`dev_real_07_l3600` 自然 EOS、
   无严重重复。正对照自然 EOS，但仅生成 675 正文字符。
3. 一个长题仍失败，足以拒绝 step-96 的直接部署资格；另一个长题改善只说明第二 epoch
   可能放大部分问题，不能证明过训是主因。HF/3,072 与 final Q8/12,288 的后端和预算不同，
   也不构成严格 checkpoint 对照。
4. 旧 A1 单题 gate 曾为本次正对照写出 `PROCEED_CLOUD_MERGE`。该状态与 B6 聚合结论冲突；
   现已增加 local-only 决策和 `cloud_merge_authorized` 机器字段，B6 不授权 merge/Q8。

决定：不转换 step-96，不扩数据，不进入 RL。下一步只做 B7 冻结训练数据的长条件、真实正文
长度、EOS 监督和结束形态审计，再选择一个主要修正变量。

## 2026-09-16 96 条 final 验收：协议通过，整体产品门失败，转 step-96 归因

1. 96 条中期 SFT 已在 32GB AutoDL 完成 2 epoch / 192 steps；adapter 重载、BF16 true
   merge、Q8_0 `--no-lazy`、有限值、Qwen3.5 MTP 与 llama.cpp 加载门均通过。本机对同步
   清单复算为 36/36 MATCH，远端已执行关机命令。
2. 本地同后端公开 dev 为 hard pass `8/8`、ARC `4/4`，相对原版 `3/8`、ARC `0/4`
   证明专有协议学习有效；但长度命中仅 `2/8`，低于原版和旧 B1 的 `4/8`。
3. 两个 3,600 字符任务均触及 12,288-token 上限，正文分别达到 11,970 与 14,074 字符，
   n-gram 重复率为 `0.9532` 和 `0.8522`。Astra 阅读确认均为机械循环；1,800/2,600 档
   又普遍过短。`hard_pass=8/8` 不能掩盖停止、长度和文学失败。
4. 隐藏身份抽样只支持 1,200 档局部持平或略好；中长档没有一致收益，最长档明确退化。
   当前不能声称通用文学能力提升，也不能直接扩大到正式大批数据。

决定：96 条 final 未通过第一产品价值门。冻结扩产、DPO/RL、27B 与发布主张；下一唯一
动作是评估已存在的 `step-000096`，先跑两个 3,600 故障题和一个 1,200 正对照，以区分
第二个 epoch 过训与数据/EOS 缺陷。完整证据见
`research/r2-r3-b1-96-mid-sft-evaluation-20260916.md`。

## 2026-09-15 R3/组合验收：有条件放行 96 条中期 SFT 工程准备

1. R3 已用临时 `gemini-3.7-flash-high` 单路串行补齐 4 个新项目、16 条中长 Story Unit；
   parser gate 4/4、raw audit 16/16 PASS。临时回退没有修改 SparkArc 主工程或永久模型配置。
2. 组合数据为 R2 中长 48 + R3 中长 16 + B1 32 = 96 条。R2 的 16 条短控制隔离；组合
   data audit 96/96、context deterministic/structure 96/96，最大 12,954 tokens，去重和
   项目泄漏均 PASS。
3. 12 条 RuntimeCapture 已满足不同项目、不同保存目标和闭环 PASS，但尚未转换为训练消息；
   因而当前是 96 条 SFT + 12 条证据，不是 108 条 SFT。
4. Astra 分层阅读 R3 的 8/16，并核对全部 16 条首尾。样本达到中期训练底线，未见整批文学
   崩坏；但伪精确专业参数、说明书化、煽情模板和个别现实性疑问仍存在。本轮不能声称通用
   文学能力提升。

决定：放行 96 条用于下一轮中期小 SFT，以最快回答相对 B1 的增量价值。先构建独立 runner、
冻结训练参数并在本地 dry-run；runner 通过前不启动 AutoDL。训练后仍只使用公开 dev 和
匹配部署后端做工程晋级，blind、DPO/RL、27B 和正式大规模训练继续后置。

完整评审见 `research/r3-gemini37-literary-gate-20260915.md`。

## 2026-09-15 B1 验收：机器门通过，放行同后端 Q8 验证

1. B1 训练闭环有效：32 条、64 steps、2 epoch 的 INT8 LoRA 训练 `PASS`，final adapter
   独立重载 `PASS`；训练本体耗时 587.06 秒，峰值 allocated/reserved 分别约 25.02/
   29.53 GiB。冻结数据、计划和 public dev 身份没有改变，blind 未读取。
2. 云端原始 `0/8` 不是模型行为结论。Qwopus chat template 已把 `<think>\n` 写入
   generation prompt，HF `generate()` 返回的 continuation 从思考正文开始。旧 runner
   把 continuation 误当完整 assistant message，导致 `thinking_missing` 与
   `markup_tag_forbidden:think` 的系统性假失败。现已在 runner 恢复模板消费的 assistant
   前缀，同时保存原始 continuation；历史结果通过独立 normalizer 派生，不覆盖原文件。
3. 规范化结果达到预注册机器门：严格 ARC `4/4`、小说格式 `4/4`、自然结束 `7/8`、
   触顶 `1/8`、长度命中 `6/8`、usable `6/8`。自然完成样本 MAPE `12.9171%`，目标与
   实际 Pearson `0.941828`，三组同项目长度单调响应 `3/3`。
4. 结果不是全面成功。`dev_real_02_l3600` 生成约 6,080 字符，在 6,144 completion token
   上限触顶，`ngram_repeat=0.7827`、`dup_para_ratio=0.836`，属于严重循环。Astra 对其余
   样本的阅读只能支持“文学质量无明确净退化”；模板化、解释性过强、套语、信息交代式
   行动、伪专业推理及局部事实矛盾仍存在，不能宣称通用文学能力提升。
5. A3 与 B1 当前不可直接作训练因果比较：前者是 BF16 true merge 后的 GGUF Q8_0 +
   llama.cpp，后者是 HF BitsAndBytes INT8 + LoRA adapter。推理后端、权重形态与量化路径
   同时变化，是 A3→B1 数值差异的竞争解释。

决定：B1 获得部署验证资格。下一步只做 final adapter 的 BF16 true merge、MTP 完整性
校验、Q8_0 `--no-lazy`、有限值与 llama.cpp 加载门，再以冻结配置复评同一 8 条 dev。
匹配后端仍过门前，不扩数据、不进入 DPO/RL、不启动 27B，也不宣传最终产品收益。

完整证据见 `research/b1-first-product-gate-20260915.md`。

## 2026-09-15 结果优先复核：原 B1 恢复训练放行

1. “未来可能需要 4,800+ 长单元”不等于“现有 B1 无法回答首个有效性问题”。原 B1
   已经冻结且 32/32 硬门通过；1,200 只有 4/32，为删除它而重做数据和入口的边际收益
   低于先获得一次训练对比的决策价值。
2. 2026-09-15 重新只读运行启动检查器：数据、计划与全部产物 hash 匹配，32 train / 8
   dev，最大完整序列 11,847 < 16,384，train/dev 项目零重叠，`blind_file_read=false`。
3. 恢复原 B1 `1200:4 / 1800:8 / 2600:10 / 3600:10` 的单候选训练放行。四个数字只是
   数值条件锚点，不冒充前端四档；结果分别报告短输出回归与中长端表现。
4. 4,800+ 扩展、训练窗口和更大显存均后置。本轮只使用 32GB、16K、batch 1 的既定
   配置，不在开机后临时改变量。

决定：可以启动 AutoDL，按 `autodl/run_b1_once.sh` 先 dry-run 后 execute；不重复
baseline，不读取 blind，不自动 merge/Q8。

## 2026-09-15 历史插曲：B1-r2 扩展建议已被上方结果优先复核后置

1. SparkArc 前端只有 `concise/standard/expanded` 三个节奏预设，并允许用户另填
   `scene_target_chars`。`1200/1800/2600/3600` 是训练采样锚点，不是产品四档。
2. 本轮目标是验证 9B 的中长 Story Unit 增益。1,200 字符样本从训练移到 dev 回归；
   这不是放弃短输出，而是把“学习资源”和“防退化测量”分开。
3. B1-r2 的 32 条预注册分布为 `1800:8 / 2600:10 / 3600:10 / 4800:4`。旧包其余
   28 条复用，只新增 4 条 4,800；不得把 4,800 称为第四个前端档位。
4. 4,800 是 16,384-token 窗口下的安全边界探针。按真实最大 prompt 8,062 tokens、
   剧本观测最大 1.22 token/字符和 +30% 浮动估算，总长约 15,675 tokens；5,000 余量
   过小，6,000 会超窗。若未来要训练 6,000+，必须单独改变训练窗口/上下文预算并重新
   测显存，不与当前单变量实验混在一起。
5. 旧 B1 冻结包不可覆盖，但其训练授权即时撤销。只有 B1-r2 重新通过 data audit、真实
   tokenizer/context preflight、项目隔离、哈希冻结和入口 dry-run 后，才重新放行 AutoDL。

完整依据见 `research/length-control-decision-20260915.md` 顶部同日复核修订。

## 2026-09-15 历史 B1 开机前验收：已被上方二次复核撤销

1. B1 冻结包的计划及 8 个直接产物 hash 已全部匹配；32/32 硬审计与 tokenizer/context
   preflight 为 PASS，最大完整序列 11,847 tokens，公开 dev 8 条与 train 项目零重叠。
2. 放行参数固定为 INT8 基座/BF16 compute、LoRA rank/alpha 16、batch 1、标准 gradient
   checkpointing、16,384 context、`1e-4`、64 steps、step-32 + final。不得在开机后临时
   扩数据、换模板、改学习率或重跑 baseline。
3. 本轮先保存并独立重载 adapter，随后评 8 条公开 dev；不读取 blind，不自动 merge/Q8。
   这是结果优先的阶段门：adapter 未过价值门时不支付部署转换成本；过门后再做 true
   merged Q8 归因。
4. 唯一入口为 `autodl/run_b1_once.sh`。真实 dry-run 已在本地通过；AutoDL 可以启动，
   但训练数据位于 Git 忽略的 `.tmp`，开机后必须先传输冻结包和 `plan.json` 快照。

## 2026-09-15 长度控制复核：保留四档 B1，拒绝只训长再截短

1. 最新研究不支持“长度控制原理上不可学”。LongWriter 证明长输出 SFT 分布影响可生成
   上限；LIFEBench 证明精确等长、上限和下限应分开；LIFT-DPO、Hansel、LDPE/CAPEL
   进一步证明显式条件或位置/倒计时机制可改善控制。但这些结果不能直接外推到 24 条中文
   `story_unit` 或当前 Qwopus 9B。
2. 推理硬截短会破坏句子、单元离场状态、ARC/工具闭合与自然 EOS，因此不进入
   Scriptwriter 主路径。`max_new_tokens` 仍只作基础设施上限，触顶即失败证据。
3. B1 的 32 条冻结数据不重做：四档实际均值随目标 `1200/1800/2600/3600` 单调上升为
   `1228/1847.5/2753.7/3770.7`，目标与实际 Pearson `0.9150`，32/32 位于 +/-30%。
   该分布提供了可学习的条件信号；删除短/中档会失去模式切换护栏。
4. B1 成功不以“平均更长”定义。训练后同时检查目标响应、Hit@30%、过短/过长、自然
   EOS、触顶、重复、单元边界、严格格式、usable 与长度匹配文学快评。第一产品价值门
   不在看到结果后降低。
5. 若 B1 只变长而不受条件控制，不扩数据；下一最小实验是同项目同内容只改变长度条件。
   若 SFT 保持协议但长度违例仍高，再研究长度匹配的 DPO/LIFT 风格偏好增强；Hansel、
   LDPE、MarkerGen/CAPEL 属于未来独立分支，不混入当前单变量 B1。

完整依据见 `research/length-control-decision-20260915.md`。

## 2026-09-14 A3 验收：协议学习阳性，产品门未过，转 B1

1. true merged Q8_0 的完整 dev 为 hard pass `6/8`、ARC `2/4`、自然完成 `7/8`、触顶
   `1/8`、长度命中 `4/8`、usable `2/8`。相对 baseline 的 `3/8` hard pass 和 `0/4`
   ARC，SparkArc 协议学习有效；但 ARC `4/4` 与 usable `3/8` 两项门槛失败。
2. 四对分层盲评为 SFT 2 胜、2 负，只能判定文学无明确净提升或净退化。不能用协议收益
   宣称通用写作能力提高。
3. 首份 GGUF 虽 finite PASS，但丢失 Qwen3.5 全部 15 个 MTP tensor，无法由 llama.cpp
   加载。正确修复是保留冻结 MTP 并维持 33 blocks；只改 block count 为 32 无效。后续
   导出必须依次通过 BF16 export、GGUF integrity v2 和真实 llama.cpp load smoke。
4. 第二轮唯一主错误桶为“长度/停止稳定性（含复读）”，同时 replay 旧协议样本防止 ARC
   回退。新增 24--48 条，以 1,800/2,600/3,600 为主，少量 1,200 作切换护栏；不同时
   修改 rank、学习率、模板或多个训练超参。
5. 当前 9B 不扩容：32GB 已实测完成，allocated/reserved 峰值为
   `25.415/30.672 GiB`。B3 数据门通过前 AutoDL 保持关机。27B INT8/FP8 LoRA 才重新
   申请至少 48GB，较长上下文优先 64GB；32GB 的 27B 路线应使用 Q4 QLoRA。

完整证据见 `research/first-true-merged-q8-evaluation-20260914.md`。

## 2026-09-14 A1 验收：HF adapter 自然终止，放行 A2 真 merge

1. 有效 A1 run 为 `D:\unsloth-workspace\runs\adapter-diagnostic-20260914-160749`。
   `dev_real_07_l1800` 在 3,072 预算内生成 2,446 token 后出现真实 EOS；
   `dev_real_01_l1200` 生成 1,125 token 后出现真实 EOS。两题均未触顶，最终决定为
   `PROCEED_CLOUD_MERGE`。
2. 较早的 1,024-token run 只生成到连贯正文中段，且冻结 baseline 完成同题需要
   1,904 token。该 run 的 `STOP_TRAINING_PATH_REPRODUCED` 是预算不足造成的假阳性，
   不得用于重训、扩数据或否定 adapter；所有 A1 真相源已改为 3,072 token。
3. Windows Torch 没有 Flash Attention，默认 SDPA 在 19,178-token GQA prefill 申请
   22 GiB 注意力临时张量。新增显式 `efficient-expanded-gqa` eval-only 路由：只在无
   显式 mask 的 CUDA GQA prefill 展开 KV heads 并强制 memory-efficient SDPA；decode
   和其他调用沿用原路由。128-token 数值对照 `allclose=true`，最大绝对差 0.015625；
   真实两题分别命中 8 个 full-attention prefill，峰值 allocated 约 14.41/13.21 GiB。
4. A2 现已放行：启动 AutoDL 后只核对决定文件与模型/adapter 指纹，执行 BF16 基座
   merge、export gate、直接 `q8_0 --no-lazy` 和 finite gate。禁止重跑训练或 baseline。
   Q8 下载后在本地用 llama.cpp 先两题、再完整 8 题 dev；冻结 blind 继续不读。

本决定只说明 adapter 本身未复现旧 LoRA GGUF 的问号循环，并把部署转换保留为竞争解释；
它不推翻首轮完整 dev 在长度、完成率和文学价值上尚未过门的结论。

## 2026-09-14 结果优先重构：先证明价值，再补论文级严谨度

用户目标被解释为“尽快获得最重要的有效性证据，同时保留低成本防废门”，不是放弃质量
或允许工程失控。当前决定以 `execution-plan.md` 的结果阶梯替代历史无条件长流程：

1. 首轮 27 条 SFT 不重训，baseline 不上云重复。先在本地用 final adapter 跑已知循环题
   `dev_real_07_l1800`（3,072 新 token）；自然 EOS 后才跑正对照
   `dev_real_01_l1200`（3,072 新 token）。
2. 任一 HF 哨兵触顶或无可靠 EOS，即把终止故障归到训练产物路径，跳过 BF16 merge、
   Q8 转换和整模传输，直接设计第二轮单错误桶小 SFT。
3. 只有两题都自然结束，才开启 AutoDL：核对本地决定、模型和 adapter 指纹，用 BF16
   基座 merge，通过 export gate 后直接 `q8_0 --no-lazy`，不生成额外 BF16 GGUF。
4. true merged Q8 下载后同样先两题、再完整 8 题。只有严格 ARC、自然终止、长度、
   usable 和四对文学快评共同达到第一价值门，才扩大独立证据和训练数据。
5. 首个候选前暂停无目标 200/600/1,200 扩产、`S200/HV200/HG200`、四格超参、三种子、
   360 对语义校准、完整 2x2、Q4、DPO/RL 和 27B。这些是候选有效后的研究资产，不是
   被否定的方向。

低成本灾难门继续零容忍：split/blind 泄漏、真实 parser、单 `story_unit`、工具/回执、
mask/EOS、零截断、NaN/Inf、adapter 身份、BF16 真 merge 和 GGUF finite。文学质量改为
机器硬门全量、Astra 分层抽样和异常审查；单篇轻微审美问题不再触发整批返工，跨样本
系统性崩坏才停批。完整依据见
`research/results-first-workflow-audit-20260914.md`。

## 2026-09-13 AutoDL 启动原则修正

本机已完成代表性训练入口、tokenizer、mask、EOS 与长度资格检查，AutoDL 不再重复一轮云端长序列训练试验。开机后只允许一次 5–15 分钟的运行环境检查（CUDA、模型加载、显存、首个 batch、输出目录）；通过后立即执行正式基线与 SFT，检查失败立即停机。当前 32 条 W200 仍是机器通过候选而非 accepted，云端启动前必须冻结可训练子集和独立 dev/blind 评测；不得因计费压力跳过数据资格，也不得在云端等待文学审阅或补数据。

## 2026-09-12 连续生产授权：不逐篇等待Astra

scope试批8条已生成；外层8/8不等于联合通过，严格长度7/8、mask7/8、联合6/8。同源renderer8/8。必须先统一final_only生产门禁的双侧±30%长度与conception置首，再继续新批，不能用allow-over-target掩盖偏差。修复旧报告Markdown占位符但保留真实原稿与原始运行证据。

Astra抽样：daily_u01基本完成当前任务，环境修饰偏多只记文学标记；daily_u02直接写父亲眼中重影（与声明的林禾限知冲突）；comedy_u02直接写马主任视网膜及隐藏芯片电流（与许一鸣限知冲突），且把非真实身份未知者的模拟语音放入[?]。这些是具体边界错误，不是通俗喜剧、术语或形容词本身有罪。daily_u04可进入候选但专业操作真实性不背书；comedy_u04的急救动作需专业事实复核，不能因宣称“规范”就当正确。以上为已知来源诊断，不伪称盲评。

授权连续工作包：先完成统一门禁和回归；scope的两条工程失败及两条明确视角失败可分别由AGY一次有限修订到独立目录，保留原文、原目标与输入来源，Luna不得代写或关键词替换。旧稿未用完的修订额度最多一次，失败隔离。

随后可由AGY新增8个独立train种子，每个4个单元，共32条候选，小说/ARC各4项目，覆盖日常之外的题材。目标仍每项目1800/2600/3600/1200；每个种子最多一次结构/自洽修订，正文每条最多一次确定性修订，异常隔离后继续独立项目。采用既有scope种子提示和v3作者入口，不新增句长、修辞、开头或情节模板，不让Luna设计故事。不逐种子或逐正文等待Astra；真实结构门禁失败不得生成该项目正文。批末只交可审计候选，Astra分层抽查每模式和异常；不得自动签署文学accepted。

这是最多40条原始候选规模的生产包（修订单独计数），不是保证40条全部合格或保证训练增益。保持项目split隔离和独立评测，禁止训练、AutoDL、下载权重和Git操作。出现来源污染、真实输入不一致、AGY上游恢复失败或统一门禁系统性故障时返回；普通单样本失败不停止全批。

## 2026-09-12 AGY恢复与8条试产范围

### 两种子验收与正文授权

Astra已全文读取`w200_scope_daily_001_rev01`及`w200_scope_comedy_002_rev01`各8个文件，真实解析均PASS，原种子哈希不变。核心缺字段、病期/知情冲突和道具不一致已修复。剩余局部输入歧义记录而不无限返修；comedy新增关键对白不构成拒收，不能要求作者删除自主表达。

授权Luna冻结两项目各4条委任与oracle，目标依次1800/2600/3600/1200，固定train归属，按单commission使用现有runner的v3作者入口、完整专有输入投影、显式final_only_v1生成8条。每条最多一次确定性修订；禁止把文学标记用作自动重写指令。完成严格审计、来源装配、完整真实tokenizer/mask/EOS预检，失败保留不回填目标；不写accepted、不训练、不上云。Astra批末抽查两模式各一条及所有异常，决定可用候选与下一批，而非要求每条出版级审美。若任一模式出现重复协议失败，报告相应错误桶，不无限重跑；其他独立样本可继续。

用户报告修复AGY，恢复探针实际返回`AGY_PROBE_OK`。继续此前两个scope种子的独立副本修订与解析验收，不修改代理。种子通过后由Astra授权8条正文。

已核对现有上下文适配器不把上一条candidate反灌入下一条author_input。因此本轮明确为8条独立种子条件的专有Story Unit，不作为真实前文连续写作实验；使用完整真实项目设定、大纲与单元契约，保持前文真实空态，不手写伪前文或StoryMemory。不为了本轮新增顺序staging管线。当前可检验格式、篇幅、输入设定使用和文学表现；连续章节能力另设独立试验。


## 2026-09-12 外部阻塞处置

AGY原调用及日本、美国两地区探针均返回区域限制；停止进一步网络重试并请求用户恢复账号/网络，原代理节点已还原。不购买资源、不启动AutoDL。数据修订授权保留，但需可用性探针成功后才能恢复；旧种子不覆盖，空revision目录不能作为成功产物。

种子真实解析门禁与final_only显式训练资格路由已完成工程验证；Astra独立通过30项真实tokenizer/P3测试及6项种子类型边界测试。此结论仅为离线工程资格，不是GPU训练成功或数据放行。当前仍无新增accepted。恢复后先完成两种子修订与8条试产，不重新要求旧200三臂。


## 2026-09-11 恢复执行：种子一致性与工程门禁

本节为当前执行授权；下文历史阶段限制仅在未被新决定覆盖时适用。当前先完成约40条可训练候选的小SFT准备，不把历史 S200/HV200/HG200 三臂或200条配额当作此次开云的先决条件。仍不因硬审计通过而宣称文学或训练收益。

1. Luna继续核验官方模型的思考模板；用户提到的Qwen3.8-27B必须单独核对身份，不得以Qwen3.5-27B替代回答。不下载权重。
2. Luna将真实SparkArc梗概、节拍表、大纲解析检查接入现有种子runner门禁，补缺字段正反例，禁止另建并行解析协议或修改主项目。
3. 两个scope种子保留原件，各在独立副本中交AGY进行最多一次修订。daily补末单元三个缺字段，并统一赵金锁对眼疾的知情、病情阶段及角色档案起始时间。comedy统一角色档案与第一单元伪装/语音发现的时间，统一必须发生事件涉及的食物道具，移除模板说明残留。具体事实选择由AGY完成；Luna不得代写文学内容。
4. 这不是因题材套路、幽默夸张或说教风格而返修，只处理同一输入中的明确冲突。作者表达、对白、节奏和情节实现不增加逐句要求。
5. 修订后报告真实解析、文件差异与来源，Astra核对冲突是否解除，再冻结最多8条commission及真实作者输入并授权正文试产。现阶段不写accepted、不调用云资源。
6. AutoDL准备检查采用当前小SFT目标：可接受候选、独立项目评测任务、完整token/mask/EOS预检、已验证的本地训练保存重载路径、云端环境与资源预算。没有证据的项列为缺口，不得把历史未执行计划当作完成。
7. 源头漂移：`scriptwriter.yaml/base.conception_spec`要求设计说明置首且不记录内部推理，但实际注入的`server/ARC_AI_Format.arc`首行是标题，且构思示例使用“明确写出你的思路”。当前试验明确采用YAML的简短成品结论置首，不静默修改真实system或主项目；标题在前的历史失败需标记为输入歧义，不归因于教师不遵循指令。原始例文完整保留供后续部署回归。
8. 已核实P3入口没有final_only配方路由，委任冻结器只接受旧项目映射。授权Luna补显式配方选择与新项目配置入口，复用现有mask及真实解析，不下载权重、不训练。两scope项目拟定各四个单元目标依序1800、2600、3600、1200可见正文字符，最后单元为少量停止控制；仅在修订种子验收后真实冻结，不能倒填已有正文目标。全部路由、配置失败和legacy默认行为先用无GPU测试验证。


2026-09-11成果优先总决策：当前首要目标是尽快得到可归因的首轮SFT结果，而不是先把数据打磨成出版级文学作品。调整为“硬协议零容忍、文学缺陷分层记录”：格式不可解析、上下文泄漏、伪工具/伪回执、严重长度不足、跨多个story_unit和明显因果/视角崩坏才拒收；术语偏多、对白说教、喜剧夸张、局部节奏问题进入`literary_flags`，不再阻塞所有训练候选。旧候选不回写，先按新规则只读重分层。

训练路线改为最小两臂验证，不先做大规模通用文学适配：A臂为SparkArc专有候选，B臂为相同专有候选加约20%版权明确或合成的通用文学Story Unit。两臂固定基座、模板、训练token、步数、LoRA和推理预算；使用项目隔离的独立dev/blind任务，比较格式、长度、上下文事实使用与隐藏身份文学盲评。首轮目标是约40条可训练候选和200条扩展候选资格，不宣称40条必然产生收益；200条只在小SFT出现方向一致增益后扩大。通用文学数据不得整本裸切，必须转为“前文状态/人物状态/本段目标→一个Story Unit”，并保留授权与来源记录。

暂停把RL、DPO、复杂奖励和27B迁移作为当前任务；只有小SFT在硬指标和文学盲评上显示稳定增益，且错误分析显示SFT无法解决，才设计偏好/RL。当前不再等待所有样本达到Astra主观高质量门；Astra只审拒收边界、分层抽样和实验结论，Luna负责批量装配、审计、训练和报告，AGY负责文学正文。

2026-09-11新种子归因：两条final_only稿已全文审阅，见`workspace/reports/w200_final_only_two_sample_astra_review_20260911.md`，不扩正文。授权仅生成两个全新种子，ID为w200_scope_daily_001（novel，日常关系）与w200_scope_comedy_002（script，喜剧），使用`prompts/w200_seed_scope_v1.md`和现有run-agy-seed-gen.ps1，既定AGY模型/effort不变。真实字段结构不改；种子聚焦事实/行动目标/状态变化，不把可选的关键台词与技术论证强行填成正文模板。具体文学内容由AGY自主决定，Luna不得代写。每项目一个生成会话，最多一次只针对文件/结构的有限修订，无文学定向返修；保留每次证据，失败不无限换目录重跑。只产种子和确定性解析报告，不冻结正文委任、不生成正文、不写accepted。Astra先读全部种子再定下一步。这是新的任务设计假设，不代表输入包或final_only已证明文学有效。

2026-09-11成品监督工程续包：Astra已审阅final_only_labels实现，完整模板结构核对与offset mask可进入下一资格步，但审计配方路由尚缺，最新展示包是测试fixture，不能称真实生产包就绪。授权完成显式final_only_v1审计/runner路由（默认legacy不变），补实际四context输入包、保留模板控制标记防注入与跨监督边界测试。仅在全部测试和两条实际输入包自检通过后，授权AGY以新配方新会话各生成daily u02（2600）与comedy u02（2600）一次，最多一次确定性返修，写独立final_only诊断目录。无需再等人确认，不扩至其余条目。两稿不带旧评语/旧稿，完整真实system/user、原v3自由文学提示，数据附加要求仅成品conception+正文、禁止人工think；训练消息不增加这些外部写文件指令。两条全部严格审计、真实长度、token mask和来源闭环后由Astra全文审阅；若仍有重大文学缺陷或执行失败，不扩批，转种子方案/教师能力归因。此轮改变输入协议与监督配方，只能称端到端可行性试验，不能称单因素因果或训练收益。不开云不训练，旧失败状态不回填。

2026-09-11成品监督离线资格：本地Qwopus模板不读取enable_thinking，不能套官方开关。依据`research/thinking-envelope-vs-story-protocol-20260911.md`与本地fixture结果，授权新增显式opt-in `final_only_v1` 配方，仅限不含tools的system/user/assistant专有正文记录：教师产物只需真实conception与正文，不强制人工非空think；模型原模板不改，完整序列中空思考前缀和全部输入均mask，仅监督最终作品与EOS。用完整序列一次分词的offset确定边界，并与apply_chat_template原token逐个核对；若有跨边界token/模板结构不符则拒绝，严禁截断/最长公共前缀猜界/人为补思考。旧默认审计与训练路径保持原样；新配方必须由明确配置选择，不能样本自行设置字段绕过门禁。先离线实现、全部测试和四真实上下文+人工短作品mask证据，不生成正文、不训练；通过Astra验收后再授权最多2条新成品协议诊断。不是取消模型内部思考，不宣称保持思考能力已证实，未来必须固定模板/预算/推理模式做基座与adapter比较及思考能力回归。此决定不把旧失败稿自动转accepted。

2026-09-11工程归因决定：单委任补证显示大型手册多次读取、幻想返修无实际写入、空think模板前缀差异。授权Luna离线实现可选的专有模式作者输入包：直接复用现有build_messages渲染的system/user完整文本，附单commission身份/路径与既有think/conception交付协议，不复制新的文学规则，不裁剪项目上下文；默认旧入口不变，不生成新正文。使用现有输入投影/快照管线，诊断新入口仅暴露本轮必要材料，不主动引导读取混合了标注、工具轨迹、研究阶段的大型生产手册；不把这理解为全局禁止作者查资料。补结构等价、单ID、缺省字段、无Oracle、长度目标和返修有无实际变更测试。Astra审查新输入包后再决定真实生成实验。职业诊断目标按原授权1200判定，严格审计仍3/4；1600只是未来配额反事实检查，不能作为旧稿实际拒收结论。daily超目标允许为当前实现事实，不代表长度控制已达标；后续奖励不能沿用无上限通行。

2026-09-11单委任诊断验收：四条已由Astra全文阅读，见`sft-data-gen/workspace/reports/w200_v3_single_commission_astra_review_20260911.md`。局部矛盾改善，但幻想格式及视角问题仍在，未满足联合放行条件，不扩批、不原样重复。当前仅继续补齐严格审计、训练token预检、作者实际文件读取与失败修订轨迹、配额修复证据；不得把raw 3/4 PASS称文学3/4通过。职业新稿42mm来自种子节拍表，不是凭空改旧稿38mm；正常“返修”不是元信息污染。下一生成实验须新的Astra书面决定。

2026-09-11最新决定：W200 v3第二次未达扩批门，至少5/16有明确重大缺陷，合格上界11/16，正式accepted仍0。详见`sft-data-gen/workspace/reports/w200_v3_astra_review_20260911.md`。不扩200、不启动AutoDL、不继续堆作者文学规则。授权修未来配额生成器并回归测试，旧目标/旧样本不得倒改；另授权4条单会话单commission调度诊断（daily u02、fantasy u03、comedy u02、profession u04），保持v3作者提示和冻结真实上下文，禁止带旧评语或旧稿。每条独立新会话，首次快照及最多一次确定性修订；不进入accepted，不作随机因果实验宣传。3/4无重大缺陷且无新增协议失败才考虑独立确认试批，否则进入种子/教师归因，不能机械重跑。执行前先验证投影只有目标commission和author_input行且不泄漏审阅材料；总候选预算280不变。括号规则暂保留，但任何括号的命中不得冒称精确的动作语义检测。

2026-09-11后续决定：W200 v2首16文学初审9条可用候选、7条需返修，未达到12/16扩批门，accepted仍0。详见`sft-data-gen/workspace/reports/w200_v2_astra_review_20260911.md`。上下文适配已改为调用真实公共构建器、冻结作者/训练同源输入，语义关键词仅供review_flags，34项Python/5项Pester测试及16条隔离装配通过。现仅授权独立v3试批16条，不授权扩大32/200：四个由AGY原创的新训练项目，小说/ARC各2，每项目1800/2600/3600和一个控制600/800/1200/1600；总候选预算280不变。作者使用literary-author-v3.md，不带旧评语，不由Luna拟情节。先检查种子协议与同源输入，首次真实启动最多一个项目验证执行可用，然后同配置完成余下三项目，批末Astra全读。若再次不足12/16，停止扩大并做教师/任务设计归因，不无限迭代提示。数据、独立基线和云部署资格未齐前不通知开云。

最新补充（2026-09-11）：按用户授权转入[W200首轮效果验证数据生产](research/pilot200-production-decision-20260911.md)。当前仅放行执行器修复和16条新v2候选，批末由Astra审阅后再扩；无需先启动AutoDL。历史R1/P2及训练工程证据保留，不等于正式数据放行。

日期：2026-09-10  
研究门：R1  
决策：**限范围通过**

## 1. 决策范围

P1 的协议与真实运行态证据足以支持有限的 P2 工程和数据流程小试，但不足以宣布工具绑定训练数据资格，也不足以进入正式 SFT、DPO/SimPO 或 RL。

允许继续的范围：

- 20–40 条不绑定工具的纯合成专有模式候选；
- 只验证项目种子、commission、oracle、单个 `story_unit`、ARC/小说格式、物理正文计数、长度诊断和文学盲评流程；
- 运行现有确定性 benchmark、selfcheck、数据审计器和不产生正式 accepted 的流程测试；
- 补做 Auto-Write capture 证据工程，但不把补做结果自动计入训练数据。

暂不放行的范围：

- 工具绑定 SFT 样本的正式生产或 accepted 标记；
- 真实 Director/Auto-Write 轨迹进入训练集；
- 200 阶段三臂数据构造、正式 SFT、DPO/SimPO、GRPO/RL；
- 下载新模型、连接 AutoDL 或新增付费资源。

## 2. 对 P1 证据的判断

### 2.1 已满足的条件

1. Director pipeline 有完整的 `prepare_script_creation → create_chapter → create_or_rewrite_script` 顺序。
2. 工具失败后同工具重试可以被真实 capture 表示；多个成功保存仍被拒绝，语义合理。
3. ARC 物理文件正文为 232/220 字符，解析到 1 个场景；小说物理正文为 312/360 字符；两者均在当前窗口内。
4. 保存回执、物理文件和 StoryMemory 均被记录；`written_chars` 可与物理正文重测结果核对。
5. Auto-Write 的 `writeStarted` 与实际落盘工具事件一致；`scene_completed` 作为事后统计处理，符合非流式工具语义。
6. 失败样本、超窗样本、非法扩展名样本和缺失 PreWrite 样本均被保留为负例或回归证据，没有被标记为 accepted。

### 2.2 仍缺少的证据

1. Auto-Write capture 当前记录了调度层 PreWrite 任务包和模型层 `create_chapter → create_or_rewrite_script`，但没有把 PreWrite 凭证作为同一条 assistant/tool 消息闭环呈现。它能证明运行过程，但还不能直接证明训练样本的完整消息协议。
2. capture 的物理文件路径存在跨复测覆盖风险。研究样本必须使用 capture 内嵌的不可变正文快照、唯一 capture ID 和唯一项目/文件身份，不能在事后读取共享路径作为该轮正文。
3. 当前 232/220 和 312/360 只证明协议与长度窗口可达，不证明文学质量、连续多单元能力或训练收益。
4. `±30%`、单元角色分桶和 Auto-Write 的长度采集方式仍需在 P2 小试中观察，不能在 R1 阶段固化为文学奖励。

## 3. 对主仓库改动的审查

### 3.1 保留：必要且与问题直接对应

- `server/agents/scriptwriter_prewrite.py`：明确禁止 `work_name` 携带 `.arc/.md` 扩展名，修复了真实请求中的身份错误。
- `server/agents/tools/scriptwriter.py`：对扩展名、空正文、未闭合/未知 Markup、不可解析 ARC 做保存前拒绝，防止伪成功和污染文件。
- `server/story/text_metrics.py`：统一正文计数、Markup 检查和 ARC/小说文档验证，收口点正确。
- `server/test/director/test_scriptwriter_prewrite.py` 与 `server/test/story_context/test_planned_scene_file_identity.py`：补充了扩展名、元数据空正文、标签失衡和文件身份回归。
- `server/agents/communication.py`：向 runtime tail 传递已解析的工具集合，保持上下文布局和工具规则一致；该修复与真实 capture 的上下文复现需要相符。

### 3.2 保留但限定用途：RuntimeCapture

`server/agents/runtime_capture.py` 以及其接入点是 P1 取证所需的工程能力。它默认关闭，只有显式设置 `SPARKARC_CAPTURE_DIR` 才写盘，符合最小影响原则。它必须继续满足：

- 不改变未开启取证时的业务输出；
- 不把 capture 内容写入普通日志；
- 保留路径约束，禁止通过保存回执读取工作区外文件；
- capture 失败不能改变正文任务的成功/失败语义；
- 生产部署默认不设置取证环境变量，并在文档中提醒 capture 含完整上下文和正文。

### 3.3 当前不要求回退

本次没有发现必须回退的主仓库改动。现有测试在项目 `llm` 环境通过 33 项；benchmark 回归通过 27 项。`unsloth` 环境缺少 `langchain_core` 的一次测试失败是解释器选择错误，不是代码回归。

## 4. 失败重试样本边界

- “失败回执 → 修正 → 成功保存”保留为独立 `recovery_trajectory` 诊断候选，不能与一次成功保存的 canonical success 混合计数。
- 只有失败回执明确、没有产生正文或状态副作用、修正依据来自工具反馈、最终只有一个成功保存时，才可进入后续恢复能力消融候选。
- 历史失败 capture、多个成功保存、共享路径后写入的快照、工具失败原因不明确的重试不得进入正例。
- P2 阶段只记录和审计恢复轨迹，不训练恢复能力。

## 5. P2 执行规定

### 输入

- 当前已通过的 benchmark-v1 renderer、validator、commission schema 和数据合成规范；
- 不绑定工具的纯合成专有模式任务；
- 现有 `D:/APP/conda/envs/llm/python.exe` 后端测试环境和 `D:/APP/conda/envs/unsloth/python.exe` benchmark 环境；
- 不下载模型、不启动训练、不连接 AutoDL。

### 过程

1. 先冻结 20–40 条 commission、oracle、项目种子和项目级 split；target 不得事后改写。
2. 文学 Agent 生成一个 `story_unit` 的正文与必要的设计说明；不得填写 `actual`、`validators`、`judge_votes`、保存回执或 provenance 事实。
3. 装配器从真实 renderer 生成 `system/user/tools`；纯合成专有模式可不绑定真实工具轨迹。
4. 脚本重新计数和审计格式、长度、终止、重复、单元边界、知识边界和字段一致性。
5. 机器通过后再做隐藏身份的文学盲评；硬门禁通过不等于 accepted。

### P2 成功标准

- 20–40 条候选均有冻结 commission 和 oracle；
- 无 target 倒填、actual 虚报、模式混淆、跨项目泄漏或单次多 `story_unit`；
- ARC/小说模式分别通过对应解析和格式门禁；
- 文学评审能够对至少 5%–10% 样本给出非空证据，分歧样本有单独记录；
- 发现系统性总结腔、阴谋化、格式混用、篇幅注水或事实越界时立即停止本批，保留失败证据并提交问题。

### P2 停止条件

- 任一系统性协议错误无法通过一次局部提示修复；
- 两次同类修订仍失败；
- 出现数据泄漏、许可不明、伪造保存回执或共享路径污染；
- 需要修改 SparkArc 主项目生产协议、扩大配额、连接云资源或改变训练路线。

## 6. Auto-Write 证据补齐要求

补证只做工程取证，不产生训练授权。下一份 capture 至少需要：

1. 调度层 PreWrite 凭证的唯一 ID、请求名称、`chapter_name`、`scene_name`、目标和签发时间；
2. 与该凭证关联的模型 assistant 消息、工具调用、工具结果和最终保存回执；
3. 唯一项目名、唯一文件身份和 capture 内嵌的物理正文快照；
4. `write_started`、`scene_completed`、`scene_saved` 与工具结果的可重建顺序；
5. 同一场景最多一个成功保存，失败重试单独标记；
6. 重新运行 `real_audit.py` 后的逐字段报告。

## 7. 下一研究门

- P2 试批、Auto-Write 补证和 B0 人工抽样完成后进入 **R2**。
- R2 决定是否构造 200 阶段三臂和是否执行训练工程资格；不能由 Luna 根据 P2 数量自动晋级。
- 正式 SFT 前仍需独立的 8 条全生命周期训练烟雾测试，以及真实长度、mask、LoRA 覆盖、保存/重载和部署生成证据。
- 费用授权、模型下载和云 GPU 使用仍需用户单独确认；本决策不包含这些授权。
