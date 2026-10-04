# SparkPen 结果优先执行总计划

> 当前版本：2026-10-03。本文是现阶段任务顺序和分支决策的唯一入口；动态事实见
> `HANDOFF.md`，命令级操作见 `workflows.md`。本轮路线调整的研究依据见
> `research/measurement-and-route-review-20261003.md`。下方 A/B 历史节点不覆盖 §0 当前入口。

## 0. 当前入口：测量修复与本地多 seed 对照

2026-10-03 独立复核已完成。撤销 09-26 “只支付一次 B10 单题反事实”的入口；该脚本
保留为历史探针，不再按一次自然结束/循环结果选择重训方向。当前决定与证据见
[测量效度与路线复核](research/measurement-and-route-review-20261003.md)。

已有 ARC/正文格式收益成立；B1 是否优于 B10、96 条扩充是否造成损伤、时间锚点是否诱发
无限循环，都尚未得到匹配多 seed 证据。当前训练是 `final_only_v1`，不含工具轨迹；
PreWrite、工具调用与真实落盘不能写成已验证收益。

### 0.1 M0：先修测量，全部本地完成

1. 每次生成前，用稳定摘要从 `eval_case_id + repeat_seed` 派生并重置实际 seed。不得
   用题目位置、模型身份或进程随机化的 Python hash。不同模型/反事实变体共享源 case
   的配对 seed；题目重排、取子集不得改变它。
2. 每行记录消息/模板摘要、模型与 adapter 身份、实际 seed、有效解码、预算及停止来源。
   修复 HF 仅设进程 seed、Q8 使用 `seed + index` 的两个入口。
3. 纯 CPU 测试守护顺序不变、模型/变体配对、参数显式和失败记录。当前哨兵脚本已经取消
   基座的质量早停，不重复修旧 bug。
4. 质量失败是评测结果，不能停止剩余 seed。身份、非有限值、OOM 等基础设施失败仍阻塞。
   循环成本早停若使用，终态写 `loop_detected_abort`，不得记为自然 EOS/长度命中；
   首轮本地 Q8 不强制先搭复杂 streaming 取消工程。

### 0.2 M1：四题 × 三模型 × 四 seed 方向快筛

1. 本地真实 B1（32 条）和 B10（112 条）adapter 均已找到且权重哈希匹配，无需为取权重
   开 AutoDL；具体路径见复核报告。A3 是 27 条，禁止用目录名中的 b1 把它顶替 B1。
2. 先核验匹配部署可行性。正式证据优先沿用 BF16 true merge → Q8_0；独立 LoRA GGUF
   先过 finite、张量映射/覆盖和载入门，只能标为该路径的诊断，不默认等于 true merge。
   本地转换若受资源或工具支持限制，再申请一次短时云端转换；不重训。
3. 固定同一 llama.cpp 二进制/模板、完整真实 context、thinking、单 slot、65,536 总窗口
   和 12,288 completion 上限。新配置显式为 `t=0.6/p=0.95/k=40/min_p=0.05/`
   `presence=0/frequency=0/repeat=1/DRY=0`，不声称精确复现所有历史默认参数。
4. 任务固定为 `dev_real_02_l3600`、`dev_real_07_l3600`、`dev_real_01_l2600`、
   `dev_real_06_l2600`，覆盖四个项目、ARC/novel。repeat seeds 为 3407–3410，
   经逐题稳定派生。基座/B1 先跑 32 次，B10 再跑 16 次，共 48 次；质量失败不删样本。
5. 不新增题、不读 blind、不调整原题锚点。02_l3600 保留为低事件容量/防注水诊断，
   不单凭欠字判能力极限。短档后续留作回归护栏，不增加短篇训练配额。

### 0.3 分层报告与 M2 确认

- 生成可靠性：自然结束、触顶、严重可见正文重复、空正文、循环中止/请求错误。
- 正文协议：ARC/novel 严格格式；工具/保存闭环当前记 `NOT_MEASURED`。
- 任务/篇幅：当前单元完成与越界、实际长度分布和 Hit@30%；保留过短/过长方向，更长不自动证明文学更好，超软目标也不自动否定有效展开。
- 文学偏好：主 Agent 看固定分层样本与系统性硬错误，不逐篇做出版级返工。抽样覆盖欠写、落窗及超软目标文本，引用新增内容的实际作用；完整文本效用与近等长诊断分别报告，样本不足记未验证。

篇幅判读采用 `AGENTS.md` §7 与
[篇幅与质量权衡复核](research/length-quality-tradeoff-review-20261003.md)：允许“质量改善、
长度控制未改善”的混合结果。明确最高长度违例仍记违例；循环、触顶、格式失败与跨单元
不能靠文采抵消。现行 Hit@30%、usable、冻结阈值和旧失败全部保留，不修改当前四题/
三模型/四 seed 矩阵，不因本次口径修订重训或放行产品门。

严重重复按既有可见正文口径和 0.30 警戒记录，不能当文学审美评分。48 次只作方向快筛；
出现跨题大差异或关键排序仍未定时，只给必要的两模型/相关题补 3411–3414，达到每题
8 seeds。不默认加全部解码/新题的笛卡尔积，不给自适应快筛套固定样本显著性主张。
多个 seed 不等于多个独立项目；候选确定后才补完整公开 dev 回归和独立长题。

### 0.4 决策分支

| 观察 | 下一步 |
|---|---|
| B1 跨题可靠性与格式优于 B10 | 恢复 B1 候选、跑公开回归；不是立刻 B12。数据损伤原因后续等 token/超参消融 |
| 两个 SFT 都明显更易循环，基座较低 | 停止叠训，核查监督/更新量/目标分布，只设计一个单变量候选 |
| 三者均有高循环风险 | 优先部署解码；harness 投影须另立产品设计，不能删正式题面难点过门 |
| 格式收益保留、可靠性足够，只有宽幅字数误差 | 保留模型价值，先看条件响应和自然完成，不为精确计数立即上 RL |
| 无跨题方向，仅一题更长或单次成功 | 不重训；只补能改变选择的 seed，不能再据单例转向 |
| 只有格式收益、无内容净收益 | 按正文协议适配展示，不声称通用文学或完整工具策略增强 |

首轮固定解码后，必要时只给最好候选和基座加一组 Qwen 官方参考解码。presence/DRY
属于部署实验，不能冒充 SFT 收益；HF 5.5.0 不应直接把 presence 与 repetition 参数互换。
中文姓名/称谓、正常对白重复和语言混杂须抽样检查。

### 0.5 费用与暂停项

2026-10-03 开机前准备已完成：两个评测入口已接入逐题稳定 seed 与显式解码，CPU 回归
及转换 dry-run 通过，B1/B10 adapter 和四题矩阵已打包。当前允许申请短时 AutoDL 做
两候选 BF16 true merge/Q8_0；不重训、不跑云 baseline。执行操作见
[`autodl/README.m1-conversion.zh-CN.md`](autodl/README.m1-conversion.zh-CN.md)。
真实远端环境、数据盘空间和转换门仍需开机后核验；这不是 M1 结果放行。
转换、同步、关机后再在本地执行 M1。云端不能等临时研究/文学审核。
若继续 HF 云端推理，FLA/causal-conv1d 只做既有 15 分钟限时吞吐 A/B，不作为本地 Q8 门。

EOS 权重/学习率/步数连续搜索、短锚点堆叠、AGY 扩产、DPO/RL、blind 调参和模型尺寸
迁移继续暂停。单题题面反事实降为后置机制探针，旧失败与原始生成全部保留。

## 0. 历史节点：取回原始生成并完成 B10 文学验收（已完成）

高容量公开题 `dev_real_07_l3600` 的单 seed 双候选快筛已完成。B11 EOS×16 触顶且严重机械
复读，路线淘汰；B10 EOS×1 自然 EOS、格式与反退化通过，但只有 `2,204/3,600`，相对误差
`38.78%`，仍未达到 Hit@30%。`three_seed_authorized=[]`。

远端已关机，原始正文尚未同步到本地。下一步不训练；下次实例因后续工作开机时，先拉回：

```text
/root/autodl-tmp/unsloth/outputs/
  sparkpen-b10-b11-capacity-probe-seed3407-20260920/
    comparison.json
    b10/hf/eval/sft_generations.jsonl
    b10/hf/eval_report.json
    b10/sentinel_gate.json
    b10/score/score.json
    b11/hf/eval/sft_generations.jsonl
    b11/hf/eval_report.json
    b11/sentinel_gate.json
    b11/score/score.json
```

读取 B10 原始正文后只做一次决策：

1. 若 2,204 字已经完整覆盖场景契约且继续展开只能注水：修正 3,600 档 benchmark 的内容容量，
   不以强迫模型注水为训练目标；
2. 若存在明显跳步、展开不足或过早收束：审计 3,600 档训练 target 的事件链密度与自然结尾，
   冻结一个数据分布实验；
3. 若正文主要靠复述、感官堆叠或其他软重复达到 2,204：先处理内容展开质量，不补三 seed；
4. 无论哪一分支，B11 EOS×16 均不恢复，新的 loss/数据实验必须单变量预注册。

当前不需要仅为取回几 MB 文本单独启动 AutoDL；复用下一次必要开机即可。文学验收完成前，
不扩大付费计算。单 seed 只作快筛；产品/论文结论仍需部署一致 sampling 多 seed。
详细证据见 `research/b10-b11-capacity-probe-result-20260921.md`。

## 0. 历史节点：B11-D1 原始 gate（重复率解释已被上方纠偏）

B11 greedy 主结论保持 `FAIL`，不因 D1 改写。为贴近 SparkArc 用户侧的 `temperature=0.6 /
top_p=0.95`，formal runner `evaluate` 增加了显式采样参数；默认 `temperature=0` 仍为
greedy，训练入口未改变。

D1 只使用 B11 final adapter、公开 `dev_real_02_l3600`、65K/12K、batch 1、seed `3407`。
结果为 `EARLY_STOP` / quality gate `FAIL`：自然 EOS 且格式通过，但正文 `1,497/3,600`，
`ngram_repeat=0.0063`、`duplicate_paragraph_ratio=0.4444`，因此 `usable=0`。这说明解码
方式确实改变了失败形态，却没有形成可用产品结果；不能解释为训练候选通过，也不是严格产品证明。
首题失败后没有运行 seed 3408/3409 或其它题。证据见
`artifacts/b11-d1-decode-t06p095-seed3407-20260920-agent2/`，远端已关机并复核连接关闭。

## 0.1 B11 训练通过，首题质量哨兵早停

B11 已在远端完成冻结训练：112/112 steps、EOS×16、step-56/final adapter、独立重载与显存
证据全部通过；训练入口没有运行 dev/baseline、blind 或 merge/Q8。首题公开 sentinel
`dev_real_02_l3600` 在 12,288 tokens 触顶且无 EOS，同时严格格式失败、n-gram 重复 `0.7792`
和段落重复 `0.8307`，因此按预注册规则 `EARLY_STOP`，质量门为 `FAIL`，不支持 H1。

当前不继续支付完整 dev、merge/Q8 或其他训练成本；后续若要继续，必须先提出新的单变量设计
并重新建立本地门禁。本轮产物与证据见 `HANDOFF.md` 中的远端路径。

## 0.1 B11 EOS×16 云端执行方案（已执行）

B10 已完成训练并被预注册哨兵淘汰。final 的两个 3,600 字符长题均生成满 12,288 tokens、
无 EOS且严重机械重复；step-56 在已见过 10/16 条新增短锚点后，最难 ARC 题仍触顶、解析
失败并严重重复。短 `u04` 唯一锚点没有产生可部署的长端停止能力。详细证据见
`research/b10-stop-anchor-rescue-result-20260917.md`。

本地 B11 设计门已经完成，并已执行一次冻结云端训练；不调用 AGY、不扩数据、不评 blind。
训练脚本 `autodl/run_b11_eos16_once.sh` 复用 B10 冻结检查器，只允许：

1. B10 完全相同的 112 条数据与顺序；
2. `112 steps / 1 epoch / lr=5e-5 / batch 1 / 16K / INT8 LoRA + BF16 / seed 3407`；
3. 唯一变量 `loss-scheme=eos, eos-weight=16`，保存 checkpoint 56 与 final adapter；
4. 训练入口不运行 baseline/dev、blind、merge/Q8，且必须存在显存、重载和 final 证据。

训练通过后运行 `autodl/run_b11_hf_sentinels_once.sh`。它在 65K/12K、greedy、batch 1、
seed 3407 下按 `dev_real_02_l3600 → dev_real_07_l3600 → dev_real_01_l1200` 逐题生成，
每题复用正式 validator 离线评分；无 EOS/触顶、严格格式失败、n-gram 或段落重复 `>=0.30`、
短题正文 `<840` 任一命中即 `EARLY_STOP`。三题全过才生成完整 score-only，不自动扩展 8 题，
不 merge/Q8，不读 blind。

精确公式、审计数字、H0/H1 与解释边界见 `research/b11-eos16-loss-design-20260920.md`。

## 0.1 已完成：B10 终止锚点 112 条训练与哨兵

B9 step-48 与 final 均已失败。当前停止继续搜索纯学习率/步数甜点，进入结果优先的 B10
救援配方。B10 已冻结：复用原 96 条，并加入此前隔离但硬门合格的 16 条 R2 短控制，形成
112 条唯一正例；不调用 AGY、不 oversample、不修改 loss。16 条锚点为小说/剧本各 8 条，
目标 `900 x 8 + 1200 x 8`，全部要求单 Story Unit 自然收束。

本地门已通过：`data_audit=112/112`，真实模板下 deterministic/structure、mask、非空 target、
EOS 监督均 `112/112`，最大完整序列 `12,954 < 16,384`，正文精确/高近重复均为 0；项目
集合仍为原 29 个。冻结检查器、训练 runner、串行三题 HF runner 和本地 prelaunch 均已建立。

训练固定为 `112 steps / 1 epoch / lr=5e-5 / batch 1 / 16K / INT8 LoRA + BF16`，保存
step-56 与 final。训练入口不运行 baseline/dev、blind、merge 或 Q8。final 回传后先用
`65K/12K、greedy、batch 1` 跑两个 3,600 故障题和一个 1,200 ARC 正对照；三题全部自然
EOS、格式通过、零严重重复、零跨单元且至少 2/3 长度命中，才进入完整 8 题。

B10 是成功率优先的候选搜索，不冒充严格因果消融。16 条锚点均为既有项目 `u04`，所以对
自然 EOS/短输出切换是直接检验，对任意中间 Story Unit 边界只是间接证据。若 B10 只改善
EOS 而不改善跨单元，下一轮补全新项目的中间单元边界正例；若 EOS 仍不改善，再单独研究
EOS/收束段 loss 加权。详细预注册见
`research/b10-stop-anchor-rescue-design-20260916.md`。

HF batch=3 历史运行只形成性能证据，不形成质量证据：相同 step-48 的 batch 输出相对串行发生
整段重启和格式漂移；峰值约 `23.56/24.57 GB`，有效吞吐只提升约 13.3%，wall time 只缩短
约 1.4%。权威质量门恢复 batch=1；batch=4/5 必须另作后端等价性与 OOM 探针，不能混进
模型价值判断。batch=5 依实测 reserved 增量外推接近物理上限，当前不授权。

## 0.2 已完成：B9 step-48 三题零训练成本诊断

B9 已完成 `96 steps / 1 epoch / lr=5e-5`。final 在正式 `65,536 / 12,288` HF 信封下
两道 ARC 题严重循环，小说题虽自然结束却跨越当前 Story Unit，因此产品可用约为 `0/3`。
final 不再运行完整 8 题、merge 或 Q8。B9 同时保存了尚未评测的 step-48，可在不训练的情况下
判断较弱累计更新是否仍失败，这是当前信息增益/成本比最高的动作。

使用 `autodl/run_b9_hf_sentinels_once.sh`，令 `SPARKPEN_ADAPTER` 指向
`artifacts/b9-96-step96-lr5e5-20260916-official/sft/checkpoints/step-000048`，并设置
`SPARKPEN_EVAL_BATCH_SIZE=3`。固定 `65,536` 总上下文、`12,288 max_new_tokens`、greedy、
seed 3407；不跑 baseline、不读 blind、不训练、不 merge/Q8。

这里的并发是单模型实例的 batch，不是多个进程重复加载权重。报告必须记录 requested/effective
batch、每批 task IDs、批峰值显存和 completion tokens/s。三题最多只能形成 effective batch=3；
若三题通过且显存有余，完整 8 题再真实试 batch=4。OOM 时保留失败证据并降低 batch，不改变
上下文或 completion 上限来假装成功。

分支决定：step-48 仍循环则停止纯学习率/步数路线，进入停止锚点、单元边界对照及损失配方的
单变量修正；step-48 若意外通过，才运行完整 8 题并考虑 true merge/Q8。该 checkpoint 对照
只作方向诊断，不冒充严格单因素消融。

## 1. 现在要证明什么

当前只追求一个 30% 级跃迁：在同一 Qwopus3.5-9B-v3 基座、同一 SparkArc harness、
同一冻结 dev 和同一推理预算下，得到一个比未训练基座更有用的 SparkPen 候选。

“更有用”必须同时包含：

- SparkArc 专属 ARC/Markdown 与单 `story_unit` 协议不退化；
- 能自然结束，不靠触及 `max_new_tokens` 停止；
- 当前单元篇幅更接近目标，不以重复和注水换长度；
- 隐藏模型身份后，文学质量至少没有明确净退化；
- adapter、merged 和最终 GGUF 都是真实、有限、可复现的产物。

早期不追求出版级文稿、完整论文置信度或一次解决所有能力。候选出现后，再做 5% 级的
精修、复现与统计。

## 2. 不可改变的边界

1. 一次正文任务只输出一个 `story_unit`；项目级短/中/长、单元 `target_chars` 和
   `max_new_tokens` 始终分开。
2. 冻结 blind 不用于选模型、补数据、调阈值或诊断 checkpoint。
3. 数据泄漏、真实 parser、工具/回执、mask、EOS、截断、非有限值、假 merged 和产物
   身份是低成本灾难门，任何阶段都不能跳过。
4. 文学 Agent 决定具体写法；子 Agent 不按个人审美改稿，主 Agent 不再逐篇做出版级审稿。
5. baseline 在模型、模板、后端、任务和解码参数不变时本地冻结一次；付费云端不重复。
6. 每轮最多改变一个主要变量。失败保留原 run，不用增加 step 赌反弹。

## 3. 当前事实

| 证据 | 当前结论 | 下一步影响 |
|---|---|---|
| 27 条 INT8 LoRA，2 epoch/56 steps | 训练、adapter 保存与重载闭环通过 | 不需要重跑首轮训练 |
| baseline dev | `usable=1/8`、自然完成 `7/8`、长度命中 `4/8` | 已冻结，本地复用 |
| 旧 LoRA GGUF final dev | 严格 ARC `4/4`，但 `usable=2/8`、自然完成 `5/8`、触顶 `3/8` | 已被部署路径混杂，不作为最终产品门 |
| true merged Q8_0 dev | hard pass `6/8`、ARC `2/4`、自然完成 `7/8`、长度 `4/8`、usable `2/8` | 协议阳性，但产品门未过；进入 B1 |
| step-28 dev | 7/8 触顶并循环 | 淘汰，不再投入 |
| lazy LoRA GGUF | 36 个 `Inf` | 作废；所有转换强制 `--no-lazy` |
| 历史 INT8 merge | 356 INT8 + 356 UINT8 tensor，保留量化配置 | 假 merged；不能当整模 |
| 首轮云端峰值 | allocated 25.415 GiB，reserved 30.672/32.760 GiB | 正式 batch 默认 1 |

详细证据见 `research/first-sft-dev-evaluation-20260914.md` 与
`research/first-true-merged-q8-evaluation-20260914.md`。部署归因已完成，当前阶段是
**B1 第二轮单错误桶小 SFT 数据准备**。

## 4. 当前关键路径

### A1：本地 HF adapter 两题哨兵

**状态：2026-09-14 已通过。**有效 run：
`D:\unsloth-workspace\runs\adapter-diagnostic-20260914-160749`。循环题 2,446 token、
正对照 1,125 token，均自然 EOS；决定为 `PROCEED_CLOUD_MERGE`。当前进入 A2。

目的：在免费本地环境先判断问号循环是否已存在于 HF INT8 + final adapter。这里不评判
完整文学质量。

固定输入：

- 模型：`D:\unsloth-workspace\models\qwopus-v3`；
- adapter：`D:\unsloth-workspace\runs\autodl-20260914-train-only-b1\adapter-final`；
- 任务：冻结 dev，不读取 blind；
- 后端：HF Transformers + BitsAndBytes INT8，BF16 compute，greedy；
- 评测总窗口：65,536 token。

顺序：

1. `dev_real_07_l1800` 已知循环题，最多生成 3,072 token；该预算必须覆盖同题 baseline
   的 1,904-token 自然完成量，禁止恢复已证明会制造假阳性的 1,024-token 上限；
2. 只有它自然 EOS，才运行 `dev_real_01_l1200` 正对照，最多生成 3,072 token；
3. 保存逐题原始输出、`eval_report.json`、显存和 adapter/模型指纹。

分支：

| 结果 | 决定 | 禁止的浪费 |
|---|---|---|
| 任一题在 3,072-token 有效预算下触顶或没有可靠 EOS | `STOP_TRAINING_PATH_REPRODUCED` / `STOP_POSITIVE_CONTROL_FAILED` | 不开云、不 merge、不传 10GB 整模 |
| 两题都自然 EOS | `PROCEED_CLOUD_MERGE` | 只允许部署归因，不重训 |
| OOM/环境错误 | 先修本地评测入口或释放显存后重试一次 | 不把基础设施失败写成模型失败 |

执行入口：

```powershell
& .\benchmark\independent_eval\diagnose_hf_adapter.ps1
& .\benchmark\independent_eval\diagnose_hf_adapter.ps1 -Execute
```

第一条只展示计划；第二条才加载模型。输出默认写到
`D:\unsloth-workspace\runs\adapter-diagnostic-<时间戳>`。

### A2：有条件的 AutoDL BF16 merge 与 Q8_0

**状态：2026-09-14 已完成。**BF16 merge 与 Q8_0 转换完成；首次导出暴露 Qwen3.5 MTP
缺失，源头保留与 integrity v2 门已修复。

只有 A1 产生 `02-positive-control-decision.json` 且状态为 `PROCEED_CLOUD_MERGE` 时执行。
云端必须使用相同模型和 adapter；入口会比对指纹。

动作：

1. 用 BF16 基座加载 adapter 并 merge；
2. `export_gate` 拒绝量化配置、INT8/UINT8 tensor 和非有限值；
3. 直接 `convert_hf_to_gguf.py --outtype q8_0 --no-lazy`；
4. 扫描最终 Q8_0 GGUF 浮点 storage；
5. 同步 Q8、merge/finite 报告、决定文件与 SHA256 后关机。

不运行 baseline、不重训、不读取 blind、不先生成额外 BF16 GGUF。命令见 `workflows.md`。

### A3：本地 true merged Q8_0 评测

**状态：2026-09-14 已完成。**两题自然 EOS 后完成 8 题 dev；hard pass `6/8`、ARC
`2/4`、自然完成 `7/8`、长度命中 `4/8`、usable `2/8`。未过第一产品价值门。

下载后仍按 fail-fast：

1. 先跑 A1 同两题；
2. 任一题复现循环、乱码、非有限输出或载入错误，停止完整集，归因到 merge/Q8/runtime；
3. 两题通过后才跑完整 8 条 dev；
4. 用冻结 baseline 做确定性比较，再做四对分层隐藏身份文学快评。

需要报告：严格格式、自然结束、触顶、目标长度 +/-30%、严重重复、usable、逐模式失败和
推理 wall time/显存。不能用一个总分掩盖关键维度下降。

### A4：归因决定

| 观察 | 归因 | 下一步 |
|---|---|---|
| HF adapter 已失败 | 训练/数据配方问题 | 跳过 A2/A3，进入 B1 |
| HF 通过，true merged Q8 失败 | merge/量化/runtime 问题 | 修部署链；不重训 |
| HF 与 true merged 都通过，旧 LoRA GGUF 失败 | 独立 LoRA GGUF 路径问题 | 淘汰旧转换路径 |
| true merged 完整 dev 达到价值门 | 首个候选成立 | 进入 C1 扩证据 |
| true merged 完整 dev 仍未过门 | 训练收益不足 | 进入 B1 |

## 5. 第二轮小 SFT：只有 A4 指向训练问题才启用

### B1：只选一个最大错误桶

**状态：原 B1 冻结包已就绪。**第二轮只处理“篇幅/停止稳定性（含复读）”，保留协议
replay；4,800+ 扩展不作为本轮先决条件。

按影响优先级选择：

1. 循环/无法 EOS；
2. 严重欠写与长度不可控；
3. ARC/Markdown 或单元边界；
4. 上下文事实/限知；
5. 文学可用性。

首轮已证明 ARC 可以学习，所以第二轮通常优先修终止与长度，同时保留足够协议 replay。
不能同时改数据配方、rank、学习率、epoch 和模板。

### B2：最小数据包

默认只准备 24--48 条定向样本，加首轮中无争议的协议 replay；精确数量由完整 token
预算而不是文件数决定。数据 Agent 批量生产，机器硬门全量运行，主 Agent 只检查：

- 每个模式/长度桶的分层样本；
- 全部确定性异常；
- 随机 10% 文学样本，至少 4 条；
- 是否出现跨样本共性崩坏。

轻微措辞、节奏或审美争议只记 `literary_flags`。格式错、泄漏、伪回执、明确事实冲突、
多单元、严重欠写/重复才隔离。单篇失败不停止独立项目；同一硬错误连续出现或随机抽样
显示系统性质量崩坏才停批修一次提示。

### B3：训练前廉价门

**状态：2026-09-15 再次复核通过。**B1 冻结包 32/32 data audit 与真实
tokenizer/context preflight 为 PASS；完整序列最大 11,847 < 16,384。公开 dev 8 条
与训练项目零重叠，冻结哈希匹配，检查器不读取 blind。

以下全量通过才允许训练，通常只需数秒到数分钟：

- train/dev/blind 项目零重叠；
- 委任和数据 ID 一一闭合，正文计数来自真实函数；
- 真实 renderer/chat template 与冻结协议一致；
- 所有完整序列小于训练 `max_seq_length`，零静默截断；
- prompt 全 `-100`、assistant target 非空、EOS 受监督；
- 数据、配置、模型和 adapter manifest/hash 完整。

文学出版级全审、360 对语义校准、三种子和完整来源消融不属于 B3。

### B4：单个候选 run

**状态：2026-09-15 已完成并通过机器产品门。**训练、final adapter 保存和独立重载均
`PASS`。规范化 HF 评测为 ARC `4/4`、小说 `4/4`、自然结束 `7/8`、长度 `6/8`、
usable `6/8`；机器门通过，但 1 条 3,600 字符剧本题严重复读并触顶。

- 基座、LoRA rank/alpha 16、batch 1、标准 gradient checkpointing 与首轮保持；
- 先保持 `1e-4` 和相近训练 target token，除非错误分析明确指向过训；
- checkpoint 只保留一个中点和 final；
- 训练中监控 loss/梯度有限、有效 label、峰值显存和吞吐；
- final adapter 必须独立重载后跑 8 题公开 dev；中点仅在 final 失败且需要判断过训时
  评测。8 题推理本身是本轮低成本决策证据，不再为了两题 fail-fast 重复加载一次模型。

这是一轮纠错候选，不是严格数据成分消融。先判断能否得到有用模型，再支付消融成本。

### B5：96 条中期 SFT 与匹配后端验证

**状态：2026-09-16 已完成，整体产品门失败。**96 条在 32GB AutoDL 完成 2 epoch /
192 steps；final adapter 重载、BF16 true merge、Q8_0 `--no-lazy`、finite、MTP 和
llama.cpp health 均通过。本地用冻结的 llama.cpp/Q8 条件跑完 8 条公开 dev。

final 的 hard pass 为 `8/8`、ARC 为 `4/4`，相对原版的 `3/8`、`0/4` 证明专有协议
学习有效。但自然结束只有 `6/8`，长度命中与 usable 均为 `2/8`。两个 3,600 字符任务
跨 ARC/小说一致触顶并高重复，1,800/2,600 档普遍欠写；Astra 文学抽样确认最长档属于
机械循环，而非合理扩写。因此不进入 C1 扩证据。

完整证据见 `research/r2-r3-b1-96-mid-sft-evaluation-20260916.md`。

### B6：step-96 过训归因

目的：用已经存在的 1-epoch checkpoint 判断 final 长端回归是否主要发生在第二个 epoch，
避免在原因未明时继续付费训练或生成大批数据。

执行顺序：

1. 保持模型、模板、任务、greedy 参数和生成预算不变，只把 adapter 换为
   `artifacts/r2-r3-b1-96-20260916-official/sft/checkpoints/step-000096`；
2. 先跑 `dev_real_02_l3600` 与 `dev_real_07_l3600`，记录 EOS、实际字符、重复和触顶；
3. 两题至少一题摆脱机械循环时，再跑 `dev_real_01_l1200` 正对照；
4. 本地 HF INT8+adapter 可作低成本方向诊断，但不能冒充 true-merged Q8 同后端结论；
5. 只有 step-96 显著优于 final，才下次开云只做 step-96 true merge/Q8 并完成 8 题复评。

分支：

| 结果 | 归因 | 下一步 |
|---|---|---|
| step-96 两个长题自然结束且无严重复读 | 第二 epoch 过训得到支持 | 转换 step-96 Q8，做 8 题同后端确认 |
| step-96 任一长题仍机械循环 | 数据条件/EOS 缺陷更可信 | 不转换；审计长样本条件、真实正文长度和终止形态 |
| HF step-96 与 final 差异不稳定 | 后端/量化仍是竞争解释 | 不作训练归因；只在必要时做 step-96 Q8 |
| 1,200 正对照显著回退 | checkpoint 选择有协议/短输出代价 | 不直接采用 step-96，先报告权衡 |

B6 已于 2026-09-16 完成 HF 方向诊断：`dev_real_02_l3600` 在 3,072 tokens 触顶并
机械循环，`dev_real_07_l3600` 自然 EOS，1,200 正对照自然 EOS 但仅 675 字符。由于一个
长题仍明确失败，step-96 不是可直接转换的候选；同时 HF/3,072 与 final Q8/12,288 不是
受控对照，不能把差异归因于第二 epoch。当前进入 B7，继续冻结正式扩产、DPO/RL、27B、
blind 和 README 收益主张。

### B7：长条件与 EOS 监督审计（当前节点）

这是只读数据归因，不调用 AGY、不训练、不启动 AutoDL。对 96 条冻结训练行按目标字符、
模式、来源批次和项目聚合：真实正文字符、target/actual 比、完整序列 token、assistant token、
EOS 监督位置、结束段形态、重复率与近重复。重点检查所有 3,600/4,800 条件是否配了明显
偏短正文，以及长样本是否用高度同质的收束模板。

审计后只允许选择一个主要修正：数据标签/正文不一致则先清洗或重标；EOS 收束形态不足则
补少量终止对照；若数据分布正常，再设计等后端 checkpoint 对照。B7 不直接授权新一轮训练。

### B4.1 长度目标解释（2026-09-15 结果优先决定）

- 产品只有三个节奏预设；训练使用的数值是连续长度条件的采样锚点，不得称为前端四档。
- 本轮原样训练冻结 B1 的 `1200/1800/2600/3600`，分布为 `4/8/10/10`。短目标仅
  4/32，不把撤除它当作训练前置工程；中长目标及短输出回归分开报告。
- 4,800 的序列估算不是新数据的实测 preflight，也不能据此预先推断 32GB OOM；
  只有本轮结果表明长端不足，才决定是否补更长训练样本及重新测窗口/显存。
- 模型不需要逐字符精确计数；主要学习目标是对长度条件产生单调响应、完成当前单元、自然
  EOS、不复读且不进入下一单元。
- `+/-30%` 仍用于冻结 baseline 的公平比较；同时报告 MAPE、过短/过长和长度响应曲线，
  不能用平均长度增长代替控制能力。
- `max_new_tokens` 是安全上限，禁止把触顶输出截短后当成成品。若产品未来确需硬字数，
  另开 Hansel/LDPE/LIFT/CAPEL 类分支，不在本轮同时改变生成协议。

研究和本地数据证据见 `research/length-control-decision-20260915.md`。

## 6. 第一产品价值门

8 题 dev 样本太小，只能作工程晋级门。首个候选至少满足：

| 指标 | 最低条件 |
|---|---:|
| 剧本严格 ARC | 4/4，不低于首轮 final |
| 自然结束 | 至少 7/8，不低于 baseline |
| 触及生成上限 | 至多 1/8 |
| 长度 +/-30% | 至少 4/8，不低于 baseline |
| usable | 至少 3/8，且高于 baseline 1/8 |
| 四对文学快评 | 无明确净退化；分歧单列 |
| L0 灾难门 | 全部通过 |

通过后的准确措辞是“首个可用候选，值得扩大证据”，不是“SparkPen 已被统计学证明”。
若只协议上升而终止/长度继续下降，仍不通过。

## 7. 候选通过后的扩证据路线

### C1：扩独立证据，而不是立刻扩模型

1. 将 dev 扩至能覆盖主要模式/长度/连续性错误桶的项目级独立集合；
2. 运行隐藏身份、长度匹配的成对人评；
3. 再做第二和第三训练 seed，估计方差；
4. 只对仍不确定的指标扩大样本，不机械补全所有题。

### C2：80--200 条定向扩产

只有小 SFT 方向一致时扩。按 dev 最大错误桶增量增加 40--80 条，机器全审、研究模型
抽样；两轮没有方向一致改善即停止该补数路线。

### C3：严格消融

候选有效后再构造等 target token、等步数、等超参的独立训练臂。优先级：

1. 协议 replay vs 协议 + 终止/长度；
2. harness-native 合成 vs 加通用文学；
3. 纯合成 vs 授权真人原文/真人结构蒸馏；
4. 最小安全 harness vs 完整 SparkArc harness 的 2x2。

step-28/final 只是学习曲线，不能冒充上述消融。

### C4：部署和论文证据

补 Q8_0 主部署、可选 Q4_K_M、吞吐/显存、失败样本、项目级 bootstrap 和人评一致性。
只有 2x2 交互效应有支持时才声称 `harness + model` 达到 1+1>2。

最终结果必须从冻结的机器评测与盲评汇总自动生成 README 可用的 SVG/PNG，不手工填写或
挑选数字。至少包含：

1. 原版 Qwen 与 SparkPen 在完整 SparkArc harness 下的协议、工具闭环、上下文遵循、
   长度/停止和端到端可用率分组对比，并同时标注样本量与项目级 95% 置信区间；
2. `模型 × harness` 2x2 的四格结果与交互效应，区分模型收益、harness 收益和二者协同收益；
3. 双方均完成协议与落盘后的文学成对盲评胜率，以及把格式、工具或落盘失败直接计负的
   end-to-end 胜率；
4. 目标字符数与实际字符数的响应曲线，以及截断、严重重复和跨 Story Unit 等主要失败率。

图表必须链接到机器可读结果、评测版本和生成命令。样本不足或后端不匹配的结果只能标为
pilot/diagnostic，不得作为仓库首页的最终效果主图。

## 8. DPO、RL 与 27B 的触发条件

这些阶段不是默认后续动作：

- SFT 已得到可用候选且两轮定向补数对同一残留缺陷饱和，才讨论偏好优化；
- 只有合法候选之间存在稳定偏好，才构造 on-policy DPO 对；
- RL 需要独立评委校准、reward 反投机题、回退模型和明确的 SFT/DPO 未解问题；
- 9B Q8_0 的产品价值通过后才迁移 27B；adapter 不跨尺寸复用。

详细研究边界见 `research/literary-multitask-and-semantic-reward.md` 与
`research/human-grounded-vs-synthetic-literary-data.md`。

## 9. 云端效率规则

1. 开机前冻结输入、命令、预期输出、停止条件和同步清单。
2. baseline、数据审计、tokenizer/mask 和脚本 dry-run 在本地完成。
3. 云端环境检查限时；不影响当前训练的可选依赖失败后立即回退。
4. GPU 训练以真实峰值和 tokens/s 逐级试探；首轮 reserved 已接近物理上限，batch 1
   是当前正式默认，不因“控制台只显示约 25GB”擅自改 batch 2。
5. 训练/merge 完成后立即做紧邻产物的廉价门、同步所需产物并关机。
6. 不在计费实例上等文学审阅、临时设计实验、重复 baseline 或下载非当前所需的 27B。
7. 当前 9B 不扩容：32GB 已完整跑通，峰值 allocated/reserved 为
   `25.415/30.672 GiB`。27B INT8/FP8 LoRA 才重新申请算力，最低 48GB、较长上下文实际
   优先 64GB；该未来路线不阻塞当前 B1。
8. B1 实测 HF 单线程 8 题生成耗时 71.2 分钟、整个评测进程 72.7 分钟，仅 5.71
   completion tokens/s，约占远端总墙钟 84%。后续云端只做训练、BF16 merge、Q8 转换和
   紧邻加载门；完整 dev 使用同步后的 Q8 在本地 llama.cpp 运行，除非并发 A/B 已证明
   云端整轮评测能在预注册时间预算内完成。

Flash Linear Attention/causal-conv1d 只做一次限时 A/B：同一样本、同配置，比较 wall
time、tokens/s、峰值和数值有限性。15 分钟内无法证明净提速就回退，不阻塞主 run。

## 10. 执行 Agent 决策表

| 观察 | 立即动作 | 是否停止整条主链 |
|---|---|---|
| blind 被读取、split 泄漏、mask/EOS 错、静默截断 | 隔离产物并报告 | 是 |
| NaN/Inf、零有效 label、假 merged、adapter 身份不符 | 停止当前 run，保留最小复现 | 是 |
| 单篇轻微文学问题 | 记录 flag，继续独立样本 | 否 |
| 单篇格式/事实硬失败 | 隔离该样本；按授权最多修订一次 | 否 |
| 同一硬错误跨样本重复 | 停批，修一个根因后小样复验 | 是，仅停止该批 |
| 可选加速依赖编译失败 | 回退已验证路径 | 否 |
| HF 循环哨兵触顶 | 写决定文件，不开云 | 是，转 B1 |
| 两道 HF 哨兵自然 EOS | 进入 A2 | 否 |
| Q8 两题失败 | 保存部署证据，不跑 8 题 | 是，修部署链 |
| 低影响文档/统计缺口 | 登记 backlog | 否 |
| 需要新付费资源、扩大配额、触碰 blind、DPO/RL/27B | 提交证据与明确问题 | 等负责人授权 |

## 11. 每个节点的最小运行交接

本节内容交给 `HANDOFF.md` 或对应运行报告，服务于可恢复执行，不是研究学习日志。不要把
命令、轮询、哈希、关机和普通进度原样复制到 `research/learning-log.md`；只有终态结果
改变研究假设或路线时，才按 `workflows.md` §10.1 提炼一个研究节点。

执行者只需提交：

```text
当前节点：B5（后续按 C1/C2/C3...）
输入身份：模型、adapter、数据、任务和配置指纹
实际执行：命令、wall time、GPU/内存峰值
硬门结果：逐项 PASS/FAIL/NOT_RUN
关键指标：只列能改变决定的数字
决定：进入哪个已预注册分支
保留产物：路径与 hash
待决问题：只有越权或方案分叉的问题
```

不要为了状态完整而重述全部历史。重要成功、失败、研究门或路线转折在终态后提炼为一条
研究节点同步到 `research/learning-log.md`；运行交接本身不等于学习结论。
