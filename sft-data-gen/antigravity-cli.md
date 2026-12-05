# SparkPen Antigravity CLI 外部文学执行器手册

本手册规定主 Agent 如何把 Google Antigravity CLI（命令 `agy`）当作文学数据合成的外部执行器。它不改变数据 schema、配额、评审标准或 SparkArc 上下文契约；这些内容仍以 [agents.md](agents.md)、[production-guide.md](production-guide.md) 和当前 SparkArc 真相源为准。

## 1. 角色边界

调用关系固定为：

```text
主 Agent（研究与编排；模型见根目录 agent-models.json -> roles.main_agent）
  -> agy CLI（文学执行器；模型与 effort 见 agent-models.json -> roles.literary_agent）
      -> 可选 Antigravity 内部子代理（默认关闭）
  -> 本地确定性装配、data_audit.py、评审与决策
```

主 Agent 必须掌握以下责任：冻结本轮目标、给出完整任务提示、按根目录 [agent-models.json](../agent-models.json) 锁定模型和 effort、控制工作目录与权限、监控运行、读取产物、运行审计并决定接受/退回。`agy` 不负责决定配额、改写 schema、放宽硬门禁或开始训练。

文学执行器的唯一写入范围是：

```text
sft-data-gen/workspace/
```

日志、中间 NDJSON 和 stderr 放在 SparkPen 根目录的 `.tmp/antigravity/`。不得把模型权重、训练输出、凭据、Git 提交或 SparkArc 父项目改动交给 `agy`。

## 2. 已核实的 CLI 事实

官方文档：

- [Antigravity CLI 概览](https://antigravity.google/docs/cli/overview)
- [Headless/print 模式](https://antigravity.google/docs/cli/headless)
- [后台任务与子代理](https://antigravity.google/docs/cli/subagents)
- [自定义子代理规范](https://antigravity.google/docs/subagents)
- [权限](https://antigravity.google/docs/cli/permissions)

本机只读核验（2026-12-05）：

- 可执行文件：`C:\Users\AIDEA\AppData\Local\agy\bin\agy.exe`；版本 `1.4.12`。
- `agy --help` 支持 `-p/--prompt`、`--model`、`--effort low|medium|high|xhigh|max`、`--agent`、`--output-format text|json|stream-json`、`--conversation`、`--continue`、`--json-schema`、`--print-timeout`、`--mode plan|accept-edits|auto`、`--add-dir`，以及 `models`、`agents` 等子命令。
- Headless 模式使用本机缓存凭据；未完成交互认证时应明确失败，不能期待它在无交互命令中等待登录。
- `stream-json` 是 NDJSON 事件流，包含 `init`、`step_update` 和最终 `result`；工具调用、子代理信息、错误和 token 用量可从中观察。

当前新增批次的文学模型 `cli_slug` 与 `effort` 统一定义在仓库根目录 [agent-models.json](../agent-models.json) 的 `roles.literary_agent` 中，不在本手册硬编码具体模型名。可用模型由本机账号、版本和配置决定，因此每次更换模型或切换环境前必须先运行 `agy models`，核验实际返回的精确 slug 后更新 [agent-models.json](../agent-models.json) 单处配置；列表中不存在该 slug 时立即停止并报告，不得猜测或静默降级。历史 3.7/3.8 批次仅按原 manifest 与 `legacy_repro_cli_slugs` 复现。

## 3. 每次运行前的只读核验

PowerShell 中使用单引号包裹含 `!` 的路径，避免历史记录展开或转义问题：

```powershell
$Agy = 'C:\Users\AIDEA\AppData\Local\agy\bin\agy.exe'
$SftRoot = 'D:\Desktop\sparkarc\!spark-pen\sft-data-gen'

& $Agy --version
& $Agy models
& $Agy agents
Test-Path -LiteralPath $SftRoot
Test-Path -LiteralPath (Join-Path $SftRoot 'agents.md')
Test-Path -LiteralPath (Join-Path $SftRoot 'production-guide.md')
```

核验规则：

1. `models` 中找不到 [agent-models.json](../agent-models.json) 中 `roles.literary_agent.cli_slug` 时立即停止并报告，不自动切模型。
2. `agents` 只用于确认当前已发现的主 Agent；没有自定义 Agent 时不要伪造 `--agent sparkpen-literary`。
3. 工作目录、`agents.md`、`production-guide.md` 及根目录 `agent-models.json` 任一不存在时不得生成数据。
4. 不要求或记录主 SparkArc 仓库的 Git 状态；需要协议时读取实际真相源。

## 4. 标准驱动方式

### 4.1 只读侦察回合

第一回合只让 `agy` 阅读当前数据契约、检查工作区和设计本轮最小任务，不允许写入：

```powershell
. (Join-Path $SftRoot 'agent-models.ps1')
$Literary = Resolve-SparkPenLiteraryModel

Push-Location $SftRoot
try {
  & $Agy `
    -p '阅读当前目录的 agents.md 和 production-guide.md。只做只读侦察：总结本轮适用的阶段、输入文件、输出目录、硬门禁和最小试批计划。不要创建、修改或删除任何文件，不要运行模型训练，不要调用网络下载。' `
    --model $Literary.Model `
    --effort $Literary.Effort `
    --mode plan `
    --output-format json `
    --print-timeout 15m
}
finally {
  Pop-Location
}
```

这里的 `$Literary.Model` 与 `$Literary.Effort` 统一来自根目录 [agent-models.json](../agent-models.json) 的 `roles.literary_agent`；实际执行前必须用 `agy models` 核验该 slug。历史 3.7/3.8 运行不由本模板重放。

### 4.2 正式小批量回合

侦察结果无冲突后，再启动一个明确阶段的写入回合。首次只允许项目种子/候选试批，不直接生产 `SFT-200`：

```powershell
. (Join-Path $SftRoot 'agent-models.ps1')
$Literary = Resolve-SparkPenLiteraryModel
$RunId = Get-Date -Format 'yyyyMMdd-HHmmss'
$LogDir = 'D:\Desktop\sparkarc\!spark-pen\.tmp\antigravity'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

Push-Location $SftRoot
try {
  & $Agy `
    -p '使用 sparkpen-literary-author-v2 执行本轮已批准的项目种子试批。你负责文学内容、单个 story_unit 正文及必要工具决策；只写 sft-data-gen/workspace/。输入仅包括项目上下文、commission、oracle、格式/工具协议、事实边界、视角、长度软目标和作品风格档案。允许保留独特修辞、实验叙事和题材表达。agents.md 与 production-guide.md 仅作为协议查阅来源，不要把文学诊断标签变成逐句禁令。不要生成 JSONL 信封，不要填写 actual、validators、judge_votes、保存回执或 provenance，不要修改任何代码、研究文档、Git 文件或父项目。完成后只汇报产物路径。' `
    --model $Literary.Model `
    --effort $Literary.Effort `
    --output-format stream-json `
    --print-timeout 30m `
    2> (Join-Path $LogDir "$RunId.stderr") `
    | Tee-Object -FilePath (Join-Path $LogDir "$RunId.ndjson")
}
finally {
  Pop-Location
}
```

正式批次还必须通过 `run-agy-data-gen.ps1` 使用全新的候选目录；该入口会拒绝复用旧目录，按委任清单推导长度下限，并同时要求 CLI 退出码为 0 且 `result.status=SUCCESS`。实际提示、委任和显式引用会保存到本次运行的 `.tmp/antigravity/<run_id>/references/`，不能把后续装配的 `messages` 当作原始教师请求。

生产提示必须明确“只写 `workspace/`”，但不能把完整 JSONL schema塞进同一个文学创作请求。模型生成与机器装配继续分离：`agy` 负责文学内容和真实工具决策，外部脚本负责记录化、实测计数、回执和审计。

### 4.2.1 真实 Scriptwriter 输入冻结

`run-agy-data-gen.ps1` 在启动 AGY 前调用 `sparkarc_scriptwriter_context.py`，把当前项目复制到临时 `USERDATA_ROOT`，通过真实的 `build_scriptwriter_context()`、`build_scriptwriter_context_pack()` 和 style fallback 生成只读 `scriptwriter_inputs.jsonl`。角色姓名键只在临时投影和输入视图中转换为 SparkArc 的数字 ID；源种子不被改写。

AGY 在输入视图中读取 `workspace/manifests/scriptwriter_inputs.jsonl` 作为本轮作者上下文的权威来源。输入视图不再投影 `seed_context.json`，也不把 Oracle、评审、旧稿、装配结果或报告暴露给 AGY。世界观、角色、大纲、梗概、节拍表仍作为项目事实供核对，但不得据此自行拼接重复的 `full_outline`、`narrative_memory`、`context` 或 `chr_map`。

运行 manifest 同时记录 `working_directory`、`script_directory`、每个回合的 `actual_cwd`、上下文适配器和冻结输入路径。默认最多执行 1 次确定性硬返修；`review_flags` 只供后置复核，不触发返修。该输入视图与快照校验是工作区边界，不等于操作系统级读取隔离证明。

### 4.3 续接与长任务

Headless 默认是无状态单回合。同一项目的种子细化、同一 `story_unit` 的诊断修订或同一工具轨迹的下一步，使用首次侦察返回的 `conversation_id`，通过 `--conversation <id>` 续接，从而避免反复读取长契约并保持项目事实连续。不要依赖 `--continue`：并发或穿插运行时它可能接到错误的“最近会话”。

不同项目、不同 split 或互不相关的样本必须新开会话，防止人物、事实和措辞跨项目泄漏。每个续接提示仍要重申当前阶段、允许写入路径和停止条件，不能只写“继续”。`conversation_id` 记录在运行报告中，但不能写进训练样本的模型上下文。

长任务使用 `--print-timeout` 明确上限。命令在 Codex 侧保持可观察的前台会话，禁止启动脱离控制的后台 `agy` 进程；结束状态必须是 `result.status=SUCCESS`，否则整批暂停。

## 5. 输出监控与接管

### 5.1 上游节点故障与暂停规则

若 `agy` 连续出现类似 `Agent run error`，且在有限重试后仍无法完成初始化或返回结果，优先按“上游拒绝当前代理节点 IP”处理，不把它误判为文学提示或工作区错误。先保留原始 stderr、`stream-json` 和会话 ID，确认工作区没有越界写入；随后可切换 Clash Verge/Mihomo 节点并重试一次。若已更换不同地区节点仍持续失败，或 `agy` 卡住使后续审计/交接无法推进，则暂停本批，向负责人请求协助，不再无限重试、改写提示、切换未批准模型或扩大权限。该暂停属于外部依赖阻塞，已生成的候选和日志必须保留，不能标记为 accepted。

解析 `stream-json` 时至少记录：

- `init.cwd`、实际 `model`、实际 `agent`、`permission_mode`；
- 每个 `tool` 步骤的工具名、参数摘要、结果或错误；
- 是否出现写入工作区外、命令权限软拒绝、网络请求或模型降级；
- 最终 `result.status`、`conversation_id`、输入/输出/思考/cache token；
- 实际新增、修改和删除的文件清单。

任何一项出现以下情况，立即停止，不让模型自行修补：模型 slug 与 [agent-models.json](../agent-models.json) 不符、effort 与配置不符、写入工作区外、调用未授权网络、生成跨越多个 `story_unit`、工具回执伪造、或 `result.status` 非 `SUCCESS`。

`agy` 的自然语言汇报不是验收证据。主 Agent / 执行 Agent 必须随后运行：

```powershell
conda run -n unsloth python .\data_audit.py `
  .\workspace\candidates\<records>.jsonl `
  --commissions .\workspace\manifests\commissions_<批次>.jsonl `
  -o .\workspace\reports\audit_<批次>.jsonl
```

实际命令以当前环境和 [production-guide.md](production-guide.md) 为准；审计失败的记录只能退回或废弃，不能由 `agy` 在原文件上静默覆盖。

## 6. 权限与内部子代理

Headless 默认对当前工作区内的读写较宽松，而命令执行、外部 URL、MCP 和工作区外路径需要权限；无交互时无法获得的权限可能被软拒绝。不要使用 `--dangerously-skip-permissions`，也不要为了让一批数据跑完而配置 `command(*)`、`write_file(*)` 或全网 URL 白名单。

本项目允许在 Antigravity 权限配置中自动批准 `python`、`python.exe`、负责人指定的 Python 绝对路径及其参数，用于运行 `raw_candidate_audit.py` 等已审核脚本。也允许工作区内必要的读取、写入、创建和枚举操作。允许 Python 不代表允许任意任务扩权：提示词必须限定脚本路径与候选目录，外层启动器仍会再次运行同一硬门禁。Git 命令及其间接调用在 `D:\Desktop\sparkarc` 全目录树中一律禁止；启动器还应从子进程 `PATH` 移除 Git 入口。

`--agent` 与 `invoke_subagent` 是两件事：

- `--agent`：为本次 CLI 会话选择一个已发现的主 Agent；它不是“让 Codex 委派文学 Agent”的必要条件。
- `invoke_subagent`：由 Antigravity 主 Agent 在其内部启动并行子代理。默认关闭，因为多个写入者会破坏项目种子、委任清单和 split 的一致性。

只有在任务可明确拆成互不写冲突的部分时，才考虑内部子代理：研究/审计子代理只读，单一生产子代理写入；禁止多个子代理同时写 `workspace/`。需要隔离时优先使用官方支持的隔离 workspace，不要让共享目录产生并行覆盖。

## 7. 推荐的高效循环

每一批按以下固定循环执行，减少无效 token 和返工：

1. Codex 先冻结一个主假设、一个任务族、一个批次上限和成功/失败阈值。
2. `agy` 为当前项目新建会话，只读侦察并复述当前契约；发现冲突就停。
3. 同一项目用明确的 `conversation_id` 续接，生成项目种子、oracle 和单个 story_unit；不接触 JSONL 审计字段。
4. 外部脚本机器装配、重测字数、检查工具轨迹和保存闭合。
5. `data_audit.py` 通过后才进入文学评审；评审不能反过来掩盖硬失败。
6. Codex 按错误桶决定接受、退回、少量修订或停止；不在同一轮同时换提示、换模型、扩配额和改 schema。
7. 只有试批证据满足 `agents.md` 和 `workflows.md` 的阶段门禁，才允许进入下一个数据规模点。

## 8. 交接清单

每次 `agy` 回合结束，运行报告至少包含：

```text
run_id
working_directory
agy_version
model_slug
effort
agent_selection
conversation_id
permission_mode
prompt_summary
allowed_write_root
changed_files
stream_log
result_status
tool_errors
audit_command
audit_result
decision: accept | revise | reject | escalate
```

不要把完整 stream 日志、思考内容、凭据或外部缓存复制进 Git；它们只保留在被 `.gitignore` 忽略的 `.tmp/` 或本地运行目录中。进入 accepted 的训练记录仍必须遵守 `agents.md` 的真实消息、工具和 provenance 结构。
