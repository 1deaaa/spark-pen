# 论文笔记：VOLTBench 与 GLoBo

- 引文：He et al., arXiv:2605.01357。
- 阅读深度：全文。
- 设计：同一 prompt 多次采样测长度波动；分析约束 token 的注意力轨迹；提出推理期 GLoBo，对结构边界和 EOS/失败短语动态加减 logits。
- 关键效果：作者报告长度波动系数从 LongWriter-8B 的 `45.4%` 降到 `14.02%`，平均长度准确率从 `31.6%` 提至 `78.25%`；吞吐从 `20.4` 降到 `18.2 tokens/s`。
- 对 SparkPen：单 seed 不能证明长度稳定；评测必须多 seed。GLoBo 是无需重训的候选，但需改生成 logits processor，并不等于模型能力提升。
- 局限：2026 预印本、结果主要来自作者自建 benchmark；解码强制可能掩盖模型缺陷，部署兼容性需单独验证。
- 标签：`volatility`、`multi-seed`、`logits-boosting`、`inference-control`。
