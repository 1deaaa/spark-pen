# Writing-Zero（2025，v2）

原文：https://arxiv.org/abs/2506.00103；核读奖励模型构造、BRPO与基座/对照描述。

写作policy与pairwise GenRM主要基于Qwen3-32B-Base；约1k冷启动GenRM数据，后续偏好训练与成组采样。讨论scalar奖励的长度偏差和投机，pairwise判别减少这一风险。属于目标尺寸上沿，但非9B或轻量奖励模型证据。

用途：后期奖励设计风险参考，不是立即RL依据。需要大评委、额外训练与人评校准；不能据此声称小于1GB的embedding可以判断文学，或“可验证奖励”就等于客观文学真值。
