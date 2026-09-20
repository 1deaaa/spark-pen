# 论文笔记：LongDPO

- 引文：Ping et al., Findings of ACL 2025，DOI:10.18653/v1/2025.findings-acl.395。
- 阅读深度：全文。
- 设计：2.5k WildChat 指令；MCTS 深度 4、每节点 4 个分支；70B critic、全局事实 memory、critique refinement；7B/8B 长写作模型做 250-step stepwise DPO，最长 32,768。
- 关键效果：Qwen 系 LongGenBench 32K completion rate 从 `58.67` 提至 `84.95`；4k–20k words 长度分从 `58.69` 提至 `67.66`。普通 DPO 会损伤部分通用能力，stepwise 方法更稳。
- 对 SparkPen：Story Unit/beat 天然适合分步偏好和全局 memory；但应在 SFT 先建立稳定长输出后再做。
- 局限：MCTS 与 70B critic 成本高；评委仍是模型，创作无真值；不能直接证明中文剧本收益。
- 标签：`stepwise-DPO`、`MCTS`、`memory`、`critique`。
