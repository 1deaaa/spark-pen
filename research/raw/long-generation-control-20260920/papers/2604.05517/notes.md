# 论文笔记：UniCreative

- 引文：Wei et al., arXiv:2604.05517。
- 阅读深度：全文。
- 设计：Qwen3 1.7B/4B/8B；动态 criteria 生成式 reward model；成对自举 reward、长短模态结构 reward、非对称长度正则；GRPO/ACPO，约 80 steps。
- 关键发现：论文报告无需 completion SFT 也能让模型按长短任务选择 plan-then-write 或 direct generation；同时指出短文本强制规划会过度决定，长文本无规划会结构崩坏。
- 对 SparkPen：支持已决定的“聚焦中长 Story Unit、不要让短档消耗训练容量”；动态 criteria 和长度正则可作后期 RL 候选。
- 局限：2026 预印本；其 plan token、任务切换与 SparkArc 的外部 harness 规划不同；自家 reward model 闭环需要独立复核。
- 标签：`creative-RL`、`dynamic-criteria`、`long-short-routing`。
