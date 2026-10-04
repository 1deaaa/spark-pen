# DPWriter（arXiv:2601.09609；ACL 2026）

- 阅读：`../dpwriter.txt` 的计划分支、奖励、训练集、表 1 和 Limitations，全文。
- 设计：Qwen3-4B-Base 与 Llama3.2-3B；约 43k 条规划冷启动 SFT、筛得 10k 条 RL；质量 reward 使用 8B 奖励模型，再叠加组内多样性贡献奖励。
- 结果：多个创意写作/多样性评测优于所列 GRPO 等基线；论文同时承认额外计算开销和质量/多样性权衡尚未解决。
- 适用：4B 也有规划式 RL 的研究证据，未来可把“计划多样性”作为独立消融，不宜把 n-gram/embedding 多样性直接变成 SparkPen 主奖励。
- 限制：数据与评委规模远大于当前 SparkPen；英文创意题和中文长 Story Unit、ARC 工具调用的迁移未验证。
