# B1 执行规格

版本：`sparkpen-b1-batch-v1`，日期：2026-09-14。

> 2026-09-15 二次复核：下述旧 B1 已作为不可变历史包冻结，但训练放行已撤销。
> 当前建立 B1-r2：复用旧包 28 条，补 4 条 4,800 字符样本，重新审计、preflight 和
> 冻结。旧 manifest、旧 hash 和旧产物不得覆盖；新门通过前不得训练。

## 目标与边界

B1 只处理首轮 true merged Q8 dev 暴露的长度/停止稳定性错误桶，包括复读、思考泄漏、重复 `conception`、跨 `story_unit` 和触顶。它不把文学审美改写成机器规则，也不改变模型、LoRA、学习率、模板或评测集。

旧批次包含 24 条新 `harness-native final_only_v1` 样本和 8 条首轮 v2 无旗标协议 replay。
B1-r2 保持总量 32，不把短目标作为训练投入：移出 4 条 1,200 字符行，补入 4 条
4,800 字符行，最终分布为 `1800 x 8`、`2600 x 10`、`3600 x 10`、`4800 x 4`。
1,200 字符样本只进入公开 dev 回归，不进入训练。

这里的四个数字是连续长度条件的采样锚点，不对应 SparkArc 前端的四个档位；前端实际是
`concise/standard/expanded` 三个节奏预设，加可选的具体字符软目标。B1-r2 也不会改成
“只训最长、推理截短”。研究显示长度条件可经 SFT、偏好优化或专门位置标记
改善，但直接截短会破坏自然 EOS、单元完整性和 ARC/工具闭合。B1 以“对条件有响应、
当前单元自然收束”为目标，`+/-30%` 是宽区间审计，不是精确计数要求。完整决定见
`../../research/length-control-decision-20260915.md`。

## 输入来源

1. `sft-data-gen/b1/b1_batch.json`：批次定义、数量、模式和目标分布。
2. `sft-data-gen/b1/*.config.json`：六个显式项目配置；每个配置给出项目 ID、模式、题材和四个目标。
3. `sft-data-gen/prompts/w200_v3_seed.md` 与 `run-agy-seed-gen.ps1`：项目种子生成入口。
4. `sft-data-gen/prompts/b1_length_stop_v1.md`、`literary-author-v3.md` 和 `run-agy-data-gen.ps1`：单委任作者入口与真实 Scriptwriter 输入投影。
5. `sft-data-gen/freeze_w200_v3_commissions.py`：从真实种子大纲冻结 commission 与 machine oracle。
6. 首轮冻结候选 `.tmp/w200-v3-prelaunch-20260913/w200_train_20260912_candidate_v2.jsonl`，以及同目录 `decisions_v2.jsonl`：replay 只能从 `decision=include` 且 `flags=[]` 的原始行中选取。
7. `assemble_w200_v2.py`、`data_audit.py`、`preflight_context_audit.py`：沿用现有真实上下文装配、机器审计和 tokenizer/context 预检。

## 阶段与产物

### 阶段 P0：准备

命令入口为 `sft-data-gen/b1_pipeline.py`。默认模式是 prepare-only：读取配置、验证 6 个项目和 24 条新样本的分布，读取首轮 v2 与 decisions，选择 4 novel + 4 script 的 replay，并输出 `plan.json`。计划中的每条命令包含阶段、参数、工作目录、预期产物和是否会调用外部 AGY。

P0 不启动 AGY、不创建种子、不调用冻结脚本、不训练、不启动 AutoDL。它可以在没有本地模型和 AGY 可执行文件时运行。

### 阶段 P1：种子

`--execute` 后按 6 个 config 顺序逐个执行既有 `run-agy-seed-gen.ps1`。每个项目必须产生 `workspace/seeds/<project_seed_id>/` 的真实 8 文件种子并通过已有 `seed_parser_gate.py`。项目 ID 全新时才允许执行；已有非空种子目录、解析失败、AGY 非零退出或区域阻断均保留证据。批次执行器会收集单项目失败并继续其他项目，不自动改提示或无限重试。

### 阶段 P2：commission/oracle 冻结

每个项目调用既有 `freeze_w200_v3_commissions.py --project-config`。脚本从真实大纲前四个单元解析出 4 条 commission 和 4 条 oracle；不从题材或模式推导目标，不把 oracle 投影给作者。输出写入本次 run 的 `frozen/`，并在批次 manifest 中记录哈希。

### 阶段 P3：逐 commission 创作

每条 commission 都独立调用既有 `run-agy-data-gen.ps1`，必须带 `-CommissionId`、`-SpecializedInputProjection`、`-AuthorEntry v3`、`-LabelRecipe final_only_v1`。每次使用新的候选 run 目录，防止旧文件伪装成新候选；成功后只复制对应的 `.md` 或 `.arc` 到该项目的聚合候选目录。runner 生成的上下文投影、AGY stream、原稿审计和 run manifest 保留在 `.tmp/antigravity/`，不由编排器重建。

P3 的文学作者可以自由写作。机器只检查 runner 自带的真实格式、路径和硬审计；不会按“AI 味”、修辞、句式或个人审美逐篇拦截。AGY `Agent run error` 按 `AGENTS.md` 的有限重试和网络节点规则处理，不能把失败标成成功。

### 阶段 P4：装配与 replay

24 条新候选沿用 `assemble_w200_v2.py`，使用真实冻结 Scriptwriter 输入，生成新 24 条 `sparkpen-sft-2` 记录。replay 行从首轮 v2 candidate JSONL 原样读取，不修改 JSON 字段、不重写正文、不补评审字段；编排器只在外部 source map 中记录原始行号、来源路径、行哈希、ID、模式和目标。

随后写出 32 条组合 JSONL（新 24 条 + replay 8 条）以及组合 commission JSONL。组合 commission 对 replay 只提供审计所需的 ID、family、mode 和原记录的目标，不改变 replay 记录本身。

### 阶段 P5：廉价门

调用既有 `data_audit.py --label-recipe final_only_v1`，再调用既有 `preflight_context_audit.py --label-recipe final_only_v1`。前者必须 32/32 PASS；后者必须确认真实 chat template 下 prompt 全 mask、assistant target 非空、EOS 受监督、无 parser 截断，并使用指定本地 tokenizer。任一失败都不冻结最终 manifest。

### 阶段 P6：冻结

只有 P5 全通过才写入 `sparkpen-b1-freeze-v1.json`，状态固定为 `candidate_frozen_not_accepted`。manifest 记录批次定义、命令计划、所有新候选和 replay 的哈希、组合 JSONL、commission、data audit、context preflight 及其哈希。不会写 `workspace/accepted`，不会宣称文学验收完成，也不会开始训练。

## 失败分支

| 事实 | 处理 |
|---|---|
| 配置、数量、模式、目标分布不符 | P0 立即失败，不调用 AGY |
| replay 源文件缺失、decision 缺失、无旗标行不足 8 条 | P0 立即失败，不猜测或回退到带旗标行 |
| 种子目录已存在且非空、parser gate 失败 | 停止对应阶段，保留证据；不覆盖种子 |
| AGY 连续有限重试仍 `Agent run error` | 保留 stream/capture；按节点规则处理，仍失败则暂停请求负责人 |
| 单条候选硬审计失败 | 现有 runner 按其一次确定性修订协议处理；最终仍失败则本批不冻结 |
| 组合 ID、目标、项目 split 或审计不闭合 | 不进入训练，修复装配/输入后重新生成全新 run |
| tokenizer/context preflight 失败 | 不冻结、不上云；保存报告，确认模型和模板身份后再处理 |

任何失败 run 均不得覆盖成功 run，也不得把 `candidate_not_accepted` 改为 `accepted`。

## 可恢复执行与状态审计

默认执行仍拒绝复用任何已有 `stage-state.json`、种子、候选或阶段产物。一次执行中，
每条命令成功后会立即写入 `stage-state.json`，记录逻辑身份、实际 argv、预期产物、
文件 SHA256/目录树哈希以及可用的 seed/AGY runner manifest。P1/P2/P3 的单项失败会
写入 `failures.json`，依赖它的项目只跳过对应项，其他独立项目继续；存在失败时绝不
进入 P4/P5/P6。

只有明确使用 `--resume -Execute` 才会续跑。续跑会逐项核验 PASS 的 argv、身份、产物
哈希和 runner manifest；任何 PASS 证据被篡改或缺失都会直接阻塞，不会把未知内容当成
成功。失败项和 P4/P5/P6 的重建会使用 `retries/attempt-XXX/` 以及新的种子/候选/
冻结输出路径，绝不覆盖旧目录，也不会把旧文件伪装成新产物：

```powershell
& 'D:\APP\conda\envs\llm\python.exe' .\sft-data-gen\b1_pipeline.py `
  -Execute -Resume -OutputRoot .tmp\b1-20260914
```

`--resume` 必须使用原有 `plan.json` 和同一 replay 源；修改计划或 replay 源后会拒绝续跑。
续跑只复用哈希完全一致的 PASS 项，不能用来绕过文学 Agent 的有限修订规则。

## 执行命令

只看计划：

```powershell
& 'D:\APP\conda\envs\llm\python.exe' .\sft-data-gen\b1_pipeline.py
```

显式执行完整 P1-P6：

```powershell
& 'D:\APP\conda\envs\llm\python.exe' .\sft-data-gen\b1_pipeline.py -Execute -Model 'D:\unsloth-workspace\models\qwopus-v3'
```

默认输出根为 `.tmp/b1-20260914`；正式执行前应使用全新输出根，禁止在未显式 `--Resume`
时复用部分完成的目录。
