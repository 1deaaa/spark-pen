# 论文笔记：LongWriter

- 引文：Bai et al., arXiv:2408.07055。
- 阅读深度：全文。
- 设计：AgentWrite 规划后分段写作；6,000 条 2k–10k words 长输出与 180k 通用 SFT 混训；GLM-4-9B、Llama-3.1-8B；另加 4k 长写作偏好对和约 50k 通用 DPO。
- 关键效果：LongWriter-9B 的 LongBench-Write 长度分 `78.6`，DPO 后 `82.6`；去掉 LongWriter-6k 后长度分降到 `48.1`。论文观察到有效输出上限受 SFT 输出长度分布约束。
- 对 SparkPen：建立 3,600 字符 Story Unit 能力的主手段应是足量、分布匹配的长 target，而不是单纯 EOS 搜参。
- 局限：目标是单次 2k–20k words 文档；SparkPen 是多 Story Unit harness，不能照搬“单次写整篇”。其训练预算远大于当前 112 条。
- 标签：`long-output-sft`、`AgentWrite`、`length-distribution`、`DPO`。
