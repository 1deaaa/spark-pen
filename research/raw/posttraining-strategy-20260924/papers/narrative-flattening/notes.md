# Narrative Flattening（arXiv:2605.27878v2）

- 阅读：`../narrative-flattening.txt` 的设计、结果、讨论与 Limitations，全文。
- 设计：同一 OLMo-32B 的 Base→SFT→DPO→RLVR 检查点，比较三类真人短篇续写的主题、情绪和文风分布；另查 Qwen2.5-32B、Llama3.1-8B、Gemma3-12B 的 base/instruct 端点。
- 结果：若干变化维度的分布在后训练中收窄；英文短篇与具体 checkpoint 的几何差异成立。
- 适用：写作质量改善不能只报告偏好胜率，还应监控题材、人物声音和多 seed 输出是否被训练压成一个模板。
- 限制：论文明确没有读者层质量验证，也未识别哪种损失/奖励导致变化；不能把“几何压平”直接称为文学质量下降，更不能据此否决 DPO/RL。
