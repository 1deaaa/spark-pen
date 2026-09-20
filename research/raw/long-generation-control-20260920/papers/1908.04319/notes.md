# 论文笔记：Neural Text Generation with Unlikelihood Training

- 引文：Welleck et al., ICLR 2020，arXiv:1908.04319。
- 阅读深度：全文。
- 设计：Wikitext-103 语言模型与 GPT-2 微调；token-level 和 sequence-level unlikelihood；自动指标与人类比较。
- 关键效果：主实验中 sequence-level 方案相对 MLE 将 greedy 4-gram 重复从 `0.442` 降到 `0.013`；少于 1,500 次更新即可明显改善。GPT-2 实验也从 `0.506` 降到 `0.042`。
- 对 SparkPen：若多 seed sampling 后仍机械循环，sequence-level unlikelihood 是比继续加 EOS 权重更匹配的训练变量。
- 局限：通用英文续写，不评价 ARC、长度命中或文学质量；负候选设计可能误伤合理回环。
- 标签：`unlikelihood`、`sequence-level`、`repetition`。
