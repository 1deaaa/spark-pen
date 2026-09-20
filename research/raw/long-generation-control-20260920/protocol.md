# 长文本终止、重复退化与长度控制研究协议

日期：2026-09-20

## 研究问题

1. SparkPen B10/B11 出现的“无 EOS、触顶、机械循环”和“自然 EOS、严重欠写、语义复述”在论文中分别如何解释？
2. EOS token 加权是否有直接研究支持，其适用任务、作用机制和风险是什么？
3. 长输出 SFT、解码控制、反重复训练与偏好优化分别解决哪一层问题？
4. 当前 `ngram_repeat`、`duplicate_paragraph_ratio` 和 0.30 阈值能否支持研究结论？

## 纳入标准

- 直接研究自回归语言模型的长输出、长度控制、EOS 决策、重复退化或反重复训练；
- 优先 2023-2026 年研究，同时保留奠基性的 nucleus sampling 与 unlikelihood training；
- 方法、实验对象和指标足以与 SparkPen 的 9B SFT/LoRA 场景对照；
- arXiv、ACL Anthology、ICLR/AAAI 等可核验来源。

## 排除标准

- 只研究长输入检索、KV cache 或推理加速而不研究长输出行为；
- 只在扩散模型、多模态模型或摘要压缩上给出无法迁移的结论；
- 二手媒体报道取代原论文；
- 只有宣传性结论，没有可核验方法或实验。

## 当前项目证据边界

- B10 greedy：两个 3,600 字符任务均无 EOS、触顶 12,288 tokens，`ngram_repeat=0.9218/0.8056`，段落重复 `0.9119/0.8574`。
- B11 greedy：EOS×16 后仍无 EOS、触顶，`ngram_repeat=0.7792`，段落重复 `0.8307`。
- B11-D1 sampling：`temperature=0.6/top_p=0.95` 后自然 EOS，但仅 1,497/3,600 字符，`ngram_repeat=0.0063`，段落重复 `0.4444`。
- 这些是单任务/少任务诊断，不能直接外推总体效果；B10-D2 尚未执行。

### 2026-09-20 指标纠偏追加

- 旧 `duplicate_paragraph_ratio` 对整份 ARC 源码计算，重复 `[旁白]` 标签造成结构性误报。
- 修复后 B11-D1 可见正文精确段落重复为 `0.0222`，8-char n-gram 仍为 `0.0063`；旧
  `0.4444` 不再作为正文重复证据。
- B10 两题可见正文段落重复重算约 `0.9157/0.8637`，机械复读结论保持。
- B11-D1 仍因 `1,497/3,600`、相对误差 `58.42%` 而不可用；失败解释改为早停与展开不足。

## 检索记录

- 2026-09-20，Tavily：`long-form text generation repetition degeneration self-reinforcement decoding large language models 2023 2024 2025`
- 2026-09-20，Tavily：`long text generation length control LLM EOS supervision training 2024 2025`
- 2026-09-20，Tavily：`text generation length control EOS token loss weighting`
- 2026-09-20，Tavily：`long-form generation benchmark repetition coherence 2024 2025 LongGenBench`
- 2026-09-20，Tavily：`LongWriter AgentWrite 10000 words long output training data length paper arxiv`

后续用 arXiv/OpenAlex 精确解析候选论文，并读取全文；最终引文必须通过引用核验。

## 检索与核验完成记录

- 纳入 13 篇全文证据，覆盖解码退化、unlikelihood、训练数据重复、长输出 SFT、长生成
  benchmark、精确长度控制、EOS weighting、stepwise DPO、写作评价、写作 RL 与长度波动。
- 2026-09-20 在 WSL 中运行 `verify_citations.py`；结果：`13 verified / 0 mismatched /
  0 not_found / 0 retracted`。Windows 直接运行因工具依赖 Unix `fcntl` 失败，改用同一脚本的
  WSL 环境完成，并非跳过核验。
- 最终综合见 `research/long-generation-repetition-strategy-review-20260920.md`；逐篇全文和
  `notes.md` 位于 `papers/<arxiv-id>/`。
