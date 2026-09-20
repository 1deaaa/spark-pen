# 论文笔记：WritingBench

- 引文：Wu et al., NeurIPS 2025，DOI:10.52202/085713-1737。
- 阅读深度：全文。
- 设计：1,000 题、6 域、100 子域；每题动态生成 5 个评价标准；155k critic SFT；24k 合成写作样本按子域筛掉后 50%，用 12k 训练 7B/8B 模型。
- 关键效果：动态 query-dependent criteria 与人工一致率 `84%`，静态全局/域标准为 `67%/58%`；过滤数据训练的 Qwen2.5-7B 在其 WritingBench 达 `7.44`，基座 `5.64`。
- 对 SparkPen：文学评价不应只用固定五维；每个 Story Unit 应从 seed/beat/约束生成任务特定 rubric，再做长度匹配成对比较。
- 局限：critic 继承 Claude-3.7 标注偏好；自家 benchmark/critic 的闭环存在偏差风险，必须保留异源评委和人类盲评。
- 标签：`dynamic-rubric`、`critic`、`data-filtering`。
