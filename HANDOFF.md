# SparkPen 全局进度与执行队列

> **2026-10-19 最新终态：**原版/B1/C-SFT56的v2各16次已完成并核验。F32 LoRA
> 主比较中，自然EOS为10/11/4，格式为6/13/14，重复警戒为10/7/13；新候选不晋级。
> C-SFT56真合并Q8的两道方向哨兵也均循环触顶。全部本轮GPU进程已停止，AutoDL未启动。
> 下一入口为`autodl/README.context-sft-followup.zh-CN.md`：优先无卡模式取回已要求保存的
> step-32及完整训练报告，本地只做一次有界检查；不重训、不扩产、不自动DPO/RL。
> 远端检查点仍须重连核实。证据与限制见`reports/csft56-local-matched-20261019.md`。

## 2026-10-18 当前入口：C-SFT56已冻结，可开启AutoDL

本轮生产与本地训练前置已完成，无本轮AGY或GPU训练任务在跑。不恢复下方生产会话、
旧矩阵或原32新稿配额。下一步需要负责人开启32GB实例并给当前SSH端口，执行
`autodl/README.context-sft.zh-CN.md`，不为数据生产开云。

- 冻结根`artifacts/context-creation-20261018/csft56-frozen/`：24新稿+32原样B1回放，
  共56条，新增小说/ARC各12、各三个完整项目；新正文98943可见字符。
- 数据/结构审计56/56，完整7934–16220 tokens，prompt全mask、target非空、EOS监督
  均通过，无超16K或截正文。`csft56-prelaunch/dry_run.json=READY`，未加载GPU权重。
- 固定八个u02留证，七份已完整阅读；其中fantasy因u04上游版权相似性ERROR整组隔离，
  history因u02超16K整组隔离，仅作预算诊断。六个入训项目的u02没有跨项目同类严重违例，
  个别知情/技术/文笔标记保留；不宣称24条全量文学无瑕疵。
- 新前文profile为`real_previous_last_window_1024_v1`，教师/学生共用真实入口捕获。
  原文旁路保留，世界观/角色/大纲及target不裁；旧B1行和策略不变。新候选从未训练
  Qwopus重新训练INT8 LoRA，56步/1epoch、16K、batch1、r16、lr1e-4、checkpoint32。
- 上传包`sparkpen-csft56-upload-20261018.tar.gz`位于本轮artifacts根，1646907字节；
  SHA256为`2e11da57965619d3c22320247463b045c3be2c455253138907be6202589b2167`，91文件逐hash
  核验，隔离目录数据审计56/56。无模型、凭据、生产用户数据或隔离原稿。
- 最新相关回归：llm环境102通过、unsloth runner37通过、PowerShell mock集成20通过。
  不调用真实上游的测试不计为生产。Git仅只读检查，无提交、推送或父项目修改。
- 训练后本地匹配v2评测；原版/B1 v2尚未跑，可与云端训练并行，不能拿旧v1分数抵扣。
  真实新adapter评测入口须显式绑定新身份，不冒充B1。云端训练后同步hash校验再关机。

数据与审阅报告：`reports/context-sft64-data-production-20261018.md`。学习结论见
learning-log尾部。本轮没有新SFT效果、文学净提升或真实工具收益结论。

## 本轮生产过程记录（已结束，不是当前待办）

- 19:19同一Gemini 3.8 Flash High最小请求真实SUCCESS，原始日志`.tmp/agy-recovery-20261018.ndjson`。
  19:20开始首项目种子，八文件与真实parser门均通过；此前地区错误是历史，不重复请求修复。
- 旧首项目试产已停止，`production-20261018/terminal.json`为`STOPPED_FOR_TRAIN_WINDOW`。
  u01正文3311可见字符、完整13389 tokens可用；u02完整17567超过16384，u03原稿保留。
  这些是完整序列预算证据，不按超软目标判文学失败；旧u02/u03不套新输入冒充新样本。
- 当前准备包`artifacts/context-creation-20261018/training-plan-v4/`，前文profile为
  `real_previous_last_window_1024_v1`：使用公共TokenTextSplitter与真实tokenizer，在生成前
  选紧邻真实前文最后原生分块、最多1024 tokens，明确披露末窗非全文；完整原稿、来源hash
  与选取记录保留。世界观/角色/大纲不裁，正文target不截。一次旧u02预算反事实为15419
  tokens，仅证明预算可行，不是训练记录，后续必须按新输入重新生成。
- 八个种子现均解析通过，`production-v2-20261018/seeds-terminal.json`为`SEEDS_READY`。
  会话51930/78909均已退出；后者因mountain的模板残留报拒绝，其他在途种子正常完成。
  主Agent只删除节拍表中的`；无则写“无”`，不改剧情；原始八文件、AGY成功及原失败报告
  保留在`seed-format-repair-mountain/original/`与旧manifest，新规范化记录显式标明人工介入：
  `.tmp/antigravity-v3-seeds/20261018-2008-mountain-format-only/seed-manifest.json`。
- 三路正文已启动，输出在`production-v2-20261018/csft-v2-20261018-lane1/2/3`；工具会话
  分别78334、15710、47365。lane1=maritime/mountain/fantasy，lane2=future/museum/family，
  lane3=history/comedy。各项目内u01→u04，不在正文并发时写种子。
  只允许复用没有前文的旧maritime u01，生成时继续锁定Gemini 3.8 Flash High/high。
  固定文学样本为每项目u02，共8条；不训练、不改教师或扩大配额。
- lane2在创作前遇一次已知空enum，已隔离重试恢复，当前工具会话改为23760；旧15710已退出。
  lane3已结束为`PARTIAL_REJECTED_PROJECTS`：history u01可入窗、u02为18227 tokens，
  未派发u03/u04；comedy四单元均完成。其余两路继续。预算分支可整组隔离history，不能
  把一份超窗稿写成文学失败。配额修订与下限见主工作单§3.2，正式训练仍未开始。
- lane1已终止并只读接管为`PARTIAL_REJECTED_PROJECTS`：maritime/mountain各4条完成；
  fantasy前三条合格，u04虽落盘但上游版权相似性过滤返回ERROR，已整项目来源隔离。
  这次接管没有重新调用AGY。lane2当前只剩family u04，工具会话23760；若通过，拟冻结
  24新稿+32回放的C-SFT56。不能将预算/安全剔除伪报为32新条已齐。

- 新包：`artifacts/context-creation-20261018/package/`，八个原创评测项目，小说/ARC 各四，
  每项目当前 u02 × seeds 3407/3408；只使用公开新开发集，不读原 blind。
- 输入调用真实两个 context builder 与 `load_prompt()`，手动现场前文显式传入 context_pack。
  旧镜像遗漏语言策略、质量偏好末尾空白与真实 loader 有差异；已登记在包内漂移报告。
  旧 renderer、旧数据和旧分数均未覆盖；新任务不是导演工具闭环。
- B1 使用既有空思考模式、Q8_0 + 已核验独立 LoRA，原版使用同一加载实例 LoRA scale=0。
  这是本地匹配诊断，不宣称 true merge 等价。原始结果分别写 `b1/`、`baseline/`。
- B1/原版各16次已完成，terminal均COMPLETED、无请求错误；summary为PAIRED_VERIFIED。
  格式16/16与5/16、自然EOS8/16与10/16、触顶8/16与6/16。B1审阅3满足、2明确违例、
  3不确定、8未交付；基座只审一份，不计算全量语义胜率或文学增益。
- 本轮自启8092实验服务已释放；PID54580、51152和旧会话号仅为历史，不恢复轮询。
- `captured-v2-package/`是后续正式比较输入，真实write_script入口本地invoke捕获，未评测。
  它澄清了物理条件，不改v1原文或分数；未来B1/候选使用同一v2，不跨版本相减。
- 当前准备包为`training-plan-v4/`：八新项目配置、32条原样B1回放及明确篇幅/前文策略；回放
  preflight原已32/32 PASS、最大11847 tokens。新正文在生产，实际数量见state；完整冻结前
  仍NOT_TRAIN_READY，v1/v2准备包留档。
- 历史阻塞：AGY 1.4.2 能列出 Gemini 3.8 Flash High，但两次种子调用在生成前被拒：地区不可用、
  工具 schema 的空 enum。最小只读请求和换新加坡节点后的有限重试仍地区不可用。
  AI 网站代理组已恢复原选择，不改全局代理模式。未生成项目文件，不继续无限重试。
  原始证据在 `.tmp/antigravity-v3-seeds/20261018-171944022`、`171944033`、`172447918`。
- 收尾定向验证：llm环境79项通过，unsloth环境runner37项通过，PowerShell mock集成15项
  通过；曾在llm环境误跑13项torch依赖测试，缺torch失败后切回正确环境，全数通过，未混装依赖。
  输入构建用 `D:/APP/conda/envs/llm/python.exe`；tokenizer/推理用 unsloth 环境，不补装服务依赖。

下一动作：接续三路正文工具会话，按主工作单完成32新
正文。种子→委任/旁路事实卡→逐ID真实入口投影→AGY正文→机器审计→固定抽8条→混合
64条冻结与token/mask/EOS门→准备上传/终态/同步/关机链，最后才通知开AutoDL。
新批次使用`-LengthPolicy context_soft_v1`，800可见字符是欠写底线，±30%仅记录；混合
审计/预检/训练传`--context-soft-ids`清单，只列32新ID，B1回放旧策略不变。
后续单元将生成前选好的真实前文末窗传`-RequestContextFile`，驱动器先引用快照再通过适配器注入；
不能假定候选目录会自动变成前文，不能把未来大纲当已发生剧情。只允许单ID绑定现场。
没有AGY产物时不重跑矩阵、不虚构64条已齐。终态报告：`reports/context-creation-result-20261018.md`。
下方全部是历史入口，不覆盖本节。

本次验证入口（均不调用真实上游或加载GPU权重）：

```powershell
& 'D:\APP\conda\envs\llm\python.exe' -m pytest benchmark/tests/test_context_creation.py benchmark/tests/test_context_length_policy.py benchmark/tests/test_data_audit.py benchmark/tests/test_raw_candidate_audit.py benchmark/tests/test_p3_training_smoke.py benchmark/tests/test_assemble_w200_v2.py -q
& 'D:\APP\conda\envs\unsloth\python.exe' -m pytest benchmark/tests/test_formal_sft_runner.py -q
Invoke-Pester -Script sft-data-gen/tests/run-agy-data-gen.Tests.ps1 -PassThru
```

## 2026-10-18 最新终态：路线研究完成，尚未开始新训练

- 本地42次完整任务：原版18、boundary8、tool-identity8、B1-boundary8。原批计划24次，
  因工具名称歧义停止其余6次，一条在途取消；不得补写24次已完成。生成累计约46.4分钟。
- 原版上下文任务2/8满足、3/8触顶；boundary5/8满足、0触顶。原版修改7/8满足；剩余一条
  在think循环，不能把70–222字的成功局部修改判作偷懒。B1新诊断自然结束8/8、2满足、
  5明确任务错误、1身份泄露待定；不宣称新增文学或训练收益。
- 工具名称明确后7/8写入模拟内存，仍有调用/依赖问题；任意角色返回同一资料、锁故障
  未真正触发、返回形状简化等使其不能充当生产落盘率或锁恢复测试。缺陷与旧原文保留。
- 8篇HTML全文/表格/笔记、官方Atom元数据已保存在research/route-exploration-20261018/review。
  Windows兼容包装器调用原技能核验函数，OpenAlex与Crossref8/8 verified，退出0。
- 真B1 adapter本地存在：artifacts/measurement-review-20261003/m1-package/b1/adapter/，
  source SHA为29c1ff48…；173MB F32 LoRA GGUF已生成，496张量有限，层与A/B覆盖检查通过，
  加载器载入496张量。普通完整checkpoint门要求MTP而FAIL，不把该门削弱：另有明确的
  standalone_lora类型检查，详见artifacts/route-exploration-20261018/b1-adapter-typed-check.json。
- B1使用独立LoRA+Q8、默认thinking；用户中途要求权重全GPU，后显式把embedding也移CUDA。
  34/34层、CUDA model9075.67MiB、LoRA165.09MiB，无CPU model buffer；显存按需使用，
  不人为卡13.7GB。旧原版embedding在CPU，本轮不是严格匹配正式增益或true-merge等价证明。
- 本轮自启实验进程已停止；没有新训练、AGY或AutoDL任务。定向CPU回归25 passed。

下一入口：`route-exploration-workflow.md` L1；先核对真实隔离context与已选择模式的残余问题，
然后准备C-SFT64方向批，不直接200条、DPO/RL、旧B10或新前缀搜索。研究与方法边界见
`research/route-exploration-20261018/review/synthesis.md`；决策见review_decision顶部。
下方全部是历史入口，不得据其状态重新启动旧实验。当前不需要AutoDL。

## 2026-10-17 最新终态：32次生成完成，已同步校验并关机

原八次前缀筛选、补测24次完成，组合形成模型×前缀模式的完整公开四格。每格16次，
基座thinking/B1thinking/基座空think/B1空think格式3/10/8/15，ARC0/3/0/7（各8份），
自然EOS12/16/16/16，严重重复4/1/1/0，Hit@30%4/13/9/11。B1协议收益仍保留；
空think提高格式但损失部分篇幅，01_l2600/3407重复conception；完整产品门仍未通过。

原八次方向门失败，补测基于用户当次额外取证授权，不是降低门槛。无文学净提升、工具
或Q8成品收益结论。后续不再排列前缀、不立刻训练/扩产/RL，先本地协议一致性设计。
报告：`reports/prefix-four-cell-result-20261017.md`；合并结果：
`artifacts/prefix-boundary-20261006/full-comparison-20261017/`。

补测包远本SHA一致、24行和4份PASS报告校验通过后执行shutdown，SSH拒绝连接。
运行间隔与终态接管存在空闲，报告已如实记录；下次须一条命令串联等待、同步校验和关机。
不重新启动下方已完成的八次筛选或补集。69项相关CPU测试通过。

## 2026-10-07 AutoDL 前置就绪：B1 推理前缀边界筛选

- 本地已核验真实 B1 训练文件 SHA 与 `training_report` 一致；32/32 条样本的首个监督
  token 前缀都与 `final_only_v1` 的空思考闭合块逐 token 对齐。
- Qwopus 本地 chat template 固定打开 `<think>`，传入 `enable_thinking=False` 前后
  渲染相同；不能把官方 Qwen 的非思考 API 参数套到此 checkpoint。
- 已准备 4 道公开题（01_l2600、02_l1800、06_l1200、07_l3600）× seeds 3407/3408，
  共 8 次 BF16 生成。固定 B1 adapter、真实题面、65K 窗口、12,288 completion、batch1、
  `t=.6/p=.95/k40/min_p=.05`；唯一变量是 generation prompt 后预填 `\n</think>\n\n`。
- 准备包：`artifacts/prefix-boundary-20261006/package-ready/`；代码与操作单：
  `autodl/README.b1-prefix-boundary.zh-CN.md`、`autodl/run_b1_prefix_boundary.sh`。
- 本地验证：相关 pytest 50 passed，Bash `-n` 与 dry-run 通过；尚未加载云端模型，未运行
  新 GPU 生成。下一步需要 32GB AutoDL，终态同步校验后关机。

## 2026-10-07 研究边界

该实验回答“与训练成品边界一致的空思考预填是否改善结构遵循”，不是关闭思考的通用证明，
也不是新的 SFT 增益或文学质量结论。若无明显收益，停止前缀排列搜索，转向协议覆盖设计；
若有收益，也必须先补同模式基座对照和公开回归，不能直接宣布产品门通过。

## 2026-10-06 补集完成并关机：完整公开回归已形成

- 新增 16 次生成于 16:20:43—17:11:04 完成，50 分 21 秒；四组各四行，无请求错误，
  terminal.exit=0。SSH 中途断开仅影响观察，未重启生成；主 Agent 阻塞续接到终态。
- 原始包远本 SHA256 一致：
  `08f1b733a6d73bce492790f8b203041708f15cbad2b9dd4111e2cd3473daf11b`。
  包内原文/配置/环境可解析、行数校验后已执行 shutdown；SSH 确认拒绝连接。
- 本地结果在 `artifacts/public-dev-continuation-20261006/result/`；合并器全部校验通过，
  原样复用旧四题，完整八题双 seed 对照在 `assembled/` 和 `comparison/`。
- 每模型 16 次：基座/B1 自然 EOS 12/16、16/16；触顶 4/16、0/16；正文重复警戒
  4/16、1/16；格式 3/16、10/16；Hit@30% 4/16、13/16；旧 usable 0/16、10/16。
  B1 ARC 3/8（各 seed 1/4、2/4），完整产品门仍未通过。
- B1 新增短题也漏标题；06_l1200/3407 自然 EOS 前重放正文，conception=2、游离
  `</think>`、8-gram=.4977。自然结束不是无循环/结构唯一的充分条件。
- 保留 B1 收益锚点，下一步本地设计单变量协议稳定性修正；不自动重训、扩产、DPO/RL、
  重复 baseline 或转换。结果报告 `reports/public-dev-b1-matched-result-20261006.md`。
  该 BF16 pilot 不证明文学净提升、工具策略或 Q8 成品收益。

## 2026-10-06 本地准备完成：下一轮只补公开四题

- 已找到真实 B1 冻结训练，SHA 与 training_report 对齐；16/16 ARC target 有唯一标题、
  真实 parser 单场解析、完整项目表内说话人。train/dev 的 script system 全文相同。
  不支持“未教标题”解释，不改正文、不按单元登场列表误删训练样本。
- `benchmark/independent_eval/continue_public_dev.py` 已生成冻结 dev 原行补集，位于
  `artifacts/public-dev-continuation-20261006/package/`；未读 blind。合并器校验新旧环境、
  模板、实际 seed、消息、有效解码、模型路径和完整行覆盖；质量失败不删行。
- 新入口 `autodl/run_public_dev_remaining.sh`：基座/B1、四道未跑题、两 seeds，16 次。
  统一既有 BF16/65K/12K/batch1；每组 45 分钟止损，不训练、不转换、不跑 B10。
- 本轮 CPU 定向测试 44 passed，Bash 语法及四组 dry-run 通过。尚未运行新增 GPU 评测，
  未连接或启动服务器、未修改主项目、未执行 Git 写操作。
- 预计新增生成 40–80 分钟（估计），极端触顶可更久；本轮不需新权重或 merge 空间。
  包路径/哈希和操作见 `autodl/README.public-dev-remaining.zh-CN.md`。
- 等待当前 SSH 端口；终态同步原文/配置/环境/日志并核对包哈希，随后关机，本地合并评分。
  旧 01_l2600 漏标题意味着原版 B1 的完整 ARC 门仍失败，补集不是重新争取过门。
  研究判断和分支见 `reports/b1-title-audit-and-public-regression-20261006.md`。

## 2026-10-04 M1 24 次完成：恢复 B1，服务器已关机

- BF16 匹配矩阵于 19:50:22—21:30:38 完成，六组各四行、无请求错误、脚本终态 0。
  task/seed/prompt token 指纹/template/预算配对一致；正式评测不使用性能 streamer。
- 基座/B1/B10 自然结束 6/8、8/8、7/8；严重重复 2/8、0/8、3/8；格式 2/8、6/8、5/8；
  Hit@30% 1/8、8/8、4/8；旧 usable 0/8、6/8、3/8。B1 两份 01 剧本缺标题，不能放宽。
- 主 Agent 恢复真实 32 条 B1 为主候选，继续暂停重训/AGY 扩产/DPO/RL/blind。下一步
  本地准备完整公开 dev 回归与最终 Q8 部署验收，不重复本轮 baseline。
- 抽样仍有场内矛盾、提前透露后续冲突等问题；没有签署文学净提升或完整产品门。
  结果报告 `reports/m1-bf16-matched-result-20261004.md`，决策见 review_decision 顶部。
- 原始 24 份结果与比较报告已同步，证据包 SHA256 远本一致：
  `962591116f22b680be269bfbc0dad55f38ca2d4bdf5168c0d5a06fab13785acf`。
  已执行 shutdown，SSH Connection refused；平台计费状态以控制台为准。

## 2026-10-04 GPU 探针完成，转入 BF16 24 次匹配评测

BF16/INT8 双精度探针均成功。热解码 25.41/7.47 tok/s，BF16 peak allocated 20.65 GiB。
主 Agent 已放行三模型统一 BF16 方向筛选，入口 `autodl/run_m1_bf16_matched.sh`；
完整 context、输出预算与采样不变，batch1，四题组 45 分钟有限止损。不重训，不转换。
探针原始包已同步到 `artifacts/measurement-review-20261004/hf-matched/`，待与远端
SHA256 核对；不与旧 INT8/Q8 分数相减。终态后同步校验再按用户授权关机。

## 2026-10-04 吞吐修复准备：等待服务器可连接后执行短探针

- 已增加逐批即时耗时落盘、首 token 日志及实际线性注意力函数来源记录；提供仅独立
  evaluate 使用的 `--eval-weight-dtype bf16`，默认 INT8 和训练配方不变。
- 新脚本 `autodl/run_hf_throughput_probe.sh` 使用冻结四题中的 07_l3600 完整上下文，
  两次同 seed 冷/热请求。BF16 和 INT8 各有限 420 秒，失败独立留证，不能因 BF16 失败
  跳过 INT8；退出码、原始日志、runtime、部分响应和吞吐汇总均保留。
- 探针为性能诊断，256-token 输出没有文学/长度评分效力；正式候选比较仍为四题 ×
  三模型 × 两 seeds、完整 65,536 窗口与 12,288 completion。
- 不得把安装 FLA、显式 for_inference 或新增 BF16 选项当成已修复。精确 Unsloth
  2026.8.19 发行代码的 generate 包装已自动调用 for_inference，漏调不是已确认根因。
  Torch CUDA 13 与 nvcc 12.8 不匹配，禁止伪装版本或强装不匹配 causal-conv1d wheel。
- 服务器最后 SSH 检查返回 Connection closed。尚未执行真实 GPU 探针；开机后按
  `autodl/README.hf-throughput-probe.zh-CN.md` 上传新隔离包，不覆盖旧实验。

## 2026-10-04 最新授权与 HF 运行终态：先解决吞吐，不重复慢速矩阵

- 用户已将 true merge/Q8 转换降为后置部署验证，不扩盘。先用现有 HF INT8 做基座、
  真正 B1/B10 的同配置对照；本地 GGUF 基座分数不可直接与 HF 候选相减。
- 原定四题 × 三模型 × 两 seed（3407/3408），共 24 次。远端 adapter 权重哈希与
  本地清单一致；基座和 adapter 的完整输入清单验证通过，未训练、未读取 blind。
- 已安装 `flash-linear-attention==0.5.2`、`fla-core==0.5.2`，未升级 Torch/Transformers/
  Unsloth；causal-conv1d 缺失，现有 Torch CUDA 13.0 与系统 nvcc 12.8 不一致，未强装
  不匹配 wheel。日志仍提示完整 fast path 不可用，不能说加速已解决。
- 第一组基座四题的 30 分钟成本时限返回 124，矩阵未完成。仅前两题完整原文落盘，
  分别自然 EOS、2741 和 3977 completion tokens；第三题没有已保存终态，第四题及
  所有 B1/B10 生成未执行。超时不是 OOM、机械循环或文学失败的证明。
- 阶段时限是本次编排的成本止损，不是模型 token/篇幅控制，不得据此报告完整四题得分。
  不自动扩大时限重跑，也不修改正文预算凑结果。先在本地查清 HF 推理快路径与运行态，
  包括既有 loader 是否完成推理模式切换，再决定最小有效复测；不据缺失数据选择候选。
- 完整原始证据在 `artifacts/measurement-review-20261004/hf-matched/`，小包未含编译缓存。
  同步压缩包 SHA256 为 `60b484d50f4d8b84166d3d00e50c6d487abc6393e3c6e8f13edc93e0708d165d`，
  与远端一致。已执行关机，SSH 关闭；平台是否停止计费仍以控制台为准。
- 用户改为不使用监控子 Agent；本轮已中止委派，使用 `autodl/wait_process_terminal.sh`
  每 5 秒静默检查受管进程/终态，主 Agent 阻塞等待至真实终态。工具报告会话 ID 不等于
  工作完成。此规则已同步 AGENTS.md 与 workflows.md，覆盖旧委派监控条款。

## 2026-10-04 云端转换被磁盘容量阻塞

- 用户提供 11149 端口后已成功公钥登录；GPU 为 RTX 4080 SUPER，32,760MiB，空闲。
- 数据盘配额 50GB，已用约 49GB，仅剩 1.5GB；系统盘仅剩 2.3GB。
  既有基座约 18GB、历史输出约 31GB。未上传新包、未转换、未训练，未删除历史产物。
- 当前转换入口要求约 75GB 空闲；建议数据盘总量至少 130GB，优先 150GB。
  已执行 `shutdown -h now` 防止空跑；是否停止计费最终以 AutoDL 控制台为准。
- 扩容后继续已有 B1/B10 的 true merge/Q8 转换，不更改冻结矩阵或重训。

## 2026-10-04 本地 M1 基座部分完成：16/48

- 用户授权后运行冻结四题 × 四 repeat seeds，基座 GGUF Q8_0 共 16 次完成。详细记录：
  `reports/m1-baseline-local-20261004.md`；原始产物：
  `artifacts/measurement-review-20261004/baseline/`。
- 首次会话中断，原因未确认；两份完整响应只读复用，补跑 14 次，未覆盖原文或改变配置。
  续跑退出码 0，四组各四题且无请求错误，题序/实际 seed/模型与模板身份核验通过。
- 基座自然停止 15/16、触顶 1/16、严重重复警戒 5/16、hard pass 5/16、ARC 0/8、
  Hit@30% 5/16、旧 usable 3/16。自然停止中有四份严重重复；未签署文学质量结论。
- 本轮服务已退出、显存已释放。没有启动 AutoDL/训练/AGY，没有读取 blind。
- M1 仅基座部分完成，B1/B10 各 16 次仍待运行，不能宣布训练增益、候选排序或阶段放行。
  下一步是短时云端执行既有转换包、同步校验并关机，然后本地补 32 次；不重训。

> **2026-10-03 判读补充，不改变下面的开机就绪状态：**任务指导已同步区分有效扩写收益
> 与篇幅遵循。超软目标不单独判整体失败；`[0.85, 1.18]` 只是近等长诊断标记。
> 主 Agent 才能依据原文签署文学收益，子 Agent 不自动删稿/压缩/重写。循环、触顶、
> 格式、单元边界及冻结数据验收不放宽。旧 Hit@30%、usable、失败和产品门原样保留；
> 下一步仍为已有 B1/B10 转换、同步关机及本地 M1，不扩产、不重训、不进入 DPO/RL。
> 决策见 `review_decision.md` 顶部，依据见 `research/length-quality-tradeoff-review-20261003.md`。

## 2026-10-03 开机就绪：M0 修复与 M1 转换包已完成

- 公共测量契约：`benchmark/sparkbench/measurement.py`，逐题 SHA256 派生实际 seed；
  不含模型身份和题序。HF 串行生成前重置，Q8 不再使用 seed+index。批量 HF 仍只作吞吐
  诊断，不宣称与串行质量评测等价。训练随机种子与 loss 未改。
- Q8 显式发送 k40/min_p.05/presence0/frequency0/repeat1/DRY0；HF 明确 k40/min_p.05/
  repetition1，并记录 presence/frequency/DRY 不受 HF 支持，不冒充后端等价。
  行级记录实际 seed、消息摘要、解码和停止来源；取消/未知终态不计完成。
- 本地冻结包：`artifacts/measurement-review-20261003/m1-package/`，两个真实 adapter
  的权重哈希与 finite 检查通过；基座逐 shard、配置、tokenizer 指纹齐全。任务集四题，
  repeat seeds 3407–3410，共 48 次，M1 尚未运行。包约 330MiB。
- 尚无 B1/B10 的可靠 true-merged Q8。本机约 24GiB 空闲 RAM，不用 CPU 分页合并去赌。
  下一步开云仅做已有候选 true merge/Q8 转换，复用 `p3_training_smoke.py` MTP 与 export
  gate、`diagnose_adapter_once.sh` 有限性/真实加载门。不是下一轮训练。
- 命令入口：`autodl/run_m1_conversion_once.sh`；操作单：
  `autodl/README.m1-conversion.zh-CN.md`。默认 dry-run，不自动关机，完成同步校验由
  监控任务关机。数据盘需约 75GB 空闲，不足报告，禁止删除历史产物。
- 两候选 Q8 下载合计约 18–20GB，BF16 merged 留云端，不下载。同步三份 PASS 报告、
  Q8、输入清单、加载日志与 SHA256SUMS 后关机，再跑本地同后端多 seed 评测。
- 本轮没有访问付费实例或启动 GPU。远端路径/解释器/磁盘和实际转换必须开机后验证；
  本地 dry-run 不代表远端部署门已过。主项目与 Git 状态均未修改。
- 测试证据：定向测量、HF runner、停止分类、转换身份、MTP/整模/finite/validator 回归
  通过；扩大测试发现 `unsloth` 环境缺 FastAPI，影响历史数据装配四例及冻结委任测试的
  收集，不修改主项目或给环境补装无关依赖。详细计数见本轮最终汇报。

## 2026-10-03 当前主线：测量复核完成，进入 M0 与本地同后端多 seed 准备

主 Agent 已核验用户提供的独立审计，正式决定见 `review_decision.md` 顶部、
`execution-plan.md` §0 和 `research/measurement-and-route-review-20261003.md`。

- 撤销下一次 B10 单题付费反事实入口；当前先修逐题 seed/解码记录，再做匹配部署对照。
- 事实纠偏：96 条报告的“旧 B1 Q8”是 27 条 A3，不是 32 条 B1。两个 B10 单 seed 结果
  同 adapter/预算却因题目位置和未重置 RNG 等存在混杂，不能用于锚点因果归因。
- B1 与 B10 原始 adapter 实际都在本地 Git 忽略目录，权重 SHA256 与训练清单匹配：
  `artifacts/b1-20260915-unattended/output/sft/checkpoints/adapter/`、
  `artifacts/b10-stop-anchor-112-20260916-official/sft/checkpoints/adapter/`。
  无需为了取权重开 AutoDL；匹配 Q8 部署仍待核验，不能默认 LoRA GGUF 与 true merge 等价。
- B1 旧生成用当前 validator 重算仍为 ARC `4/4`、自然结束 `7/8`、Hit@30%/usable `6/8`。
  这是旧 HF greedy/6,144 预算的结果，不与 B10 sampling/12,288 直接相减。
  派生结果在 `artifacts/measurement-review-20261003/b1-current-validator/`，未覆盖旧分数。
- 下一执行顺序：M0 纯 CPU 代码/测试 → 本地部署身份与完整性 → M1 四公开题 × 基座/B1/B10
  × 四 repeat seeds，共 48 次；只给必要的比较补到八 seeds，不读 blind、不扩 AGY、不重训。
- 本轮没有修改评测运行代码，没有加载 GPU、训练或远端操作；仅研究落盘和历史离线重算。
  不能把 M0/M1 标为已完成。本轮未查询 AutoDL 实时状态；旧关机证据保留在历史节点。
- 文档检查发现既有非本轮入口的三个断链：`research/paper-roadmap-and-novelty-audit.md`
  （两处引用）与 `research/post-training-beginner-guide.md`（一处引用）。当前文件不存在，
  未擅自删除引用或编造替代文档；新研究入口链接另行验证。

## 2026-09-26 历史主线：本地题面反事实已完成（后续放行已被 10-03 撤销）

同 HF INT8、同 seed、同真实 SparkArc context 的基座/B10 哨兵已完成并关机。B10 在
`dev_real_01_l1200` 上通过严格格式和反退化门，正文 `1,033/1,200`；在
`dev_real_07_l3600` 上完成约 `1,641` 个计数字符后进入“`一秒。`”机械循环，最终触顶，
正文 `8,325`，8-gram 重复 `0.8475`，重复段比例 `0.9858`。完整原始产物位于
`artifacts/autodl/sparkpen-matched-public-20260926/`，AutoDL 已停机。

训练集只读审计没有发现对应的表面复读：去除 ARC 结构行后，52 条剧本的重复段均值为
`0.0005`、最大 `0.0143`；精确短句“`一秒。`”和“`秒针每隔一秒跳动一次`”在 112 条
assistant target 中均为 0 次。随后在本地 Q8 基座上只替换 guidance 中重复的当前单元关键对白：
正文由 `2,170` 增至 `2,744`，8-gram 重复率由 `0.0294` 降至 `0.0132`，两者均自然 EOS；
这支持题面锚点会改变字面展开倾向，但未在基座上重现 B10 的无限循环。详见
`execution-plan.md` §0.6、`research/b10-training-repetition-audit-20260926.md` 与
`research/b10-anchor-counterfactual-result-20260926.md`。

下一步只准备一次 B10 adapter 的同 HF INT8、同 seed/采样/65K/12K 单题反事实配对；不跑完整
dev、不扩 AGY 数据、不恢复 EOS 搜索、DPO/RL 或 27B 迁移。AutoDL 当前仍关机，未产生云端费用。
执行入口为 `autodl/run_b10_anchor_counterfactual_once.sh`；它默认 dry-run，显式 `--execute`
后只运行一条 B10 adapter 反事实题，并在输出中保留原始生成、评测报告、输入哈希和显存字段。

## 2026-09-25 历史主线：匹配对照准备中

路线已从“再造一题并继续容量诊断”切换为一次有限、可归因的公开对照。已有 B10 adapter
与身份明确的未训练 `Qwopus3.5-9B-v3` 必须使用同一 HF INT8 后端、chat template、真实
SparkArc context、65K/12K 生成信封、`temperature=0.6`、`top_p=0.95` 和固定 seed。
第一阶段先使用现有 8 条公开 dev，两个模型各跑 2 个 seed；先用 4 个哨兵检查载入、解析、
严重循环、截断和工具/保存闭合。哨兵通过后才考虑增加 4 条训练项目隔离的公开 Story Unit，
避免为了凑数量先产生云端费用。

本轮报告拆成流程完成率、生成可靠性、任务/篇幅遵循和文学偏好四层。窄字数命中不能代表
文学质量，单篇普通审美争议不能阻塞批量；触顶、严重复读、工具未落盘、跨单元和数据/模型
身份错误属于阻塞项。已有身份不匹配的结果可以作为历史证据，不能直接计算 SFT 增益。

**执行顺序：**先在本地准备并冻结 manifest、任务隔离、模板/mask/EOS、采样和输出目录；
若本地无法运行 HF INT8，再启动 AutoDL，只执行上述匹配对照或一个已批准训练候选。云端
必须保留原始生成、评分、显存和退出码，完成后关机。当前不启动 B11、EOS 搜索、AGY 扩产、
DPO/RL、blind 调参或 27/32B 迁移。

云端执行脚本已准备为 `autodl/run_matched_public_probe_once.sh`。它要求传入全新
`SPARKPEN_OUTPUT`，默认寻找 `/root/autodl-tmp/unsloth/models/qwopus-v3` 和
`/root/autodl-tmp/unsloth/inputs/b10-d2-adapter/adapter`；若 B10 adapter 不在持久数据盘，
先同步 adapter，再运行脚本的 `--dry-run`。本轮 formal runner 只评测正文和确定性指标，
工具/保存闭合字段会明确记录为 `NOT_MEASURED_BY_FORMAL_RUNNER`。

## 2026-09-24 最新执行节点：多事件高容量 Story Unit 本地诊断完成，未授权开云

- 从未进入当前 dev/blind 的 `real_09` 真实种子构造独立 `capacity_real_09_attic_l6000`；真实 SparkArc prompt、世界观、角色卡、StoryMemory 和 novel parser 均复用，未进入训练集或正式分数。
- 本地 `qwopus-v3-q8_0.gguf` 运行：llama-server `n_ctx_slot=65,536`、Flash Attention、单 slot、`temperature=0.6/top_p=0.95`、seed `3407`、`max_tokens=12,288`。服务日志确认 65K 实际生效，单题 `50.5s`，完成后自动停服。
- 结果：正文 `2,739/6,000`，自然 EOS、未触顶、严格格式 PASS、8-gram 重复 `0.0093`、段落重复 `0`；相对短缺 `54.35%`。原文发现第二张显影画面提前出现祖母/父亲，属于上下文边界风险，机器格式门无法覆盖。
- 结论：多事件题仍在约 2,700 字收束，支持当前基座存在长端停止/事件展开不足信号，但单题单 seed、无同后端 adapter，不能计算 SFT 增益或排除提示词构造因素。
- 下一节点：若要付费，只在 AutoDL 用同一 HF INT8 后端做原版基座 vs B10 adapter 的同题同 seed 哨兵；若 B10 不明显延长，转向长端数据分布/事件密度；不恢复 EOS 权重搜索、DPO/RL 或大批量训练。
- 证据：`research/local-capacity-calibration-20260924.md`、`artifacts/local-capacity-calibration-20260924/capacity-diagnostic-manifest.json`、`artifacts/local-capacity-calibration-20260924/q8-baseline/`。

## 2026-09-24 最新执行节点：本地 Q8 容量校准已完成，未授权开云

- 使用公开 `dev_real_07_l3600`，原版 `qwopus-v3-q8_0.gguf`，llama-server 65K 上下文、
  `temperature=0.6/top_p=0.95`、实际 seed `3407`，只运行一题。
- 基座自然 EOS，严格格式 PASS，正文 `2,170/3,600`，无触顶，8 字 n-gram 重复
  `0.0294`，耗时 `40.388s`；长度门和 `usable` 仍 FAIL。
- 该结果与 B10 HF INT8 + LoRA 的 `2,204/3,600` 接近，但后端和 adapter 不同，不能写成
  SFT 对照结论。更合理的解释是旧题自然事件容量约在 2,000 多字。
- 原始报告：`research/local-capacity-calibration-20260924.md` 和
  `artifacts/local-capacity-calibration-20260924/`；本地 Q8 服务已停止。
- 当前仍不启动 AutoDL。下一步先本地冻结一条多事件、明确离场的新 Story Unit 题并完成容量/边界审计。

## 2026-09-24 最新执行节点：同 adapter context A/B 已完成，云端已关机

- 入口：`autodl/run_context_projection_probe_once.sh`；投影构造：
  `benchmark/independent_eval/project_current_unit.py`。公开原题和历史 A 结果均未覆盖。
- 两个候选分别以自身 adapter、相同题/seed/sampling/65K/12K/batch 1 运行投影组。
  B10：`2,204→3,213` 字符，均自然 EOS；B11：`14,955→15,484` 字符，均触顶。
  B11 投影组没有提前引入笑脸实体，但仍严重循环；B10 新增长度含机械枚举，不能写成
  文学质量提升。研究结论见 `research/context-projection-ab-result-20260924.md`。
- 原始生成、报告、score、投影 manifest、运行日志与退出码已同步至
  `artifacts/context-projection-ab-20260924/`；本地逐项 JSON/任务/配置/adapter 核对通过。
  云端退出码 `0`，独立 SSH 检查显示连接已关闭。AutoDL 控制台是否停止计费仍以平台显示为准。
- 指定的 GPT 6 Luna max 子 Agent 连续遇到模型服务 503，未能实际接管监控；本次改由
  本地确定性守护脚本 `.tmp/watch_context_projection_31935.ps1` 低频监督、同步并关机。
  不能把此记录写成子 Agent 完成了监控。
- 当前入口转 `execution-plan.md` §0：本地设计一题多事件、明确离场的 3600 字符
  Story Unit 公开诊断题并先审事件容量。此刻无需启动 AutoDL，不恢复 B11 训练。

## 2026-09-24 历史研究节点：B10/B11 原文已验收，等待同 adapter context 归因

- B10/B11 两份原始生成已经同步并由 Astra 复核，见
  `research/b10-b11-raw-text-acceptance-20260921.md`。下方 2026-09-21 节的“原文未同步”
  与“下次先拉回”均是当时状态，不再执行。
- 研究范围扩至约 4–32B 的可负担部署模型；9B 仍是当前实验基座。POLARIS 等新论文改变了
  “文学能力必须 SFT→DPO→RL”的绝对说法，但**没有**授权立即 RL 或扩大算力。
- 当前入口是 `execution-plan.md` §0：同 adapter 上下文归因。B10 A/B 只问长度/事件展开，
  B11 的禁入实体泄漏需 B11 自身 A/B，不能跨 adapter 推因果。完整判断见
  `research/posttraining-capability-boundaries-20260924.md`。
- 本节点未训练、未启动 AutoDL、未改 SparkArc 主仓库。引文原站身份已核对；OpenAlex 429
  导致自动引文/撤稿核查未完成，详见
  `research/raw/posttraining-strategy-20260924/citation-verification.md`。

> 本文件是运行状态与任务交接面板，不是研究学习日志。这里可以保留可恢复执行所需的
> 命令、配置、资源、产物和失败状态；不要把每次轮询、重试、SSH、同步或关机过程复制到
> `research/learning-log.md`。只有终态改变研究判断时，才把结果按
> `workflows.md` §10.1 提炼为一个研究节点。

## 2026-09-21 最新节点：高容量长题快筛完成，B11 淘汰，B10 未晋级

- 已在公开 `dev_real_07_l3600` 上按相同
  `temperature=0.6/top_p=0.95/seed=3407/65K/12K/batch=1` 顺序评测 B10 EOS×1 与
  B11 EOS×16；只推理，不训练、不读 blind、不 merge/Q8。远端入口正常退出并已关机。
- B10：自然 EOS、格式通过、反退化通过，正文 `2,204/3,600`，相对误差 `38.78%`，
  `ngram_repeat=0.0041`、可见正文段落重复 `0.0833`。它距离 Hit@30% 下界 2,520 字符还差
  316 字，故长度门与产品门均失败，`usable=0`，不授权三 seed。
- B11：生成满 `12,288` tokens、无 EOS，正文膨胀到 `14,955` 字符，
  `ngram_repeat=0.8320`、可见正文段落重复 `0.8738`。反退化、长度和产品门全部失败；结合此前
  greedy 与低容量题 sampling 结果，EOS×16 路线淘汰。
- 该结果说明 B10 在高容量题上比 B11 稳定，但不能证明 B10 已通过产品门或文学质量提升。
  监控执行者关机前核验了全部 JSON，却未拉回原始 `sft_generations.jsonl`；因此本轮语义完整性、
  第二人称质量、是否靠冗余接近 2,204 字仍为 `unknown`，禁止补写主观文学结论。
- 远端证据保留在
  `/root/autodl-tmp/unsloth/outputs/sparkpen-b10-b11-capacity-probe-seed3407-20260920/`。
  下次开机的第一步是拉回该目录的轻量报告与两份原始生成，再做 Astra 文学验收；验收前不启动
  新训练、扩数据、三 seed、blind、merge/Q8、DPO/RL 或 27B。
- 正式机器结果报告：`research/b10-b11-capacity-probe-result-20260921.md`。

## 2026-09-20 最新节点：B10-D2 已完成，转高容量长题快筛

- B10 EOS×1 final 已在 `dev_real_02_l3600` 上完成部署一致 sampling：
  `temperature=0.6/top_p=0.95/seed=3407/65K/12K`。结果自然 EOS、严格 ARC 通过，正文
  `1,250/3,600`，`ngram_repeat=0.0045`，可见正文段落重复 `0.0`，`usable=0`。
- 文学复核确认输出在“检查三处涂改、确认暗码、带走密卷”后自然收束，不是突然截断。
  B11-D1 的 `1,497` 字也没有相称的新增剧情推进。当前证据不能把两者欠写直接归因于训练数据，
  因为该低张力、单人静态勘验任务本身缺少承载 3,600 字的事件链。
- `dev_real_02_l3600` 保留为低容量场景的自然收束/防注水诊断题，不再单独承担 3,600 字长度
  主门。哨兵已拆分反退化门、Hit@30% 长度门和产品质量门，避免“自然 EOS + 低重复”被误写为
  候选质量通过。
- 下一步只冻结 `dev_real_07_l3600` 的 B10/B11 同 seed sampling 双候选快筛。该小说单元含
  坠落、污染、自检、计时锚定和纪律建立，事件容量明显更高。一键 runner、质量门与本地
  契约测试已经通过；该历史授权已于 2026-09-21 执行完毕，结果见顶部最新节点。执行中未训练、
  未扩数据、未读 blind、未 merge/Q8。
- 正式结果与分支条件见
  `research/b10-d2-sampling-and-capacity-result-20260920.md`。
- 执行入口：`autodl/run_b10_b11_capacity_probe_once.sh`。需要 B10/B11 两个既有 adapter 路径和
  一个全新输出目录；固定公开题、sampling、seed 3407、65K/12K 与 batch 1。

## 2026-09-20 历史节点：长生成论文复核与重复指标纠偏

- 已完成 13 篇全文复核与引用核验，结果为 `13 verified / 0 mismatched / 0 not_found /
  0 retracted`。正式结论见
  `research/long-generation-repetition-strategy-review-20260920.md`，全文与逐篇笔记见
  `research/raw/long-generation-control-20260920/`。
- 发现正式 validator 的 `duplicate_paragraph_ratio` 错把 ARC 源码中的重复 `[旁白]` 标签计为
  正文段落重复。现已改为与 n-gram 相同，只在解析后的可见正文上计算；两个公共入口回归测试
  分别守护“结构标签不计重复”和“真实正文复读仍被检测”。
- B11-D1 用新口径重算：`dup_para_ratio=0.0222`，不是旧值 `0.4444`；`ngram_repeat=0.0063`
  不变。该题仍因正文仅 `1,497/3,600`、相对误差 `58.42%` 而不可用。旧 gate 的“段落重复
  超阈值”解释失效，新的失败归因为自然 EOS 后严重欠写、语义复述与叙事展开不足。
- B10 的机械循环结论不受影响：两题可见正文段落重复约 `0.9157/0.8637`，8-char n-gram
  重复 `0.9218/0.8056`，均为真实复读。
- B10-D2 已按上述配置完成，结果见本文顶部最新节点。
- 产品主评测改为部署一致 sampling；greedy 降为退化压力诊断。单 seed 只用于快筛，晋级候选
  至少三 seed。EOS×4/×8 搜索继续暂停。

## 2026-09-20 历史节点：B11-D1 原始 gate（重复率解释已被上方纠偏）

- 为区分 B11 greedy 失败与部署侧解码差异，formal runner 的 `evaluate` 新增显式
  `--temperature`（默认 `0`）和 `--top-p`（默认 `1`）。`temperature=0` 保持
  `do_sample=false`；正值才启用采样并透传 `temperature/top_p`。参数范围、实际模式和
  数值均写入 `run_config.json`、`eval_report.json` 的 `config` 与生成汇总；训练入口和历史
  默认未改变。
- D1 使用 B11 final adapter、公开 `dev_real_02_l3600`、65K/12K、batch 1、seed `3407`、
  `temperature=0.6`、`top_p=0.95`。远端目录：
  `/root/autodl-tmp/unsloth/outputs/sparkpen-b11-d1-decode-t06p095-seed3407-20260920-agent2/`；
  本地证据：`artifacts/b11-d1-decode-t06p095-seed3407-20260920-agent2/`。
- 结果为 `EARLY_STOP` / quality gate `FAIL`。该题自然 EOS，未触顶，严格格式通过；正文
  `1,497/3,600` 字符，`ngram_repeat=0.0063`，但 `duplicate_paragraph_ratio=0.4444`
  超过 `0.30` 门限，因此 `usable=0`。score-only 基础评分文件本身为 `PASS`，但
  `length_fit_30=0`，不能改变哨兵质量结论。
- 按首题失败规则没有运行 seed `3408/3409`，也没有扩展其它题；没有读取 blind、训练、
  merge/Q8、AGY、DPO/RL 或 27B。D1 只说明采样能改变 greedy 的“无 EOS/高 ngram 复读”
  形态，不能覆盖 B11 greedy `FAIL`，也不是严格产品证明。
- 证据拉回后已执行 `shutdown -h now`；随后 SSH 复核为 `Connection closed by ... port 20842`，
  远端实例已不可用。

## 2026-09-20 最新节点：B11 训练通过，首题质量哨兵早停

- 远端输出根目录：`/root/autodl-tmp/unsloth/outputs/sparkpen-b11-eos16-112-20260920-agent2-fused/`。
  训练报告为 `PASS`：112/112 steps、112 samples、batch 1、EOS×16、`eval=NOT_RUN`、
  `merge=SKIPPED`、final adapter 独立重载 `PASS`；step-56 与 final adapter 均已保存。
- 训练峰值显存证据为 `28,322,525,696 allocated / 31,566,331,904 reserved` bytes；训练 run
  内没有 blind 文件，merged 目录不存在，GPU 进程已退出。
- 首次远端尝试因自定义 PyTorch `cross_entropy(logits.float())` 额外申请约 9.86 GiB 而 OOM；
  已将 CUDA 路径改为复用 Unsloth `Fast_CrossEntropyLoss`，保持 EOS×16 数学口径不变。修复后
  正式训练完整通过，峰值回到既有 32GB 配方范围内。
- 三题 HF sentinel 固定信封执行：`dev_real_02_l3600` 首题触发 `EARLY_STOP`，没有继续生成
  后两题。首题无 EOS、触顶 12,288 tokens、严格格式失败（`parenthetical_action`）、
  `ngram_repeat=0.7792`、`duplicate_paragraph_ratio=0.8307`；质量门为 `FAIL`。
- 因质量门失败，不支持 H1；没有运行完整 dev、score-only、merge/Q8、blind、AGY 或关机。
  详细 gate：`.../hf-sentinels/sentinel_gate.json`，逐题分数：
  `.../hf-sentinels/hf/eval/sentinel_scores.jsonl`。

## 2026-09-20 B11 EOS×16 本地设计门与执行记录

- B11 已冻结为 B10 完全相同的 112 条数据与顺序；唯一训练变量是
  `--loss-scheme eos --eos-weight 16`。配方固定为 `112 steps / 1 epoch / lr=5e-5 / batch 1 /
  16K / INT8 LoRA + BF16 / seed 3407 / checkpoint 56`。
- 本地 EOS 审计已完成：assistant target 共 `263,294` tokens、112 个 EOS、范围 `843–4,533`；
  普通 token 池 EOS 占比 `0.042538%`，EOS×16 加权占比约 `0.676293%`。实现明确在 causal
  shift 后对最后 EOS label 使用权重 16，uniform 路径保持模型内置 mean CE。
- 新增 `autodl/run_b11_eos16_once.sh`，复用 B10 冻结检查器；强制检查 eos×16、step-56、
  final adapter、reload、显存证据，并拒绝训练入口的 baseline/dev、blind、merge/Q8。
- 新增 `autodl/run_b11_hf_sentinels_once.sh` 与 formal runner sentinel 模式。三题固定
  `dev_real_02_l3600 → dev_real_07_l3600 → dev_real_01_l1200`、65K/12K、greedy、batch 1、
  seed 3407；逐题离线评分，触发无 EOS/触顶、格式失败、重复率 `>=0.30` 或短题正文 `<840`
  即 `EARLY_STOP`。
- 本地聚焦测试结果：B11 Python 测试 `15 passed`（默认环境 9，加 Torch 环境 6）；两个入口
  `bash -n`、相关 Python 编译、`git diff --check` 和 B11 两个 dry-run 均通过。首次远端
  OOM 后已复用 Unsloth fused CE 修复并完成正式执行，未覆盖 B10 证据、读取 blind、merge/Q8
  或关机。
- 研究设计见 `research/b11-eos16-loss-design-20260920.md`。云端只执行 B11 训练与允许范围内
  的逐题哨兵；训练或哨兵终态后再登记 H0/H1，不自动扩展完整 dev。

## 2026-09-17 最新节点：B10 训练成功但终止救援失败，转 B11 loss 设计门

- B10 已完成 `112 steps / 1 epoch / lr=5e-5 / batch 1 / 16K / INT8 LoRA + BF16`；训练
  `PASS`，step-56、final adapter 和 final 独立重载均 `PASS`。训练本体 `986.03s`，吞吐
  `1152.53 tokens/s`；峰值 allocated/reserved 为 `28,323,202,560/32,954,646,528` bytes。
- final 按权威 `65,536 context / 12,288 max_new_tokens / greedy / batch 1` 先跑两个长题。
  两题都触顶且无 EOS，正文为 `13,062/15,361` 字符，n-gram/段落重复分别为
  `0.9218/0.9119` 与 `0.8056/0.8574`；自然结束、长度命中和 usable 均为 `0/2`。
- 评测包装进程在第三题前意外退出，未形成原定三题总报告；这不影响预注册淘汰决定，因为
  任一长题复现机械循环即淘汰。已对两条完整原始生成补做独立离线评分并保存 partial 报告。
- final 相比 B9 final 出现强度回归，故按预注册分支补评 step-56 的最难 ARC 一题。step-56
  此前已实际看过 `10/16` 条新增短锚点，但该题仍在 `12,288` tokens 触顶、无 EOS，正文
  `13,615` 字符，严格 ARC 解析为空，n-gram/段落重复为 `0.8124/0.8232`，usable `0/1`。
- B10 证伪的是强命题“仅加入 16 条短 `u04` 终止锚点足以修复长端停止”。它没有证明所有
  边界数据都无效，也没有区分 EOS 单点监督稀释与完整收束段监督不足。下一阶段为本地 B11
  设计门：先选择一个 loss 变量并建立过早 EOS/短输出退化护栏，再决定是否付费重训。
- 本地产物位于 `artifacts/b10-stop-anchor-112-20260916-official/`；final、step-56 adapter 与
  原始生成已和远端 SHA256 对齐。正式结果见
  `research/b10-stop-anchor-rescue-result-20260917.md`。不读 blind、不进入 DPO/RL/27B。

## 2026-09-16 历史节点：B10 112 条终止锚点配方冻结并上云

- B10 复用原 96 条，并加入此前因中长专项而隔离的 16 条 R2 短控制，组成 112 条唯一正例。
  锚点为 16 个既有项目的 `u04`，小说/剧本各 8 条，目标 `900 x 8 + 1200 x 8`；没有调用
  AGY、没有 oversampling、没有自定义 loss，也没有新增 split 项目。
- 本地全量门通过：data audit `112/112`，真实模板下 deterministic/structure、prompt mask、
  非空 assistant target、EOS 监督均 `112/112`，最大完整序列 `12,954 < 16,384`，精确重复
  与高近重复均为 0。正式 prelaunch 已识别 `112 train / 112 steps / checkpoint 56`。
- 训练配方固定为 `1 epoch / 112 steps / lr=5e-5 / batch 1 / 16K / INT8 LoRA + BF16`；
  step-56 和 final 均保存。入口：`autodl/run_b10_stop_anchor_112_once.sh`。
- final 训练后先运行 `autodl/run_b10_hf_sentinels_once.sh`，固定三题、65K/12K、greedy、
  seed 3407、权威串行 batch 1。三题全部自然 EOS、格式通过、零严重重复、零跨单元且至少
  2/3 长度命中才进入完整 8 题；不再用 batch>1 做晋级判断。
- 解释边界：16 条锚点均为 `u04`，直接检验自然 EOS/短输出切换，对任意中间 Story Unit
  边界只提供间接证据。B10 是候选搜索；成功后再做严格消融，失败后才考虑中间边界新数据或
  EOS/收束段 loss。设计见 `research/b10-stop-anchor-rescue-design-20260916.md`。
- 当前不读 blind、不进入 DPO/RL/27B。AutoDL 开机后先同步冻结包与当前代码，再 dry-run，
  通过后立即训练；无需在云端重复 baseline。

## 2026-09-16 历史节点：B9 step-48 亦失败，转数据/损失单变量修正

- B9 step-48 的权威串行三题结果为 `format=1/3、length=0/3、usable=0/3`：一个 ARC 长题
  12,288 tokens 触顶机械循环，另一个 ARC 虽自然 EOS 但严格解析失败且正文只有 347 字符；
  小说自然 EOS但仅 1,502/3,600 字符，并越过当前 Story Unit。step-48 不具备晋级价值。
- 同 checkpoint 的 batch=3 性能实验出现显著输出漂移和序列重启，不能作为串行 greedy 的
  质量等价后端。其峰值 allocated/reserved 为 `23.56/24.57 GB`，现场余约 8.5GB；有效吞吐
  仅从 `5.458` 提高到 `6.182 tok/s`，wall time 仅缩短约 1.4%，远非三倍加速。
- batch=5 按 reserved 增量粗略外推已接近 32.76GiB 物理上限，不能因一次余量就宣称安全；
  batch=4 也没有必要为已失败候选继续付费验证。HF batch 暂只允许独立性能试验，权威质量门
  保持 batch=1，直到完成逐题等价性验证。
- step-48 协议尚未学稳且偏短，final 协议学会却严重循环/越界，说明当前纯步数和学习率路线
  没有产生可用甜点。下一阶段停止 B9，设计数据/损失的单变量修正：优先短 ARC 自然终止锚点
  与 Story Unit 明确边界对照，再决定是否需要 EOS/收束段加权或短样本 oversampling。
- AutoDL 已执行 `shutdown -h now`；平台计费状态仍以控制台为准。本轮不读 blind、不 merge/Q8、
  不训练、不启动 27B。

## 2026-09-16 历史节点：B9 final 已淘汰，转 step-48 零训练成本归因

- B9 已完成同一 96 条的 `96 steps / 1 epoch / lr=5e-5` 训练；训练、step-48、final adapter
  与独立重载均通过。训练耗时 `1103.40s`，峰值 allocated/reserved 为约 `28.33/31.74 GB`。
- B9 final 在正式 HF INT8+adapter、65,536 context、12,288 completion-token 信封下完成三题：
  两道 ARC 题均触顶并出现严重机械循环；小说题自然 EOS、长度命中且低重复，但语义上越过
  当前 Story Unit。机器 `hard/format=3/3` 不能代表产品可用，人工边界复核后约为 `0/3`。
- final 已淘汰：不跑完整 8 题、不 merge、不转 Q8，也不继续只调学习率或训练步数。下一步先
  评测已存在的 `sft/checkpoints/step-000048`，用同三题判断较弱累计更新是否仍循环；这是低成本
  方向诊断，不包装成严格单变量消融。
- HF INT8+adapter 用于直接读取任意 LoRA checkpoint，避免每个 checkpoint 都支付 BF16 merge、
  GGUF 转换和整模传输成本；最终候选仍必须用 true-merged GGUF Q8_0 + llama.cpp 做部署同后端门。
- formal HF runner 已支持单模型实例左填充 batch；下一次 step-48 三题指定 batch=3，并记录每批
  任务、吞吐和峰值显存。三道题无法真实验证 batch=4；只有 step-48 三题过门、进入完整 8 题时，
  才在显存证据允许下使用 batch=4。不得启动三个或四个独立模型进程。
- 若 step-48 仍失败，停止纯超参路线，进入数据/损失修正：补少量短 ARC 停止锚点与单元边界
  终止对照，并在 EOS/短样本 oversampling 等方案中一次只选一个主要变量。
- 最近端点 `connect.nmb1.seetacloud.com:13117` 已返回 `Connection refused`，符合关机状态；
  batch=3 的 GPU 峰值与吞吐尚未实测，不能把 CPU 假模型回归写成云端性能结论。

## 2026-09-16 历史节点：B8 已完成，B9 已冻结

- B8 已完成 `48 steps / 0.5 epoch / lr=1e-4`。云端 HF INT8 三题均触及历史 3,072-token
  诊断围栏；两个输出已出现明确机械循环，B8 不具备部署价值。由于围栏来自本地 fail-fast，
  三题未 EOS 不能外推为正式 12,288-token 预算下仍不会结束。
- 当前推理资源边界已经分开：本地 GGUF Q8_0 可稳定使用 65,536 总上下文；HF INT8+adapter
  在本地会进入 WDDM 共享内存，在 32GB 云端仅占约 16GB；训练配方峰值约 28.1GB allocated、
  32.1GB reserved。训练继续使用 16K/batch 1，云端 HF 评测使用 65K/12K 正式信封。
- B9 已冻结为同一 96 条、`96 steps / 1 epoch / lr=5e-5`，其余训练变量不变；保存 step-48
  与 final。入口为 `autodl/run_b9_96_step96_lr5e5_once.sh`，训练通过后运行
  `autodl/run_b9_hf_sentinels_once.sh` 三题公开 dev，不跑 baseline、不读 blind。
- formal HF 默认生成预算已从 6,144 统一为 12,288；离线评分默认上下文已从 16,384 统一
  为 65,536。B8 的 3,072 脚本只用于历史复现，不得作为当前云端价值门。
- 该节点的 SSH 阻塞后来已经解除，B9 训练与 final 三题评测均已完成；以本文件顶部最新节点为准。

## 2026-09-16 已完成节点：step-96 仍有长端循环，转数据/EOS 审计

- B6 已在本地完成 step-96 的 HF INT8+adapter 诊断。`dev_real_02_l3600` 在 3,072
  completion tokens 触顶，实际正文 1,412 字符，n-gram/段落重复率 `0.5256/0.5634`；
  `dev_real_07_l3600` 在 2,965 tokens 自然 EOS，正文 2,507 字符，重复率低。
- 1,200 正对照自然 EOS，但正文只有 675 字符。原始单题 gate 沿用旧 A1 语义写出过
  `PROCEED_CLOUD_MERGE`；该状态已判为不适用于 B6，多题诊断现强制 local-only，并以
  `cloud_merge_authorized=false` 作为机器边界。不得用旧单题 JSON启动云端部署。
- B6 没有形成“第二 epoch 过训”的受控证据：step-96 使用 HF/3,072，final 使用
  Q8/12,288，且 step-96 自身仍有一题机械循环。step-96 不进入云端 merge/Q8。
- **当前唯一执行入口：B7。**只读审计 96 条冻结数据的长条件/真实正文长度、完整 token、
  EOS 监督与结束段形态；不调用 AGY、不训练、不开 AutoDL、不读取 blind。审计后只选择
  一个主要修正变量。

## 2026-09-16 已完成节点：96 条 final 协议阳性，但长端回归

- 96 条中期 SFT 已完成：INT8 LoRA、BF16 compute、rank/alpha 16、16K、batch 1、
  2 epoch / 192 steps。训练本体 1,626.637 秒，final adapter 重载 PASS；BF16 true merge、
  Q8_0 `--no-lazy`、finite、Qwen3.5 MTP 与 llama.cpp health 均 PASS。
- 官方产物位于 `artifacts/r2-r3-b1-96-20260916-official/`；本机复算远端 SHA256 为
  36/36 MATCH。Q8 SHA256 为
  `7fa56bc288c6e463c7cde961c04ab1a207dee8d931e173d6232914b887f80020`。
- 远端已经执行 `shutdown -h now` 且 SSH 拒绝连接；平台是否停止计费只以 AutoDL 控制台
  为准。
- 本地相同 llama.cpp/Q8 后端的公开 dev 已完成：hard pass `8/8`、ARC `4/4`、自然结束
  `6/8`、长度 +/-30% `2/8`、usable `2/8`。相对原版 `3/8`、ARC `0/4`，协议学习
  明确阳性；相对原版和旧 B1 的长度 `4/8`，长度/停止回退。
- 两个 3,600 字符任务都触及 12,288-token 上限并机械复读；正文为 11,970/14,074 字符，
  n-gram 重复率为 `0.9532/0.8522`。1,800/2,600 档普遍过短。Astra 文学抽样不支持通用
  文学能力提升，最长档明确退化。
- **当前唯一执行入口：**不要扩数据、重训 final、进入 RL、读取 blind 或启动 27B。先用
  已同步的 `sft/checkpoints/step-000096` 跑两个 3,600 故障题和一个 1,200 正对照。若
  step-96 不循环，再决定是否支付云端 true merge/Q8；若仍循环，转数据长度条件/EOS 审计。
- 正式报告：`research/r2-r3-b1-96-mid-sft-evaluation-20260916.md`。

## 2026-09-15 最新节点：R3 缺口闭合，96 条中期 SFT 有条件放行

- `gemini-3.8-flash-high` 连续在完整种子任务末尾返回服务端 503；按负责人授权，本轮临时
  回退 `gemini-3.7-flash-high` / `effort=high` 并改为单路串行。未修改 SparkArc 主工程、
  AgentMatchBox、网关或线上模型绑定。
- R3 已补齐 4 个全新项目、16 条中长 specialized Story Unit；parser gate `4/4 PASS`、
  raw audit `16/16 PASS`。Astra 分层阅读 8/16 并核对全部首尾：达到中期协议/长度 SFT
  文学底线，未见 3.7 特有整批净退化；但仍有煽情模板、伪精确专业参数、说明书化和个别
  法律/工程现实性风险，不能宣称通用文学能力提升。
- 最终 SFT 口径为旧 R2 中长 48 + R3 中长 16 + B1 32 = **96 条**。旧 R2 的 16 条短控制
  继续隔离；`data_audit=96/96 PASS`、context preflight deterministic/structure 均
  `96/96 PASS`，最大完整序列 `12,954 < 16,384`，跨批去重与 train/dev/blind 项目泄漏
  均 PASS。
- 真实 RuntimeCapture 共 25 条，14 PASS/11 REJECT；最终只选 12 条不同项目且不同保存
  目标的闭环证据，capture id/path/hash 亦无重复。它们尚未转换为 `final_only_v1` 训练消息，
  所以是独立候选资产而不是 SFT 行。准确表述是 **96 条 SFT + 12 条闭环证据 = 108 项候选
  资产**，不得写成“108 条 SFT”。
- Astra 已有条件放行 96 条进入中期 SFT 工程准备，用于比较原版 Qwen、B1 与本轮候选的
  协议、长度、停止、复读和端到端可用率；这不授权 DPO/RL、27B、文学增强结论或正式大规模
  训练。下一步先完成 96 条专用 AutoDL runner 的本地 dry-run 与冻结门，再通知开机。
- 冻结入口：`.tmp/r2-380-production/final/combined-108-20260915/`；文学决定见
  `research/r3-gemini37-literary-gate-20260915.md`。

## 2026-09-15 最新节点：R2-380 runner 并发回归通过，候选仍冻结

- R2-380 当前有 64 条 candidate、16 个项目；`data_audit=64/64 PASS`、context preflight
  `64/64 PASS`，仍为 `candidate_not_accepted`，`accepted_written=false`，
  `training_authorization=false`。本节点没有启动真实 AGY 扩产、训练或 AutoDL。
- 已定位 runner 的并发误报根因：共享 workspace 快照只排除当前候选目录，把其他并发 worker 在
  `workspace/candidates` 的正常落盘当成越界新增。`run-agy-data-gen.ps1` 现在支持多个排除根，
  将标准 candidates 输出树作为并发管理区排除；自己的候选目录仍由精确白名单和最终文件门独立检查，
  workspace 其他位置继续走快照保护。
- 新增三路独立 PowerShell worker 的 fake-AGY 回归：3/3 成功、0/3 失败，AGY 延迟窗口实际重叠；
  每路 effective commission、input-view、Scriptwriter source/view、audit capture 和 candidate
  目录均只含自身样本，manifest 的 run/path 标识均唯一。Pester 全套为 14/14 PASS。
- 使用 `D:\APP\conda\envs\llm\python.exe` 并临时设置 `PYTHONPATH=benchmark`，真实事件审计、
  原始候选审计和数据审计回归共 35 passed。
- 当前真实 harness 仍只有 7 个独立 capture（4 PASS、3 REJECT），14 条切片 trace 不能代替 12 条
  独立训练轨迹。后续计划口径为 64 条 R2 candidate + 12 条独立 capture + 32 条 B1（24 条新样本
  + 8 条 verbatim replay）= 108 条；4 个全新项目/16 条中长正文和缺少的独立 capture 尚未生成。
- 在 Astra/阶段负责人完成人工与专业语义终验前，不得把任何 candidate 写入 `accepted`，不得发放
  training authorization；真实 AGY、训练和 AutoDL 继续按现有停止条件执行。

## 2026-09-15 当前执行入口：B1 adapter 过机器门，下一步只做匹配后端部署验证

- B1 已在 32GB AutoDL 完成：32 条、64 steps、2 epoch、INT8 LoRA、BF16 compute、
  rank/alpha 16、16,384 context。训练 `PASS`，final adapter 独立重载 `PASS`；训练本体
  587.06 秒，峰值 allocated/reserved 为 26,868,431,872 / 31,706,841,088 bytes。
- 整轮远端墙钟约 86 分钟，其中 HF 单线程 8 题推理耗时 4,272.27 秒（71.2 分钟），
  整个评测进程 4,359.89 秒（72.7 分钟），吞吐仅 5.71 completion tokens/s。下次云端
  只做 merge/Q8/加载门，Q8 同步后立即关机；完整 dev 回到免费本地 llama.cpp 执行。
- 原始 HF 结果的 `hard_pass=0/8` 是评测信封缺陷，不是模型协议失败。Qwopus chat template
  已在 generation prompt 末尾写入 `<think>\n`，而 `generate()` 只返回其后的 token；旧评分器
  因缺开标签而把 8 条全部误判。修复后保留 `raw_continuation` 和 `assistant_prefix`，历史
  原始文件不覆盖。
- 规范化机器结果：hard pass `8/8`、ARC `4/4`、小说格式 `4/4`、自然结束 `7/8`、
  触顶 `1/8`、长度 +/-30% `6/8`、usable `6/8`、MAPE `12.9171%`、Pearson `0.941828`，
  三组同项目长度单调响应 `3/3`。机器部分已过第一产品价值门。
- `dev_real_02_l3600` 是明确失败：实际正文 6,080 字符，6,144 completion tokens 触顶，
  `ngram_repeat=0.7827`、`dup_para_ratio=0.836`，存在大段循环。其余 7 条自然结束。
- Astra 文学初审：没有明确净退化，但也没有证据证明通用文学能力提升。B1 修复了部分旧
  复读和跨单元倾向，仍有模板化、解释性写法、套语、感官形容堆叠、伪专业推理及个别事实
  连续性问题。
- B1 当前评测是 HF INT8+adapter；A3 是 BF16 true merge 后的 GGUF Q8_0 + llama.cpp。
  后端与部署量化不同，所以不能把 A3→B1 的数值提升全部归因于 B1 数据。
- **当前唯一高价值动作：**下次开云只对 B1 final adapter 做 BF16 true merge、MTP 完整性
  门、Q8_0 `--no-lazy` 和有限值/llama.cpp 加载门；同步 Q8 后，用冻结 baseline/A3 完全
  相同的 llama.cpp 配置跑同一 8 条 dev。该结果仍过门后才扩 dev、人评、seed 或 80--200
  条数据。现在不扩数据、不进 DPO/RL、不训练 27B。
- 本轮产物已同步到 `artifacts/b1-20260915-unattended/`，远端任务 `exit_code=0`，并已执行
  `shutdown -h now`；SSH 已拒绝连接。平台是否停止计费仍以 AutoDL 控制台为准。
- 正式验收见 `research/b1-first-product-gate-20260915.md`；同步证据见
  `artifacts/b1-20260915-unattended/SYNC_MANIFEST.md`。

## 2026-09-15 原 B1 开机前门与执行详情

- B1 已完成：24 条新长度/停止样本 + 8 条协议 replay，共 32 条；硬审计 32/32 PASS，
  tokenizer/context preflight 32/32 PASS，完整序列 7,934--11,847 tokens，0 条超过 16K。
- 冻结数据位于 `.tmp/b1-20260914/retries/attempt-011/b1-combined-32.jsonl`，SHA256
  `acab25ebe4b52faa4748974f13c151be06aff75d6acb25188bef4b2efd118d5f`；冻结 manifest
  为同目录 `sparkpen-b1-freeze-v1.json`。
- 2026-09-15 长度研究决定保留 1200/1800/2600/3600 四个锚点作为本轮小试；
  “不改成只训最长再推理截短”的原则继续有效。
  当前目标是条件响应、自然 EOS、单 Story Unit 和无复读；`+/-30%` 是宽区间指标，
  不是逐字符文学门。依据见 `research/length-control-decision-20260915.md`。
- B1 专用入口已完成：`autodl/run_b1_once.sh`。默认 dry-run；`--execute` 才执行
  `64 steps / 2 epoch / checkpoint 32 / batch 1 / lr 1e-4 / 16,384 context`。它不调用
  AGY、不下载模型、不读取 blind、不重跑 baseline，也不在候选过门前支付 merge/Q8 成本。
- 真实冻结门与 Shell dry-run 已通过：32 train / 8 public dev、train/dev 项目零重叠，
  计划及 8 个冻结产物 hash 全部匹配，`blind_file_read=false`。计划快照必须使用
  `.tmp/b1-20260914/plan.json`（SHA256
  `f9b9aa4b1e9713aedbe4890bdfceda12c5e8a98e805722c08213ba26a4574331`）；
  `sft-data-gen/b1/b1_batch.json` 是批次配置，不是这份运行计划快照。
- 开机后先传输 B1 冻结包与计划快照，运行一次同机 dry-run；通过即执行。训练结束自动
  校验 step-32、final adapter、独立重载和训练峰值，再用 final adapter 独立加载评 8 条
  dev，生成 `dev-score/score.json`。只有 final 失败且需要判断过训时才评 step-32。

## 2026-09-14 当前执行入口：A3 已完成，进入 B1；AutoDL 保持关机

- true merged Q8_0 已完成完整 dev：hard pass `6/8`、ARC `2/4`、小说格式 `4/4`、
  自然完成 `7/8`、长度命中 `4/8`、usable `2/8`。相对 baseline 的协议学习阳性，
  但 ARC 与 usable 未过第一产品价值门；文学快评为 SFT 2 胜、2 负，无明确净变化。
- 当前最大错误桶冻结为“长度/停止稳定性（含复读）”。下一步本地准备 24--48 条定向
  样本并保留协议 replay；B3 全部门禁通过前不开 AutoDL，不扩到 200 条，不进入 DPO/RL。
- 当前 9B 不扩容。首轮 32GB vGPU 峰值 allocated/reserved 为
  `25.415/30.672 GiB`，batch 1 已完整跑通。27B INT8/FP8 LoRA 才重新评估：最低 48GB，
  较长上下文实际优先 64GB。
- 正式报告：`research/first-true-merged-q8-evaluation-20260914.md`。

## 2026-09-14 已完成节点：A1 通过并执行 A2/A3

- 本地 HF final adapter 两题诊断已通过：`dev_real_07_l1800` 在 2,446 token 自然 EOS，
  `dev_real_01_l1200` 在 1,125 token 自然 EOS。有效 run 为
  `D:\unsloth-workspace\runs\adapter-diagnostic-20260914-160749`，决定状态为
  `PROCEED_CLOUD_MERGE`。旧 clean LoRA GGUF 的问号循环没有在 HF adapter 复现，部署
  转换仍是当前竞争解释。
- 1,024-token 首跑在连贯正文中段触顶；同题冻结 baseline 自然完成需要 1,904 token，
  因此该 STOP 属于评测预算假阳性，已作废。A1 默认预算统一改为 3,072 token。
- 云端入口 `autodl/diagnose_adapter_once.sh` 已改为只接受本地
  `PROCEED_CLOUD_MERGE` 决定文件，核对模型/adapter 指纹后执行 BF16 merge、export gate、
  直接 `q8_0 --no-lazy` 和最终 finite gate；不重跑 baseline、HF 哨兵或训练。
- true merged Q8 下载后仍先两题，再跑完整 8 条 dev。第一产品价值门为：严格 ARC 4/4、
  自然完成至少 7/8、触顶至多 1/8、长度 +/-30% 至少 4/8、usable 至少 3/8，且四对
  隐藏身份文学快评无明确净退化。该门只授权扩证据，不能直接写成统计学证明。
- 无目标 200/600/1,200 扩产、来源三臂、四格超参、三种子、360 对语义校准、完整 2x2、
  Q4、DPO/RL 和 27B 已全部后置。低成本灾难门没有删除：split/blind、parser、单元边界、
  工具/回执、mask/EOS、零截断、finite、adapter 身份和真 merge 始终阻塞。
- 研究依据：`research/results-first-workflow-audit-20260914.md`；任务顺序：
  `execution-plan.md`；确定性命令与分支：`workflows.md`。新会话只需先读本文件顶部、
  `AGENTS.md` 和 `execution-plan.md`，历史节点按需读取。

## 2026-09-14 当前状态：首轮 27 条 SFT 的 dev 评测完成，协议阳性但整体未过门

- 有效三臂冻结 dev 已完成：baseline `usable=1/8`、clean step-28 `0/8`、clean
  final `2/8`。最终 checkpoint 将剧本严格 ARC 从 `0/4` 提升到 `4/4`，但完整结束
  从 baseline 的 `7/8` 降到 `5/8`，截断从 `1/8` 增到 `3/8`；step-28 有 7/8
  问号循环并触及生成上限。当前只证明协议学习方向有效，长度、稳定性和文学质量未过门。
- `sft-final-dev` 与 `sft-step28-dev` 使用了含 36 个 `Inf` 的 lazy 转换 GGUF，已
  作废。有效评测只使用 `--no-lazy` 产物；新增 GGUF finite gate 可稳定接受 clean
  final（496 tensors、0 非有限值）并拒绝旧产物（36 个非有限值）。
- 原云端 `merge_report.status=PASS` 经本地复核为假阳性：输出仍含 BitsAndBytes
  INT8/UINT8 tensor 和量化配置，不能转换为普通 GGUF。adapter 保存和独立重载仍
  有效；merge 证据作废。runner 已改为 BF16 基座 merge，并在保存后检查量化残留、
  dtype 与非有限值；该步骤留到 32 GiB 云端执行。
- 冻结 `blind` 未触碰。当前禁止进入无目标 200 条扩产、DPO/RL 或 27B。原计划在
  AutoDL 先跑两题已被顶部 results-first 决定取代：HF adapter 哨兵已在本地使用
  3,072/3,072 token 通过；现在开云只执行真正 BF16 merged 导出和直接 Q8_0 转换。
  下载后在本地跑同一 dev，排除独立 LoRA GGUF 部署混杂因素。完整历史报告见
  `research/first-sft-dev-evaluation-20260914.md`。

### 当前收益与消融边界

- 可以确认的是**训练显著改变了专有协议行为**：在同一冻结 dev、同一基座、同一
  prompt、同一 llama.cpp 后端和 greedy 解码下，最终 checkpoint 的 4 道剧本题严格
  ARC 解析从 baseline `0/4` 提升到 `4/4`。这与训练数据反复监督的 SparkArc 格式直接
  对应，且 clean LoRA GGUF 已通过 finite gate，因此构成协议学习阳性信号。
- 不能确认的是整体产品收益：完整结束 `7/8→5/8`、长度 ±30% 命中 `4/8→2/8`、
  截断 `1/8→3/8`，已知身份文学诊断也没有方向一致胜出。`hard_pass 3/8→6/8` 不得
  脱离这些退化单独宣传；4 道剧本题的样本量也不足以形成统计学强结论。
- 当前允许执行的是**部署路径消融**：同一最终 adapter 依次比较 HF INT8+adapter、
  clean LoRA GGUF、BF16 merged 和 merged Q8_0。它只隔离转换/挂载路径，不增加训练。
- step-28 与 step-56 只是 checkpoint 学习曲线，不是严格消融；二者既改变训练步数，
  又存在非单调循环行为，不能据此归因某个数据成分。
- 当前不能声称完成数据成分消融。尚无等 token、等步数、等超参数的“仅协议”“协议+
  长度”“协议+长度+文学”独立训练臂。只有部署归因确认故障属于训练后，才设计第二轮
  小规模受控数据消融；归因前不扩到 200 条。

## 2026-09-14 历史状态：首轮 27 条云端探索性 SFT 已完成

- AutoDL 单张 `NVIDIA GeForce RTX 4080 SUPER`（32,760 MiB）上已完成
  W200 v2 的 27 条探索性候选训练：BitsAndBytes INT8 基座、BF16 计算、LoRA
  rank/alpha 16、batch 1、16,384 context、2 epoch / 56 steps、无 CPU/smart
  offload。`training_report.json` 与 adapter reload 为 `PASS`。当时 merge 报告也写为
  `PASS`，但已被上方新门禁复核判为无效证据。
- 训练本体耗时 543.93 秒，处理 558,972 tokens，平均 1,027.65 tokens/s。
  单批 PyTorch 峰值 allocated 为 25.415 GiB，峰值 reserved 为 30.672 GiB；
  后续 runner 已增加峰值对应 step、样本与 token 数的显式记录。
- `step-28` 与最终 `step-56` adapter 均已下载到
  `D:\unsloth-workspace\runs\autodl-20260914-train-only-b1\` 并与远端
  SHA256 对照一致。每个 adapter 权重约 165 MiB，连 tokenizer/配置约
  185 MiB；未下载约 10–12 GiB 的 merged，因本地已有相同 HF 基座。
- 本轮没有在云端重新生成 baseline。未训练基座的冻结 baseline 在本地生成一次；
  评测任务、模型、量化/推理后端、chat template 或解码参数变化时才失效。
- 当前云端实例已执行 `shutdown -h now`，SSH 已关闭；实际停止计费状态仍以
  AutoDL 控制台为准。
- 下一次开云前需补齐独立 checkpoint 评测入口：推理独立进程记录模型加载后
  显存、单请求峰值、整轮峰值、生成 tokens/s 和 wall time；优先使用共享权重的
  batch 2，而不是两个重复加载权重的 Python 进程。训练后先跑最终 checkpoint 的
  8 题 dev；若实测不超过 10 分钟可继续云端候选评测，否则下载 adapter 后转本地。
  `test_blind` 仍不得用于 checkpoint 选择。

## 2026-09-13 当前状态：W200 v2 已冻结，AutoDL 可开机执行但尚未开云

- 原始 W200 批次为 32 条；依据 Astra 已确认的视角、因果、算术和空间自洽问题，v2 冻结候选排除 5 条，保留 **27 条**探索性候选。状态为 `candidate_frozen_not_accepted`，`accepted=0`；5 个纳入旗标只作运行/诊断记录，不等于文学通过。
- v2 产物位于 `.tmp/w200-v3-prelaunch-20260913/`，manifest 为 `w200_train_20260912_candidate_manifest_v2.json`。`data_audit=27/27 PASS`，真实 tokenizer/context preflight `27/27 PASS`；完整序列 `8114–13434` tokens，26 条超过 8192，0 条超过 16384；prompt 全 mask、assistant target 非空、EOS 监督和无截断均通过。
- 独立评测已冻结为 8 条 dev + 8 条 blind（训练项目零重叠），并有合并器、确定性离线比较器和匿名成对盲评包生成器。评测硬失败是实验结果；只有请求/生成异常、OOM、非有限值、保存/重载/合并失败才停止流程。
- 正式 runner 为 BitsAndBytes INT8 LoRA、`final_only_v1`、batch 1、标准 gradient checkpointing、无 CPU/smart offload、`max_seq_length=16384`。当前首轮固定 2 epoch / 56 steps / `1e-4`，每 28 steps checkpoint；先生成同一模型加载周期的 baseline，再训练并生成 SFT，随后独立 reload/merge 和离线比较。
- 唯一云端入口为 `autodl/run_once.sh`：默认 dry-run；显式 `--execute` 才加载模型、运行 M0 和正式 SFT。它不依赖预启动 HTTP 推理服务、不下载模型、不等待文学审阅；开机后先把模型与 v2 冻结文件放到数据盘，dry-run 看到 `v2 冻结门禁 PASS`、`27 train / 16 eval`、`56 steps` 后即可执行。
- 本机已验证：真实 HF checkpoint prelaunch `READY`；不依赖 SparkArc 服务的核心测试 `71 passed`；bash 语法、Python 编译和入口 dry-run 通过。全量 pytest 仍有一个既有环境缺口：`unsloth` 环境缺少 `fastapi`，导致 SparkArc 导入型测试无法收集；未擅自安装或修改主项目。
- 未训练、未连接 AutoDL、未产生云端计费。开云后 M0 只做一次短环境/首 batch 门禁，通过即连续执行；硬件或依赖门失败立即停机并保留证据。

## 2026-09-11 当前执行入口更正

### 2026-09-12 本轮终态：AGY外部区域限制

- 两个scope种子的真实AGY修订调用均失败，错误为`FAILED_PRECONDITION: User location is not supported for the API use.`；独立revision目录为空，旧种子保持不变，accepted仍为0。
- 已按用户授权通过mihomo控制接口尝试日本、美国两个地区的低成本探针，均返回相同区域限制。原新加坡节点已恢复。证据在`.tmp/agy-probes/`及`.tmp/antigravity-v3-seeds/20260911-234945057/`、`20260911-235008883/`。这只能确认跨地区仍失败，不能确定是账号还是出口策略。
- 工程已完成：种子runner真实解析门禁、独立副本有限修订与原文件保护；显式项目配置委任冻结；P3的final_only配方路由、显式sample-id选择、数据/模板预检失败时停止加载权重。
- Astra独立复跑：真实tokenizer及P3路由30项通过，种子结构边界6项通过；较早定向审计/冻结/P3测试27项通过。Luna另报告benchmark全量73 passed、15 skipped，跳过的tokenizer项已在unsloth环境专项实跑。未加载权重、未训练，不能称GPU新配方生命周期已通过。
- 恢复入口：用户恢复AGY账号/网络可用性后，先低成本探针，再用已有runner继续两个scope独立副本修订；Astra核对后冻结8条并做正文试产。不重新造管线、不改提示绕过地区限制、不自动开云。
- 历史B0六份输出已完成Astra非盲诊断，见`research/b0-six-output-diagnostic-review-20260911.md`；不是新配方盲评成绩。

以下历史状态板和三臂路径保留作探索记录；与本节冲突时，执行`review_decision.md`顶部最新决策。当前目标是约40条可训练候选的小SFT准备，不要求先完成旧S200/HV200/HG200。accepted仍为0，尚无正式训练收益证据。

- 两个scope种子各由AGY做一次独立副本修订：缺字段、前后事实与起始知情一致性；不做逐句文学返修。Luna将真实解析检查接入种子runner，Astra验收种子后再授权最多8条正文。
- 原版Qwen思考模板核验与`final_only_v1`训练接入检查并行；不下载权重、不启动云GPU。官方模型模板与本地Qwopus自定义模板分开判断。
- 当前显式final-only成品以唯一conception开头，内部思考不是作者必交作品。真实ARC范例与YAML的位置/构思表述冲突已记录，不静默修改主仓库或完整训练输入。
- 历史P3生命周期和B0数据是可复用工程证据，不等于新配方或新数据已通过。新配方仍须完整token/mask/EOS与训练入口检查，独立评测任务仍须隔离。
- 无需等待用户说“继续”来完成已授权的本地工程与数据步骤；真正涉及用户付费资源、无法恢复的外部服务障碍或新授权时再请求用户。

> 更新日期：2026-09-15（顶部最新节点记录 R2-380 runner 并发回归与候选冻结状态；历史节点按时间顺序保留）  
> 本文件是**动态状态、阶段门禁与任务顺序的唯一真相源**；长期约束以 `AGENTS.md` 为准，具体执行细节以 `workflows.md` 和 `sft-data-gen/agents.md` 为准。

## 1. 一句话状态

**执行入口：**[后训练执行总计划](execution-plan.md)。首轮 27 条探索性 SFT 已在
AutoDL 完成，冻结 dev 三臂评测也已完成；结果为“协议学习阳性，但完整性、长度与
文学收益未过门”。step-28 已淘汰，最终 checkpoint 只保留作诊断产物。历史
BitsAndBytes INT8 merge 已被证明是假整模；下一次云端只做 HF adapter 短诊断、BF16
整模 merge 与部署归因。正式 accepted 口径仍为 0；blind、200 条扩产、DPO/RL 与
27B 继续冻结。

旗舰研究复核已落盘：[多目标、真人锚点与奖励复核](research/flagship-reassessment-20260908.md)，含 2026-09-09 的证据强度与统计边界更正。论文路线与多 Agent/信标/恢复机制的相似性审查见：[论文路线与新颖性审查](research/paper-roadmap-and-novelty-audit.md)。保留 200 阶段来源三臂；60/25/15 仅为后续待验证假设，不是执行配额。通用保持评测必做，replay 另行消融。下一研究工程重点是连续 3–5 个 story_unit、原子事实与知情边界、语义污染检查，以及本地评委校准；不得将这些设计项标成已经实现或测过。

SparkPen 当前处于**首轮小 SFT 后的部署归因阶段**：9B Q8_0 baseline、27 条探索性
SFT 和冻结 dev 评测已完成。当前证据不足以扩大数据或声称文学收益，必须先排除 LoRA
GGUF 转换/挂载链与假 merged 的混杂因素；DPO、RL 和 27B 尚未开始。

P1 报告：[首次真实运行态报告](benchmark/reports/P1-20260909-real/contract_drift_report.md)；[加入干净 Director capture 后的复测报告](benchmark/reports/P1-20260909-recheck/contract_drift_report.md)；[最终通过报告](benchmark/reports/P1-20260909-final/contract_drift_report.md)。最终证据使用隔离 `sft` 用户与项目 `p1_scriptwriter_recheck_20260909`：Director capture 的 `prepare_script_creation → create_chapter → create_or_rewrite_script` 在一次失败正文后成功重试，Auto-Write capture 的 `create_chapter → create_or_rewrite_script` 成功；两者均有真实保存回执、物理文件和 StoryMemory。审计器现在允许失败回执后的同工具重试，但仍拒绝多个成功保存。工具绑定数据在 R1 前继续冻结。

当前基座为 `Jackrong/Qwopus3.5-9B-v3`。一次正文任务只输出一个 `story_unit`；9B 完成可归因验证后才迁移 27B。

## 2. 全局状态板

| 工作域 | 状态 | 已有产物 | 尚缺内容 | 是否阻塞下一步 |
|---|---|---|---|---|
| 研究设计 | 已完成当前轮 | Qwen3.5/Unsloth/量化、长度、多目标、真人原文与结构蒸馏、轻量奖励、DPO/RL 研究 | 后续只随实验结果补充 | 不阻塞 |
| 本地环境 | 已完成；最小探针 10/10 PASS，生产长度资格有限通过 | Windows `unsloth` 环境；Qwopus 9B HF 源、Q8_0 GGUF、llama.cpp CUDA 链路；标准 GC 的 5.8K/6.6K/7.8K 单步证据和 6.6K 完整保存闭环 | Linux/云端可迁移显存与多步稳定性仍需独立验证 | R2 数据门仍阻塞正式训练 |
| benchmark-v0 | 已完成 | `length_smoke` 24 题、确定性 validator、fixture、B0 两轮重判 | 无 | 不阻塞 |
| B0 文学基线 | 机器部分完成 | 6 份盲评抽样已导出 | 负责人填写最终文学判断 | **只阻塞基座训练决策** |
| benchmark-v1 | 核心实现完成，P1 真实验收通过，R1 限范围通过 | 三模态渲染、工具 reference/rules/schema、PreWrite→建章→保存、回执和伪成功门禁；未知 Markup、正文重复、失败重试和真实生命周期审计已补齐 | P2 纯合成专有模式试批；补齐 Auto-Write PreWrite 闭环证据 | **工具绑定数据和训练仍冻结** |
| 数据生产管线 | 工程骨架完成 | 委任/oracle→创作隔离→机器装配→零信任审计；`data_audit.py` | 与 benchmark-v1 共用的真实渲染和工具闭环 | 部分阻塞 |
| 文学试产 | R2 首轮文学门未通过；四条 revision 已完成 | 旧批失败证据；P2 32 条原稿硬门；`r2_quality_revision_*` 四条修订与独立确定性审计 | Astra/人工文学终态、Oracle 语义和是否入库仍未决；修订稿不得直接 accepted | **阻塞训练数据** |
| W200 v3 独立试批 | 工程终验完成；严格正文审计 13/16；等待文学/Oracle 验收 | 4 个全新项目、16 条候选、AGY 运行与失败重试证据、装配/严格审计/tokenizer 报告 | 3 条 `parenthetical_action` 失败的负责人判断；隐藏来源文学盲评；Oracle 语义核验 | **阻塞训练数据** |
| 真人数据路线 | 方案已预注册 | `S200/HV200/HG200` 等 token 三臂；许可、泄漏、来源标签和记忆审计规范 | 许可清单及 8–12 条流程试批 | 阻塞真人臂 |
| 探索性 SFT 数据 | 已冻结并完成首轮训练 | 27 条 candidate-only v2；真实 tokenizer/context preflight 27/27 PASS | 不是正式 accepted；不能据此直接扩产 | 阻塞扩产 |
| 9B SFT | 首轮探索训练和 dev 评测完成；整体未过门 | step-28/final adapter、三臂 dev、训练/显存/转换证据 | HF adapter 与 true BF16 merged 归因 | **阻塞第二轮训练** |
| DPO/SimPO | 未开始 | 仅有资格与奖励设计 | 必须先出现稳定的 SFT 剩余缺陷 | — |
| 27B | 仅完成算力路线研究 | 32GB 单 vGPU 已核验；Q4 QLoRA 训练、Q8 部署路线明确 | 9B 价值验证 | — |
| GRPO | 研究支线 | POLARIS 等近邻证据已核验 | 奖励校准、额外算力与明确剩余缺陷 | 当前不进入 |

### 2.1 当前正式计数

- 可训练 accepted：**0 条**。`sft-data-gen/workspace/` 内旧 accepted、候选、修订稿和审计报告只作失败回归或提示词研究证据。
- W200 v3：**16 条候选；严格正文审计 13/16；tokenizer 结构 16/16；0 条 accepted**。3 条 `parenthetical_action` 失败保留在候选和报告中，未静默放行。
- R2 修订：**4 条已完成、0 条 accepted**。四条原稿仍在原候选目录，修订稿位于独立 `workspace/revisions/p2_medium_long_v1_20260910_r2_quality_revision_20260910/`，仅待 Astra/人工文学验收。
- B0 待人工抽样：**6 份**，位于 `benchmark/reports/B0-20260822-q8_0-gpu/human_review/`：`ns07/sc01/sc04/sc07/sc10/sc12`。
- benchmark-v1：**核心实现完成；P1 真实运行态验收 PASS**。Director 与 Auto-Write capture、真实保存回执、ARC/小说正文、StoryMemory 和生命周期均通过；工具绑定数据在 R1 前冻结。
- benchmark 回归：**27 项通过**；本轮 Scriptwriter/场景身份定向回归：**33 项通过**；此前正确 `llm` 环境下后端定向回归：`15 + 11 + 15 + 39` 项通过。
- SFT run：**1 个首轮 27 条探索性 run**；DPO/RL run：**0 个**。
- P3 本机工程烟雾测试：**1 个 run，10/10 PASS**；仅为训练生命周期资格证据，不是正式 SFT，也不产生文学收益结论。
- 本轮回归：benchmark **38 passed**；`run-agy-data-gen.Tests.ps1` **5 passed, 0 failed**。使用 `llm` 环境完成 benchmark；`unsloth` 环境缺 `fastapi` 的两项初始失败不是代码回归。
- 8080 推理服务：本轮检查仍在监听；它是当前本地模型服务，不把“正在监听”写成跨会话常驻保证，重启后按 `windows.md` 重新确认。
- 本轮临时取证服务 `6689`、`6690`、`6691` 已停止；`6688` 原服务与 `8080` 本地推理服务未改动。

## 3. 依赖关系与并行边界

```text
文档/协议收口（本轮）
  ├─> benchmark-v1 真实抽样验收 ─> R1 旗舰复核 ─> 工具绑定类试产 ─┐
  ├─> 纯专有模式小试批 ──────────────┤
  └─> 许可清单 schema ─> 真人流程试批 ┤
                                      ├─> 小试批通过 ─┐
B0 六份人工盲评 ─> 基座继续/回滚决策 ───────────────┤
8 条训练生命周期烟雾测试 ───────────────────────────┤
                                                         └─> S200/HV200/HG200 数据冻结
                                                              └─> 9B 三臂 SFT
                                                                   └─> 胜出配方 600/可选 1200
                                                                        └─> 自动筛选闭环
                                                                             └─> 条件满足才 DPO/SimPO
                                                                                  └─> 9B 部署与 2×2
                                                                                       └─> 27B 迁移
```

关键边界：

- 6 份人工盲评不阻塞 benchmark-v1、规范同步、许可登记模板和不进入训练集的小试批；它只阻塞“是否继续以当前 9B 基座正式训练”。
- benchmark-v1 的核心代码不阻塞不绑定工具的专有工作模式正文试批；真实运行态抽样验收前仍阻塞 chat/pipeline/tool trajectory 的正式生产。
- 不先建设 80 个项目种子。先用足以验证流水线的少量项目做试批，闸机和文学抽样通过后才按最缺任务桶增量扩建。
- 训练前必须同时满足：基座决策通过、数据冻结、8 条生命周期烟雾测试通过。

## 4. 已按性价比重排的执行队列

耗时是计划量级，不是承诺；“机器耗时”包含编码、自动生成或训练，“人工”指必须由负责人或人工评委投入的时间。

| 优先级 | 任务 | 依赖 | 机器/Agent 耗时 | 人工占用 | 收益与停止条件 |
|---|---|---|---:|---:|---|
| P0 | 收口全局文档、统一 `S200/HV200/HG200` | 无 | 已完成 | 0 | 消除执行 Agent 按旧方案烧数据的风险 |
| P1 | benchmark-v1 真实运行态抽样验收 | P0；核心代码已完成 | 1–4 小时 | 约 15–30 分钟 | 确认动态上下文顺序和工具闭环可进入生产；失败则只修渲染/审计，不扩数据 |
| P1-并行 | 负责人评完 B0 六份文学抽样 | 无 | 0 | **30–60 分钟** | 决定保留当前 9B 基座还是暂停训练归因；不拖住 P1 机器工程 |
| P2 | 小规模数据流程试批 | P0；专有模式可立即开始，工具类需 P1 | 1–2 天 | 抽查 5%–10%，约 30–60 分钟 | 20–40 条纯合成专有模式试批；P1 后再做 8–12 条许可/反向上下文和工具轨迹试批；失败即修流程，不扩量 |
| P3 | 8 条非正式样本 INT8 LoRA 全生命周期烟雾测试 | 数据 schema 稳定；用户授权启动训练 | 2–6 小时 | 约 10 分钟看报告 | 在扩产前排除训练链路故障；任何 dtype、mask、视觉塔、保存/重载、合并或生成失败即停 |
| P4 | 构造 200 阶段三臂所需独特数据池 | P1、P2、B0 基座通过、P3 | 2–7 天，取决于文学返工率 | 只审不确定项和分歧项 | 约 260 条独特样本即可支持三臂，不是生产 600 条 |
| P5 | 9B `S200/HV200/HG200` 等 token 消融 | P4 | 每臂数小时至 1 天，须实测 | 评测抽样 1–3 小时 | 只扩大相对 `S200` 有净收益且过四道门槛的来源 |
| P6 | 胜出配方学习曲线：600，再决定 1200 | P5 有胜出项 | 数天 | 分阶段抽评 | 200 与 600 无方向一致收益则停止；600 饱和则 1200 只作确认或取消 |
| P7 | 自动筛选与主动学习闭环 | P5/P6 暴露错误桶 | 2–5 天工程 + 批量推理 | 只审模型不确定样本 | 脚本硬审计优先；embedding/NLI 只报警；异源强评委换位成对判断 |
| P8 | 小规模 DPO/SimPO | SFT 饱和且主观缺陷稳定 | 1–3 天起步 | 偏好校准 1–3 小时 | 先 200–400 对；若不优于修订 SFT，则停，不扩到大规模 |
| P9 | 9B 合并、Q8/Q4 部署回归和 harness/model 2×2 | 最佳 9B checkpoint | 1–3 天 | 核心盲评 | 这是“9B 验证有效”的论文与迁移门 |
| P10 | 27B 迁移 | P9 通过、用户授权云算力 | 数天到数周 | 复用既有评测 | 32GB 用 Q4 QLoRA 训练；Q8 用于基线、冻结推理和最终部署，不做 Q8 长正文训练 |
| P11 | GRPO/参考注入式 RL 研究支线 | SFT+DPO 饱和、judge 校准、另有足够算力 | 高，POLARIS 近邻为 4×A100 80GB 级 | 高校准成本 | 当前 32GB 主线不执行；奖励黑客或独立 eval 下降立即停止 |

### 4.1 P2 的最小试批定义

本轮采用 [中长单元优先决策](research/medium-long-decision-20260910.md)：新批固定 32 条，26 条中长、4 条标准、2 条短控制。短评测保留，短训练仅作护栏。研究依据包括 LongWriter（ICLR 2025）、LongWriter-Zero（2026 更新稿）、LongWeave（EMNLP Findings 2025）和 UniCreative（2026 预印本）；它们支持长度分布与长文本能力存在关系，但不证明本地 9B 的精确边界，也不授权删除短目标。

1. **纯合成专有模式：20–40 条候选。**只验证项目种子、委任、正文、长度、格式、来源标签和文学抽样，不伪造工具轨迹。
2. **真人流程：8–12 条。**至少覆盖 4 部许可明确作品；验证许可登记、边界切分、反向上下文、答案泄漏审计和真实 harness 装配。它们是流程试批，不自动计入 `HV200/HG200`。
3. **工具绑定轨迹：benchmark-v1 通过后再试产。**模型逐回合决策，脚本环境返回真实或 oracle 投影结果；保存回执由机器产生。
4. 每批必须先有不可回填的委任清单，通过 `data_audit.py` 后才进入文学抽样；硬审计通过不等于 accepted。

### 4.2 三臂数据的实际生产量

三臂共享 160 条，因此不需要独立生产 600 条：

- 160 条三臂公共样本；
- 40 条仅用于 `S200` 的合成替换样本；
- 40 条用于 `HV200` 的授权真人原文；
- `HG200` 复用其中 20 条真人原文，再增加 20 条真人结构蒸馏。

在允许复用上述 20 条真人原文的预注册下，**总独特样本约 260 条**。三个训练臂的 assistant target token 差异控制在 2% 内。40 条真人相关单元按当前长度预算约需 12–18 万中文可见字符。

## 5. 阶段门与负责人动作

### G0：基座文学资格

- 输入：B0 六份匿名抽样。
- 负责人动作：判断文笔是否具备“值得后训练”的下限，并记录主要病灶。
- 通过：继续 Qwopus 9B。
- 不通过：暂停正式数据扩产和训练；是否重开官方 Qwen 对照需用户明确决策。

### G1：协议评测资格（已通过，等待 R1 复核）

- benchmark-v1 的 system/user/tools 已由真相源渲染并通过 demo/fixture；真实 P1 已在隔离 `sft` 项目中通过。
- PreWrite、`create_chapter`、`create_or_rewrite_script` 的顺序、参数和回执逐字段可判。
- fake success、缺失落盘、契约漂移均能以 fixture 复现并失败。
- 放行证据已同时包含真实 Director 与 Auto-Write 的完整 `system/user/tools/assistant tool_calls/tool results/final file/StoryMemory receipt`；仅有展示层事件仍不够。R1 需复核该证据是否足以支撑 P2 试批。

### G2：数据生产资格

- 试批全部有冻结委任与来源记录。
- `data_audit.py` 全绿，人工抽样无系统性 AI 腔、阴谋化、程序化或总结式收束。
- 真实渲染样本不再出现 `system_summary_not_rendered`、`system_missing:*` 或 `tool_schema_invalid`。

### G3：训练工程资格

- 8 条非正式样本完成加载、LoRA 注入、前反向、保存/重载、合并、生成和 assistant-only label mask 审计。
- 视觉参数全部冻结；无 CPU offload；峰值显存和吞吐有记录。

### G4：扩大数据资格

`HV200/HG200` 相对 `S200` 必须同时满足：长度匹配文学偏好分至少 55%，项目级 bootstrap 95% CI 下界超过 50%；协议成功率下降不超过 1 个百分点；通用护栏下降不超过 3 个百分点；长度、重复、多样性不恶化；无越界逐字复现。否则不扩大真人数据。

## 6. 已完成的关键事实

- B0 Q8_0 基线 24 题运行成功并完成 v0.2 重判；基座存在 conception 缺失、ARC 格式失败、长度失控和 think 过重等明确病灶。
- 2026-09-09 首次 P1 真实运行态复测判定 REJECT：剧本保存文件 333/220 字符并含 `</div>`；小说文件含额外 `</conception>`；Auto-Write 进度显示 `write_started=true` 但最终状态为 `writeStarted=false`。该条是历史失败证据，已由后续修复与最终 PASS 报告覆盖。
- benchmark 新增未知 Markup/标签平衡、工具正文重复进入 assistant content、SSE 生命周期与状态快照一致性门禁；纯 benchmark 回归 24 项通过。
- 主项目 `server/agents/routes/auto_write.py` 已修复 `writeStarted` 只在每个 story_unit 落盘工具调用后置位并写入状态的遗漏；正确 `llm` 环境下相关后端回归通过。
- benchmark-v0 已有严格解析、长度、括号动作解释等确定性门禁；文学质量仍由盲评负责。
- 两轮旧数据试产暴露了 `actual` 虚报和 target 倒填；四段式管线和委任清单因此建立，不能退回一体化“模型自写自报自评”。
- 2026-08-26 的长篇试产证明 Gemini 能写满并遵守硬协议，但 `fresh_v4/v5/compact` 仍有文学质量问题，因此 Gemini 保留为协议/规划/数据工程执行器，不再垄断文学真值。
- 真人数据不是“整本小说裸 SFT”。当前预注册为 `S200/HV200/HG200`；小说转 ARC 单列 `human_grounded_transformed`，不混进 `HG200` 的真人结构变量。
- 轻量 embedding/NLI/RM 只在人工校准后作报警或辅助排序；AI 文本检测器不判文学质量。
- 主线是 SFT → 必要时 DPO/SimPO → 条件满足才考虑 RL。POLARIS 提升了参考注入式 RL 的研究价值，但其 4×A100 80GB 级资源不适合当前主线。
- P1 最终通过的确定性证据：Auto-Write `232/220` 字符、ARC 解析 1 场景；小说探针 `312/360` 字符；两种入口均保存至物理文件并回写 StoryMemory；`writeStarted` 与落盘事件一致。
- Auto-Write 曾出现两类真实失败：非法 `work_name` 扩展名和未匹配 PreWrite；新增提示与错误回执后，下一轮在一次模型请求内完成合法落盘。该失败样本保留为回归证据，不进入 accepted 数据。
- 审计器将“失败工具回执后的同工具重试”与“多个成功保存”区分开；这是运行时容错语义，不是放宽正文或文件协议。

## 7. 冻结决策与可挑战项

### 7.1 用户拍板项

1. 基座为 `Jackrong/Qwopus3.5-9B-v3`，官方 Qwen3.5-9B 对照当前取消。
2. 本地训练主线为 BitsAndBytes INT8 LoRA，备选 Unsloth FP8；thinking 默认开启。
3. 视觉编码器冻结且不进入 LoRA；部署 GGUF 不带 mmproj。
4. 一次 completion 只对应一个 `story_unit`。
5. 1,500 候选/1,200 accepted 是首轮上限，不是立即生产目标；dev 96、blind 192 保持隔离。
6. Critic 修正意见池与风格执行卡暂缓。
7. 权重、数据、缓存和运行产物不进入正式源码；`D:\Desktop\sparkarc` 全目录树禁止一切 Git 命令。

### 7.2 可由证据挑战的工程初值

- think 正文占比、±30% 长度窗、长度 tier 中点、双评委结构和资产池规模均为工程初值，需用真实分布校准。
- 工具轨迹使用真实 SparkArc 沙箱还是 oracle 投影，待 benchmark-v1 后比较保真度和成本。
- 中文 think 是否应覆盖基座英文结构化 CoT，需通过小消融验证。
- DPO/RL 资格阈值可由 SFT 实证修订，但不能在看到 test_blind 后倒改。

## 8. 运行环境备忘

```text
本地 GPU：NVIDIA GeForce RTX 4070 Ti SUPER，15.992 GiB
Python：D:\APP\conda\envs\unsloth\python.exe
Unsloth：2026.8.19
PyTorch：2.11.0+cu130
本地缓存根：D:\unsloth-workspace\cache
9B HF 源：D:\unsloth-workspace\models\qwopus-v3\
GGUF：D:\unsloth-workspace\models\gguf\
云端：AutoDL 单 32GB vGPU，当前关机
```

直接调用 Python 前按 `windows.md` 显式设置缓存变量。AutoDL 不是近期依赖，未经用户授权不启动或连接。

27B 在 32GB 上的高性价比边界：Q8/INT8 适合冻结推理、基线和最终部署评测；长 `story_unit` 训练采用 Q4 QLoRA。Q8/INT8 权重占用后激活余量过小，不安排 27B Q8 长正文 SFT/DPO，更不安排 GRPO。

## 9. 新对话启动摘要

新 Agent 应先读 `AGENTS.md`，再读本文件，并以以下状态开始：

```text
当前阶段：训练前资格阶段；B0 机器基线完成，6 份文学盲评待负责人；benchmark-v1 核心实现完成，P1 真实运行态验收为 PASS；P3 本机 INT8 LoRA 工程烟雾测试 10/10 PASS；R2 首轮文学门未通过，四条指定 revision 已完成，等待 Astra 终态验收。
正式数据：0 条；旧批和 8 月 26 日试产只作失败回归/提示词研究。
当前最高优先级：由 Astra 审阅 `r2_quality_revision_provenance_20260910.json`、四条 revision 和 diff，完成文学/Oracle 终态决策；随后再决定是否为通过样本重新装配。不要把 revision 直接复制到 `accepted/`，不要在缺少 teacher 原始消息时伪造 provenance。工具绑定数据、正式训练和 DPO/RL 仍冻结。
数据路线：先小试批，再以约 260 条独特样本构造等 token 的 S200/HV200/HG200。
训练路线：P3 8 条生命周期烟雾测试已通过 → 等待 R2/数据门 → 9B 三臂 SFT → 胜出配方 600/可选 1200 → 条件满足才 DPO。
27B：仅在 9B 通过部署和 2×2 后迁移；32GB 用 Q4 QLoRA 训练、Q8 部署。
禁止：Git、未授权下载/训练/AutoDL、放行未过闸数据、把整部作品当单次输出；R2 文学/Oracle 终态验收前禁止工具绑定数据生产、正式训练和 DPO/RL。P3 的 PASS 不改变这些门禁。
```

## 2026-09-10：R2 文学门修订验证完成

角色：Luna（执行）/ AGY（文学修订）/ Astra（待终态验收）

R2 首轮文学抽样未通过，但 Astra 允许只对四条原样本做修订验证，不扩增独特样本数。原稿保留在 `workspace/candidates/p2_medium_long_v1_20260910/`；四条 revision 写入独立目录 `workspace/revisions/p2_medium_long_v1_20260910_r2_quality_revision_20260910/`，并在其 `originals/` 下保留原稿副本。`workspace/accepted/` 未写入。

修订目标固定为：`p2_novel_008=3600`、`p2_script_001=1800`、`p2_script_008=3600`、`p2_script_014=1200`。AGY 使用已核验的 `gemini-3.7-flash-high`、`effort=high`，实际运行日志为 `.tmp/antigravity/r2-quality-revision-20260910.ndjson`，最终 `result.status=SUCCESS`。过程中一次绝对路径 `write_to_file` 被 AGY artifact 规则拒绝，随后同一会话成功完成写入；该错误已留在日志和 provenance，未扩大重试。

独立确定性结果：

- `p2_novel_008`：3722 字符，误差 3.39%；
- `p2_script_001`：1615 字符，误差 10.28%，ARC 单场解析成功；
- `p2_script_008`：3183 字符，误差 11.58%，ARC 单场解析成功；
- `p2_script_014`：1048 字符，误差 12.67%，ARC 单场解析成功；
- 四条均有唯一 `think`/`conception`，无括号动作、未知 Markup、代码围栏；原稿硬审计 4/4 通过。

证据入口：`workspace/reports/r2_quality_revision_provenance_20260910.json`、`r2_quality_revision_contract_20260910.json`、`r2_quality_revision_audit_20260910.jsonl`、`r2_quality_revision_diff_20260910.patch` 和 `.tmp/antigravity/r2-quality-revision-prompt-20260910.md`。本轮不作文学质量通过结论；Astra/人工仍需检查证据边界、连续性、文学增量和是否重新装配。原始候选 JSONL 的 `messages` 未被升级为 AGY 原始请求，缺少 teacher capture 的来源继续标记为 `unknown`；`p2_novel_007` 保持 `provenance_incomplete`。

## 2026-09-10：P3 本机 INT8 LoRA 工程烟雾测试完成

角色：Luna（执行）/ Astra（此前已授权本机工程资格）

状态：**10/10 PASS**。本轮只验证训练工程生命周期，不验证文学质量，不产生正式训练授权。

### 输入与边界

- 本地 HF Transformers 检查点：`D:\unsloth-workspace\models\qwopus-v3`；GGUF 未用于训练。
- 固定隔离数据：8 条 P2 非正式样本（4 条小说、4 条 ARC），复制到本 run 的 `data\p3_smoke_samples.jsonl`；没有扩大数据集。
- 配置：BitsAndBytes `load_in_8bit=True`、BF16 计算、LoRA rank/alpha=16、batch=1、Unsloth gradient checkpointing、`AdamW8bit`、`max_seq_length=2048`、无 CPU offload。
- P3 run：`D:\unsloth-workspace\runs\20260910-p3-qwopus-int8-smoke-20260910-150000`。

### 已验证证据

1. 环境与 CUDA 导入、HF checkpoint、数据 schema/确定性审计、Chat Template/mask/token budget 全部 PASS。
2. 模型加载和设备映射 PASS：单卡 `NVIDIA GeForce RTX 4070 Ti SUPER`，总显存 15.992 GiB；模型加载后约 11.5 GiB；`Qwen3_5ForConditionalGeneration` 首参数位于 `cuda:0`。
3. LoRA 与视觉冻结 PASS：预期 248 个文本线性投影目标全部注入，视觉参数没有可训练项。
4. 单步前向、loss、反向和 `AdamW8bit` 更新 PASS：最小非质量探针 62 tokens，loss `3.9633`，梯度有限，496 个梯度张量和 496 个 adapter 张量发生更新。该 loss 和更新只说明生命周期能运行，不能说明文学收益。
5. adapter 保存 PASS；独立进程重载和生成 PASS（32 个生成 token）。当时“合并导出
   PASS”只表示 6 个 safetensors 分片成功序列化；2026-09-14 追溯复核发现其仍含
   BitsAndBytes INT8/UINT8 tensor 和量化配置，**整模导出结论已作废**。
6. `workspace\accepted\` 没有新增 P3 样本，run 中 `accepted_written=false`。目录内已有的历史 `sft_10_samples_v2.jsonl` 未被本轮改写；它不构成 P3 accepted。

### 长度资格边界

8 条真实样本按真实 Chat Template 完整渲染均未被静默截断，但全部超过本轮 `max_seq_length=2048`：小说约 12,696–14,710 tokens，剧本约 5,791–7,815 tokens。每条均满足 prompt 标签全为 `-100`、assistant target 非空且 EOS 位于监督区域。故本轮 2K 只证明最小工程生命周期；生产长度必须另做 4K/8K 等资源资格测试，不能把本轮 PASS 当作完整 story unit 可训练的证明。

### 失败与警告

- 首次独立合并因 Qwen3.5/Unsloth 配置树含不可序列化 `function` 失败，保留在
  `merge_report_initial.json`；清理配置树后虽得到 `merge_report.status=PASS`，但
  2026-09-14 新 export gate 证明它是假整模，该 PASS **不得再作部署证据**。
- PEFT 仍警告：将 LoRA 合并到 8-bit 线性层可能因量化舍入造成生成差异；合并成功不等于与 adapter 推理质量等价。
- 8080 的 `llama.cpp` GGUF 推理服务确认是独立基线，本轮未停止、未作为训练模型使用。

### 交接决策边界

正式 SFT、DPO/SimPO、RL、工具轨迹扩产、云端运行和 accepted 放行均未由 P3 自动授权。待 Astra 完成 R2 文学/Oracle 终态、基座资格和数据冻结审查后，再决定是否进入正式三臂 SFT；当前仍不能把最小探针、生成文本或合并产物解释为后训练收益。

证据入口：`artifacts.json`、`lifecycle_report.md`、`decision.md`、`length_feasibility.json`、`reload_report.json`、`merge_report.json`、`merge_report_initial.json`、`data_manifest.json`。

### 复现命令

以下命令用于新建独立 run；不要把新的完整运行指向已有 run 目录：

```powershell
& 'D:\APP\conda\envs\unsloth\python.exe' 'D:\Desktop\sparkarc\!spark-pen\sft-data-gen\p3_training_smoke.py' `
  --data 'D:\Desktop\sparkarc\!spark-pen\sft-data-gen\workspace\candidates\p2_medium_long_v1_20260910.jsonl' `
  --commissions 'D:\Desktop\sparkarc\!spark-pen\sft-data-gen\workspace\manifests\commissions_p2_medium_long_v1_20260910.jsonl' `
  --model 'D:\unsloth-workspace\models\qwopus-v3' `
  --run-dir 'D:\unsloth-workspace\runs\<new-run-id>' `
  --max-seq-length 2048
```

本次已执行的独立子流程命令记录在 `artifacts.json`；其固定参数为 `--reload-only` 和 `--merge-only`，均使用同一 run 的 `checkpoints\adapter` 与 `--max-seq-length 2048`。数据审计命令也完整保存在 `artifacts.json` 的 `data_audit.command` 字段。

## 2026-09-10：P3 生产长度资格测试完成

角色：Luna（执行）/ Astra（待验收）

### 测试目的与边界

在不进入正式 SFT、不扩大数据、不写入 `workspace/accepted/` 的前提下，使用本地 `unsloth/Qwen3.5-9B` HF 检查点和当前 BitsAndBytes INT8 LoRA 配置，对三条固定真实候选执行完整 assistant target 的一次 forward、loss、backward 与 `AdamW8bit` optimizer step。测试禁止截断，独立进程、独立 run；不使用 GGUF 训练，不启用 CPU offload，不启动 DPO/RL。

执行脚本已增加独立入口：`p3_training_smoke.py --qualification-only --qualification-id ...`。该入口按固定候选 ID 隔离数据，重新运行 SparkArc 数据闸机和真实 chat template，完整监督 assistant target，保存环境、模型、mask、梯度、显存和异常报告。

### 三档结果

| 候选 | 完整序列 | 状态 | 关键结果 | 独立 run |
| --- | ---: | --- | --- | --- |
| `p2_script_014` | 5,791 tokens | **PASS** | loss `2.2383`；496 个梯度张量有限并更新；约 1,230.7 秒 | `D:\unsloth-workspace\runs\20260910-p3-length-qualification-int8-20260910-230000-script014` |
| `p2_script_008` | 7,815 tokens | **PASS** | loss `2.0744`；496 个梯度张量有限并更新；约 321.8 秒 | `D:\unsloth-workspace\runs\20260910-p3-length-qualification-int8-20260910-232500-script008` |
| `p2_novel_008` | 14,710 tokens | **OOM** | 首次完整 forward 的 BitsAndBytes INT8 矩阵量化阶段 CUDA OOM；未完成反向 | `D:\unsloth-workspace\runs\20260910-p3-length-qualification-int8-20260910-233200-novel008` |

三条样本的确定性数据闸机、assistant-only mask、EOS 监督和完整 token 渲染均通过；前两档没有静默截断。前两档报告中的 `peak_allocated/peak_reserved` 分别约为 24.43/25.53 GB、33.06/34.64 GB，显著高于 RTX 4070 Ti SUPER 的 15.992 GiB 物理显存，说明 Windows WDDM/Unsloth 智能梯度卸载参与了运行，不能把这些虚拟分配值当成可迁移到 Linux 云端的真实显存需求或良好吞吐证明。

### 解释边界

- `PASS` 只表示当前本机路径能完成一次完整序列的训练生命周期探针，不表示正式 SFT 可接受，也不表示文学收益。
- 14,710 tokens 在相同配置下 OOM，因此当前本机 INT8 LoRA 配置没有获得该长度档的生产资格；按授权停止更长档，不能以截断、CPU offload 或改 batch 掩盖边界。
- 5,791 tokens 档耗时约 20.5 分钟，7,815 tokens 档约 5.4 分钟，耗时异常差异和 Windows 分页行为需要 Astra 在正式训练决策中单独解释；Luna 不据此推荐训练配方。
- Qwen tokenizer 仍报告 Mistral regex 修复警告；本轮没有擅自改变 tokenizer 或重新生成历史 token 统计，需 Astra 决定是否建立 tokenizer 修复后的对照资格 run。

### 8080 服务状态

为释放约 5 GiB 显存，资格测试开始前已正常停止此前确认的 PID `42452` 的独立 `llama-server`；SparkArc 后端及其他进程未停止。当前没有 `llama-server` 进程。需要恢复基线时使用原命令：

```powershell
& 'D:\unsloth-workspace\tools\llama.cpp\bin\llama-server.exe' `
  --model 'D:\unsloth-workspace\models\gguf\qwopus-v3-q8_0.gguf' `
  --host 127.0.0.1 --port 8080 --n-gpu-layers all `
  --ctx-size 65536 --parallel 1 --alias qwopus-v3-q8
```

### Astra 验收边界

本轮没有授权正式 SFT、数据放行、云端运行、DPO/SimPO 或 RL。Astra 需要结合 R2 文学/Oracle 终态和数据冻结，决定是否保留当前 5.8K/7.8K 档作为正式训练候选、是否先处理 tokenizer 警告，以及正式训练是否必须迁移到 Linux/云端再做长度资格。所有资格证据入口为各 run 的 `qualification_report.json`、`qualification_report.md`、`artifacts.json`、`length_feasibility.json` 和 `data_manifest.json`。

## 2026-09-11：P3 标准 Gradient Checkpointing 更正复测

角色：Luna（执行）/ Astra（待验收）

### 触发与目标

历史 5,791/7,815 token 资格 run 的参数使用了 `use_gradient_checkpointing="unsloth"`，运行时出现 `Unsloth: Will smartly offload gradients to save VRAM!`。它们只能标记为 `execution_pass / offload_detected`，不能作为“无 smart offload”显存资格证据。本轮依据 Unsloth 当前公开实现，将 `FastVisionModel.from_pretrained` 和 `FastVisionModel.get_peft_model` 两处参数统一改为 `use_gradient_checkpointing=True`，不改 site-packages、不启用权重 CPU offload、不修改模型和候选数据，然后在新 run 中复测前两档。14,710 token 档不重测。

### 标准 GC 运行时判定

`p3_training_smoke.py` 现在把运行时 checkpoint 实现写入报告：标准路径应为 `CheckpointFunction`、`checkpoint`、`transformers.modeling_utils.checkpoint`，并且 `smart_gradient_offload_active=false`。两次新 run 均满足这一判定；模型报告仍显示 `device_map=null`、首参数位于 `cuda:0`、`is_loaded_in_8bit=true`，没有证据表明权重被放到 CPU。

### 复测结果

| 候选 | 完整序列 | 状态 | 运行时间 | loss | 峰值 allocated/reserved | smart offload | 新 run |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| `p2_script_014` | 5,791 tokens | **PASS** | 3,010.45 秒 | 2.2383466 | 25.80/27.17 GB | false | `D:\unsloth-workspace\runs\20260911-p3-length-qualification-int8-standard-gc-script014` |
| `p2_script_008` | 7,815 tokens | **PASS** | 549.03 秒 | 2.0743830 | 34.97/36.86 GB | false | `D:\unsloth-workspace\runs\20260911-p3-length-qualification-int8-standard-gc-script008` |

两档均通过真实 Chat Template、assistant-only mask、EOS 监督、完整 forward/loss/backward、有限梯度和 `AdamW8bit` 更新；每档 496 个 LoRA 张量发生更新。两档均未静默截断，`accepted_written=false`。详细证据在各 run 的 `qualification_report.json`、`qualification_report.md`、`length_feasibility.json`、`data_manifest.json` 和 `logs`。

### 解释边界

- 这两次 PASS 是“标准 GC 条件下单条真实样本完成一次训练步骤”的工程执行证据，不是正式 SFT 资格、吞吐承诺或文学质量收益。
- PyTorch 的虚拟 `allocated/reserved` 数值高于 15.992 GiB 物理显存，说明 Windows WDDM 共享系统内存/分页可能参与；这不是 Unsloth smart gradient offload，也不能直接换算为 Linux/云端真实显存需求。
- 5,791 档耗时约 50 分钟、7,815 档约 9 分钟，差异说明本机 WDDM 分页/缓存状态对吞吐影响很大；不得据此给正式训练估算速度。
- 启动时仍有 tokenizer 的 Mistral regex 修复警告。本轮没有改变 tokenizer，也没有重算历史 run；是否另建 `fix_mistral_regex=True` 对照由 Astra 决定。
- 14,710 token 历史 run 仍为 OOM，按原停止条件不重测；更长档不得通过截断或未授权 offload 掩盖。

### 服务与后续边界

本轮没有连接 AutoDL、没有下载模型、没有写入 `accepted/`、没有启动正式 SFT/DPO/RL，也没有修改 SparkArc 主项目链路。资格测试结束后应恢复 8080 独立 `llama-server` 并检查 `/health`；服务恢复不改变上述训练结论。Astra 后续需要决定：是否在 Linux/云端重复长度资格、是否先做 tokenizer 修复对照、以及是否把 5.8K/7.8K 纳入正式训练候选。

## 2026-09-11：P3 本机资格阶段交接收口

角色：Luna（执行）/ Astra（待验收）

### `p2_script_001` 完整生命周期

独立 run：`D:\unsloth-workspace\runs\20260911-p3-length-qualification-int8-standard-gc-script001-lifecycle`；报告：`qualification_report.json`、`qualification_report.md`、`length_feasibility.json`、`data_manifest.json`、`artifacts.json`。

- 完整序列 `6,638` tokens；prompt `4,638`；assistant target `2,000`；正文 `2,822` 字符；无截断，EOS 在监督区。
- 标准 PyTorch Gradient Checkpointing：`CheckpointFunction` / `checkpoint`；`smart_gradient_offload_active=false`；`cpu_offload=false`；`device_map=null`；首参数位于 `cuda:0`。
- full forward/loss/backward、`AdamW8bit` 更新、496 个 LoRA 张量有限且发生更新：**PASS**；loss `2.2645113468170166`。
- adapter 保存：**PASS**；独立重载与生成：**PASS**（41.76 秒）；合并导出：**PASS**（47.91 秒）。完整生命周期四项均通过。
- 峰值统计约为 allocated `29.60 GB` / reserved `30.83 GB`。这是 Windows WDDM/PyTorch 虚拟分配观测，不能直接当作 Linux 物理显存需求。
- `accepted_written=false`；没有把资格样本写入正式数据。

### 8 条真实样本的长度状态

| 样本 | 完整 tokens | 本阶段状态 | 说明 |
| --- | ---: | --- | --- |
| `p2_novel_001` | 13,185 | `NOT_RUN` | 仅有 62-token 最小探针，完整长度未运行 |
| `p2_novel_004` | 13,905 | `NOT_RUN` | 仅有 62-token 最小探针，完整长度未运行 |
| `p2_novel_008` | 14,710 | `OOM` | 历史完整长度测试 OOM；按停止条件不重测 |
| `p2_novel_014` | 12,696 | `NOT_RUN` | 仅有 62-token 最小探针，完整长度未运行 |
| `p2_script_001` | 6,638 | `PASS` | 标准 GC、完整 forward/backward/optimizer、保存/重载/合并均通过 |
| `p2_script_004` | 7,364 | `NOT_RUN` | 仅有 62-token 最小探针，完整长度未运行 |
| `p2_script_008` | 7,815 | `PASS` | 标准 GC 完整单步通过；未做保存/重载/合并 |
| `p2_script_014` | 5,791 | `PASS` | 标准 GC 完整单步通过；未做保存/重载/合并 |

这里的 `NOT_RUN` 指没有完成真实长度的训练步骤，不是失败；历史最小探针的 10/10 PASS 也不能外推到完整 Story Unit。三个 `PASS` 只表示当前 Windows 工程路径在相应边界完成一次真实长度训练步骤，其中只有 `p2_script_001` 完成了完整保存闭环；不表示正式 SFT 已获准、不表示文学质量收益，也不表示云端资源已经资格通过。

### 8080 服务状态

独立 `llama-server` 已按既有 Q8 GGUF 基线命令恢复，PID `34584`，`GET http://127.0.0.1:8080/health` 返回 `HTTP 200` 与 `{"status":"ok"}`。本次只恢复独立推理基线，没有停止或修改 SparkArc 后端。

### 下一步边界

父代理验收前继续冻结：不重测 `p2_novel_008`，不扩充数据，不写 `workspace/accepted/`，不连接 AutoDL，不启动正式 SFT、DPO 或 RL。若进入云端，必须重新记录 Linux 物理显存、权重设备、checkpoint/offload 模式、序列长度、吞吐和多步稳定性；不能复用 Windows WDDM 数值。

## 2026-09-11：P3 迁移风险审计完成

详细报告：[P3 本机资格结果的迁移风险审计](research/p3-migration-risk-audit-20260911.md)。本轮没有重新加载模型或运行长序列 GPU；只读取脚本、已有 run、safetensors header、安装源码、tokenizer/config 和 8 条固定材料，并运行纯函数回归。

### 关键结论

- `merge_only` 的真实链路是：INT8 基座 `load_in_8bit=True` → `PeftModel.from_pretrained(adapter)` → `merge_and_unload()` → `save_pretrained()`。没有 BF16/F16 反量化合并分支。
- 初次失败是 `merged.config` 中 `get_loading_attributes` callable 无法 JSON 序列化；当前清理逻辑只把 `merged.config` 内 callable 替换为字符串，不删除量化配置，也不改变 tensor dtype。
- merged 产物共 1472 个 tensor：`BF16=189`、`F32=571`、`I8=356`、`U8=356`；有 356 个 `I8` 权重、356 个 `F32 SCB` 和 356 个 `U8 weight_format`。配置仍为 BitsAndBytes `load_in_8bit=true`，`torch_dtype=null`。
- PEFT 日志存在 8-bit merge rounding warning。`merge_export=PASS` 只代表序列化成功，不能代表可部署或与 adapter 推理等价。
- 已有 `reload=PASS` 只验证“INT8 基座 + adapter”，没有从 `checkpoints/merged` 独立加载；merged 部署状态为 `NOT_PROVEN`。
- Mistral regex warning 是 Transformers `5.5.0` 的通用检测误触发：Qwen3.5 `model_type=qwen3_5`，本地 tokenizer 配置正则与 Qwen3.5 源码逐字一致。本轮未启用 `fix_mistral_regex=True`，未改历史 token 统计。
- `p2_script_001` 的 `2822` 是 assistant raw content 字符数，`1918` 是 `count_story_body_chars(..., "arc")` 的正文字符数；同一原文、不同口径，没有数据被改写。

### 本轮改动与验证

- 修复 `p3_training_smoke.py` 资格报告重复 checkpoint 行，并让 `CUDAOutOfMemoryError` 也写出资源边界说明。
- 新增 `benchmark/tests/test_p3_training_smoke.py`，不加载模型覆盖 OOM 不误标 PASS、无静默截断、报告字段和生命周期 gate。
- 绝对路径 Python 回归：`29 passed`；没有连接 AutoDL、下载模型、扩大数据或写入 `accepted/`。

### 迁移阻塞项

迁移前必须新增“从 merged 目录独立加载、生成、记录 dtype/量化配置和输出差异”的验证。当前 `--reload-only` 仍只加载原始 INT8 基座和 adapter，8080 运行的是原始 Q8 GGUF，也不能替代 merged 验证。Linux/云端显存、多步训练和 tokenizer 版本对照仍未覆盖。

## 2026-09-11：AutoDL 首启前数据与环境预检完成

角色：Luna（客观工程审计）/ Astra（后续验收）

### 本轮完成

- 重新运行 P2 原始装配 JSONL 的 `data_audit.py`，使用真实委任清单，结果 **32/32 PASS**；输出：`sft-data-gen/workspace/reports/preflight_data_audit_p2_20260911.jsonl`。
- 新增 tokenizer-only 预检脚本：`sft-data-gen/preflight_context_audit.py`。它复用 P3 的真实 `apply_chat_template`、prompt 前缀和 assistant-only mask 逻辑，不加载模型权重、不执行 GPU 训练。
- 使用本地 HF 检查点 `D:\unsloth-workspace\models\qwopus-v3` 重新计算 P2 全部 32 条完整上下文：输出：`sft-data-gen/workspace/reports/preflight_context_audit_p2_20260911.json` 与同名 `.md`。
- 预检结果：完整序列范围 `5,568–14,710` tokens；32/32 超过 2K，32/32 超过 4K，16/32 超过 8K，0/32 超过 16K；32/32 assistant target 非空、EOS 位于监督区、prompt 标签全为 `-100`。
- 角色、工具调用/回执配对和 provenance 表面字段均为 32/32 PASS；这不等于 provenance 已经过 AGY 原始请求真实性核验，也不等于文学质量或 Oracle 语义通过。
- 新增首启手册：`research/autodl-first-start-package-20260911.md`，固化基础镜像、代理、缓存、M0–M4 阶段、9B/27B 边界、镜像保存门和停止条件。

### 当前决策

**可以准备并执行第一条 Linux/AutoDL 迁移资格测试；不能直接放行小批 SFT。**

允许的首启范围：

1. M0：记录单 vGPU、物理显存、CUDA、实际 Python/Unsloth 版本和缓存路径；
2. M1：在云端仅运行 tokenizer/parser 预检；
3. M2：在隔离短 fixture 上做 batch 1、rank 16、标准 PyTorch gradient checkpointing、BF16 计算、`AdamW8bit` 的 3-step 生命周期测试。

仍然冻结：连接后立即跑全 P2、正式 SFT、`workspace/accepted/` 写入、AGY 扩产、DPO、RL、27B 长序列和任何把 P2 candidate 当 accepted 的操作。正式数据仍需 R2 文学/Oracle/Astra 终态、B0 基座决定和三臂数据冻结。

### 云端验收必须补齐的证据

- Linux 实际物理显存、权重设备、checkpoint/offload 运行态和峰值；
- 2K/4K/6K–8K 代表性长度的无截断资格；必要时再决定 12K–16K；
- 多 step loss/梯度有限性、adapter 保存、独立重载、继续训练和部署导出；
- merged 目录独立加载/生成与 adapter 路径差异；
- 云端 tokenizer/Transformers 版本是否改变历史 token 统计。

AutoDL 首启包已明确：镜像只保存干净环境，模型、数据、缓存、checkpoint 和日志
放 `/root/autodl-tmp` 或独立文件存储；保存镜像前必须停止 Studio、清理 token/代理
明文并记录版本清单。若真实 GPU 数、显存、依赖、mask/EOS、保存恢复或无 offload
门失败，保留独立 run 并停止，不用截断或 CPU offload 掩盖。

## 2026-09-11：AutoDL 命令可执行性与数据分层收口

角色：Luna（执行与客观工程审计）

### 首启手册修正

- M0 现在实际执行 `1024×1024` CUDA FP16 矩阵乘并检查有限值，不再只记录版本。
- Studio 启停/升级脚本改为逐项检查：基础镜像尚未安装脚本时不把 M0 误判为脚本失败，但明确只能停在 M0，安装官方 Studio 后才进入 M2。
- M1 统一使用 `SPARKPEN_REPO`，要求它是包含 `benchmark` 与 `sft-data-gen` 的 SparkPen 子项目根目录；同时补齐 `data_audit.py --commissions` 和 tokenizer-only 预检的可直接命令。
- M2 统一使用数据盘 `SPARKPEN_DATA`、HF Transformers checkpoint 路径和独立 `M2_RUN_DIR`，调用 P3 内联 `minimal_probe_messages()`；当前入口执行一次非质量 probe step，并完成 adapter 保存、独立重载和 merged 序列化，不把它伪装成多步或文学训练。
- `p3_training_smoke.py` 改为从自身 `!spark-pen` 子项目定位 `PROJECT_ROOT`。云端只复制 SparkPen 子项目时，内部 `data_audit` 子进程不会再错误寻找主仓库父目录下的 `!spark-pen`。

### 数据分层清单

正式清单：
`sft-data-gen/workspace/manifests/data_strata_manifest_v1_20260911.json`，人读版同名 `.md`。

- P2 原始候选：32 条，全部为 `candidate_not_accepted`；硬审计 32/32，但 Oracle、文学和 Astra 终态未完成。
- R2 返修候选：4 条，状态 `revision_complete_not_accepted`；与 P2 的四个 ID 重叠，返修 think/conception 不能与原 teacher trace 拼接，原始 teacher provenance 为 unknown。
- 工程 fixture：内联最小探针 1 个、P3 smoke 选样 8 条、benchmark v0 fixture 9 个；全部 `never_training_data`。
- 历史 `sft_10_samples_v2.jsonl`：10 条混合旧批，缺当前 quality/provenance 证据，状态 `legacy_quarantine`；路径含 `accepted` 不改变当前正式 accepted 为 0 的事实。

### 下一阶段唯一入口

用户明确启动 AutoDL 后，按首启包逐步执行 M0 → M1 → M2。M0–M2 结果交 Astra 验收，
再决定是否进行 R2 终态、长度资格和 S200/HV200/HG200 冻结。此交接前不得生成新 AGY
数据、扩充 P2、写入 accepted、启动正式 SFT、DPO 或 RL。

资源选择不由代理代替用户：

- 32GB 先测：默认建议，成本低，先验证现有单 vGPU 路线；
- 48GB 直接测：为 27B/更长上下文留余量，但仍必须执行 M0–M2，不能购买或切换实例后宣称已通过训练资格。

## 2026-09-11：W200 v2 本机试批完成，等待文学验收

角色：Luna（执行与确定性审计）；本节不作文学质量结论，不授权训练。

### 批次范围与生成证据

- 批次：`w200_v2_20260911`；入口：`sparkpen-literary-author-v2`；固定 AGY 模型：`gemini-3.7-flash-high`，`effort=high`。
- 4 个全新项目、每项目 4 条独立 `story_unit`，共 16 条纯合成专有模式候选；没有下载模型，没有训练，没有写入 `workspace/accepted/`。
- 项目为：日常关系小说、幻想冒险小说、喜剧 ARC、现实职业 ARC。项目种子 `context` 保持真实空态，没有伪造 StoryMemory 或前置正文。
- 执行器修复包括：引用文件快照、动态最小长度、全新候选目录、越界文件禁止、委任文件存在性检查、AGY 退出码和 `result.status=SUCCESS`/模型锁定检查、运行 manifest/候选快照/审计记录，以及只针对确定性审计错误的自动修订。Pester：`3 passed, 0 failed`。
- 4 个 AGY 会话均返回 `SUCCESS`：
  - 日常关系：`bf7ceede-64be-46ec-baa0-875abe51d26a`；正文字符 `1479/2291/3467/446`，4/4 通过。
  - 幻想冒险：`3e64fe2b-2f9f-4be6-95f9-dab07e33b708`；正文字符 `1741/2445/3225/712`，4/4 通过。
  - 喜剧：`de2c5fc1-18b0-46da-b128-3c9b989e7e22`；正文字符 `1750/2437/3316/1169`，4/4 通过。`u02` 曾因确定性生产元词 `原稿` 被定向替换为排练语境中的“老台本/旧台本”，再次审计通过；没有文学重写。
  - 现实职业：`bdc37b90-fe1d-4fd3-b468-dce3c3bc1220`；正文字符 `2053/2710/3521/1626`，4/4 通过。

### 装配与硬门禁

- 新增 `sft-data-gen/assemble_w200_v2.py`。它复用 `benchmark.sparkbench.prompts.build_messages`、SparkArc `count_story_body_chars` 和真实项目文件；assistant 原稿逐字保留，`system + user + assistant` 消息规范化保存，本批没有工具调用，因此没有伪造 `tools/tool_calls`。
- 装配输出：`sft-data-gen/workspace/assembled/w200_v2_20260911_sparkpen_sft2.jsonl`，16 条；合并委任：`w200_v2_20260911_commissions.jsonl`；装配 manifest：`w200_v2_20260911_assembly_manifest.json`。
- `length_spec.actual`、原稿审计和 provenance 哈希均由脚本实测回填。`source_id` 使用 `synthetic:<sample_id>` 以通过 provenance 表面闸机；AGY 未暴露的原始 teacher request/response 仍明确记录为 `unknown`，不能解释为完整 teacher trace。
- `data_audit.py --commissions --allow-over-target`：**16/16 PASS**。正文格式、唯一 conception、ARC 解析/小说模式、括号动作、长度窗口和实测元数据均通过；`accepted_written=false`，`quality.human_reviewed=false`。

### tokenizer-only 证据

- 模型 tokenizer：`D:\unsloth-workspace\models\qwopus-v3`，`model_type=qwen3_5`，`TokenizersBackend`。没有加载模型权重或执行 GPU 计算。
- 输出：`w200_v2_20260911_token_audit.json/.md` 与 `w200_v2_20260911_token_summary.json/.md`。
- 全量 chat template：完整序列 `3845–7595` tokens，总计 `93834`；prompt 总计 `60799`，assistant target 总计 `33035`；SparkArc 正文总计 `34388` 字符。
- 16/16 超过 2K，15/16 超过 4K，0/16 超过 8K；16/16 prompt 标签全为 `-100`、assistant target 非空、EOS 位于监督区、解析器侧无截断。
- 模式聚合：小说 8 条，完整序列 `3845–6557`、assistant target 总计 `14143`；ARC 8 条，完整序列 `5594–7595`、assistant target 总计 `18892`。详细项目/模式/长度桶统计见 token summary。
- Transformers 仍打印 Mistral regex 通用警告。本轮未传 `fix_mistral_regex=True`，未修改 tokenizer，统计必须与未来修复分支分开比较。

### 当前边界与下一步

- W200 v2 当前状态是 `candidate_assembled_hard_audit_pending_literary_review`，正式 accepted 仍为 **0**。硬门禁通过不等于文学质量、Oracle 语义、跨单元连续性或可训练收益通过。
- 下一道门是 Astra/人工隐藏来源的文学盲评与 Oracle 语义核验；在该门完成前，不把 16 条复制到 `accepted/`，不启动正式 SFT、DPO/SimPO 或 RL，不扩充 W200。
- teacher 原始请求/响应不可追溯是本批 provenance 限制；如果后续正式训练要求真实 teacher trace，必须让 AGY 适配器保存原始输入/输出捕获，再单独装配新 revision，不能事后从本 JSONL 推断。

## 2026-09-11：W200 v3 独立试批执行包

R1 复核未达到 v2 的 12/16 扩批门（暂列 9 条可用、7 条需返修），因此只执行独立 v3 16 条，不救旧稿、不扩到 32/200。四个项目由 AGY 全新原创，小说/ARC 各两个；每项目四个独立 `story_unit`，前三个目标为 1800/2600/3600，第四个为 600/800/1200/1600 控制目标。具体世界观、角色、梗概、大纲和节拍由 AGY 先行生成并在正文前冻结；Luna 只负责格式、配额、目录隔离、同源上下文、确定性硬审计和装配。

本轮启动器支持 `-AuthorEntry v3`，默认 `v2` 保持兼容。v3 运行必须使用 `sft-data-gen/literary-author-v3.md`，只向 AGY 投影冻结的真实 Scriptwriter 输入和协议文件；不投影 `seed_context.json`、Oracle、旧稿、旧评语、装配结果、报告、style/Muse/Critic 内容。`run-manifest.json` 记录 author entry、模型、effort、实际工作目录、脚本目录、引用快照、输入投影、候选快照、CLI 状态和硬审计报告。

执行顺序固定为：先运行一个全新项目验证 AGY 入口和隔离边界，成功后用相同配置运行余下三个项目；最多一次确定性硬返修，`review_flags` 不触发返修。保存原稿和所有 CLI/审计日志；原 teacher envelope 不可见，标记 `unknown`。AGY 沙箱/权限类错误若两次同因失败立即停止并上报，不得关闭安全边界或无限重试。批末产出 16 条装配、硬审计、token 审计、题材/字符/token 汇总，正式 accepted 仍为 0，等待 Astra 全量审阅。

## 2026-09-11：W200 v2 协议对齐 p3

本轮只修正 `!spark-pen` 内的上下文、审计和启动器链路，没有生成新的文学候选，没有运行真实 AGY 生产回合，也没有写入 `workspace/accepted/`。

- 新增 `sft-data-gen/sparkarc_scriptwriter_context.py` 作为真实上下文适配器：临时投影项目、恢复 `USERDATA_ROOT`、canonical 化角色和关系，并调用 `build_scriptwriter_context()`、`build_scriptwriter_context_pack()` 与真实 style fallback。`author_input` 不含 Oracle 或 `seed_context` 重复字段。
- `assemble_w200_v2.py` 现在必须读取冻结 `--scriptwriter-inputs`；新默认输出使用 `w200_v2_20260911_protocol_alignment_p3_*` 独立命名。已有 16 条旧候选重新装配为新的 candidate-only JSONL，`accepted_written=false`。
- `raw_candidate_audit.py` 将生产元词记录为包含 `term` 和短 `context` 的 `review_flags`，不再因合法对白或叙事中的“上一章/本文/返修”等词硬失败；think、conception、代码围栏、小说 ARC marker、长度和 think 上限仍是硬门禁。
- `run-agy-data-gen.ps1` 默认最多 1 次确定性返修，启动前生成只读 `scriptwriter_inputs.jsonl`，不投影 `seed_context.json`，并记录 `init.cwd` 为 `actual_cwd`。输入视图和快照校验明确标注不等于 OS 级读取隔离。

验证结果：benchmark pytest `38 passed`；Pester `5 passed`；四个项目原稿硬审计 `16/16`；新装配 `data_audit.py` `16/16`；tokenizer-only 预检 `16/16`，完整序列 `3912–7641` tokens，无解析截断。tokenizer 预检使用已有 `unsloth` 环境，因为 `llm` 环境缺少 PyTorch/Torchvision；保留 Mistral regex 警告，未修改 tokenizer。

独立证据位于 `sft-data-gen/workspace/assembled/w200_v2_20260911_protocol_alignment_p3_*`、`sft-data-gen/workspace/reports/w200_v2_20260911_protocol_alignment_p3_raw_audit_*` 和 `workspace/reports/w200_v2_20260911_protocol_alignment_p3.md`。文学盲评、Oracle 语义核验和 teacher 原始 envelope 仍未完成，正式 accepted 继续为 0。

## 2026-09-11：W200 v3 试批终验完成，等待文学与 Oracle 终态

角色：Luna（确定性执行与证据整理）；AGY（唯一文学作者）；Astra/人工（待文学与 Oracle 终态验收）

### 批次事实

- 批次：`w200_v3_20260911`；入口：`sparkpen-literary-author-v3`；固定模型：`gemini-3.7-flash-high`，`effort=high`。
- 四个全新项目、两个 novel 与两个 script，每项目 4 条独立 `story_unit`，共 16 条候选。项目为 `w200_v3_daily_rel_001`、`w200_v3_fantasy_002`、`w200_v3_comedy_003`、`w200_v3_profession_004`。
- 四个项目最终种子运行均 `SUCCESS`、8 个种子协议文件完整。幻想项目保留一次“缺少 `seed_index.json`”失败重跑；职业项目保留一次 `result_status=ERROR` 失败重跑。
- 正文阶段四个最终 AGY 运行均 `SUCCESS`。喜剧和职业项目各使用一次既定确定性硬返修；职业项目的日志含被拒绝的 `unsandboxed RunCommand`，没有关闭沙箱或执行权限绕过。
- 16 条 ID 唯一，provenance 全部为 `AGY:sparkpen-literary-author-v3`。四份冻结作者输入无 `oracle`/`seed_context` 字段或 Oracle 实例；其中 `builder_trace.limitations` 的字面审计说明已在终验报告中单独说明。

### 审计与 tokenizer

- 装配 manifest：`sft-data-gen/workspace/assembled/w200_v3_20260911_assembly_manifest.json`；装配 JSONL 16 条，`accepted_written=false`。
- 外层 AGY 原稿硬门最终 16/16；严格 `data_audit.py` 报告 `13/16 PASS`。拒绝 ID 为 `w200_v3_comedy_003_u03`、`w200_v3_profession_004_u03`、`w200_v3_profession_004_u04`，原因均为 `parenthetical_action`。命中的是技术/规格括号，不能由执行者自行放宽 validator；本轮唯一 AGY 修订轮已耗尽。
- tokenizer：`D:\unsloth-workspace\models\qwopus-v3`；完整序列 `8264–11722`，16/16 超过 8K，0/16 超过 16K；prompt mask、assistant target、EOS 和解析截断均 16/16 通过。tokenizer 总状态因 3 条严格正文失败而为 `FAIL`，不是模板解析失败。
- 正式 `accepted` 仍为 **0**。`workspace/accepted/sft_10_samples_v2.jsonl` 是历史隔离文件，不属于本批。

### 回归与边界

- `D:\APP\conda\envs\llm\python.exe -m pytest benchmark/tests -q`：**38 passed**。
- `Invoke-Pester -Path .\sft-data-gen\tests\run-agy-data-gen.Tests.ps1`：**5 passed, 0 failed**。
- 详细终验报告：[W200 v3 最终工程报告](sft-data-gen/workspace/reports/w200_v3_20260911_final.md)。
- 本批只证明真实上下文投影、AGY 隔离创作、装配、确定性审计和 tokenizer 结构链路；不证明文学质量、Oracle 语义、连续性或训练收益。Astra/人工完成隐藏来源文学盲评和 Oracle 语义核验前，不得把候选复制到 `accepted/`，不得启动正式 SFT、DPO/SimPO、RL 或付费云资源。

### 下一交接动作

1. 读取终验报告、16 条候选、4 份 Oracle 和全部严格失败上下文，完成隐藏来源文学盲评与 Oracle 语义核验。
2. 由负责人判断技术/规格括号的审计分类和 3 条失败样本的处理方式；执行者不在本批自行修正文稿或修改门禁。
3. 只有在可接受子集冻结后，才重新计算 token 配平、项目级 split 和训练前长度资格；正式训练路线仍冻结。
