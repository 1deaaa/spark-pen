# 论文笔记：Hansel

- 引文：Song et al., arXiv:2412.14033。
- 阅读深度：全文。
- 设计：在 target 中周期性插入“剩余长度”特殊 token；四个摘要/对话数据集、约 2.7B–3B 模型；与普通提示和长度提示微调比较。
- 关键效果：在多个数据集上把长度 MAE 压到约 `0.03–0.49`，并在分布外长度上保持较好控制。
- 对 SparkPen：如果未来把精确长度当论文主变量，周期性倒计时 token 是可复现候选；不适合当前第一阶段，因为会改变 tokenizer、训练 target 和部署输出清洗。
- 局限：短摘要/对话、专用 token 和较短最大序列，不能直接外推长篇中文文学。
- 标签：`length-token`、`countdown`、`deployment-change`。
