# 论文笔记：LongGenBench

- 引文：Wu et al., ICLR 2025，arXiv:2409.02076。
- 阅读深度：全文。
- 设计：16K/32K 长输出任务，测 completion rate 与细粒度约束遵循；比较多类长上下文模型。
- 关键发现：长输入窗口不等于长输出能力；论文报告约 `45%` 的长生成出现明显重复，普通 repetition penalty 的改善有限。
- 对 SparkPen：支持把“能装下 64K context”和“能稳定写完 3,600 字符”分开报告，也支持保留真实长输出压力题。
- 局限：结构化长任务多于中文文学叙事；指标不能替代文学盲评。
- 标签：`benchmark`、`long-output`、`constraint-following`。
