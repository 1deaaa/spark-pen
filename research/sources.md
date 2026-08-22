# SparkPen 后训练来源台账

> 最后核验：2026-08-22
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

| 等级 | 来源 | 用途 |
|---|---|---|
| A | [WritingBench](https://arxiv.org/abs/2503.05244) | 开放式写作的多维评测与写作任务覆盖参考 |
| A | [DPO](https://arxiv.org/abs/2305.18290) | 无显式奖励模型的直接偏好优化主线 |
| A | [SimPO](https://arxiv.org/abs/2405.14734) | 无参考模型、长度归一化偏好目标的消融候选 |
| A | [Length Desensitization in DPO](https://arxiv.org/abs/2409.06411) | 偏好优化中的长度偏差风险与长度控制评测依据 |
| A | [AgentTuning](https://arxiv.org/abs/2310.12823) | Agent 交互轨迹与通用指令数据混合，避免只学最终答案 |
| A | [ReAct](https://arxiv.org/abs/2210.03629) | 推理与动作交错轨迹的理论背景；SparkPen 只保留可审计的外显行动结论 |
| A | [Toolformer](https://arxiv.org/abs/2302.04761) | 工具选择与调用行为的训练背景 |
| A | [LongWriter / LongBench-Write](https://arxiv.org/abs/2408.07055) | 6,000 条长输出 SFT 解锁 9B 长生成；中文以字符计；公开 120 题基准。其长度分数对 SparkPen 单章控制过宽，质量仍依赖 LLM 评委 |
| A | [HelloBench](https://arxiv.org/abs/2409.16191) | 长文本常见约 2,000 词上限，专门长输出模型仍可能严重重复和质量下降；通用长文本结论不能直接等同于中文叙事或 SparkArc 工具协议 |
| A | [Suri](https://aclanthology.org/2024.findings-emnlp.94/) | 提供 20K 长文多约束数据与 I-ORPO；强 LLM 对长文约束判断与人类一致率仍有限，不能把单一 LLM 评委当作约束真相源 |
| A | [LongWriter-Zero](https://arxiv.org/abs/2506.18841) | 使用长度、写作质量和结构复合奖励做超长 RL，并公开讨论重复注水与奖励关键词偏好；其 32B 超长设置不能直接外推到 9B Scriptwriter |
| A | [LitBench](https://arxiv.org/abs/2507.00769) | 长度去偏的人类创意写作成对偏好基准，可用于校准奖励模型；英文 Reddit 社区偏好不代表中文商业叙事审美 |
| A/B | [中国作家网：短篇小说的体裁与评价之惑](https://www.chinawriter.com.cn/n1/2024/0327/c404033-40204435.html) | 引述鲁迅文学奖、茅盾文学奖相关条例中的短篇、中篇、长篇字数范围，同时说明文体划分并无统一定论；仅作为中文纸媒体裁锚点，不直接充当 SparkArc 产品契约 |

## 6.1 Windows 原生训练环境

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

## 8. AutoDL 与 RTX 4080 Super

| 等级 | 来源 | 本项目采用的事实 |
|---|---|---|
| A | [NVIDIA RTX 4080 SUPER 规格](https://www.nvidia.com/en-us/geforce/graphics-cards/40-series/rtx-4080-family/) | 零售卡标称 16GB、计算能力 8.9；AutoDL 实例实际通过 vGPU 向容器暴露 32,760MiB，研究报告必须记录容器实测值而非套用零售规格 |
| A | [AutoDL 学术资源加速](https://www.autodl.com/docs/network_turbo) | 终端使用 `source /etc/network_turbo`；结束后取消代理；服务不承诺稳定性 |
| A | [AutoDL 镜像文档](https://www.autodl.com/docs/image) | 保存镜像只保存实例系统盘，可在新实例选择“我的镜像”恢复 |
| A | [AutoDL 存储目录说明](https://www.autodl.com/docs/env) | 系统盘进入镜像；`/root/autodl-tmp` 数据盘不进入镜像；文件存储可跨实例共享 |
| A | [AutoDL Hugging Face 缓存说明](https://www.autodl.com/docs/huggingface) | Hugging Face 缓存应迁移到数据盘，避免撑满系统盘和污染环境镜像 |
