# 论文笔记：EOS Token Weighting

- 引文：Stergiadis et al., arXiv:2506.05017。
- 阅读深度：全文。
- 设计：CNN/DailyMail 与 XL-Sum；T5-base、Llama2-7B QLoRA；10k/100k 训练样本；target 最长 512；EOS 权重 `1/10/100/1000`。
- 关键效果：固定长度 CNN/DM 上 Llama2-7B 的超长率由 `7.6%` 降到 `1.8%`（W=10），但 BERTScore `34.6` 降至 `33.2`；更大权重继续缩短并明显损伤质量。动态长度在偏斜 XL-Sum 上可能不改善。
- 对 SparkPen：B11 的 loss 形式有直接先例，但论文目标是“上限控制”，不是精确命中；`W=16`、112 条、843–4,533 target tokens 是明显域外外推。
- 局限：摘要任务、短 target、数据量大几个数量级；不能解释或修复机械重复和文学展开。
- 标签：`EOS-weight`、`upper-bound`、`QLoRA`、`early-stop-risk`。
