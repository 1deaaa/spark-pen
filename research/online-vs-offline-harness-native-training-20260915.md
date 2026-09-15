# SparkPen：Harness-native 在线与离线后训练路线

日期：2026-09-15  
研究角色：Astra  
适用阶段：B1 完成后，B5 匹配后端部署验证前后

## 1. 结论

“在线训练使用真实 harness 数据，离线训练使用模拟数据”抓住了一部分现象，但把两条独立
维度合并了。更准确的分类是：

1. **训练适应性轴**：数据集是否在模型更新过程中冻结。固定数据训练是 offline；当前策略
   在更新间持续产生新 rollout 并回流训练是 online/on-policy。
2. **环境与数据来源轴**：轨迹来自真实生产用户，还是合成任务、仿真环境或隔离 sandbox。

因此，真实生产日志可以冻结后离线训练；模拟环境也可以让当前模型实时 rollout，从而构成
在线训练。今后文档必须写成“离线合成 SFT”“离线真实日志 SFT/DPO”“在线 sandbox RL”
或“在线生产 continual learning”，不要只写含混的“在线/离线”。

SparkPen 当前主方案是**离线、合成、harness-faithful 的 SFT**。它不等于随意模拟：训练
消息复用了 SparkArc 真实的 Scriptwriter context builder、message renderer、协议格式和
项目种子；但目标正文由 AGY 预先生成，32 条数据在训练前冻结，训练中的 SparkPen 没有在
真实 SparkArc 工具循环里探索并根据回执更新。因此它不是 online training，也还不是完整的
harnessed agentic RL。

## 2. 四象限

| | 合成/仿真环境 | 真实生产来源 |
|---|---|---|
| **离线固定数据** | 当前 SparkPen：真实格式投影 + AGY 标签；可复现、便宜，但看不到学生自己会走到的失败状态 | 脱敏并冻结的真实用户任务、工具轨迹和修订结果；分布真实，但有隐私、授权、选择偏差与版本漂移 |
| **在线/当前策略 rollout** | 当前模型在隔离 SparkArc 项目中实时执行，环境回执/解析器/文件状态给奖励；最适合下一步协议与工具学习 | 部署流量直接参与采样和更新；最贴近产品，但安全、隐私、回滚和因果归因成本最高 |

“真实 harness”也要再分两层：只复用 context builder 和格式真相源，属于 harness-faithful；
让部署时同一套 context、工具执行和控制流直接拥有 rollout loop，才符合 Agent Lightning
v1.0 所定义的 harnessed agentic RL。

## 3. 离线方案的价值与边界

### 价值

- 数据一次生成，多次训练复用；split、hash、标签、上下文长度和版权都可在开 GPU 前审计。
- 容易做等 token、等步数、等超参数的消融，适合先证明 ARC、Story Unit 边界、长度条件、
  EOS 和基础写作是否可学。
- 教师可覆盖稀有题材和预设难例，不必等待真实用户自然触发。
- SFT 与 DPO 工具链成熟；对 SparkPen 的 32GB 单卡预算更现实。

### 边界

- 行为克隆只见教师状态。部署时学生的一次小错误会改变后续 context 和工具回执，产生训练
  集里没有的状态；DAgger 论文把这类序列分布偏移作为核心问题。
- 教师可能生成“过于干净”的轨迹，掩盖工具失败、重试、上下文压缩、历史恢复和回执异常。
- 固定数据只能优化数据覆盖范围内的行为；offline RL 还存在对分布外动作错误估值的问题。
- 文学标签中的教师风格偏差会被直接蒸馏。增加数据量不能自动消除套语、解释性写法或事实
  连续性错误。

## 4. 在线方案的价值与边界

### 价值

- 当前模型进入自己会访问的状态，能直接发现“不调用工具、把正文写进 content、错误重试、
  上下文崩坏、跨 Story Unit、触顶复读”等部署型失败。
- 奖励可以读取解析器结果、真实落盘文件、工具回执、StoryMemory 和单元边界；对协议行为
  比纯文本 judge 更可信。
- 失败 rollout 可以自动生成后续课程，WebRL 与 DAgger 都支持“围绕当前策略失败继续采样”
  的价值。
- 训练和部署使用同一 harness 时，能缩小 train-inference discrepancy。2026 年 Agent
  Lightning v1.0 与 LEGO-RL 已把它明确为独立研究方向。

### 边界

- rollout 昂贵且长尾明显；一个长 Story Unit、工具超时或复读会拖慢整批。
- 在线 RL 对奖励质量更敏感。文学质量没有可靠的确定性真值，容易学会字数、格式等代理指标
  而牺牲文本；reward hacking 不能靠增加一个正则解决。
- 原生 harness 会改写历史、压缩 context 或产生动态数量的模型调用。若 trainer 重建的
  token 序列与采样时不同，策略梯度失真；B1 已发生过 `<think>` assistant 前缀信封差异，
  这正是本项目的现实警告。
- 真实生产在线更新还涉及用户授权、PII、恶意提示污染、版本回滚、A/B 因果归因和灾难性
  退化。对当前个人项目不值得首先承担。

## 5. 对 SparkPen 的候选增益路线

现有 B5 与后续扩证据顺序不变。下面是 B5 通过后可小规模比较的候选增益路线，不是当前
工作流的替代品，也不授权立即建设在线 RL：

1. **先闭合 B5**：B1 final adapter 做 BF16 true merge、Q8_0 `--no-lazy`，在本地用与
   baseline/A3 完全相同的 llama.cpp 后端复评 8 条 dev。
2. **按证据决定是否增加真实 harness shadow rollout**：固定模型权重，在隔离的
   SparkArc 项目副本中执行 Scriptwriter 的真实 context、工具和回执链路；记录 exact
   prompt/token、tool call、tool
   result、文件状态、终止原因和 validator 结果。先采集，不在线更新。
3. **把 student-state 难例离线化**：由 AGY 或人工只对当前模型失败状态给出修复动作/正文；
   成功轨迹进入 rejection-sampling SFT，成败对进入 DPO。每批冻结后再训练，形成低适应频率
   的 DAgger-like 循环，而不是实时生产更新。
4. **只在硬奖励任务上试 online sandbox RL**：格式解析、合法工具顺序、真实落盘、当前
   Story Unit 完成、无越界、自然终止、无灾难复读可以进入奖励；通用文学质量暂不作为单一
   scalar reward。若两轮定向 SFT/DPO 仍饱和，再付 online RL 成本。
5. **真实用户数据最后进入**：采用 opt-in、脱敏、授权和版本化冻结，周期性离线回灌；默认
   不让真实用户会话触发即时权重更新。

若后续采用，这一路线实际介于传统纯离线与完全在线之间：每一轮训练内部是 offline，
但下一批数据来自最新模型在真实 harness sandbox 中访问的状态。它保留 SparkPen 当前
工程的可复现性，也
解决固定 AGY 教师数据无法覆盖学生错误分布的问题。

## 6. 当前阶段判断

B1 的数据与 adapter 小试已经达到“值得继续”的门槛：32 条、64 steps、2 epoch，final
adapter 独立重载通过；规范化公开 dev 为 hard pass 8/8、ARC 4/4、自然结束 7/8、长度
命中 6/8、usable 6/8。它证明小数据可明显改变专有协议行为，并给出了长度响应阳性信号。

但小阶段还不能写成“端到端完成”。B1 评测是 Transformers 的 INT8+adapter，A3/baseline
使用 true merged GGUF Q8_0 + llama.cpp。后端和量化路径不一致；唯一 3,600 字符剧本题
还发生严重复读并触顶。准确状态是：

> **adapter 方向验证有条件通过，当前处于 B5 匹配后端部署验证；B5 通过后，首轮小模型
> 可部署验证才算闭环。**

## 7. 可证伪门

- B5 同后端若 strict ARC、usable 或自然结束明显回退，停止扩数据，先处理 merge/Q8/模板
  归因。
- shadow rollout 若没有暴露离线 dev 之外的新错误桶，不建设完整 online RL 基础设施。
- 两批 student-state 修复数据若不优于等量随机离线合成数据，停止 DAgger-like 扩展。
- 硬奖励与盲评文学质量出现负相关时，禁止用该奖励继续 RL。
- 没有精确保存 rollout token 序列和 harness 版本前，不启动 policy-gradient 更新。

## 8. 参考文献与证据范围

- Levine et al. (2020), arXiv:2005.01643：offline RL 的固定数据定义与分布外风险。
- Ross, Gordon, Bagnell (2011), AISTATS：行为克隆的序列分布偏移与数据聚合。
- Pang et al. (2024), NeurIPS：离线合成 LLM rollout 的可行案例。
- Xi et al. (2025), ACL：交互环境、实时反馈和多轮 agent 学习。
- Qi et al. (2025), ICLR：失败驱动的在线课程与 policy drift 风险。
- He et al. (2026), arXiv:2608.17528：harnessed agentic RL 定义、工程难点和代码 agent 实验。
- Du et al. (2026), arXiv:2608.17393：原生 harness 与策略梯度之间的 token、执行及奖励完整性问题。
- ASTRA (2026), arXiv:2601.21558：离线合成 SFT + 在线合成环境 RL 的两阶段实例。
- Kassis et al. (2026), arXiv:2609.00065：本报告采用的可复现学术检索协议来源。

论文与项目原始链接、检索式、摘录和证据等级见
`research/raw/online-vs-offline-harness-native-20260915.md`。
