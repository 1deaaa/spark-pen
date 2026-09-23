# B11：EOS×16 loss 方案与执行门

> 2026-09-20 研究纠偏：后续全文检索找到 Stergiadis et al., _Controlling Summarization
> Length Through EOS Token Weighting_（arXiv:2506.05017），其 loss 形式与 B11 直接相关。
> 论文在摘要任务中使用 Llama2-7B QLoRA、10k–100k 样本、最长 512 target tokens，主权重
> `W=10`；结论是控制长度上限，并明确存在高权重导致短移和质量下降的风险。B11 的 112 条、
> 843–4,533 target tokens、EOS×16 属于域外外推，不能据此期待精确定长、反重复或文学增强。
> 同日还发现旧段落重复指标把 `[旁白]` 计入正文；B11-D1 重算为 `0.0222`，但仍因
> `1,497/3,600` 严重欠写而失败。完整复核见
> `research/long-generation-repetition-strategy-review-20260920.md`。

## 1. 触发与研究问题

B10 在 112 条冻结样本、普通 token-level mean CE 下完成了训练工程门，但两个 3,600 字符长题
都在 12,288 completion tokens 触顶且机械复读。B10 只改变了短 `u04` 样本曝光，不能区分
“EOS 单点监督被长 target 稀释”和“完整收束段监督不足”两个解释。本轮只选择前者做一个
可证伪的 loss 试验，不扩数据、不搜索新的步数甜点。

研究假设：

- H0：EOS×16 不改善两个长题的自然结束，或使短题过早结束/明显欠写。
- H1：EOS×16 使两个长题自然结束，同时短题正文不少于 840 字符且不出现明显格式或复读退化。

H1 是行为假设，不承诺通用文学能力提升；LongWriter、Precise Length Control 和 HelloBench
只作为长度控制难题的背景，不能作为 EOS×16 的直接证据。

## 2. 冻结配方

输入沿用 B10 的完整冻结包，数据和顺序均不变：

- 112 条唯一 `final_only_v1` 样本，96 条 replay 加 16 条既有短 `u04` 锚点；
- `112 steps / 1 epoch / lr=5e-5 / batch=1 / max_seq_length=16,384`；
- BitsAndBytes INT8 LoRA、BF16 compute、seed `3407`、rank/alpha 与 B10 相同；
- checkpoint `56`，保留 step-56 与 final adapter；
- 唯一改变：`--loss-scheme eos --eos-weight 16`；`tail`、oversampling、baseline、dev、blind、
  merge/Q8、AGY、DPO/RL 和 27B 均不执行。

冻结检查继续复用 `autodl/check_b10_stop_anchor_112_freeze.py`，训练入口为
`autodl/run_b11_eos16_once.sh`。训练入口必须报告显存峰值、step-56、final adapter 和独立
reload PASS；训练入口的 `eval` 必须为 `NOT_RUN`，`merge` 必须为 `SKIPPED`。

## 3. 精确 loss 定义

对每行 `final_only_v1` 标签，prompt 和 padding 位置保持 `-100`。设 causal shift 后的有效
assistant target 集合为 `V`，普通 CE 权重为：

```text
w_t = 16,  如果 y_t 是该行受监督的 EOS
w_t = 1,   其他 t ∈ V
w_t = 0,   t ∉ V
L = sum(t ∈ V, w_t * CE(logits_t, y_t)) / sum(t ∈ V, w_t)
```

EOS 仍是 assistant target 的最后一个 token；权重在 causal shift 后再取用，不能只检查未
shift 的 label 矩阵。实现位于 `sft-data-gen/b11_loss.py`，uniform 路径继续直接使用模型内置
mean CE，避免默认训练行为漂移。

本地真实模板审计得到 assistant target 总计 `263,294` tokens、112 个 EOS，长度范围
`843–4,533` tokens。普通 token 池中 EOS 占 `0.042538%`；EOS×16 后的加权 EOS 池占比为
约 `0.676293%`，仍不是把 EOS 当成主要正文信号。该计算使用加权 mean 的分母修正，不能把
`16 / target_tokens` 当作最终占比。

## 4. 早停与退化护栏

final adapter 的 HF 评测只使用公开 dev 的三题、一次加载、串行 batch 1，固定
`65,536 context / 12,288 max_new_tokens / greedy / seed 3407`，顺序为：

1. `dev_real_02_l3600`
2. `dev_real_07_l3600`
3. `dev_real_01_l1200`

每题生成后立即复用正式 validator 离线评分，并把结果追加到
`sentinel_scores.jsonl`。命中任一条件就写 `EARLY_STOP`，不生成下一题：

- 没有 EOS 或触及 generation 上限；
- 严格格式失败；
- `ngram_repeat >= 0.30`；
- `duplicate_paragraph_ratio >= 0.30`；
- 短目标题正文少于 `840` 字符。

早停是候选质量门失败，不是训练基础设施失败。只有三题全部通过才形成完整三题 score-only
报告；本轮不因三题通过自动支付完整 8 题、merge 或 Q8 成本。

## 5. 解释边界

EOS×16 若改善长题，只能先表述为“在同一数据和训练配方下，增加 EOS 单点监督权重的候选
行为结果”。它不能区分所有收束段信号，也不能证明中间 Story Unit 边界、通用文学质量或部署
量化等价性得到改善。若长题仍循环但短题通过，下一步应转向收束段/边界监督的独立设计；若
短题明显欠写，则拒绝该权重并保留退化证据。

本轮不改变 system prompt、chat template、训练数据消息顺序或评测任务定义，因此不会把
提示词协议变化与 loss 变量混在一起。所有生成原文、逐题评分和配置都留在新输出目录，不覆盖
B10 证据。
