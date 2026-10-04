# Disentangling Length from Quality in DPO（DOI:10.18653/v1/2024.findings-acl.297）

- 阅读：`../dpo-length.txt` 的摘要、实验和讨论，全文。
- 设计：研究 DPO 如何利用偏好数据的冗长偏差，并提出正则化；任务主要是摘要与对话。
- 适用：SparkPen 的文学偏好对若 chosen 系统性更长，DPO 可能学到灌水而非写作质量；需要长度差审计与长度匹配评测。
- 限制：不是中文小说或 ARC 的直接实验，不能推断某一 DPO 配方一定有害。
