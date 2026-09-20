# 论文笔记：Writing-RL

- 引文：Lei et al., ACL 2026，DOI:10.18653/v1/2026.acl-long.255。
- 阅读深度：全文。
- 设计：在 WritingBench SFT 强基线上做 PPO/GRPO；每个来源选 1.5k 高学习潜力 prompt；成对 judge reward；按模型是否战胜当前参考动态提高参考难度。
- 关键效果：Qwen2.5-7B SFT 三 benchmark 平均 `82.17`，PPO/GRPO 后 `84.49/84.51`；Llama3.1-8B 从 `84.04` 到 `87.29`。100 题人类评估也偏好 RL 版本。
- 对 SparkPen：RL 有价值，但位置在强 SFT 之后；应使用长度匹配的成对奖励和动态参考，而不是固定绝对文学分。
- 局限：依赖强模型 judge 与多候选 rollout，成本高；论文是一般长写作，不含 harness 工具协议。
- 标签：`PPO`、`GRPO`、`pairwise-reward`、`curriculum`。
