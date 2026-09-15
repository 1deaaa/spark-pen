# B1 首个产品价值门验收报告

日期：2026-09-15  
审查角色：Astra  
实验身份：`sparkpen-b1-20260915-unattended`

## 1. 结论

B1 的 HF INT8+adapter 候选通过了预注册机器产品门，但还不能认定为最终部署收益。规范化
后的 8 条公开 dev 中，严格 ARC 为 `4/4`，小说格式为 `4/4`，自然结束为 `7/8`，长度
命中为 `6/8`，usable 为 `6/8`。这些结果足以支付一次 BF16 true merge 和 Q8_0 匹配
后端验证的成本。

结论有两个限制。第一，唯一 3,600 字符剧本题发生严重循环并触及 6,144-token 上限，停止
稳定性尚未解决。第二，A3 使用 GGUF Q8_0 + llama.cpp，B1 当前使用 BitsAndBytes INT8 +
LoRA adapter + Transformers；两者不是受控对照。当前可以说“B1 adapter 具备部署验证
资格”，不能说“B1 数据已经证明优于 A3”或“通用文学能力得到提升”。

## 2. 实验与训练闭环

| 项目 | B1 实际值 |
|---|---:|
| 基座 | `Jackrong/Qwopus3.5-9B-v3` |
| 训练方式 | BitsAndBytes INT8 LoRA，BF16 compute |
| LoRA rank / alpha | 16 / 16 |
| 数据 | 32 条，24 条长度/停止定向 + 8 条协议 replay |
| 数值锚点 | `1200:4 / 1800:8 / 2600:10 / 3600:10` |
| 训练窗口 | 16,384 tokens |
| 批次 / 步数 / epoch | 1 / 64 / 2 |
| 总 token | 623,992 |
| assistant target token | 153,820 |
| 训练本体耗时 | 587.06 秒 |
| 吞吐 | 1,062.90 total tokens/s |
| 峰值 allocated | 26,868,431,872 bytes（约 25.02 GiB） |
| 峰值 reserved | 31,706,841,088 bytes（约 29.53 GiB） |
| final adapter 重载 | PASS |

step-32 与 final adapter 文件均完整。final adapter 权重 SHA256 为
`29c1ff48298eb09616487a921decfdf8a220ded7212835875bcf11ea0e6cedf5`。本轮按预注册路线
跳过 merge，没有读取 blind，也没有在云端重复 baseline。

### 2.1 时间与付费效率

远端控制任务从 01:45:21 运行到 03:11:30，墙钟约 86.2 分钟。训练本体仅 587.06 秒；
含保存和独立重载的训练 runner 共 783.48 秒。随后 HF 单线程生成 24,383 completion
tokens，用时 4,272.27 秒，吞吐 5.71 tokens/s；整个评测进程耗时 4,359.89 秒，约占
远端总墙钟的 84%。评测峰值 reserved 约 14.87 GiB，也没有充分利用 32GB 显存。

因此，本轮最主要的付费时间不是训练，而是 Transformers 单线程长输出评测。下一次云端
只承担本地无法完成的 BF16 merge、Q8 转换和加载门；Q8 同步完成后立即关机，完整 dev
返回本地 llama.cpp。除非以后实测并发评测可把整轮压到可接受时间，否则不再把 8 题 HF
评测绑定在云端训练尾部。

## 3. 评测器事件：原始 0/8 为什么无效

云端原始评分报告为 hard pass `0/8`、strict ARC `0/4`、usable `0/8`。8 条输出同时出现
`thinking_missing` 和 `markup_tag_forbidden:think`。逐层核对 token 边界后确认，这不是模型
同时忘记协议，而是评测信封构造错误。

Qwopus 的 chat template 在 generation prompt 结尾已经写入：

```text
<|im_start|>assistant
<think>
```

Transformers `generate()` 只返回 prompt 之后的新 token。因此旧 runner 保存的 continuation
从思考正文开始，包含 `</think>`，却不包含已位于 prompt 中的 `<think>`。llama.cpp/OpenAI
风格响应返回完整 assistant content，旧评分器隐含依赖了这一差异。

修复遵循不覆盖证据原则：

- runner 从实际 chat template 文本中提取 assistant marker 之后的已消费前缀；
- 新结果同时保存 `assistant_prefix`、`raw_continuation` 和恢复后的 `content`；
- 历史 8 条由独立 normalizer 生成派生文件，原始 JSONL 保持不变；
- 未识别的模板直接拒绝，不猜测前缀。

原始 JSONL SHA256：
`28a2fe203505bdf9546cb9995077b1f7468f17727ae58c06ed686c179644eb83`。  
规范化 JSONL SHA256：
`a5de595a74fd2aa084da5d8678a1de981d95655b3b835bf77fec783b79401b53`。

这次事件说明，跨推理后端比较时必须先统一“完整 assistant message”语义；只统一 prompt、
采样参数和任务集仍不够。

## 4. 规范化机器结果

| 指标 | 结果 | 预注册门 | 判定 |
|---|---:|---:|---|
| 严格 ARC | 4/4 | 4/4 | 通过 |
| 小说格式 | 4/4 | 观察项 | 通过 |
| 自然结束 | 7/8 | 至少 7/8 | 通过 |
| 触及生成上限 | 1/8 | 至多 1/8 | 通过边界 |
| 长度 +/-30% | 6/8 | 至少 4/8 | 通过 |
| usable | 6/8 | 至少 3/8 | 通过 |
| MAPE | 12.9171% | 报告项 | 仅自然结束样本 |
| 目标/实际 Pearson | 0.941828 | 报告项 | 阳性响应 |
| 同项目单调响应 | 3/3 | 报告项 | 通过 |

usable 的定义仍是 `hard_pass AND natural EOS AND Hit@30%`。它不是文学质量分数。

### 4.1 唯一灾难样本

`dev_real_02_l3600` 的目标是 3,600 字符，实际正文约 6,080 字符，生成 6,144 completion
tokens 后触顶。其 `ngram_repeat=0.7827`、`dup_para_ratio=0.836`，重复“测影铜仪、三度
偏差、反向校准”等完整段落。该输出虽然格式解析通过，却不是可用成品。

这个案例同时暴露机器指标命名风险：当前 `hard_pass` 主要表达协议/格式硬门，并不包含
自然结束、长度或重复。报告时必须同时给出 usable、触顶和复读指标，禁止单独宣传 `8/8`
hard pass。

## 5. 文学质量初审

7 条自然结束输出整体可读，单 Story Unit 边界和长度条件响应较 A3 的问题样本更稳定。
B1 修复了 `dev_real_01_l2600` 的严重结尾复读；`dev_real_07_l3600` 也更好地停留在当前
单元，没有提前进入下一空间。

这不是通用文学能力提升的证据。样本仍有模板化和解释性过强、高频“冷冽、克制、坚定、
目光”等套语、感官形容堆叠、人物行动服务于信息交代、专业推理伪科学或跳跃，以及局部
事实连续性矛盾。部分输出只是更长，没有更好。文学判定冻结为：

> 没有明确净退化，但也没有证据证明通用文学能力提升。

## 6. 证据强度与竞争解释

| 主张 | 当前证据强度 | 原因 |
|---|---|---|
| B1 学会 SparkArc 输出协议 | 中等 | 8/8 格式、ARC 4/4，但仅 8 条公开 dev |
| B1 改善长度条件响应 | 初步阳性 | 6/8 Hit@30%、Pearson 0.941828、3/3 单调对，但后端不匹配 |
| B1 解决停止/复读 | 不支持 | 仍有 1/8 灾难循环触顶 |
| B1 提升通用文学能力 | 不支持 | 无隐藏身份匹配人评，初审只见持平和混合变化 |
| B1 优于 A3 部署模型 | 未决 | HF adapter 与 llama.cpp Q8_0 混杂 |

替代解释包括：Transformers 与 llama.cpp 的模板/停止处理不同；INT8+adapter 与 merged
Q8_0 的量化误差不同；8 条 dev 的单样本波动较大。下一步必须优先排除这些解释，而不是
立即扩充训练数据。

## 7. 决策与下一步

B1 通过机器部分的第一产品价值门，放行一次匹配后端部署验证。下次 AutoDL 只执行：

1. final adapter 与原基座做 BF16 true merge；
2. 通过 Qwen3.5 MTP 完整性门；
3. Q8_0 `--no-lazy` 转换；
4. 通过有限值检查与真实 llama.cpp 加载门；
5. 同步 Q8、报告、指纹和必要日志后关机。

Q8 下载到本地后，使用冻结 baseline/A3 的完全相同 llama.cpp 配置跑 8 条 dev。只有这次
匹配比较仍满足产品门，才进入扩大 dev、隐藏身份人评、额外 seed 或 80--200 条定向数据。
当前不进入 DPO/RL，不扩 27B，不围绕单个灾难样本立刻追加大批数据。

## 8. 可复现证据

- 同步清单：`artifacts/b1-20260915-unattended/SYNC_MANIFEST.md`
- 训练报告：`artifacts/b1-20260915-unattended/output/sft/training_report.json`
- 原始生成：`artifacts/b1-20260915-unattended/output/dev-final/eval/sft_generations.jsonl`
- 规范化生成：`artifacts/b1-20260915-unattended/output/dev-final/eval/sft_generations.normalized.jsonl`
- 规范化 manifest：`sft_generations.normalized.jsonl.manifest.json`
- 规范化评分：`artifacts/b1-20260915-unattended/output/dev-score-normalized/score.json`
- runner 修复：`sft-data-gen/formal_sft_runner.py`
- 历史结果规范化：`benchmark/independent_eval/normalize_formal_generations.py`
