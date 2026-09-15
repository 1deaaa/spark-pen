# Harness-native 在线/离线后训练检索审计

检索日期：2026-09-15  
检索角色：Astra  
问题：在线/离线是否等同于真实/模拟；SparkPen 当前属于哪一类；下一阶段如何组合。

## 检索式

- `online versus offline post-training for LLM agents and harness-native agent models`
- `LLM agent online reinforcement learning environment rollout 2025 Agent Lightning AgentRL RAGEN`
- `offline agent trajectory fine tuning synthetic tool use data distribution shift DAgger`
- `offline reinforcement learning fixed dataset definition survey Levine Kumar Tucker Fu 2020`
- `arxiv 2608.17528 Agent Lightning v1.0 Towards Harnessed Agentic RL`
- `arxiv 2608.17393 LEGO-RL Harness-Native Reinforcement Learning for Coding Agents`

arXiv API CLI 在本机网络下长时间无响应，已终止该请求；论文元数据改由 arXiv 论文页、
正式会议论文页和作者/机构项目页交叉核验。未把无法核验的搜索摘要写入研究结论。

## 原始来源与关键摘录

### 1. Offline RL 定义与固定数据限制

- Levine et al., *Offline Reinforcement Learning: Tutorial, Review, and Perspectives on Open Problems*：
  https://arxiv.org/abs/2005.01643
- 2025 理论教程的定义摘录：offline RL 在固定的、预先收集的轨迹数据上优化，不再与环境
  交互；主要难点是覆盖不足、分布偏移和函数逼近误差：
  https://arxiv.org/html/2508.07746v1

### 2. 模仿学习的 learner-state 分布偏移

- Ross, Gordon, Bagnell (AISTATS 2011), *A Reduction of Imitation Learning and Structured
  Prediction to No-Regret Online Learning*：
  https://proceedings.mlr.press/v15/ross11a.html
- 关键摘录：序列决策中未来观测依赖之前动作，不满足普通 i.i.d. 假设；DAgger 让学习器
  访问自己的状态并聚合专家动作，针对行为克隆的 covariate shift。

### 3. 离线合成 rollout 可以有效，但不是线上交互

- Pang et al., NeurIPS 2024, *KALM: Knowledgeable Agents by Offline Reinforcement Learning
  from Large Language Model Rollouts*：
  https://proceedings.neurips.cc/paper_files/paper/2024/hash/e4cdb4090e04816422afcbb08d4badcf-Abstract-Conference.html
- 关键事实：从 LLM 的 imaginary rollouts 做 offline RL；机器人操作 1,400 个新目标上成功率
  为 46%，对照为 26%。该结果证明“合成”与“离线 RL”可以共存，但任务域与 SparkPen
  文学写作不同，不能直接外推效果量。

### 4. 交互式环境与实时反馈

- Xi et al., ACL 2025, *AgentGym: Evaluating and Training Large Language Model-based Agents
  across Diverse Environments*：
  https://aclanthology.org/2025.acl-long.1355/
- 关键摘录：AgentGym 支持多轮交互、实时环境反馈、自改进和 RL。它说明 online rollout
  可以发生在可控环境，不要求接入真实用户流量。

- Qi et al., ICLR 2025, *WebRL: Training LLM Web Agents via Self-Evolving Online Curriculum
  Reinforcement Learning*：
  https://proceedings.iclr.cc/paper_files/paper/2025/hash/c66e1fcc9691aae706250638f36f681b-Abstract-Conference.html
- 关键摘录：从失败尝试生成新任务，并用 outcome-supervised reward model 处理稀疏反馈；
  论文同时把 policy distribution drift 列为 online learning 的核心难点。

### 5. 2026 年 harness-native 直接证据

- He et al., *Agent Lightning v1.0: Towards Harnessed Agentic RL*：
  https://arxiv.org/abs/2608.17528
  https://arxiv.org/html/2608.17528v1
- 官方定义摘录：harnessed agentic RL 通过部署时同一个 agent harness 训练；context
  construction、tool execution 和 agent-environment loop 由 harness 而非 trainer 持有。
  这能保留部署期上下文策略、工具协议与执行语义。
- 论文报告：约 6K 训练样本使 Qwen3.5-9B 在 SWE-bench Verified 从 41.8% 提升到
  56.4%；同时明确列出 retokenization、动态样本数、advantage 计算、loss normalization、
  reward-hacking 防护和调度问题。该结果是代码 agent 证据，不代表文学写作也有同等收益。
- Microsoft Research 中文项目说明：
  https://www.microsoft.com/en-us/research/articles/agent-lightning-v1-0-%E5%BC%80%E6%BA%90%EF%BC%9A%E9%9D%A2%E5%90%91%E7%9C%9F%E5%AE%9Eagent-harness%E7%9A%84%E8%BD%BB%E9%87%8F%E7%BA%A7%E5%BC%BA%E5%8C%96%E5%AD%A6%E4%B9%A0%E6%A1%86%E6%9E%B6

- Du et al., *LEGO-RL: Harness-Native Reinforcement Learning for Coding Agents*：
  https://arxiv.org/abs/2608.17393
  https://arxiv.org/html/2608.17393v1
- 关键摘录：保留原生 harness 控制流能减少 train-inference discrepancy；但上下文压缩、
  历史改写会使 trainer 重建的 token 序列不同于 rollout，sandbox 故障、超时、验证器误配
  与 reward hacking 也会污染轨迹和奖励。

### 6. 两阶段合成环境路线

- *ASTRA: Automated Synthesis of agentic Trajectories and Reinforcement Arenas*：
  https://arxiv.org/abs/2601.21558
  https://arxiv.org/html/2601.21558v2
- 关键摘录：先用静态合成轨迹做 SFT warm-start，再在代码可执行、规则可验证的合成环境中
  做 online multi-turn RL。它直接证明“在线”不等于“真实用户”，“合成”不等于“离线”。

## 证据等级

- 高：AISTATS、NeurIPS、ACL、ICLR 正式论文页对定义、方法与实验范围的描述。
- 中：2025--2026 arXiv 技术报告及官方开源项目；新、贴近 harness-native，但尚缺长期复现。
- 低：第三方博客和聚合摘要；仅用于发现候选，不作为结论依据。

## 元数据复核与可复现入口

访问日期：2026-09-15。使用 Semantic Scholar Graph API 的单次 batch lookup 复核
`ARXIV:2005.01643`、`ARXIV:2404.09248`、`DOI:10.18653/v1/2025.acl-long.1355`、
`ARXIV:2608.17528`、`ARXIV:2608.17393`、`ARXIV:2601.21558`；六条均返回匹配标题、
年份和外部 ID。另用 `/paper/search/match` 复核 Ross et al. 与 WebRL 标题；前者返回
arXiv `1011.0686`，后者返回 arXiv `2411.02337`。接口：

- `https://api.semanticscholar.org/graph/v1/paper/batch`
- `https://api.semanticscholar.org/graph/v1/paper/search/match`

`literature-review/scripts/verify_citations.py` 在 Windows 上因 Unix-only `fcntl` 导入失败，
未发出核验请求；这项工具兼容性失败已由以上 API 与论文官方页面的双重核验替代。

检索过程采用了 Scientific Agent Skills 的可复现检索协议：Kassis et al. (2026),
*Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*,
arXiv:2609.00065，https://arxiv.org/abs/2609.00065 。

## 本项目直接证据

- `sft-data-gen/assemble_w200_v2.py` 把来源标为 `synthetic_harness_native`，从冻结的真实
  Scriptwriter 输入和 SparkArc message renderer 构造训练消息，然后追加 AGY 生成标签。
- B1 的 32 条数据在训练前冻结；训练过程没有让当前 SparkPen 策略进入 SparkArc 环境重新
  rollout，也没有依据环境回执即时更新模型。
- 公开 dev 的模型生成只是评测推理。因为结果没有回流为本轮训练更新，它不构成 online
  training。
