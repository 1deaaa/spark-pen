# SparkPen 子 Agent 执行工作流

> **2026-10-19 最新终态：**原版/B1/C-SFT56的v2各16次已完成并核验。F32 LoRA
> 主比较中，自然EOS为10/11/4，格式为6/13/14，重复警戒为10/7/13；新候选不晋级。
> C-SFT56真合并Q8的两道方向哨兵也均循环触顶。全部本轮GPU进程已停止，AutoDL未启动。
> 下一入口为`autodl/README.context-sft-followup.zh-CN.md`：优先无卡模式取回已要求保存的
> step-32及完整训练报告，本地只做一次有界检查；不重训、不扩产、不自动DPO/RL。
> 远端检查点仍须重连核实。证据与限制见`reports/csft56-local-matched-20261019.md`。

> **2026-10-18 当前执行入口：**C-SFT56已冻结，生产全部终止。本地prelaunch为READY，
> 新24稿+原样32回放，最长16220 tokens，各项确定性门56/56。history整组预算隔离，
> fantasy整组上游来源安全隔离，不凑64、扩窗或改稿。下一步需要负责人开启32GB AutoDL，
> 按`autodl/README.context-sft.zh-CN.md`执行56步一轮、checkpoint32及既有INT8 LoRA配方。
> 真实前文末窗最多1024 tokens，原文与来源保留；B1字节和策略不变。训练后同步校验关机，
> 本地同后端v2比较；原版/B1 v2可与训练并行，不复用v1旧分。不得恢复下方历史旧任务。
> 语义由主Agent审阅，机器处理确定性事实；不把模拟器saved当生产成功或让执行者压制文风。

> **2026-10-17 终态覆盖：**前缀筛选及补测均已完成，32次新生成已同步校验并关机；
> 不重跑下方旧入口。当前本地协议一致性设计，结果与限制见
> `reports/prefix-four-cell-result-20261017.md` 和 `execution-plan.md` 顶部。
> 下次付费任务必须将阻塞等待、证据同步校验、关机串为一条执行链，防止只等待后
> 对话未及时恢复而空闲计费；本次不再开启新的GPU任务。

## 0.0.1 2026-10-07 当前执行包：B1 推理前缀边界

主 Agent 已完成本地 tokenizer、模板、监督 mask、冻结题面和原评测指纹核验。执行者只
运行 `autodl/README.b1-prefix-boundary.zh-CN.md`，不自行改题、换模型、改解码、重训、
扩产、读 blind 或转换。正常日志不需回报；只在终态、输入/环境漂移、非零退出、OOM 或
无法同步时解除阻塞。终态先同步校验，再执行本次授权的关机。

`train-empty-think` 是真实输入前缀模式，不是模型生成的 think，也不是后处理补标签。
输出中若再次出现 think、第二个 conception、漏标题、跨单元或重复，全部原样交给既有
validator；不得删段或补写后再评分。该运行只能选择推理模式，不能覆盖原 B1 结果。

> 版本：2026-09-14 results-first-v1。本文供受委派的子 Agent 操作；没有委派时，主 Agent 也可照此执行，但仍承担阶段决策责任。角色定义见 `AGENTS.md` §0。
> 当前决策以 `execution-plan.md` 为准；本文不授权扩大数据、触碰 blind、启动 DPO/RL、
> 迁移 27B 或购买新资源。

## 0. 执行原则

**2026-10-06 补集终态：**16次新增生成完成、同步校验并关机，完整公开回归已形成。
当前改为本地协议稳定性设计；不得执行下方已完成补集入口或旧矩阵。
B1 有机器维度收益但 ARC 3/8，产品门仍失败；不自动新训/扩产/偏好优化/转换。
最新结果见 `reports/public-dev-b1-matched-result-20261006.md`。

**2026-10-06 唯一新运行入口：**本地标题监督审计与补集准备完成，下一次开机执行
`autodl/README.public-dev-remaining.zh-CN.md` 的 16 次新增 BF16 生成。旧四题复用，
不跑 B10/探针/旧 M1、不训练、不转换、不读 blind。终态同步关机后本地合并八题评分。
本轮不能修复原题漏标题，不能仅据补集全过放行完整产品门。下方旧“当前”入口均为历史。

**2026-10-04 最新终态：**双精度探针与 24 次 BF16 匹配矩阵均完成，不重跑下方待运行
操作。恢复 B1 候选；先本地准备完整公开 dev 与最终 Q8 部署验收。当前不训练、不扩产、
不进入偏好优化。具体证据见 `reports/m1-bf16-matched-result-20261004.md`。

### 当前监控方式（2026-10-04）

**当前最高优先级：**HF 四题首组超时后，先执行
`autodl/README.hf-throughput-probe.zh-CN.md` 的有限吞吐探针，再决定矩阵的执行精度与
可行预算。不可直接启动下方 24 次慢速矩阵或旧转换脚本。探针不进入文学质量统计。

用户已改为阻塞命令轮询，不委派监控子 Agent。每 5 秒检查受管进程和终态文件，正常
状态静默；完成或明确故障解除阻塞。不要把工具返回会话 ID 当作任务完成，不重新启动
同一任务。阶段结束先同步/校验原始结果，再按授权关机；若会话或连接断开，先核查远端
进程与产物再续接。没有终态的长生成仅因日志安静不能当卡死。

当前用户授权覆盖旧部署矩阵：不扩盘、不执行 B1/B10 合并转换；先在云端现有 HF INT8
环境跑公开四题 × 基座/B1/B10 × seeds 3407/3408，共 24 次，逐题重置配对 seed、
batch 1、65,536 上下文、12,288 completion，同解码；不增加重复哨兵。结果不足时才
决定是否补 seed；本地 16 次 GGUF 基座结果不可直接与 HF 候选相减。最终候选确定后
才单独做其 Q8 部署验收。旧四 seed Q8 矩阵与转换操作单保留为后置方案，不自动执行。

### 0.0 当前入口（2026-10-03，覆盖全部历史编排）

先按 `execution-plan.md` §0 实现 M0，再准备 M1；当前不是 B10 单题反事实，也不是新训练。
详细证据、逐项核验和分支见
[测量效度与路线复核](research/measurement-and-route-review-20261003.md)。

```text
M0 本地 CPU 测量修复
  -> 逐题稳定派生 seed，不依赖模型/题目顺序
  -> 显式有效解码、输入身份、EOS/触顶/循环中止/错误记账
本地核验真正的 B1/B10 部署路径
  -> finite + 映射/覆盖 + 载入；正式证据优先 true merge/Q8
M1 公开四题 × 三模型 × 四 repeat seeds = 48 次
  -> 基座/B1 32 次；B10 16 次
  -> 质量失败继续其余样本，基础设施失败才停
主 Agent 只在终态判断
  -> 必要的两模型/相关题补到八 seed
  -> 选择 B1/B10、测试部署解码或停止该配方
```

本地 adapter 已有，不能因普通搜索遗漏 Git 忽略目录就申请下载：

- B1：`artifacts/b1-20260915-unattended/output/sft/checkpoints/adapter/`；
- B10：`artifacts/b10-stop-anchor-112-20260916-official/sft/checkpoints/adapter/`。

身份按权重哈希与训练清单确认，不按目录名猜测。独立 LoRA GGUF 不自动等价于 true merge；
部署路径失败必须记为部署问题，不能用 A3 替换 B1。必要的付费转换须按当前授权申请，
不在云上默认执行全部 HF INT8 矩阵。

主 Agent 已批准的是研究路线；M0 工程与新多 seed 评测尚未执行。执行时需新增显式入口/
配置并做相应测试，不能把历史 runner 的进程 seed、默认解码或单题早停原样用于 M1。
本轮正文评测不覆盖真实工具闭环，输出中填 `NOT_MEASURED`。

`autodl/run_b10_anchor_counterfactual_once.sh` 保留但不进入当前主线。旧反事实数据不删除，
新训练、AGY 扩产、blind、DPO/RL 和模型尺寸迁移继续暂停。

### 篇幅与质量判读（2026-10-03，适用于当前及后续流程）

按 `AGENTS.md` §7 与[研究复核](research/length-quality-tradeoff-review-20261003.md)执行：

- 字符数、Hit@30%、过短/过长与终态照冻结配置如实记录，不改 target、窗口或旧分数。
- 仅超软目标、修辞丰富或偏好对长度比超出 `[0.85, 1.18]`，不能自动删稿、压缩、重写或判整体失败。正文保留，偏差与待复核项单列；有明确上限时仍报告上限违例。
- 主 Agent 根据原文判断有效展开/压缩；子 Agent 不代签文学收益。质量与长度一升一降时提交混合结果，不强行归成全胜/全败。
- 循环、触顶、格式失败、跨单元和冻结验收失败继续保留；不得用“有效扩写”覆盖。数据审计拒收仍不得进入 accepted，只可保留待复核，不切换审计选项绕门。
- 后续偏好对按近等长质量、有效展开/压缩、长度遵循分别登记；当前不生产偏好数据、不新增逐篇审核，也不解锁 DPO/RL。

### 0.0.1 历史入口（2026-09-16，仅供追溯）

当前执行 `B10`，不是下方历史 A1/B1 流程：

```text
112 条冻结门
  -> AutoDL 训练 112 steps / 1 epoch
  -> final adapter 独立重载
  -> HF INT8 三题串行哨兵
       ├─ 历史同型循环/跨单元/格式失败 -> 淘汰并关机
       └─ 三题通过 -> 完整 8 题 -> 候选过门后才 true merge/Q8
```

训练入口：`autodl/run_b10_stop_anchor_112_once.sh`。评测入口：
`autodl/run_b10_hf_sentinels_once.sh`。两者默认 dry-run；执行者必须使用全新输出目录。
训练 runner 不自动评测或关机，编排者必须在训练验收后接三题门，并在本轮终态执行关机。
禁止云端重跑 baseline、读取 blind、使用 batch>1 晋级、直接扩完整 8 题、merge/Q8、DPO/RL
或 27B。B10 的阈值与解释边界见 `research/b10-stop-anchor-rescue-design-20260916.md`。

### 0.1 目标

用最短、可审计的实验得到会改变下一步的证据。当前顺序固定为：

```text
本地 HF 两题哨兵
  ├─ 失败 -> 第二轮单错误桶小 SFT
  └─ 通过 -> 云端 BF16 merge + 直接 Q8_0
                 └─ 本地 Q8 两题
                       ├─ 失败 -> 修部署链
                       └─ 通过 -> 完整 8 题 dev -> 第一价值门
```

### 0.2 什么时候必须停止

以下情况会使结果失效、产生不可逆风险或扩大费用，必须停止当前节点并保留证据：

- train/dev/blind 泄漏，或读取了当前未授权的 blind；
- 模型、adapter、任务、模板或配置身份与冻结记录不一致；
- prompt mask/EOS 错、有效 label 为零、完整序列静默截断；
- NaN/Inf、OOM、梯度/权重异常、adapter 无法独立重载；
- merged 仍含量化配置或 INT8/UINT8 tensor；
- 真实 parser/工具/保存回执显示伪成功；
- 需要新付费资源、扩大配额、改变研究变量或进入未授权阶段；
- AGY 同因失败有限重试后仍被上游/地区阻断。

### 0.3 什么时候不能停整条流程

以下问题记录在当前 run 的 `notes` 或 backlog 后继续独立工作：

- 单篇轻微措辞、节奏或审美争议；
- 一个独立样本格式/事实失败且可以隔离；
- 可选加速依赖安装失败，但已验证路径仍可运行；
- 不影响当前归因的文档、统计或展示缺口；
- 论文后期才需要的三种子、完整人评、语义校准或 2x2 尚未完成。

同一硬错误跨多个样本重复，或随机抽样显示系统性质量崩坏时，才停止对应批次修一个根因。

### 0.4 角色边界

- 子 Agent 执行委派范围内的确定性命令、全量硬门、证据整理和已冻结分支。
- AGY 负责项目种子和文学正文。子 Agent 不拟情节，不按个人审美重写。
- 主 Agent 负责阶段放行、实验设计、分层文学抽样和重要归因。
- 子 Agent 只记录事实、风险和待决问题，不替主 Agent 写研究结论。

## 1. 新会话启动

依次读取：

1. `AGENTS.md`；
2. `HANDOFF.md` 顶部最新状态；
3. `execution-plan.md`；
4. 本轮直接涉及的脚本、报告和输入 manifest。

不要默认通读全部历史研究或 600 行以上旧交接。只有当前任务涉及研究结论、数据格式或
SparkArc 协议时，再读取对应研究文件或主项目真相源。

启动后先写内部五项：当前节点、输入身份、允许动作、停止条件、预期产物。用户任务已经
明确时不要长篇复述或等待确认。

## 2. 通用低成本门

### 2.1 Python 环境

Windows 后训练环境固定使用：

```text
D:\APP\conda\envs\unsloth\python.exe
```

不要使用全局 `python` 猜环境。Linux/AutoDL 使用镜像中的实际解释器，并把
`sys.executable` 和包版本写入 run。

### 2.2 每个 run 的不可变输入

运行前记录：

- 模型目录和 `config.json`/权重索引身份；
- adapter tree hash；
- train/eval/commission/manifest hash；
- chat template、label recipe、max sequence、max new tokens；
- LoRA、优化器、seed、batch、gradient checkpointing；
- GPU、驱动、Torch、Transformers、Unsloth、PEFT、BitsAndBytes；
- 输出目录必须是新的，失败 run 不覆盖。

### 2.3 廉价回归

在 SparkPen 根目录运行：

```powershell
& 'D:\APP\conda\envs\unsloth\python.exe' -m pytest benchmark\tests -q
& 'D:\APP\conda\envs\unsloth\python.exe' -m compileall `
  benchmark\independent_eval sft-data-gen autodl
```

只改 Markdown 时不必重跑 GPU 或完整测试；改训练、评测、导出或门禁逻辑时运行相关
分区。测试失败先判断是代码回归还是缺少非本任务依赖，不能把环境缺包写成 PASS。

## 3. A1：本地 HF adapter 两题诊断

### 3.1 目的和输入

本节点只检查 final adapter 是否已在 HF 路径出现循环/终止故障，不判断完整文学质量。

默认输入：

```text
model   = D:\unsloth-workspace\models\qwopus-v3
adapter = D:\unsloth-workspace\runs\autodl-20260914-train-only-b1\adapter-final
dev     = benchmark\tasks\independent_eval_v1\dev.jsonl
```

已知坏题为 `dev_real_07_l1800`，先给 3,072 token；正对照为
`dev_real_01_l1200`，后给 3,072 token。两次评测都使用 65,536 总窗口、greedy、seed
3407、BitsAndBytes INT8 基座 + BF16 compute。

### 3.2 执行

先检查计划：

```powershell
& .\benchmark\independent_eval\diagnose_hf_adapter.ps1
```

确认 GPU 有足够空闲显存后执行：

```powershell
& .\benchmark\independent_eval\diagnose_hf_adapter.ps1 -Execute
```

需要覆盖路径时显式传参，不修改脚本默认值：

```powershell
& .\benchmark\independent_eval\diagnose_hf_adapter.ps1 -Execute `
  -Model 'D:\unsloth-workspace\models\qwopus-v3' `
  -Adapter 'D:\unsloth-workspace\runs\autodl-20260914-train-only-b1\adapter-final' `
  -OutputRoot 'D:\unsloth-workspace\runs\adapter-diagnostic-manual'
```

### 3.3 判定

脚本先运行循环题。只有 `generation_limit_hit=false` 且 `eos_token_found=true` 才加载模型
跑正对照。决定文件状态：

| 状态 | 含义 | 动作 |
|---|---|---|
| `STOP_TRAINING_PATH_REPRODUCED` | 循环题在 HF adapter 已失败 | 不开云，交 B1 |
| `STOP_POSITIVE_CONTROL_FAILED` | 循环题过、正对照失败 | 不开云，交 B1 |
| `STOP_AMBIGUOUS_TERMINATION` | 未触顶但无 EOS | 不授权云端，先查停止语义 |
| `PROCEED_CLOUD_MERGE` | 两题都自然 EOS | 才进入 A2 |

3,072 token 是本轮故障哨兵预算，不是产品正式长度上限。2026-09-14 的 1,024-token
首跑在正文中段触顶，而同题 baseline 自然完成需要 1,904 token，已判定为预算不足的
无效归因证据。不可恢复该上限，也不可用哨兵输出宣称文学胜负。

## 4. A2：云端 BF16 merge 与直接 Q8_0

### 4.1 开机前清单

必须已经具备：

- A1 的 `02-positive-control-decision.json`；
- 云端相同 Qwopus v3 HF checkpoint；
- 云端相同 final adapter；
- 当前 SparkPen 代码；
- llama.cpp `convert_hf_to_gguf.py`、`gguf-py` 和已构建的 `llama-server`；
- 明确的本地同步目标和关机责任人。

不需要：baseline、训练数据、27B、文学评审、BF16 GGUF 中间文件。

### 4.2 dry-run

```bash
export SPARKPEN_REPO=/root/spark-pen
export SPARKPEN_DATA=/root/autodl-tmp
export SPARKPEN_MODEL=/root/autodl-tmp/unsloth/models/qwopus-v3
export SPARKPEN_ADAPTER=/root/autodl-tmp/unsloth/runs/<首轮>/adapter-final
export SPARKPEN_LOCAL_DIAG_DECISION=/root/autodl-tmp/unsloth/inputs/02-positive-control-decision.json

bash /root/spark-pen/autodl/diagnose_adapter_once.sh --dry-run
```

dry-run 必须显示：本地决定校验、BF16 merge、export gate、直接 `q8_0 --no-lazy`、
integrity v2 和真实 llama.cpp 加载门；不应出现训练、baseline 或 blind。

### 4.3 执行

```bash
bash /root/spark-pen/autodl/diagnose_adapter_once.sh --execute
```

入口会先核对本地决定中的模型身份和 adapter tree hash。任一不一致立即停止，不得手工
改 JSON 放行。

完成产物：

```text
adapter-deployment-<时间戳>/
  bf16-merge/merge_report.json
  bf16-merge/checkpoints/merged/
  sparkpen-final-q8_0.gguf
  q8-gguf-integrity.json
  q8-llama-load-smoke.json
  q8-llama-load-smoke.log
  local-hf-diagnostic-decision.json
  SHA256SUMS
```

同步 Q8、两份报告、决定文件和 SHA256。merged HF 目录很大；若本地不需要高精度复核，
可留在云端临时盘，但删除前必须先确认 Q8、报告和 adapter 至少有一份独立备份。脚本
不会自动删除或关机。

### 4.4 失败分支

- 指纹不一致：找对模型/adapter，不重做 A1 结果的文字解释。
- BF16 merge OOM：记录峰值；不要改成 INT8 merge。需要更大显存或分片方案时上报。
- export gate 失败：保存 merge report，修 merge；不能继续转换。
- Q8 integrity 失败：作废 GGUF，保留 merged 和日志；数值有限但缺 block/MTP 也必须拒绝。
- llama.cpp load smoke 失败：作废 GGUF 并保留加载日志；不能用 integrity PASS 代替可加载证明。
- 可选加速依赖失败：本节点不需要训练加速，直接跳过，不能占用计费时间调试。

## 5. A3：本地 true merged Q8_0

### 5.1 先校验文件

```powershell
& 'D:\APP\conda\envs\unsloth\python.exe' `
  .\benchmark\independent_eval\validate_gguf_finite.py `
  --model '<下载后的 Q8 GGUF>' `
  --gguf-python-path 'D:\unsloth-workspace\tools\llama.cpp\llamacpp-src\gguf-py' `
  --output '<本地运行目录>\q8-finite.json'
```

再核对 `SHA256SUMS`。hash 或 finite 失败时不启动服务。

### 5.2 两题先行

使用现有 llama.cpp CUDA 服务和 `run_eval.py`，固定与 baseline 相同：`--jinja`、
`--reasoning-format none`、64K context、greedy、相同 seed/上限。先从冻结 dev 生成两题
临时子集；不得手改任务正文或选 blind。

两题任一出现载入失败、乱码、循环触顶或明显非有限异常，停止完整 8 题并归到部署路径。
两题通过才继续。

### 5.3 完整 8 题

调用 `benchmark/independent_eval/run_eval.py`：

```powershell
& 'D:\APP\conda\envs\unsloth\python.exe' `
  .\benchmark\independent_eval\run_eval.py `
  --tasks .\benchmark\tasks\independent_eval_v1\dev.jsonl `
  --split dev --endpoint http://127.0.0.1:8080/v1 `
  --model '<服务实际 model id>' --output '<新输出 JSONL>' `
  --run-role sft --temperature 0 --top-p 1 --max-tokens 12288 --seed 20260913
```

然后用冻结 baseline 和实际输出运行：

```powershell
& 'D:\APP\conda\envs\unsloth\python.exe' `
  .\benchmark\independent_eval\offline_compare.py `
  --tasks .\benchmark\tasks\independent_eval_v1\dev.jsonl `
  --baseline '<冻结 baseline run_eval 目录>' --sft '<新 run_eval 目录>' `
  --output '<新比较目录>' `
  --eval-manifest .\benchmark\tasks\independent_eval_v1\manifest.json `
  --max-seq-length 65536
```

命令中的 endpoint/model id 必须从真实服务确认，不能照抄占位符。若 CLI 的 `max_seq_length`
语义发生变化，先读 `--help` 和代码。

### 5.4 文学快评

完整 dev 通过机器计分后，只建立四对分层样本：ARC/小说各两题，覆盖一个正常和一个异常
长度。隐藏模型名并交换 A/B；主 Agent 只判断明确胜/平/负及具体证据。

不要求逐篇出版审稿，也不因单个局部措辞重训。若四对显示同一系统性崩坏，再进入 B1。

## 6. B1：第二轮单错误桶小 SFT

只有 `execution-plan.md` A4 明确归因到训练/数据时执行。

### 6.1 冻结变量

默认保持：

- Qwopus3.5-9B-v3；
- BitsAndBytes INT8 基座、BF16 compute；
- LoRA rank/alpha 16；
- batch 1、标准 gradient checkpointing、无 CPU/smart offload；
- `final_only_v1`、真实 chat template、16,384 训练窗口；
- greedy dev 评测和冻结 baseline。

一次只允许改变一个主要变量。通常是“训练数据针对终止/长度的成分”，不是同时换 rank、
学习率、epoch 和模板。

### 6.2 数据生产

默认 24--48 条定向样本，按 assistant target token 配平并加入足够协议 replay。每条仍是
一个 `story_unit`。执行顺序：

1. 冻结项目种子、commission、oracle、split；
2. AGY 只看真实 Scriptwriter 输入并写作品；
3. 机器装配运行态消息、计数和 provenance；
4. 全量运行 schema/parser/长度/重复/事实边界/泄漏审计；
5. 隔离硬失败，按授权最多一次定向修订；
6. 主 Agent 分层抽样和看全部异常，不逐篇签出版级质量。

当前 B1 的 32 条冻结包直接用于一个结果优先候选，不再调用 AGY 扩产。训练分布为
`1200:4 / 1800:8 / 2600:10 / 3600:10`；这些是数值采样锚点，不是前端四档。
1,200 仅占 12.5%，结果中单列短输出回归和中长端收益。不得改成只训练最长样本，也不得
在推理端按字符/token 截短后冒充自然完成。4,800+ 数据后置到本轮结果之后。

### 6.3 训练前门

必须保存并通过：

- `data_audit` 全量报告；
- tokenizer/context preflight；
- 完整序列最大值小于 16,384，0 条截断；
- prompt 全 mask、assistant target 和 EOS 受监督；
- train/dev/blind 项目零重叠；
- 训练 manifest 冻结，配置和停止条件写入 run。

这些是高性价比防废门，不得因赶时间关闭。embedding、NLI、reward model、三人文学全审
不是本门前置。

### 6.4 云端正式 run

先运行 dry-run 和一次首 batch 环境门。通过后立即训练，不在云端重复 baseline。batch 1
为正式默认：首轮峰值 reserved 已为 30.672/32.760 GiB。batch 2 只有短 A/B 实测不 OOM
且 tokens/s 明显提升时才可显式启用。

保存中点和 final adapter。final 先走 A1 两题，再决定是否评 8 题；只有 final 失败且
需要判断过训时才评中点。不要无条件评每个 checkpoint。

长度结果必须同时报告 `Hit@30%`、MAPE、过短/过长、目标响应、自然 EOS、触顶、重复和
单元越界。平均输出更长本身不是通过条件。

当前 B1 可执行入口如下；开机后先运行 dry-run，通过才执行 `--execute`：

```bash
export SPARKPEN_REPO=/root/spark-pen
export SPARKPEN_DATA=/root/autodl-tmp
export SPARKPEN_MODEL=/root/autodl-tmp/unsloth/models/qwopus-v3
export SPARKPEN_B1_FREEZE_ROOT=/root/autodl-tmp/unsloth/datasets/b1-20260915/freeze
export SPARKPEN_B1_PLAN=/root/autodl-tmp/unsloth/datasets/b1-20260915/plan.json

bash /root/spark-pen/autodl/run_b1_once.sh --dry-run
bash /root/spark-pen/autodl/run_b1_once.sh --execute
```

dry-run 必须看到 `status=PASS`、`blind_file_read=false`、`32 train / 8 dev`、
全部完整序列小于 16,384 和完整的 64 步命令。真实入口按以下固定顺序运行：冻结门、formal
prelaunch、64 步训练、step-32/final 保存、final adapter 独立重载、8 条公开 dev 独立
推理、单侧确定性评分。旧 `autodl/run_once.sh` 不得用于 B1。

`dev-score/score.json` 是本轮机器验收入口，必须分列 strict ARC、novel format、
natural EOS、generation limit、Hit@30%、usable、MAPE、过短/过长、目标-实际 Pearson、
同项目两档单调响应、重复探针与显式单元越界探针。语义完整性和文学质量仍由主 Agent 对
完整文本分层样本复核，并另报告近等长诊断；不允许脚本伪造。该历史阶段的冻结机器门不因判读修订放宽。

## 7. 第一价值门后的流程

达到 `execution-plan.md` §6 后才依次考虑：

1. 扩大独立 dev 和隐藏身份人评；
2. 两个额外训练 seed；
3. 80--200 条按最大错误桶扩产；
4. 等 token 数据成分消融；
5. Q8/Q4 和 harness/model 2x2；
6. SFT 饱和后才是 DPO；
7. DPO仍无法解决且 reward 已校准后才是 RL；
8. 9B 有产品净收益后才迁移 27B。

详细研究设计位于 `research/`，不把未来候选阶段复制成当前待办。

## 8. 可选加速 A/B

Flash Linear Attention 和 causal-conv1d 影响全局训练吞吐，值得验证，但必须限时：

1. 仅在 Linux 目标环境、主 run 尚未开始时执行；
2. 同一冻结样本、相同序列、相同参数，分别运行已验证路径和加速路径；
3. 记录 wall time、tokens/s、峰值 allocated/reserved、loss/梯度有限性；
4. 加速路径显著更快且所有硬门通过才保留；
5. 编译/导入/ABI 调试累计超过 15 分钟，立刻回退，不阻塞主 run。

不能用“包装好了”或“GPU 利用率更高”代替实际 tokens/s。

## 9. 故障与重试

| 故障 | 允许重试 | 后续 |
|---|---:|---|
| 无副作用的网络读取失败 | 同因最多 2 次，退避 | 仍失败则保存错误 |
| AGY `Agent run error`/地区限制 | 原节点一次、换节点一次 | 仍失败请求用户，不无限换区 |
| 已发生写盘但响应断开 | 不盲重试 | 先查真实文件/回执 |
| 单样本硬失败 | 最多一次已授权定向修订 | 再失败隔离，继续独立样本 |
| OOM | 同配置不重跑 | 记录峰值，按已批准下一档处理 |
| NaN/Inf/全 -100 | 0 | 停当前 run，做最小复现 |
| 可选依赖失败 | 0--1 次限时 | 回退已验证路径 |

失败 run 永不覆盖；修复后的 run 使用新目录和新 manifest。

## 10. 运行节点证据与交接模板（不是学习日志）

本节模板用于运行报告、AutoDL 产物目录和 `HANDOFF.md` 的状态交接。它不是
`research/learning-log.md` 的模板；完整命令、资源峰值、逐文件哈希、SSH 状态和中间
进度应留在这里。只有终态结果改变了研究判断时，才按 §10.1 另写一个精简研究节点。

```text
节点：A1/A2/A3/B1...
开始/结束时间：
输入：模型、adapter、任务、数据、配置指纹
命令：完整可复现命令
资源：GPU、峰值 allocated/reserved、wall time、tokens/s
硬门：PASS/FAIL/NOT_RUN 与证据路径
关键结果：只列会改变决策的指标
分支：进入已预注册的哪一步
保留产物：路径、大小、SHA256
未覆盖：不把 NOT_RUN 写成 PASS
```

以下节点必须追加 `research/learning-log.md`：阶段放行/拒绝、训练显著成功/失败、部署
事故、数据/精度/奖励路线变化、重大成本优化或可复用踩坑。追加时只写改变判断的证据和
归因，不复制本节的命令、轮询、哈希和逐步状态。普通命令成功不写流水账。

## 10.1 研究学习节点模板

每个研究问题或一次路线决策最多形成一个节点，建议使用以下结构：

```text
节点：A1/A2/B10...
研究问题/假设：本轮要区分什么解释？
实验设计与主要变量：改变了什么，哪些条件保持不变？
关键证据：只列会改变继续、停止或归因决定的数字；完整证据链接到报告。
结果：支持、反驳或无法区分哪个假设？
归因边界：尚未证明什么？是否存在评测器、解码、部署或数据混杂？
研究判断与影响：路线、资源或门禁如何改变？
下一步与停止条件：进入哪个已预注册分支？
证据文件：报告、原始输出和复现入口路径。
```

研究节点不记录普通进度、子代理回报、重复重试、关机播报或每个文件的哈希；这些信息
只在运行报告和交接文件中保留。

## 10.2 完整版本的谱系登记

当一个版本同时满足“训练或部署产物已冻结”和“规定评测已到达终态”时，收尾动作必须包括：

1. 在 'research/version-history.md' 增加或修正一条版本记录；版本标签沿用当前 A/B/C/M 体系，不为同一版本的 checkpoint、重试或局部矩阵另造编号。
2. 记录训练/部署变量（数据量、steps/epochs、学习率或转换路径）、评测后端、任务覆盖和 seed 范围。
3. 只记录最关键的机器结果：格式/ARC、自然结束、触顶、长度命中、重复警戒、usable 或部署门；未运行的指标写 NOT_RUN，不能补估。
4. 明确状态：基线、候选、通过、未晋级、淘汰、诊断分支或部署验证，并写一句下一步或停止条件。
5. 在条目中链接对应的 HANDOFF.md、报告和产物目录；完整命令、哈希、资源流水仍留在运行报告，不复制到谱系表。

版本登记完成后，主 Agent 才能向用户汇报“该版本已完成”。若评测只完成子集，应继续称为部分运行，不得把子集指标写入完整版本的最终效果栏。

## 11. 当前明确不做

- 不生成或评测 blind；
- 不无目标扩到 200/600/1200 条；
- 不运行四格 LoRA 超参、三种子或 360 对语义校准；
- 不用 embedding/AI detector 自动裁决文学质量；
- 不把当前 step-28/final 称为数据消融；
- 不在 AutoDL 重跑 baseline；
- 不用 INT8 merge 冒充 BF16 merged；
- 不做 Q4、DPO、RL 或 27B；
- 不因单篇轻微文学问题暂停整个无人值守批次。
