# 原始来源与摘录

检索日期：2026-10-03。原始全文优先复用既有研究缓存，不重复下载。短摘录保留原文，分析文档使用简体中文。

## 查询记录

- `2025 2026 length controlled generation small language models 7B 8B word count LDPE countdown`：搜索连接失败。
- `DPO length bias verbosity disentangling quality length regularization 2024 2025 paper`：4 条结果，核验 Park 原页。
- `LongWriter 6000 SFT length control 9B 8B 2025 long writing`：4 条结果，核验论文与作者数据页。
- `LIFT DPO length instruction fine tuning preference optimization 2406.17744`：3 条结果，使用原论文而不是第三方评论。
- `2025 2026 precise length control LLM 7B 8B Hansel MarkerGen CAPEL words`：3 条结果；精确计数方案不作为当前工程建议。
- `POLARIS Guiding Small Models to Write Long Stories 2606.04095`：3 条结果，核验 v2 原页与已有全文。
- `LitBench 2026 length bias creative writing preferences 65.25`：3 条结果，使用原页与已有全文。
- `LIFEBench 2505.16234 10800 length following equal at least at most small models 2025`：3 条结果，核验 arXiv 与 NeurIPS 原页。
- `site:arxiv.org 2026 length control small language model writing word count quality`：3 条结果，仅作新近候选发现，不从摘要外推本项目训练收益。
- `site:arxiv.org/html/2606.04095v2 length reward tolerance 0.72`：1 条原文结果。
- `site:arxiv.org/html/2507.00769v1 symmetric length histogram bias`：1 条原文结果。

以上数量是搜索工具返回条目数，不是数据库总命中数，不作 PRISMA 计数。

技能脚本复核：WSL 下 `search_arxiv.py` 对六个 ID 的查询成功，返回六篇的标题、作者、摘要与版本。`verify_citations.py` 对 `refs.json` 的跨库检查在有界等待中没有返回，已中止；撤稿状态未核验，不将空输出当作通过。Windows 原生脚本的 `fcntl` 导入错误没有通过修改技能或安装软件绕过。

## 核心证据

### LIFT

原页：https://arxiv.org/html/2406.17744v1

本地全文：`../length-control-20260915/text/following.txt`，表 4 与局限。

摘录："This length instruction augmented dataset is used in finetuning a model via Direct Preference Optimization"。

表 4：Llama3-8B-Instruct 的 AlpacaEval-LI 违例率 7.0 → 3.1，MT-Bench-LI 20.0 → 10.8。主要是最大词数约束；不是中文长章节的预测值。

### LongWriter

原页：https://arxiv.org/abs/2408.07055

作者数据页：https://huggingface.co/datasets/zai-org/LongWriter-6k

摘录："6,000 SFT data with ultra-long output ranging from 2k-32k words in length (both English and Chinese)"。

本地全文：`../length-control-20260915/text/2408.07055.txt`。8B/9B 长输出训练；不是逐字符计数或 SparkArc 工具研究。

### LIFEBench

原页：https://arxiv.org/abs/2505.16234

全文：https://arxiv.org/html/2505.16234v2

摘录："models often generate far too short outputs, terminate prematurely, or even refuse the request"。

方法段分别定义 Equal To、At Most、At Least；英文 words、中文 characters。本次只核验摘要与方法段，不引用搜索提取的多列表格数值。

### POLARIS

原页：https://arxiv.org/html/2606.04095v2

本地全文：`../posttraining-strategy-20260924/papers/polaris.txt`，§3.1、长度分层与局限。

摘录："a dominant length penalty often destabilized training"；"Length compliance. POLARIS-9B maintains rubric quality at long target lengths but undershoots the requested length (length ratio 0.72 at 8–12k)."

9B 英文长故事 RL；其结果说明质量与长度分可分离，不保证本项目的配方或预算可复现。

### DPO 长度偏差

原页：https://arxiv.org/abs/2403.19159

本地全文：`../posttraining-strategy-20260924/papers/dpo-length.txt`。

摘录："a small bias in preference towards longer responses"；"the un-regularized DPO model produces answers twice as long on average"。

证据来自摘要、对话等任务；不能把所有文学扩写解释成奖励投机。

### LitBench

原页：https://arxiv.org/html/2507.00769v1

本地全文：`../posttraining-strategy-20260924/papers/litbench.txt`，§3.2、§5.3。

摘录："prune pairs until achieving symmetry with balanced proportions where chosen stories are both shorter and longer"。

原始 chosen 65.25% 更长；作者做长度差分布平衡，不要求逐对等长。该数据是 Reddit 人类偏好代理，不能作为中文 ARC 真值。
