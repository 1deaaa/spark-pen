# R1 旗舰研究复核决策

最新补充（2026-09-11）：按用户授权转入[W200首轮效果验证数据生产](research/pilot200-production-decision-20260911.md)。当前仅放行执行器修复和16条新v2候选，批末由Astra审阅后再扩；无需先启动AutoDL。历史R1/P2及训练工程证据保留，不等于正式数据放行。

日期：2026-09-10  
研究门：R1  
决策：**限范围通过**

## 1. 决策范围

P1 的协议与真实运行态证据足以支持有限的 P2 工程和数据流程小试，但不足以宣布工具绑定训练数据资格，也不足以进入正式 SFT、DPO/SimPO 或 RL。

允许继续的范围：

- 20–40 条不绑定工具的纯合成专有模式候选；
- 只验证项目种子、commission、oracle、单个 `story_unit`、ARC/小说格式、物理正文计数、长度诊断和文学盲评流程；
- 运行现有确定性 benchmark、selfcheck、数据审计器和不产生正式 accepted 的流程测试；
- 补做 Auto-Write capture 证据工程，但不把补做结果自动计入训练数据。

暂不放行的范围：

- 工具绑定 SFT 样本的正式生产或 accepted 标记；
- 真实 Director/Auto-Write 轨迹进入训练集；
- 200 阶段三臂数据构造、正式 SFT、DPO/SimPO、GRPO/RL；
- 下载新模型、连接 AutoDL 或新增付费资源。

## 2. 对 P1 证据的判断

### 2.1 已满足的条件

1. Director pipeline 有完整的 `prepare_script_creation → create_chapter → create_or_rewrite_script` 顺序。
2. 工具失败后同工具重试可以被真实 capture 表示；多个成功保存仍被拒绝，语义合理。
3. ARC 物理文件正文为 232/220 字符，解析到 1 个场景；小说物理正文为 312/360 字符；两者均在当前窗口内。
4. 保存回执、物理文件和 StoryMemory 均被记录；`written_chars` 可与物理正文重测结果核对。
5. Auto-Write 的 `writeStarted` 与实际落盘工具事件一致；`scene_completed` 作为事后统计处理，符合非流式工具语义。
6. 失败样本、超窗样本、非法扩展名样本和缺失 PreWrite 样本均被保留为负例或回归证据，没有被标记为 accepted。

### 2.2 仍缺少的证据

1. Auto-Write capture 当前记录了调度层 PreWrite 任务包和模型层 `create_chapter → create_or_rewrite_script`，但没有把 PreWrite 凭证作为同一条 assistant/tool 消息闭环呈现。它能证明运行过程，但还不能直接证明训练样本的完整消息协议。
2. capture 的物理文件路径存在跨复测覆盖风险。研究样本必须使用 capture 内嵌的不可变正文快照、唯一 capture ID 和唯一项目/文件身份，不能在事后读取共享路径作为该轮正文。
3. 当前 232/220 和 312/360 只证明协议与长度窗口可达，不证明文学质量、连续多单元能力或训练收益。
4. `±30%`、单元角色分桶和 Auto-Write 的长度采集方式仍需在 P2 小试中观察，不能在 R1 阶段固化为文学奖励。

## 3. 对主仓库改动的审查

### 3.1 保留：必要且与问题直接对应

- `server/agents/scriptwriter_prewrite.py`：明确禁止 `work_name` 携带 `.arc/.md` 扩展名，修复了真实请求中的身份错误。
- `server/agents/tools/scriptwriter.py`：对扩展名、空正文、未闭合/未知 Markup、不可解析 ARC 做保存前拒绝，防止伪成功和污染文件。
- `server/story/text_metrics.py`：统一正文计数、Markup 检查和 ARC/小说文档验证，收口点正确。
- `server/test/director/test_scriptwriter_prewrite.py` 与 `server/test/story_context/test_planned_scene_file_identity.py`：补充了扩展名、元数据空正文、标签失衡和文件身份回归。
- `server/agents/communication.py`：向 runtime tail 传递已解析的工具集合，保持上下文布局和工具规则一致；该修复与真实 capture 的上下文复现需要相符。

### 3.2 保留但限定用途：RuntimeCapture

`server/agents/runtime_capture.py` 以及其接入点是 P1 取证所需的工程能力。它默认关闭，只有显式设置 `SPARKARC_CAPTURE_DIR` 才写盘，符合最小影响原则。它必须继续满足：

- 不改变未开启取证时的业务输出；
- 不把 capture 内容写入普通日志；
- 保留路径约束，禁止通过保存回执读取工作区外文件；
- capture 失败不能改变正文任务的成功/失败语义；
- 生产部署默认不设置取证环境变量，并在文档中提醒 capture 含完整上下文和正文。

### 3.3 当前不要求回退

本次没有发现必须回退的主仓库改动。现有测试在项目 `llm` 环境通过 33 项；benchmark 回归通过 27 项。`unsloth` 环境缺少 `langchain_core` 的一次测试失败是解释器选择错误，不是代码回归。

## 4. 失败重试样本边界

- “失败回执 → 修正 → 成功保存”保留为独立 `recovery_trajectory` 诊断候选，不能与一次成功保存的 canonical success 混合计数。
- 只有失败回执明确、没有产生正文或状态副作用、修正依据来自工具反馈、最终只有一个成功保存时，才可进入后续恢复能力消融候选。
- 历史失败 capture、多个成功保存、共享路径后写入的快照、工具失败原因不明确的重试不得进入正例。
- P2 阶段只记录和审计恢复轨迹，不训练恢复能力。

## 5. P2 执行规定

### 输入

- 当前已通过的 benchmark-v1 renderer、validator、commission schema 和数据合成规范；
- 不绑定工具的纯合成专有模式任务；
- 现有 `D:/APP/conda/envs/llm/python.exe` 后端测试环境和 `D:/APP/conda/envs/unsloth/python.exe` benchmark 环境；
- 不下载模型、不启动训练、不连接 AutoDL。

### 过程

1. 先冻结 20–40 条 commission、oracle、项目种子和项目级 split；target 不得事后改写。
2. 文学 Agent 生成一个 `story_unit` 的正文与必要的设计说明；不得填写 `actual`、`validators`、`judge_votes`、保存回执或 provenance 事实。
3. 装配器从真实 renderer 生成 `system/user/tools`；纯合成专有模式可不绑定真实工具轨迹。
4. 脚本重新计数和审计格式、长度、终止、重复、单元边界、知识边界和字段一致性。
5. 机器通过后再做隐藏身份的文学盲评；硬门禁通过不等于 accepted。

### P2 成功标准

- 20–40 条候选均有冻结 commission 和 oracle；
- 无 target 倒填、actual 虚报、模式混淆、跨项目泄漏或单次多 `story_unit`；
- ARC/小说模式分别通过对应解析和格式门禁；
- 文学评审能够对至少 5%–10% 样本给出非空证据，分歧样本有单独记录；
- 发现系统性总结腔、阴谋化、格式混用、篇幅注水或事实越界时立即停止本批，保留失败证据并提交问题。

### P2 停止条件

- 任一系统性协议错误无法通过一次局部提示修复；
- 两次同类修订仍失败；
- 出现数据泄漏、许可不明、伪造保存回执或共享路径污染；
- 需要修改 SparkArc 主项目生产协议、扩大配额、连接云资源或改变训练路线。

## 6. Auto-Write 证据补齐要求

补证只做工程取证，不产生训练授权。下一份 capture 至少需要：

1. 调度层 PreWrite 凭证的唯一 ID、请求名称、`chapter_name`、`scene_name`、目标和签发时间；
2. 与该凭证关联的模型 assistant 消息、工具调用、工具结果和最终保存回执；
3. 唯一项目名、唯一文件身份和 capture 内嵌的物理正文快照；
4. `write_started`、`scene_completed`、`scene_saved` 与工具结果的可重建顺序；
5. 同一场景最多一个成功保存，失败重试单独标记；
6. 重新运行 `real_audit.py` 后的逐字段报告。

## 7. 下一研究门

- P2 试批、Auto-Write 补证和 B0 人工抽样完成后进入 **R2**。
- R2 决定是否构造 200 阶段三臂和是否执行训练工程资格；不能由 Luna 根据 P2 数量自动晋级。
- 正式 SFT 前仍需独立的 8 条全生命周期训练烟雾测试，以及真实长度、mask、LoRA 覆盖、保存/重载和部署生成证据。
- 费用授权、模型下载和云 GPU 使用仍需用户单独确认；本决策不包含这些授权。
