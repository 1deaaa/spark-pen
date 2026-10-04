# SparkPen 后训练能力边界与路线复核：检索协议

日期：2026-09-24。类型：面向具体工程决策的范围性文献复核，不宣称 PRISMA 系统综述或穷尽性检索。

## 研究问题

在 SparkArc 真实 Scriptwriter harness 中，约 4–32B 的本地或可负担部署模型，哪些缺陷适合用 SFT、离线偏好优化或在线 RL 改进，哪些主要受上下文组织、任务内容容量、解码或评测设计制约？9B 的 B10/B11 长端停滞之后，下一轮最省钱且最有辨别力的实验是什么？9B 是项目当前实验实例，不是研究结论的尺寸上限。

## 纳入标准

- 语言模型的长输出/长度控制、长上下文检索/干扰、指令层级/约束遵循、创意写作评价、SFT/DPO/偏好优化、解码重复或层级生成；
- 2023–2026 年优先，必要时纳入更早的奠基性论文；
- 优先同行评审或已公布方法、数据、可核查原文的预印本；
- 明确记录模型规模、任务、对照和指标，不把英语摘要/QA结果直接等同中文小说/ARC；
- SparkPen 已调查的论文作为起点，另外搜索可能推翻既有推断的新证据。

## 排除标准

- 只有营销叙述或社区口碑、缺少可核查实验的材料；
- 把精确 token/word 长度结果直接外推中文可见字符；
- 只凭一个自动评委给出文学质量结论；
- 未能解析论文身份的引用。

## 查询日志

本次是针对已有候选论文的范围性更新，不把搜索命中数当成系统综述的总文献数。既有全文检索与核验见 `../long-generation-control-20260920/` 与 `../length-control-20260915/`。

| 日期 | 接口与原始检索式 | 返回 | 主要用途 |
|---|---|---:|---|
| 2026-09-24 | Tavily：`2026 POLARIS long form creative writing Qwen3.5 9B GRPO SFT human preferences arxiv 2606.04095` | 5 | 核对新近写作 RL、对照和论文身份；以 arXiv 原文而非摘要站点作为结果依据 |
| 2026-09-24 | Tavily：`2026 narrative flattening reinforcement learning creative writing OLMo 32B arxiv 2605.27878` | 5 | 查找后训练多样性退化的反证及其归因边界 |
| 2026-09-24 | Tavily：`2025 2026 long form story generation planning RL 7B DOME dynamic outline ConWriter` | 5 | 核对规划、记忆、状态校验路线和正式出版入口 |

核心论文的开放全文提取保存在 `papers/*.txt`，重要主张必须回到原文的设计、结果和局限段核对。此次未做穷尽检索、引文滚雪球或正式偏倚风险评分；不得声称未发现的方案不存在。

## 引文身份核对状态

2026-09-24 尝试运行 `literature-review/scripts/verify_citations.py` 核对 `refs.json`，OpenAlex 返回 HTTP 429，`Retry-After: 24002` 秒且当前额度为零。该脚本按要求等待，故主动终止；**本次没有自动核验的 exit 0，也没有完成自动撤稿检查**。随后改用 arXiv 官方摘要页的 `citation_title` 元数据核对 6 个 arXiv ID，用 Crossref `/works/{doi}` 核对 6 个正式 DOI 标题；`10.48550/arxiv.2408.07055` 由 arXiv 原站核对，不把 Crossref 空标题当作失败或通过。身份核对详情见 [`citation-verification.md`](citation-verification.md)。
