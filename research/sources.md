# SparkPen 后训练来源台账

> 最后核验：2026-08-31
> 证据等级：A = 论文/官方模型卡/官方文档；B = 官方仓库 issue 或可复现实验报告；C = 社区经验，仅用于形成假设。

本文件只记录可追溯证据。推理量化结果不得冒充训练稳定性证据，框架宣称的显存与 loss 结果不得冒充 SparkPen 任务质量结果。

## 1. Qwen3.5 与官方模型发布

| 等级 | 来源 | 本项目采用的事实 | 边界 |
|---|---|---|---|
| A | [Qwen3.5 官方集合](https://huggingface.co/collections/Qwen/qwen35) | 官方尺寸与 checkpoint 清单；FP8 包含 27B、35B-A3B、122B-A10B、397B-A17B | 集合中没有官方 0.8B/2B/4B/9B FP8 |
| A | [Qwen3.5-9B 模型卡](https://huggingface.co/Qwen/Qwen3.5-9B) | 9B 架构、上下文、推理与工具调用说明 | 模型卡指标不是微调显存基准 |
| A | [Qwen3.5-27B 模型卡](https://huggingface.co/Qwen/Qwen3.5-27B) | 27B dense 基座信息与官方使用方式 | 不能由参数量直接推断训练一定可用 |
| A | [Qwen3.5-27B-FP8 模型卡](https://huggingface.co/Qwen/Qwen3.5-27B-FP8) | block size 128 的细粒度 FP8；官方称指标近似原模型；列出 Transformers/vLLM/SGLang/KTransformers 兼容性 | 内容主要面向推理/服务，不证明 PEFT 训练、合并、再导出完整可用 |
| B | [9B 官方仓库的 FP8 请求讨论](https://huggingface.co/Qwen/Qwen3.5-9B/discussions/5) | 社区仍在请求官方 9B-FP8，可辅助确认官方缺口 | 评论中的“无损”是个人推理观察，不作为训练证据 |

## 2. INT8、QLoRA 与训练精度

| 等级 | 来源 | 本项目采用的事实 | 边界 |
|---|---|---|---|
| A | [LLM.int8() 论文](https://arxiv.org/abs/2208.07339) | 将异常值特征分离到 16-bit 计算，其余执行 8-bit 矩阵乘 | 主要目标是大模型推理与前向计算 |
| A | [BitsAndBytes LLM.int8() 文档](https://huggingface.co/docs/bitsandbytes/main/en/reference/nn/linear8bit) | `Linear8bitLt`、异常值阈值、INT8 权重保存与混合精度计算机制 | `load_in_8bit` 不等于 GGUF Q8，也不等于 8-bit optimizer |
| A | [Transformers BitsAndBytes 量化文档](https://huggingface.co/docs/transformers/main/en/quantization/bitsandbytes) | 8/4-bit 训练只支持额外参数，冻结量化基座 | 不支持把量化基座当普通全参数训练模型 |
| A | [QLoRA 论文](https://arxiv.org/abs/2305.14314) | 表 3：GLUE 中 BF16 LoRA/INT8 LoRA 均为 88.8；T5-11B Super-NaturalInstructions 均为 60.7；4-bit NF4 的方法依据 | 非 Qwen3.5、非 Gated DeltaNet、非长篇文学或工具轨迹；不能宣称 Qwen3.5 已被证明无损 |
| A | [HALO：低精度优化论文](https://arxiv.org/abs/2501.02625) | 在其 PEFT 任务上，BF16 LoRA 与专门设计的 FP8/INT8 训练接近，说明 8-bit 训练可行但依赖算法 | HALO 不是 BitsAndBytes/Unsloth 的直接等价实现 |

截至核验日，未找到 Qwen3.5-9B 或 27B 在同一数据、超参、seed 与训练 token 下对比 BF16 LoRA、BitsAndBytes INT8 LoRA、Unsloth FP8 LoRA 的严格公开基准。该空白必须由 SparkPen 的精度资格试验补齐。

## 3. Unsloth 与 FP8 LoRA

| 等级 | 来源 | 本项目采用的事实 | 边界 |
|---|---|---|---|
| A | [Unsloth Qwen3.5 微调指南](https://unsloth.ai/docs/models/qwen3.5/fine-tune) | 官方 Qwen3.5 SFT 加载、LoRA target、2K 起步、OOM 调整和 RL 注意事项 | 示例主线使用 16-bit LoRA，未给出 Qwen3.5 FP8 SFT 质量基准 |
| A | [Unsloth FP8 强化学习文档](https://unsloth.ai/docs/get-started/reinforcement-learning-rl-guide/fp8-reinforcement-learning) | `load_in_fp8=True`；冻结基座/激活 FP8、LoRA 与反向 BF16；支持 L4/Hopper/RTX 40/50 等；T4 不支持；展示 BF16/FP8 SFT loss 曲线；报告 Qwen3-8B 约节省 8GB | 框架自测，主流程聚焦 RL；loss 接近不等于 SparkPen 文学、协议和长上下文指标非劣 |
| A | [Unsloth Qwen3 通用微调指南](https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune) | 区分 `load_in_8bit`、`load_in_4bit` 与完整 16-bit 加载 | Qwen3 与 Qwen3.5 架构支持不能无条件互推 |
| A | [Unsloth LoRA 超参指南](https://unsloth.ai/docs/get-started/fine-tuning-llms-guide/lora-hyperparameters-guide) | LoRA target、rank/alpha、completion-only loss 等实验起点 | 建议值必须经 SparkPen dev 集筛选 |
| A | [Unsloth 多 GPU 指南](https://unsloth.ai/docs/basics/multi-gpu-training-with-unsloth) | 大模型可用 `device_map="balanced"` 做模型分片；DDP/FSDP 与模型分片是不同内存语义 | 没有 Qwen3.5-27B INT8/FP8 在 AutoDL 特定 32GB vGPU 上的官方成功基准，必须按实际拓扑实测 |

## 4. FP8 工程风险记录

以下来源用于制定生命周期验收，不代表对应问题在当前最新版必然仍存在。

| 等级 | 来源 | 风险信号 | SparkPen 对策 |
|---|---|---|---|
| B | [Transformers #46736](https://github.com/huggingface/transformers/issues/46736) | FP8 checkpoint 与 PEFT/量化训练保护逻辑可能阻止 LoRA 训练 | 锁版本并验证加载、前反向、保存、恢复、合并、重载 |
| B | [LLaMA-Factory #10328](https://github.com/hiyouga/LlamaFactory/issues/10328) | Qwen3.5-27B-FP8 的 LoRA 合并链路出现失败报告 | 不把“能训练 adapter”当作可交付；合并和再部署是硬门槛 |
| B | [Unsloth #6200](https://github.com/unslothai/unsloth/issues/6200) | Qwen FP8 加载曾出现 scale tensor 丢失并导致极端 perplexity | 对 scale tensor、固定 logits、PPL/KLD 做加载前后校验 |
| B | [Unsloth #3902](https://github.com/unslothai/unsloth/issues/3902) | RTX 50/CUTLASS FP8 初始化存在过兼容问题 | GPU、驱动、CUDA、PyTorch 和 CUTLASS 版本全部入 manifest |
| B | [Unsloth #2679](https://github.com/unslothai/unsloth/issues/2679) | 视觉/统一模型路径曾忽略 `load_in_8bit=True` | 不能只检查配置值；必须核对实际 layer dtype 与显存 |

## 5. 推理量化与部署回归

| 等级 | 来源 | 本项目采用的事实 | 边界 |
|---|---|---|---|
| A/B | [Unsloth Qwen3.5 GGUF 基准](https://unsloth.ai/docs/models/qwen3.5/gguf-benchmarks) | 不同 GGUF 量化的部署质量与速度需要分别评测 | GGUF 推理基准不能预测 BnB/FP8 LoRA 的训练结果 |
| B | [Qwen3.5-9B GGUF 量化报告](https://huggingface.co/eaddario/Qwen3.5-9B-GGUF) | 提供 KLD/top-token 等量化误差方向性数据 | 社区转换与测试设置，非官方训练基准 |
| C | [LocalLLaMA Qwen3.5-9B 量化比较](https://www.reddit.com/r/LocalLLaMA/comments/1rr72lr/qwen359b_quantization_comparison/) | Q8 与不同 Q4 方法的退化并不相同，支持保留三点量化曲线 | 社区单次测试，只用于形成部署消融假设 |

## 5.1 候选第三方基座调研：Jackrong Claude-4.6-Opus 蒸馏系（2026-08-22）

背景：评估社区模型 `Jackrong/Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled(-v2)` 替代官方 `Qwen/Qwen3.5-9B` 作为 SparkPen 微调基座的可行性。

| 等级 | 来源 | 本项目采用的事实 | 边界 |
|---|---|---|---|
| A | [v2 HF 模型卡](https://huggingface.co/Jackrong/Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled-v2) | 基于 `Qwen/Qwen3.5-9B` 的 SFT+LoRA（Unsloth，response-only 掩码 `<|im_start|>assistant\n<think>`），已合并为完整 BF16 safetensors（4 分片约 19.3GB）；config 为 `Qwen3_5ForConditionalGeneration` / `model_type=qwen3_5`，**架构未改动**；Apache-2.0 | 模型卡自称 "test version intended solely for learning and demonstration purposes" |
| A | [v1 HF 模型卡](https://huggingface.co/Jackrong/Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled)、[v1 GGUF](https://huggingface.co/Jackrong/Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled-GGUF) | v1 数据：`nohurry/Opus-4.6-Reasoning-3000x-filtered`（约 2.33k）+ `TeichAI/claude-4.5-opus-high-reasoning-250x` + `Jackrong/Qwen3.5-reasoning-700x`（约 633），后追加 Qwen3.5-27B 蒸馏数据；微调上下文 16,384；loss 0.5138→0.35786；v1 未公布任何基准 | 训练超参（lr/epoch/rank）未公开，训练本身不可复现 |
| A | [v2 GGUF 模型卡](https://huggingface.co/Jackrong/Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled-v2-GGUF) | v2 新增 `Roman1111111/claude-opus-4.6-10000x`（约 9.63k），总量约 14,000 条通用域推理样本（数学、文字题、逻辑演绎、常识与指令混合，刻意非代码密集）；目标是 "think more economically"：推理 token/字符减少 20% 以上且 HumanEval/HumanEval+ 峰值准确率超基线（具体分数仅在截图，无文本数值） | 官方公告明示 "broad general-purpose capabilities might be slightly impacted"；基准仅 HumanEval 系，无中文、无创意写作、无 Agent 工具任务证据 |
| A | v2 仓库 `chat_template.jinja`（2026-08-22 实拉比对） | 生成提示恒为 `<|im_start|>assistant\n<think>\n`，**无 `enable_thinking=false` 路径**，思考强制开启；工具调用回退为旧版 `<tool_call>{"name":..,"arguments":..}</tool_call>` JSON 风格，而官方 Qwen3.5 模板为 `<function=..><parameter=..>` 嵌套格式 | 模板偏离官方协议；若部署需推理后端按该格式解析工具调用，与 SparkArc 工具链的兼容性必须单独验证 |
| A | [Qwopus3.5-9B-v3 HF 仓库](https://huggingface.co/Jackrong/Qwopus3.5-9B-v3)、[GGUF](https://huggingface.co/Jackrong/Qwopus3.5-9B-v3-GGUF) | v3（2026-04 发布，Claude 系三代目）：完整 BF16 safetensors 四分片 + 标准 `qwen3_5` 架构 + Apache-2.0；仓库内附作者同 harness（同 hash `fe585eb`）的 HumanEval/HumanEval+ 原始结果 JSON，2026-08-22 实算（164 题）：官方 Qwen3.5-9B 81.7%/76.2%，v2 82.3%/78.7%，**v3 87.2%/82.3%**；v3 主打"复杂任务保持深度推理 + 削减废话思考"的平衡 | 作者自评、非独立复现；训练数据为非代码通用推理，仍无中文/写作/Agent 域证据，须由 SparkPen 基线实测补齐 |
| C | [Reddit H2H 帖](https://www.reddit.com/r/LocalLLaMA/comments/1s89udc/h2h_testing_of_jackrongs)、[AkitaOnRails 实测](https://www.akitaonrails.com/en/2026/04/05/testing-llms-open-source-and-commercial-can-anyone-beat-claude-opus) | 社区确认推理风格迁移成功（更像 Opus、更简洁）；但 27B 蒸馏版在真实 Agent 编码任务中出现 "deeper hallucination"，另有知识深度下降报告 | 社区单次测试，仅用于形成假设与故障注入项；幻觉纪律必须进 SparkPen 基线预注册标准 |

调研结论（2026-08-22 已由研究负责人最终拍板）：

1. **架构没有大改。**它是标准 Qwen3.5-9B 权重上的 LoRA SFT 合并产物，config/tokenizer 均为原生 `qwen3_5`；可直接按 `workflows.md` 用 Unsloth 在其上继续 LoRA 微调（该模型本身就是用 Unsloth 训练出来的）。
2. **基座决策：`Jackrong/Qwopus3.5-9B-v3` 为唯一微调基座与"原版"基线。**thinking 开启政策消除了原主冲突；v3 修复了 v2 自认的通用能力自损问题（HumanEval/+, 同 harness +5.5/+6.1pp）；Claude 教师血统与文学用途对齐。官方 Qwen3.5-9B 对照基线取消，SparkPen 增益只相对未训练 v3 归因。
3. **遗留风险由基线实测覆盖**：中文文学底子、幻觉纪律（社区对 27B 版的主要投诉）、工具调用稳定性必须在 SparkArc harness 基线（B0）中量化，作为 SFT 前置验收；若 B0 暴露致命缺陷，基座决策可回滚（届时需重新授权下载官方模型）。

## 6. 长输出、偏好优化与 Agent 后训练

| 等级 | 来源 | 本项目采用的事实 | 边界 |
|---|---|---|---|
| A | [WritingBench](https://arxiv.org/abs/2503.05244) | 开放式写作的多维评测与写作任务覆盖参考 | 评委与训练任务存在同源风险 |
| A | [DPO](https://arxiv.org/abs/2305.18290) | 无显式奖励模型的直接偏好优化主线 | 仍依赖可靠的 chosen/rejected 数据 |
| A | [SimPO](https://arxiv.org/abs/2405.14734) | 无参考模型、长度归一化偏好目标的消融候选 | 不保证自动消除文学偏好中的长度偏差 |
| A | [Length Desensitization in DPO](https://arxiv.org/abs/2409.06411) | 偏好优化中的长度偏差风险与长度控制评测依据 | 非中文剧本研究，需本地复核 |
| A | [AgentTuning](https://arxiv.org/abs/2310.12823) | Agent 交互轨迹与通用指令数据混合，避免只学最终答案 | 其工具与任务分布不等于 SparkArc |
| A | [ReAct](https://arxiv.org/abs/2210.03629) | 推理与动作交错轨迹的理论背景 | SparkPen 只保留可审计的外显行动结论 |
| A | [Toolformer](https://arxiv.org/abs/2302.04761) | 工具选择与调用行为的训练背景 | 不提供 SparkArc 的具体工具协议 |
| A | [LongWriter / LongBench-Write](https://arxiv.org/abs/2408.07055) | 6,000 条长输出 SFT 解锁 9B 长生成；中文以字符计；公开 120 题基准 | 长度分数对 SparkPen 单章控制过宽，质量仍依赖 LLM 评委 |
| A | [LongWriter Table 4 反向指令消融](https://arxiv.org/pdf/2408.07055) | 从预训练语料筛选 2K—32K 中英文长文本并反向生成 6K 指令；反向指令组总分 60.4，低于 LongWriter-9B 的 80.5 和 plan-augmented 的 81.4，在 4K—20K 档长度分为 0 | 直接反对“高质量长答案 + 反向指令自然学会复杂要求”；不证明真人文本本身无用 |
| A | [HelloBench](https://arxiv.org/abs/2409.16191) | 长文本常见约 2,000 词上限，专门长输出模型仍可能严重重复和质量下降 | 通用长文本结论不能直接等同于中文叙事或 SparkArc 工具协议 |
| A | [Suri](https://aclanthology.org/2024.findings-emnlp.94/) | 提供 20K 长文多约束数据与 I-ORPO | 强 LLM 对长文约束判断与人类一致率仍有限，不能把单一 LLM 评委当作约束真相源 |
| A | [LongWriter-Zero](https://arxiv.org/abs/2506.18841) | 使用长度、写作质量和结构复合奖励做超长 RL，并公开讨论重复注水与奖励关键词偏好 | 32B 超长设置不能直接外推到 9B Scriptwriter |
| A | [LitBench](https://arxiv.org/abs/2507.00769) | 长度去偏的人类创意写作成对偏好基准，可用于校准奖励模型 | 英文 Reddit 社区偏好不代表中文商业叙事审美 |
| A | [Writing-RL](https://arxiv.org/abs/2506.05760) | 在 Qwen2.5-7B 上，三项长写作 benchmark 平均分由基座 69.88、12K SFT 的 82.17 提升到 RL 的 84.49；1.5K 精选 RL prompt 优于 5K 全量，且 100 题人评支持其相对 SFT 的增益 | 2026-04 修订版的评委与任务仍不同于 SparkPen，不能只复用 PPO/GRPO 算法名 |
| A | [RLMR：创意写作混合奖励](https://arxiv.org/abs/2508.18642) | Qwen2.5-32B 上，写作单 reward 将写作分 6.14→6.35，却使 ComplexBench 74.78%→68.42%、IFEval 83.36%→80.41%；约束单 reward 又使写作分降至 5.73、WriteEval 降至 1.24%；混合奖励写作分达到 7.13 | 直接支持“文学质量与约束不可单目标优化”，但 32B、reward model 和 benchmark 均不能直接外推到 9B 中文剧本 |
| A | [LIMA](https://openreview.net/forum?id=KBMOKmX2he) | 65B 基座仅用 1,000 条精选 SFT 学到强交互格式；人类比较中对 GPT-4 为等价或更优 43% | 证明少量高质量示范可能有效，不证明 9B 可凭少量样本学到基座没有的文学能力；作者也明确指出鲁棒性不足 |
| A | [LoRA Learns Less and Forgets Less](https://arxiv.org/abs/2405.09673) | 在代码/数学的约 100K 指令对与约 10B continued-pretraining token 实验中，LoRA 通常比全参微调学得少、忘得也少；rank、target module 和学习率影响学习—遗忘权衡 | 非创意写作实验；不能把 LoRA 当成“不会遗忘”的保证 |
| A | [Weaver](https://arxiv.org/abs/2401.17268) | 创意写作专模采用 continued pretraining、SFT、偏好优化；约 1M 指令候选筛至 400K SFT，并报告自建 benchmark 与人评增益 | 训练语料、算力与评测不可充分复现，规模远超 SparkPen；只作为成熟多阶段路线参考 |
| A | [Writing-Zero](https://arxiv.org/abs/2506.00103) | Qwen3-32B-Base 使用原则驱动的 pairwise GenRM 与 BRPO，不经 SFT；WritingBench `6.89 -> 8.29`，内部测试 `1.23 -> 3.84` | 私有评委、32B 和内部集不能外推；只借鉴组内成对比较和临时参考，不把 GenRM 称为客观文学真值 |
| A | [RLSVR / SpyRL](https://arxiv.org/abs/2607.23802)、[官方仓库](https://github.com/wangqinsi1/RLSVR) | 将开放任务变换为预置 spy 身份的可验证多 Agent 自博弈；Qwen3-4B/8B 有 WritingPrompts/WritingBench 结果，10 名博士生对 400 题盲评中对三种基线总体胜率约 74%–80% | spy 识别仍是质量代理；多 Agent rollout 与中文 ARC/连续性尚未验证，列为远期候选 |
| A | [OPERA](https://arxiv.org/abs/2606.25757) | 用反思关键状态的 perplexity 动态构造内在 reward，并用合成反思轨迹冷启动；Qwen3-8B 多项开放任务改善 | perplexity 下降不等于文学改善；依赖特定反思轨迹，且为 2026 预印本，不进入首轮 reward |
| A | [From Coarse to Fine / WRL](https://arxiv.org/abs/2604.27453)、[官方仓库](https://github.com/Rainier-rq1/From_Coarse_to_Fine) | 7B 写作 RM 的 Correlation/IL/PL 为 `94.6/97.3/78.0`，论文人类为 `95.7/97.9/79.4`；Qwen3-8B WRL 边际增益约 1.3 | 7B RM 超过本地 1 GiB 预算；评测域不等于中文单 story unit，数值不能直接用作采用证明 |
| A | [R2-Write](https://arxiv.org/abs/2604.03004) | 3K SFT 后用答案奖励与反思/修订过程奖励做 PPO；Qwen3-8B 的 pointwise PPO 与 pairwise PPO 约 73.42/78.42 | 奖励依赖 DeepSeek-V3.1，过程轨迹平均数千 token；适合未来 Critic 修订链，不适合首轮低成本 RL |
| A | [POLARIS](https://arxiv.org/abs/2606.04095) | Qwen3.5-9B、1,388 个真人故事、100 本短篇选集、431 位作者；Gemini 3 Flash 反向提示/思考轨迹；同数据 SFT 严重退化，GRPO/POLARIS 明显提升；盲评相对基座为 57.5% 胜、20% 平、22.5% 负 | 4×A100 80GB、英文全故事、强 LLM judge、商业购买版权文本；HRI 是带偏的 demonstration-augmented GRPO，不能直接搬到 32GB vGPU |
| A | [StoryAlign / StoryRMB](https://arxiv.org/abs/2605.04831) | 1,133 条人工核验故事偏好；现有 RM 最佳约 66.3%；直接用真人故事作 chosen、AI 故事作 rejected 时，训练 RM 平均准确率低于 30%，后改用真人续写指导的同分布 LLM 对 | 直接说明来源差异会成为奖励捷径；英文 WritingPrompts 不等于中文 SparkArc，但禁止“真人来源=最高 reward” |
| A | [Can Good Writing Be Generative?](https://arxiv.org/abs/2601.18353) | CHI 2026；30 位作者分别微调 GPT-4o，每位约 0.9M—10.9M token；200—450 词模仿任务中，专家偏好从 in-context 下 82.7% 选真人，反转为微调后 62% 选 AI | 作者专属、闭源模型、短片段、在世作者版权作品；证明可学习文学信号，不证明几本小说能增强 9B 通用文学能力 |
| A | [R²：小说转剧本](https://arxiv.org/abs/2503.15655) | ICLR 2025；Reader–Rewriter、因果情节图和 hallucination-aware refinement 优于直接转换 | 转换输出仍是模型文本；任务格式不是 SparkArc ARC，需按真实解析器另验 |
| A | [Beyond Direct Generation](https://arxiv.org/abs/2510.23163) | 50K 结构化微调样本；将小说式叙事生成与剧本适配分解；其核心模型另有约 30B token 小说/专业剧本 CPT | 数据、72B 级模型和算力远超 SparkPen；只借鉴分解式转换，不照搬 CPT |
| A/B | [UniCreative](https://arxiv.org/abs/2604.05517)、[官方仓库](https://github.com/weixiaolong94-hub/UniCreative) | 动态 criteria 的 AC-GenRM；论文报告 0.6B/8B 在 LitBench 为 0.728/0.807，Qwen3-8B 经 ACPO 后 WritingBench 提升约 5.31 | 截至核验日官方模型列表只见 8B AC-GenRM；英文 LitBench 与中文短祝福集不能证明中文剧本/小说能力 |
| A/B | [中国作家网：短篇小说的体裁与评价之惑](https://www.chinawriter.com.cn/n1/2024/0327/c404033-40204435.html) | 引述鲁迅文学奖、茅盾文学奖相关条例中的短篇、中篇、长篇字数范围，同时说明文体划分并无统一定论 | 仅作为中文纸媒体裁锚点，不直接充当 SparkArc 产品契约 |

## 6.1 写作案例的关键数字与可迁移结论

| 来源 | 关键数字 | SparkPen 采用方式 |
|---|---|---|
| [WritingBench v4](https://arxiv.org/html/2503.05244v4) | 1,000 个中英写作查询、6 大域、100 子域；critic 与人类一致率 84%；24K SFT 按子域筛到 12K 后，Qwen2.5-7B 由 5.64→7.44，Llama3.1-8B 由 4.42→7.39 | 借鉴“任务依赖 rubric + 先筛后训”；必须另做中文剧本校准，防止训练/筛选/评测同源 |
| [Suri](https://aclanthology.org/2024.findings-emnlp.94/) | 20K 真人长文本 + 反向生成约束指令 + 损坏指令；Mistral-7B 输出约 1K→5K token | 借鉴真人答案的 instruction backtranslation；不照搬其超长目标和 I-ORPO 假设 |
| [LongWriter](https://arxiv.org/abs/2408.07055) | 6K 合成长输出 SFT；LongWriter-9B-DPO 在英文 LongBench-Write 总分 84.4；120 题中英 benchmark | 证明 8B/9B 长度能力可后训练；SparkPen 只学单个 story_unit，不训练单次整部作品 |
| [POLARIS](https://arxiv.org/abs/2606.04095) | 同一 Qwen3.5-9B、1,388 真人故事；SFT 的 Story Quality 18.5→-60.6，普通 GRPO 49.7，HRI-POLARIS 52.1；人评明显优于基座 | 真人答案并非天然适合 token 级 SFT；Gemini 可负责反向条件，真人可在偏好/RL 中作参考锚点 |
| [Can Good Writing Be Generative?](https://arxiv.org/abs/2601.18353) | 每位作者约 0.9M—10.9M token 的 GPT-4o 作者专属微调；专家在微调条件下 62% 偏好 AI | 证明高质量书籍包含可学习的局部文笔/声音信号；不外推到跨作者长单元通用文学 |
| [StoryAlign / StoryRMB](https://arxiv.org/abs/2605.04831) | 1,133 条人类核验 benchmark；直接真人-vs-AI 训练 RM <30% 准确率；真人续写指导的同分布偏好对约 10K | 偏好对必须长度、任务、载体和来源分布匹配，禁止把来源检测当质量学习 |
| [LitBench](https://arxiv.org/abs/2507.00769) | 43,827 训练偏好对、2,480 去偏测试对；训练的 8B RM 达 78% 人类一致，最佳零样本 judge 73%；新故事在线人评 57% 选择 RM preferred、41% 选择 rejected | 支持写作 RM 必须做人类成对校准和长度去偏；不直接使用其英文 Reddit reward |

## 6.2 小型语义模型、文学评判与 AI 文本检测

| 等级 | 来源 | 本项目采用的事实 | 边界 |
|---|---|---|---|
| A | [Qwen3 Embedding 论文](https://arxiv.org/abs/2506.05176)、[0.6B 官方模型卡](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) | 0.6B、28 层、32K、最多 1024 维、支持 MRL；官方 C-MTEB `Mean(Task)=66.33`、检索 71.03 | 检索/相似 benchmark 不证明能判断矛盾、叙事因果、“AI 味”或文学质量；Q8 权重小于 1GiB 不保证长上下文运行峰值小于 1GiB |
| A | [Qwen3-Reranker-0.6B 官方模型卡](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B) | 0.6B、32K；官方 `CMTEB-R=71.31`、`MLDR=67.28` | 可重排事实/beat 与正文证据，相关性不等于事实一致性；与 embedding 功能重叠，首轮不同时引入 |
| A/B | [mDeBERTa-v3 multilingual NLI 模型卡](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7) | 约 0.3B；模型卡报告中文 XNLI accuracy 0.803，可输出 entailment/neutral/contradiction | 模型卡自报且 XNLI 是短句域；用于中文叙事前必须做本地项目隔离校准 |
| A | [Skywork-Reward-V2 论文](https://arxiv.org/abs/2507.01352)、[0.6B 官方模型卡](https://huggingface.co/Skywork/Skywork-Reward-V2-Qwen3-0.6B) | 0.6B Bradley-Terry RM，训练混合约 26M 偏好对；七个通用 RM benchmark 平均 70.9 | 没有中文长篇文学的人类校准；只能先做离线 baseline probe，未过 SparkPen `75%/72%/90%` 门槛不得参与自动偏好或 RL |
| A/B | [PairRM 0.4B 模型卡](https://huggingface.co/llm-blender/PairRM)、[SPPO](https://arxiv.org/abs/2405.00675) | 小型成对偏好模型被多项在线偏好工作采用；模型卡候选最大长度约 412 token | 英文通用短回答分布和长度上限不匹配中文 story unit，不列为首轮主候选 |
| A | [RAID](https://arxiv.org/abs/2405.07940) | 600 万以上文本、11 生成器、8 领域、11 攻击、4 采样策略；现有 detector 对未见模型/领域、采样变化和攻击明显失稳 | 直接反对把通用 AI detector 当 SparkPen 文学质量 reward |
| A | [Ghostbuster](https://aclanthology.org/2024.naacl-long.95/) | 域内 98.4 F1、跨域平均 97.0 F1；仅 perplexity 在部分域外/非母语数据可低于随机 | 英文新闻、学生作文、创意写作分布；高检测准确率仍不等于文学质量判断 |
| A | [Rethinking Creativity Evaluation](https://arxiv.org/abs/2508.05470) | 其创意写作实验中，即使联合逻辑、原创性等 LLM 分数筛选，识别专家创意标签的准确率仍约 0.51 | 单篇论文和特定数据不能否定所有 judge，但足以要求 SparkPen 做人工校准，禁止把自动分当真值 |
| A | [LLM-as-a-Judge Survey](https://arxiv.org/abs/2411.15594) | 汇总位置、长度、自偏好等系统偏差；A/B 换位、重复判分和校准只能缓解而非证明无偏 | 支持现有盲评去偏协议，不支持宣称换位后评委绝对可靠 |
| A | [Lost in Stories / ConStory-Bench](https://arxiv.org/abs/2603.05890) | 长故事仍集中出现事实细节与时间逻辑错误；其直接检测在 character/factual/coherence 三类 F1 分别约 0.742/0.718/0.507 | 2026 arXiv 预印本，检测 pipeline 使用较强模型；说明长程一致性本身不是小 embedding 可解决的简单任务 |

## 6.3 Windows 原生训练环境

| 等级 | 来源 | 本项目采用的事实 | 边界 |
|---|---|---|---|
| A | [Unsloth Studio 安装说明](https://unsloth.ai/docs/new/studio/install) | 最新版支持 Windows 原生 NVIDIA 训练；Python 3.11 至小于 3.14；允许 Conda/venv/uv | Windows Triton/内核与 Linux 不同，仍需实际生命周期验证 |
| A | [PyTorch cu130 wheel 索引](https://download.pytorch.org/whl/cu130) | Windows CPython 3.12 可安装 PyTorch 2.11.0+cu130 | 驱动 CUDA 上限、PyTorch runtime 与本地 Toolkit 是三个概念 |

## 7. 引用与结论纪律

1. “QLoRA 论文中 INT8 与 BF16 接近”只能写成跨模型的可行性证据，不能写成“Qwen3.5 INT8 无损”。
2. “Unsloth FP8 loss 接近、节省约 8GB”属于框架自测；论文必须同时报告 SparkPen 的任务质量、显存和吞吐。
3. 官方 FP8 checkpoint 的推理性能不得推导出训练稳定性；训练版必须通过完整生命周期。
4. 任何社区模型卡、Reddit 帖和 issue 都不能单独支撑主结论，但可以定义故障注入与回归项目。
5. 精确显存是配置函数而非模型常数。报告必须包含 GPU、序列长度、有效 batch、LoRA rank/target、checkpointing、attention backend、模型实际 dtype 和峰值测量方式。

## 7.1 真人数据、合成数据、版权与记忆

| 等级 | 来源 | 本项目采用的事实 | 边界 |
|---|---|---|---|
| A | [Synthetic Eggs in Many Baskets](https://aclanthology.org/2026.findings-acl.360/) | 多来源合成数据能缓解输出分布收窄、保持人类文本建模与词汇多样性；来源数量和教师尺寸会影响结果 | Findings of ACL 2026，任务并非文学；支持多来源设计，不给出 SparkPen 最优配比 |
| A | [Machine-generated text detection prevents language model collapse](https://arxiv.org/abs/2502.15654) | 在人类/合成混合来源未知时，用检测置信度选择性重采样可缓解递归训练坍缩；GPT-2/SmolLM2 124M—1.7B 上验证 | 检测器用于来源重采样，不是文学质量、AI 味或 RL reward |
| A（预印本） | [Alignment Whack-a-Mole](https://arxiv.org/abs/2603.20957) | 在公版 Virginia Woolf 文本上微调，也可能激活对其他版权书籍的逐字抽取；纯合成文本未出现同等级长逐字片段 | 2026 待同行评审，不能下确定因果；足以要求 canary、最长公共片段与提示续写抽取审计 |
| A | [中华人民共和国著作权法](https://www.ncac.gov.cn/xxfb/flfg/flfg_532/202103/t20210309_50530.html) | 第二十二条：署名、修改和保护作品完整权不受期限限制；第二十三条：自然人作品相关财产权通常为作者终生加死后五十年 | 具体译本、整理本、合作作品和法域仍需逐项判断；本文不是法律意见 |
| A | [生成式人工智能服务管理暂行办法](https://www.cac.gov.cn/2023-07/13/c_1690898327029107.htm) | 第七条要求训练数据合法来源、不侵害知识产权，并提高真实性、准确性、客观性和多样性 | 适用范围与实际部署方式有关；商业发布前仍需专业合规复核 |
| A | [Project Gutenberg Terms](https://www.gutenberg.org/policy/terms_of_use.html)、[License](https://www.gutenberg.org/policy/license.html) | 只保证美国法语境；美国境外用户必须核验当地版权；去除其商标/许可证包装后才是纯作品文本层 | “Gutenberg 可下载”不等于在中国可任意训练、改编和发布 |
| C | [lechmazur/writing](https://github.com/lechmazur/writing) | 2026-08 榜单中 Gemini 3.7 Flash High 约第 28 名、估计胜率 44%，说明它不是明显的顶级英文文学教师 | 社区仓库、英文短篇、LLM 评委；只作教师风险信号，不作为中文质量结论 |

## 8. AutoDL 与 RTX 4080 Super

## 8.1 篇幅与网文章节产品参考（2026-09-10）

| 等级 | 来源 | 用途与边界 |
|---|---|---|
| C | [起点问答：写网络小说一般一章多少字](https://m.qidian.com/ask/tiqenjdhv) | 给出约 2000–4000 字、2000–3000 常见；作者问答，不是代表性统计 |
| C | [QQ 作家专区：小说每一章节多少字合适](https://write.qq.com/ask/qtcxafow) | 给出 2000–5000 字建议；平台问答，不能视为强制规则 |
| C | [知乎：写网文每个章节一般要多少字](https://www.zhihu.com/question/482606465) | 提到“2000流/3000流”；社区经验，可能存在转载和选择偏差 |
| A | [LongWeave，EMNLP Findings 2025](https://aclanthology.org/2025.findings-emnlp.549/) | 多长度长文评测；需同时看长度与一致性，不能直接换算中文字符目标 |
| A/预印本 | [UniCreative 2026](https://arxiv.org/html/2604.05517v1) / [代码](https://github.com/weixiaolong94-hub/UniCreative) | 研究长规划与短创作的模式选择；不能外推为删除短样本或复制其 RL |
| A/预印本 | [LongWriter-Zero](https://arxiv.org/html/2506.18841v3) | 长度、写作、格式、重复联合奖励；Qwen2.5-32B/14B 实验不能直接外推本地 9B |

| 等级 | 来源 | 本项目采用的事实 |
|---|---|---|
| A | [NVIDIA RTX 4080 SUPER 规格](https://www.nvidia.com/en-us/geforce/graphics-cards/40-series/rtx-4080-family/) | 零售卡标称 16GB、计算能力 8.9；AutoDL 实例实际通过 vGPU 向容器暴露 32,760MiB，研究报告必须记录容器实测值而非套用零售规格 |
| A | [AutoDL 学术资源加速](https://www.autodl.com/docs/network_turbo) | 终端使用 `source /etc/network_turbo`；结束后取消代理；服务不承诺稳定性 |
| A | [AutoDL 镜像文档](https://www.autodl.com/docs/image) | 保存镜像只保存实例系统盘，可在新实例选择“我的镜像”恢复 |
| A | [AutoDL 存储目录说明](https://www.autodl.com/docs/env) | 系统盘进入镜像；`/root/autodl-tmp` 数据盘不进入镜像；文件存储可跨实例共享 |
| A | [AutoDL Hugging Face 缓存说明](https://www.autodl.com/docs/huggingface) | Hugging Face 缓存应迁移到数据盘，避免撑满系统盘和污染环境镜像 |
| A | [AutoDL 公共 API](https://www.autodl.com/docs/common_api/)、[容器实例 Pro API](https://www.autodl.com/docs/instance_pro_api/) | 普通实例公开 API 未提供生命周期控制；官方稳定的 list/status/power_on/power_off 只属于 `pro-...` 实例，且 API 暂不支持无卡开机。普通实例网页内部接口不是公开兼容承诺，SparkPen 不接入无人值守主链 |
| A/B | [AutoDL 服务协议](https://www.autodl.com/docs/agreements/)、[当前前端资源](https://www.autodl.com/assets/instance.4daa8be5.js)、[社区逆向实现](https://github.com/Hockwang/autodl-remote) | 普通实例当前网页端存在 `api/v1/instance/power_on`/`power_off` 内部接口，但它依赖网页登录 JWT、可能随前端变化且有未授权调用风险；只作能力调查，不自动调用 |
| A | [llama.cpp issue #21125](https://github.com/ggml-org/llama.cpp/issues/21125)、[PR #23969](https://github.com/ggml-org/llama.cpp/pull/23969)、[PR #21354](https://github.com/ggml-org/llama.cpp/pull/21354) | Qwen3.5 LoRA/V-head 转换仍有活跃修复；本地默认 lazy 转换实测产生 36 个 `Inf`，`--no-lazy` 后为 0。上游修复不能替代逐产物 finite gate；可加载 GGUF 也可能已损坏 |
