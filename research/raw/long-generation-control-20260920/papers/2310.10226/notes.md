# 论文笔记：Repetition In Repetition Out

- 引文：Li et al., NeurIPS 2023，arXiv:2310.10226。
- 阅读深度：全文。
- 设计：Wikitext-103、OpenWebText2、FreeLaw、PubMed、arXiv 五域；GPT-2 分片训练；另测 OPT 尺寸与 Llama2-7B instruction tuning；提出 repetition dropout。
- 关键发现：训练数据重复与生成重复强相关，模型可把数据重复放大十倍以上；Llama2-7B 指令微调仍受训练数据重复率影响。Wikitext-103 上 repetition dropout 将 4-gram 重复从 `32.64%` 降到 `2.14%`，但 PPL 变差。
- 对 SparkPen：必须审计 112 条 target 内的复述和同构句式；不能只在推理端补 repetition penalty。
- 局限：以 n-gram 为主，无法区分文学中的合理呼应；方法需要注意力层改造，不是当前 LoRA 配方的低成本直接替换。
- 标签：`training-data`、`repetition-amplification`、`dropout`。
