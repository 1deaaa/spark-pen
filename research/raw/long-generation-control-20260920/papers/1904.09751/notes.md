# 论文笔记：The Curious Case of Neural Text Degeneration

- 引文：Holtzman et al., ICLR 2020，arXiv:1904.09751。
- 阅读深度：全文。
- 设计：GPT-2 Large；5,000 个 WebText 前缀；比较 greedy、beam、top-k、纯采样与 nucleus sampling，生成上限 200 tokens。
- 关键发现：最大概率解码会进入高概率、低信息、重复的吸引子；nucleus sampling 在开放生成中更接近人类文本分布。
- 对 SparkPen：直接解释 B10/B11 greedy 触顶复读；支持把 greedy 降为压力诊断，把 nucleus sampling 作为产品主评测。
- 局限：短英文开放续写、老基座、200-token 上限，不能证明 9B 中文长篇的最佳温度或 top-p。
- 标签：`decoding`、`repetition`、`nucleus-sampling`。
