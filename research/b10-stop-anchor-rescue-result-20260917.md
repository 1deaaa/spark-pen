# B10 终止锚点救援实验结果

日期：2026-09-17  
结论：训练工程通过，候选未过产品门；短 `u04` 锚点强假设被拒绝。

## 1. 问题与预注册判据

B10 检验：在原 96 条上加入 16 条唯一短自然收束 `u04`，是否足以改善长任务的自然 EOS、
长度响应与 Story Unit 停止，同时保留 SparkArc 格式。训练配方固定为 112 steps、1 epoch、
`lr=5e-5`、batch 1、16K、BitsAndBytes INT8 LoRA + BF16 compute。final 先跑两个 3,600
字符历史故障题和一个 1,200 ARC 正对照；任一长题复现机械循环即淘汰。

## 2. 训练工程结果

| 指标 | 结果 |
|---|---:|
| 状态 | PASS |
| samples / steps / epochs | 112 / 112 / 1.0 |
| 训练耗时 | 986.03 s |
| 总 token / assistant target token | 1,136,431 / 263,294 |
| 吞吐 | 1,152.53 tokens/s |
| 峰值 allocated | 28,323,202,560 bytes（26.38 GiB） |
| 峰值 reserved | 32,954,646,528 bytes（30.69 GiB） |
| step-56 / final adapter | PASS / PASS |
| final 独立重载 | PASS，103.39 s |

训练入口没有运行 baseline、dev、blind、merge 或 Q8。工程闭环与模型行为失败必须分开。

## 3. final 哨兵结果

固定信封为 HF INT8 + final adapter、65,536 context、12,288 max new tokens、greedy、
batch 1、seed 3407。

| 任务 | 模式 | EOS | 触顶 | 正文字符 | n-gram 重复 | 段落重复 | 格式 |
|---|---|---:|---:|---:|---:|---:|---|
| `dev_real_02_l3600` | ARC | 否 | 是 | 13,062 | 0.9218 | 0.9119 | 严格 ARC 通过 |
| `dev_real_07_l3600` | 小说 | 否 | 是 | 15,361 | 0.8056 | 0.8574 | 小说格式通过 |

两题均为目标 3,600 字符，长度命中、自然结束与 usable 均为 `0/2`。原始输出显示第一题
循环复制测影铜仪与三处涂改段落，第二题反复复制“你用力按压了一下”等句块，不是正常的
长篇展开。

评测包装进程在第三题之前意外退出，没有形成原定三题 `eval_report.json` 与总 `score.json`。
两条已完成生成均各自写满 12,288 tokens，且无 OOM 或部分写入迹象。我们另以这两条原始
生成补做 `score-partial/score.json`。第三题缺失降低了完整性，但不影响预注册淘汰决定。

## 4. step-56 诊断

final 相比 B9 final 出现强度回归：B9 能自然结束但越界的小说长题，在 B10 final 变成机械
循环。该变化满足预注册的中间 checkpoint 诊断条件。训练顺序表明，step-56 前已经实际见过
10/16 条新增短锚点，因此用相同信封只评最难 ARC 长题。

`dev_real_02_l3600` 用时 2,314.52 s，生成 12,288 tokens 后触顶，无 EOS；正文 13,615
字符，严格 ARC 解析为空，n-gram/段落重复为 `0.8124/0.8232`，usable `0/1`。这排除了
“锚点在前半轮已形成可用甜点，只在后半轮被覆盖”的简单解释。其余两题不再运行。

## 5. 结论边界

证据支持拒绝以下强命题：在当前数据和普通 token-level mean CE 下，仅加入 16 条短组尾
`u04` 正例，足以修复 9B 模型的长端停止与复读。

证据没有证明：

- 所有 Story Unit 边界数据都无效；B10 没有加入 `u01/u02/u03` 中间边界正例；
- EOS 或收束区加权一定有效；B10 没有改变 loss；
- SFT 对 SparkPen 无价值；此前结果已经证明 ARC 协议学习为阳性；
- 量化部署失败；B10 在 merge/Q8 前已被 HF checkpoint 门淘汰。

最合理的下一问题从“是否再加短文”收缩为：普通 mean CE 是否把单个 EOS 与末段收束信号
稀释到不足以约束长生成，以及应优先加权 EOS 单点还是完整收束区。EOS 单点大幅加权存在
提前结束投机风险，B11 必须同时设置短输出退化与长度命中门。

## 6. 产物

本地根目录：`artifacts/b10-stop-anchor-112-20260916-official/`。

- final adapter SHA256：`0a101fe6b33c20d8907a68be238b39b57f710b1413205c3cdc9b2129d0fd8bd2`
- step-56 adapter SHA256：`a5cad016a907041c3cb58b5c080a8fc92f89c09184e4dbdcbf2a2e4639a42b71`
- final 两题原始生成 SHA256：`9b71b7ce6a6af665fc7122a223ce99dfcabe2d05886e4fb1957974aed334de80`
- step-56 单题原始生成 SHA256：`385efc8f9bfa42aba16831952917d22c76e24e1aa557d358b5e753173adfef7e`
- step-56 单题评分 SHA256：`b104e07444d6cc6a82978b126b73965917734d3cf91c7038c96f13055c03f99c`

完整 8 题、merge/Q8、blind、DPO/RL 和 27B 均未执行。
