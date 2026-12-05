# SparkPen 结果优先执行总计划

> **2026-10-19 最新终态：**原版/B1/C-SFT56的v2各16次已完成并核验。F32 LoRA
> 主比较中，自然EOS为10/11/4，格式为6/13/14，重复警戒为10/7/13；新候选不晋级。
> C-SFT56真合并Q8的两道方向哨兵也均循环触顶。全部本轮GPU进程已停止，AutoDL未启动。
> 下一入口为`autodl/README.context-sft-followup.zh-CN.md`：优先无卡模式取回已要求保存的
> step-32及完整训练报告，本地只做一次有界检查；不重训、不扩产、不自动DPO/RL。
> 远端检查点仍须重连核实。证据与限制见`reports/csft56-local-matched-20261019.md`。

## 2026-10-18 终态覆盖：C-SFT56训练前置已齐

24条新条件稿+32条原样B1回放已冻结，数据/结构/token/mask/EOS为56/56，最长16220，
本地formal prelaunch为READY。新增六个完整项目，小说/ARC各三组；history预算失败、
fantasy上游来源安全ERROR均整组隔离，不继续合成凑64，不截正文或扩窗。
下一步需要开启32GB AutoDL，按`autodl/README.context-sft.zh-CN.md`执行单候选56步一轮，
checkpoint32，其他既有INT8 LoRA配方不变。上传包约1.57MiB已核验，不下载模型或27B。
云端不重复baseline/dev或等文学审阅；训练后同步校验关机，本地完成同后端captured-v2
比较。原版/B1的v2对照尚未跑，可与训练并行，不能跨v1扣分。尚无新模型收益结论。
下节为本轮准备过程，不覆盖本节。

## 2026-10-18 当前入口：L1完成，推进C-SFT64准备（覆盖下方历史入口）

本轮42次任务完成；8篇一手全文、arXiv身份、OpenAlex题名/DOI与Crossref检查已归档。
原版上下文8次3触顶；边界提示后8次均自然结束，但仍有3份事实/状态错误。B1独立LoRA
诊断8次均结束、5份明确任务错误。修改7/8满足，工具模拟器存在效度缺口，不报生产成功率。
完整方法、证据与限制：`research/route-exploration-20261018/review/synthesis.md`。

新增L1八项目双seed的原版/B1共32次本地生成完成。格式5/16→16/16；自然EOS10/16→8/16。
B1自然结束稿有3满足、2明确违例、3不确定，另8份触顶未交付。格式收益保留，内容任务
缺口仍在；基座未做全量语义审阅，不声称语义净增益或文学提升。报告见
`reports/context-creation-result-20261018.md`。当前无需再跑v1矩阵。

下一步按`route-exploration-workflow.md`的L2→L4执行：32条新条件创作+32条协议原样回放，
统一使用真实入口捕获和澄清后的v2评测输入，放行一个C-SFT主臂。
有明确事实偏好且SFT无收益时才核验一个C-DPO后备；不自动RL或默认200条扩产。正式训练前
先齐备数据、评测、配置和终态同步关机链，再请求AutoDL，当前不需要开机。

当前准备包`artifacts/context-creation-20261018/training-plan-v4/`。完整前文试产u02为17567
tokens，旧队列已停。新稿生成前用公共分块器/真实tokenizer选择最多1024 tokens的真实
前文末窗，明确标注节选、保留全文与来源；其余context与正文不裁。旧u02须重新生成，
只可复用无前文u01。八个种子均已通过parser，三路独立进程正按项目内顺序生产。
进度以HANDOFF和state为准。完整64条冻结与执行链齐备后才申请AutoDL。
生产资源分支覆盖上句的固定数量：history u02已实测超过16K，允许只因这类预算失败整项目
隔离；小说/ARC各至少三个完整新项目时，可按56/60/64条实际混合批冻结，训练一轮、步数
等于真实行数，不复制样本凑数。固定八份u02仍审阅，其他硬门和效果方向门不变，见主工作单§3.2。
来源安全分支：fantasy u04的AGY版权相似性过滤ERROR整组隔离，不规避；与预算剔除分开
留证。若剩余六项目全部完成，当前实际候选为24新稿+32回放的C-SFT56，56步/1epoch。
新批次显式`context_soft_v1`：800可见正文字符底线、软目标偏差只记录；混合64条用独立
ID清单保留B1旧窗口。parser、单元边界、mask/EOS、16K不截断和抽样审阅保持。
当前文学数据生产在跑、没有新训练；本轮自启8092实验服务已释放。旧完整产品门与旧分数保留，
不会因搁置精确字数而回改历史结果，也不会拿未完美通过旧门当作路线级研究的绝对前置。

## 2026-10-17 最新入口：四格完成，回到本地协议一致性设计

前缀筛选8次与独立授权补测24次均完成，服务器已同步校验并关机。B1空think格式
15/16、ARC7/8、EOS16/16、严重正文重复0/16；同模式基座ARC0/8。SFT协议收益保留，
但一例重复conception、多个欠写仍阻止完整产品门。原八次方向门未通过，不改门槛。

下一步只本地：保留两模式原文，核清唯一剩余结构失败与提示示例顺序，冻结一个协议
一致性修正；不继续前缀排列或EOS/步数搜索。不立刻训练/扩产/RL/转换、不读blind，
不改生产harness。新公开项目及恢复策略须单独设计，不反复用旧dev凑过门。
下一次开云前把等待终态、同步校验、关机串成一条阻塞执行链，避免本轮已暴露的接管空档。
证据：`reports/prefix-four-cell-result-20261017.md`。下方入口全部为已完成历史。

## 0. 当前入口（2026-10-07）：B1 推理前缀边界筛选

公开 dev 补集已经完成，B1 的机器收益保留但完整 ARC 门仍失败。最新本地审计确认：
训练 `final_only_v1` 监督的是空 `<think>...</think>` 闭合后的成品，而 Qwopus 推理默认
从打开的 `<think>` 开始；本地模板不响应 `enable_thinking=False`。这只是可检验的竞争
解释，不是已证实根因。

当前只放行一个不训练的推理模式变量：在 generation prompt 后预填空思考闭合块。固定
B1 adapter、四道公开题、两 seed、BF16、65K/12K、batch1、既有采样与逐题 seed，共 8
次新生成。机器验收仍使用原 parser/validator，不补标题、不删重启、不更改旧分数。

云端执行前置已完成：`artifacts/prefix-boundary-20261006/package-ready/manifest.json`。
操作单 `autodl/README.b1-prefix-boundary.zh-CN.md`。运行结束同步原文、配置、环境、
终态并关机，再本地配对评分。实验若未达到预注册方向门，不再继续前缀排列或 EOS/步数
搜索；若达到，也先做同模式基座对照和公开回归，不能直接放行产品门。

本阶段不训练、不扩产、不 DPO/RL、不读取 blind、不做 Q8 转换。服务器当前关机。

### 0.1 已完成：2026-10-06 完整公开回归

公开 dev 补集已运行、同步并关机，旧题原样复用。每模型完整 16 次，基座/B1 格式
3/16→10/16、自然 EOS 12/16→16/16、Hit@30% 4/16→13/16、严重重复4/16→1/16。
B1 的 ARC 为3/8，两个 seed 都未过4/4；收益锚点保留，完整产品门仍失败。
报告：`reports/public-dev-b1-matched-result-20261006.md`。

下一步全部本地：把标题遗漏、结构重启与文学/上下文问题分开，设计一个主变量的协议
稳定性修正。已有短目标也漏标题，不能只补长数据；自然 EOS 后仍有重复结构，不能
继续仅优化终止指标。标题监督已存在，具体失效机制尚未确定，不按猜测立即新训。

不重跑已完成公开回归，不扩产、不 DPO/RL、不读 blind、不修改主项目或冻结题。
固定对照、验收与预算并经主 Agent 决定后才申请下一次 AutoDL；服务器当前已关机。
最终 Q8 部署验收继续后置，不扩盘、不启动旧两候选转换包。

### 已完成的本地准备与补集入口（历史）

本地审计与执行包已完成。B1 16/16 剧本监督有标题且真实解析为单场，训练与
01_l2600 的 system 完全相同；不按“没教过标题”扩产或重训。原始漏标题仍失败。

唯一下一轮入口：`autodl/README.public-dev-remaining.zh-CN.md`，基座/B1 × 未跑的
01_l1200、02_l1800、06_l1200、07_l1800 × 两 seeds，共 16 次新增 BF16 生成。
旧四题复用，随后本地按 seed 合成八题；不跑 B10、不重复旧 baseline、不训练、
不转换、不读 blind。开机前准备已通过 CPU 测试与 shell dry-run。

本轮回答短输出护栏与同项目长短响应，不能修复旧 01 的失败，因而不能借补集宣布
ARC 4/4 或完整产品门。补集稳健则保留 B1 收益锚点、下一轮只设计协议稳定性修正；
补集广泛退化则暂停部署投入。原始数据与预注册分支见
`reports/b1-title-audit-and-public-regression-20261006.md`。

等待用户启动 32GB AutoDL 并提供当前 SSH 端口。每 5 秒静默阻塞至终态，先同步
哈希校验再按已有授权关机。最终 Q8 验收与磁盘方案后置，不启动旧两候选转换包。

## 历史入口与阶段记录（不覆盖上方 §0）

> **2026-10-04 M1 终态，覆盖下方探针/矩阵待运行入口：**BF16 三模型四题双 seed 共
> 24 次完成。B1 自然结束 8/8、Hit@30% 8/8、严重重复 0/8、格式 6/8；B10 严重重复
> 3/8。恢复真实 32 条 B1 为主候选，不立即重训、扩产或 DPO/RL。
> 当前下一步：本地准备 B1 的完整公开 dev 回归及最终 Q8 部署验收，仅必要资源步骤
> 才申请 AutoDL。四题双 seed 不能替代完整产品门。结果、文学诊断与归因限制见
> `reports/m1-bf16-matched-result-20261004.md`。服务器已同步校验并关机。

> **2026-10-04 当前入口更新，覆盖下方旧 Q8 转换顺序：**用户已将转换降为最终候选的
> 后置部署验收，不扩盘。24 次 HF 同后端矩阵首组超时，尚未完成候选比较。下一步先执行
> `autodl/run_hf_throughput_probe.sh`：完整真实上下文、两种精度各冷/热两次、每次仅生成
> 256 tokens，每种精度最多 420 秒。此为吞吐诊断，不是质量评测，不改变正式 12,288
> completion 预算。先根据实际函数来源、首 token 延迟、解码速度与峰值显存解决瓶颈，
> 不重跑旧 30 分钟慢速脚本。BF16 仅为诊断选项，默认 INT8 与训练配方不变。
> 若改用 BF16 做方向筛选，三个模型必须统一精度并另行记录，不能与旧 INT8/Q8 分数相减。
> 监控使用每 5 秒静默阻塞命令，不委派监控子 Agent。操作与分支见
> `autodl/README.hf-throughput-probe.zh-CN.md`；动态状态见 `HANDOFF.md` 顶部。

> 当前版本：2026-10-03。本文是现阶段任务顺序和分支决策的唯一入口；动态事实见
> `HANDOFF.md`，命令级操作见 `workflows.md`。本轮路线调整的研究依据见
> `research/measurement-and-route-review-20261003.md`。下方 A/B 历史节点不覆盖 §0 当前入口。

## 历史 M0/M1 入口：测量修复与本地多 seed 对照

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
