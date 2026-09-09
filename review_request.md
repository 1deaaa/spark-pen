# R1 旗舰研究复核请求

> 本文件是 P1 真实运行态验收后的研究门交接包。它只请求研究决策，不把执行者的建议当成批准。除非 `review_decision.md` 明确给出范围和停止条件，执行者不得把本文件视为训练或扩产授权。

## 1. 研究门与当前请求

- 研究门：**R1**，对应 SparkPen 阶段 A（协议同步与真实运行态验收之后）。
- 当前阶段：训练前资格阶段；P0、P1 已完成，正式 accepted 数据数为 **0**。
- 需要旗舰研究 Agent 书面决定的事项：
  1. P1 的真实证据是否足以放行 P2 小试，放行到哪些任务族和哪些模态；
  2. 失败工具回执后的同工具重试应如何采集、标记和进入（或不进入）训练数据；
  3. 当前长度门禁和 Auto-Write 采集语义是否足以支持小试，是否需要先补证据；
  4. P2/P3 的最小配额、授权范围、成功阈值和停止条件。
- 这不是要求重新研究 Qwen/Unsloth/量化路线；那些研究材料已存档。本门只审查 P1 证据与后续执行边界。

## 2. 已验证事实

### 2.1 P1 报告

- 最终报告：[benchmark/reports/P1-20260909-final/contract_drift_report.md](benchmark/reports/P1-20260909-final/contract_drift_report.md)
- 机器报告：[benchmark/reports/P1-20260909-final/contract_drift_report.json](benchmark/reports/P1-20260909-final/contract_drift_report.json)
- 总判定：`p1_verdict=PASS`。
- 报告判定依据是物理文件、工具结果、StoryMemory 和生命周期状态，不采用模型自报字数或“已完成”文本替代事实。

### 2.2 Director pipeline 真实 capture

- 文件：[.tmp/posttraining-resume-20260909/captures-recheck/2026-09-09T142254.837644+0000-59569c226cd24d819c6d4cc3dc658eca.json](../.tmp/posttraining-resume-20260909/captures-recheck/2026-09-09T142254.837644+0000-59569c226cd24d819c6d4cc3dc658eca.json)
- 用户：隔离账号 `sft`，实际用户 ID `1017`；项目：`p1_scriptwriter_recheck_20260909`。
- 模态：`chat_stream` / `pipeline`，`skip_tool_confirmation=true`。
- 工具轨迹：
  1. `prepare_script_creation`：成功，返回 PreWrite 交接包；
  2. `create_chapter`：成功，创建 story_group 物理文件夹；
  3. `create_or_rewrite_script`：失败，正文含被禁止的 Markup（工具返回可执行错误）；
  4. `create_or_rewrite_script`：同工具重试成功，返回 `status=saved`。
- capture 审计：`PASS`。工具名称、参数语义、初始 `system/user` 布局、工具结果关联、物理文件快照和 StoryMemory 均被记录。
- 失败回执没有产生第二个成功保存；审计器允许“失败回执 -> 同工具重试”，但拒绝两个成功变更动作。
- capture 内嵌的第一次成功保存正文快照与工具回执独立保留；后续 Auto-Write 复测使用了同一测试项目/路径，因此研究数据必须以 capture 内嵌快照和唯一样本 ID 为准，不能事后读取共享路径冒充该轮正文。

### 2.3 Auto-Write 真实 capture 与生命周期

- capture 文件：[.tmp/posttraining-resume-20260909/captures-recheck/2026-09-09T151511.395931+0000-c7f14be531ac407ebdf86cf8ff315571.json](../.tmp/posttraining-resume-20260909/captures-recheck/2026-09-09T151511.395931+0000-c7f14be531ac407ebdf86cf8ff315571.json)
- 生命周期 SSE：`.tmp/posttraining-resume-20260909/auto-write-recheck-arc-3.sse`。
- 最终状态：`auto_write_state.json` 的 `writeStarted=true`，状态为 `chapter_paused`，阶段为 `writing`，阶段工具为 `create_or_rewrite_script`。
- SSE 事件顺序：`started -> chapter_start -> prewrite -> model_request_started -> model_request_succeeded -> prewrite_tool -> tool_succeeded -> prewrite_tool -> tool_succeeded -> writing_scene -> scene_completed -> scene_saved -> chapter_saved -> paused`。
- capture 中的模型工具轨迹为：`create_chapter -> create_or_rewrite_script`；PreWrite 作为 Auto-Write 调度层事件和任务包被记录，不是 capture 中再次调用的普通工具。该差异需要 R1 明确是否足以支持“完整工具绑定样本”，还是必须补一份能把 PreWrite 凭证与 assistant/tool 消息一一闭合的 capture。
- capture 审计：`PASS`；保存回执、物理正文和 StoryMemory 快照存在。

### 2.4 物理保存文件的重新计数

最终报告重新读取文件并调用 SparkArc 的正文计数函数：

| 载体 | 文件正文字符 | 目标 | 相对偏差 | 结构结果 | 判定 |
|---|---:|---:|---:|---|---|
| ARC 剧本 | 232 | 220 | 5.45% | ARC 解析到 1 个场景 | PASS |
| 小说 Markdown | 312 | 360 | 13.33% | 正文非空 | PASS |

- `written_chars` 与最终保存文件的正文重新计数一致。
- ARC 文件通过未知/失衡 Markup、`<conception>` 唯一性、说话人白名单和非空解析检查。
- 小说文件通过正文非空和长度窗口检查；没有把 ARC 节点误套到小说模式。
- 这些是协议与确定性事实，不是文学质量通过证明。

### 2.5 历史失败证据（全部不进入 accepted）

- `.tmp/posttraining-resume-20260909/captures-recheck/2026-09-09T144023.782079+0000-c2150d12ca1046019c8bae903d42877b.json`：缺失匹配的 PreWrite，未保存；保留作失败回归。
- `.tmp/posttraining-resume-20260909/captures-recheck/2026-09-09T150702.177112+0000-f59774461e0246b5b4001f1794d48e90.json`：一次保存达到 `324/220`，超过当前长度窗口；不能因工具返回 `saved` 就接受。
- 更早的真实请求曾出现：`work_name` 带 `.arc` 扩展名被工具拒绝、ARC 标记与正文同一行导致解析为空、`</div>`/重复 `</conception>` 污染、`writeStarted` 与落盘事件不一致。这些问题已作为修复前失败证据保留，不能改写成成功样本。

## 3. 本轮已完成的工程修复

- `server/agents/scriptwriter_prewrite.py`：Auto-Write 提示明确 `work_name` 不得带 `.arc/.md` 扩展名。
- `server/agents/tools/scriptwriter.py`：带扩展名的 `work_name` 返回明确可执行错误。
- `!spark-pen/benchmark/sparkbench/real_audit.py`：允许明确失败回执后的同工具重试；多个成功保存仍拒收。
- `!spark-pen/benchmark/tests/test_real_audit.py`：覆盖失败重试通过、多个成功保存拒收。
- 同步文档：`HANDOFF.md`、`benchmark/README.md`、`execution-plan.md`、`.tmp/posttraining-resume-20260909/status.md`。

## 4. 回归与运行命令

环境解释器：`D:/APP/conda/envs/unsloth/python.exe`，Python 3.12.13。

已验证：

```powershell
& 'D:/APP/conda/envs/unsloth/python.exe' -m pytest !spark-pen/benchmark/tests -q
# 27 passed

# 本轮 Scriptwriter / 场景身份定向回归
# 33 passed
```

P1 报告生成命令（证据路径已在报告中固定；不需要重新请求模型）：

```powershell
& 'D:/APP/conda/envs/unsloth/python.exe' -m sparkbench.real_audit `
  --progress '.tmp/posttraining-resume-20260909/auto-write-recheck-arc-3.sse' `
  --state 'server/_userdata/uid_1017/projects/p1_scriptwriter_recheck_20260909/auto_write_state.json' `
  --arc 'server/_userdata/uid_1017/projects/p1_scriptwriter_recheck_20260909/stories/一 · 最后一户/1-1 干净闭环门铃.__spark__chap=001.scene=001.order=001001.arc' `
  --novel 'server/_userdata/uid_1017/projects/p1_novel_probe_20260909/stories/一 · 旧屋/1-1 收音机.__spark__chap=001.scene=001.order=001001.md' `
  --capture-dir '.tmp/posttraining-resume-20260909/captures-recheck' `
  -o '!spark-pen/benchmark/reports/P1-20260909-final/contract_drift_report.md'
```

## 5. 当前比较基线与实验边界

- 基座：`Jackrong/Qwopus3.5-9B-v3`；未训练 Qwopus 是原版基线，不写成官方 Qwen。
- 部署对照：现有 GGUF `Q8_0`；本地 8080 服务当前只是可复现的推理服务，不等于训练已开始。
- 一次 completion 只对应一个 `story_unit`；项目规模（短/中/长）不能替代当前单元目标。
- 当前正式 accepted：0；SFT、DPO/SimPO、RL：均未开始。
- 目标长度来自冻结 commission；实际长度必须由物理保存文件和 `server.story.text_metrics.count_story_body_chars` 重测。
- 文学质量仍需隐藏身份的异源盲评；P1 只证明协议、落盘和确定性门禁。

## 6. 需要 R1 明确的决策问题

### Q1：P1 是否足以放行 P2 小试？

请在以下范围中选定一种，并写明允许的任务族、模态、最大条数和停止条件：

- **分层放行 A**：只允许 20–40 条不绑定工具的纯合成专有模式候选；工具绑定、真实 Director/Auto-Write 轨迹继续冻结，直到补齐 Auto-Write 的 PreWrite 消息闭环。
- **分层放行 B**：允许 20–40 条纯合成专有模式，并允许 8–12 条真实工具轨迹试批；每条必须携带完整 capture、保存文件快照、StoryMemory 和失败/重试标记。
- **补证据后放行 C**：P1 的 Director 证据通过，但 Auto-Write capture 语义尚不足；先补一轮只读/不扩产的 Auto-Write capture，再决定 P2。

无论选择哪一项，P2 不等于正式 accepted 扩产，也不等于训练授权。

### Q2：失败回执后的同工具重试如何进入数据？

请明确以下边界：

1. 是否保留完整的“失败回执 -> 修正 -> 成功保存”作为 `recovery_trajectory` 诊断/训练候选；
2. 若保留，是否从 canonical success 子集剔除，是否单独计数，是否要求失败为无副作用且错误可由工具反馈直接修复；
3. 是否禁止把历史失败 capture、多个成功保存或共享路径后写入的快照纳入正例；
4. 是否允许在正式 SFT 前只做小规模错误恢复消融，而不改变主线配额。

待 Astra 判断：失败回执后的同工具重试是否作为独立的恢复能力候选；它是否必须与“首轮一次成功保存”分开计数；错误不可修复、已产生副作用或事实/正文已落盘后再重试的轨迹应如何处理。

### Q3：长度门禁和 Auto-Write 采集语义是否合理？

请确认：

- 当前 `±30%` 是小试硬门还是仅诊断窗口；是否按 `story_unit` 角色/目标档位分桶；
- 是否继续把 232/220、312/360 作为通过例，而把 324/220 作为拒收例；
- Auto-Write 的 `PREWRITE_MAX_REQUESTS=4` 仍解释为调研请求上限，不能解释为正文分段数；
- `write_started` 只由落盘工具事件触发，`scene_completed` 只做事后统计，不恢复逐字正文流；
- 需要补哪些字段，才能把调度层 PreWrite 凭证与模型消息、工具结果和最终保存闭合为一条可训练轨迹。

待 Astra 判断：长度是否继续以保存文件实测为唯一事实来源；`±30%` 是小试硬门还是诊断窗口；超窗样本是否只保留为失败诊断而不修改 commission。

### Q4：P2/P3 的最小授权范围

请冻结以下值或给出替代值：

- 纯合成专有模式候选：20–40 条；
- 许可/真人反向上下文流程试批：8–12 条，独立于正式 HV/HG 计数；
- 工具绑定真实轨迹：是否允许，若允许上限多少；
- 8 条非正式训练生命周期烟雾样本是否可以在 P2 后、正式 SFT 前执行；
- 是否允许使用现有本地 8080 和当前 Windows 环境，是否禁止连接 AutoDL、下载新模型和付费请求；
- 每批的硬审计、文学盲评、数据泄漏/许可审计和失败停止条件。

## 7. 候选执行分支（最多三项，不排序）

以下分支仅列出待 Astra 选择的不同范围，Luna 不对其排序或推荐。

### 分支 A：纯合成专有模式先行

- 先做 20–40 条纯合成、不绑定工具的专有模式样本；只验证项目种子、commission、oracle、单 `story_unit`、ARC/小说格式、实测长度和文学盲评流程。
- 同时补 1–2 条 Auto-Write 只读/受控 capture，专门闭合 PreWrite 凭证，不扩产。

### 分支 B：加入受限工具轨迹

- 在分支 A 基础上最多增加 8–12 条工具绑定轨迹；每条必须有真实或明确标注的沙箱回执、唯一保存、物理文件快照和 StoryMemory。
- 失败重试轨迹单独标记 `recovery_trajectory`，不混入 canonical success 指标。

### 分支 C：补齐证据后再生产

- 暂停所有候选生成，只补 Auto-Write 完整消息/工具/PreWrite 闭环、capture 不可变快照和跨入口一致性证据。

待 Astra 判断：选择哪个分支、是否需要修改条数或字段，以及每个分支对应的成功阈值和停止条件。

## 8. 当前禁止范围

在 `review_decision.md` 通过且用户明确授权前，执行者不得：

- 生成或标记正式 accepted 工具绑定数据；
- 扩大到 1,200 条、构造 S200/HV200/HG200 或启动正式 SFT；
- 启动 DPO/SimPO、GRPO/RL 或设计新的自动奖励门禁；
- 下载新模型、连接 AutoDL、产生新的付费 API/GPU 费用；
- 修改 SparkArc 主项目生产协议或提示词来迁就数据；
- 把历史失败 capture、模型自报长度、共享路径当前内容或单个漂亮样例当作成功事实；
- 使用 Git 命令或把权重、数据、日志、密钥写入正式源码目录。

## 9. 等待 R1 时仍可做的独立工作

- 整理文档、样本索引和失败证据，不改变样本语义；
- 运行现有 benchmark 单元测试和 `selfcheck`；
- 完成 B0 六份人工文学抽样的准备或记录（不能由脚本冒充人工文学结论）；
- 检查数据审计器对既有 fixture 的确定性行为；
- 准备 P2 委任模板和审计命令，但不批量生成、不写 accepted。

## 10. 旗舰输出格式

请在 `!spark-pen/review_decision.md` 写明：

1. `通过`、`限范围通过`、`补证据` 或 `否决`；
2. 对 Q1–Q4 的逐项决定及证据依据；
3. 批准的任务族、模态、条数、数据字段和预算；
4. 失败重试样本的标签、计数和 canonical/diagnostic 边界；
5. 长度门禁、Auto-Write capture 补证据要求和人工盲评要求；
6. P2/P3 的逐步执行命令、成功阈值、停止条件和回退版本；
7. 下一次旗舰介入点（R2 或补证据复审）；
8. 明确写出费用授权仍需用户单独确认，不把研究通过当成用户费用批准。
