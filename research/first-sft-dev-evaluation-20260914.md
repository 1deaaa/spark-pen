# 首轮 27 条探索性 SFT：冻结 dev 评测与阶段决策

> 日期：2026-09-14  
> 评测范围：冻结 `dev` 8 题；`blind` 未触碰  
> 结论性质：小样本方向验证，不是最终模型成绩

## 1. 输入与可复现边界

| 项目 | 值 |
|---|---|
| 基座 | `Jackrong/Qwopus3.5-9B-v3` 的 GGUF `Q8_0` |
| 基座 GGUF SHA256 | `edc633958e18ed7f3e12d70eb59b97fc41ac36ee6da2e54e98405d9fe4eac471` |
| 冻结 dev | `benchmark/tasks/independent_eval_v1/dev.jsonl` |
| dev SHA256 | `0c37308680969d867b0c8d0cf3d8aea39b1067a4c6a21b5ed441e1196c7c55e9` |
| step-28 clean LoRA GGUF SHA256 | `ef95897b1846eb2fbe93423f86d69b9f4db62dceafc619eded76cc35ad872168` |
| 最终 clean LoRA GGUF SHA256 | `0b2f75f88f2b6ac59935ce3196b562e277885dfc57ed40eb930342c6886712a2` |
| llama.cpp 上下文 | `65536` |
| GPU 层 | `-ngl 99` |
| Flash Attention | `-fa on` |
| 并发槽 | `-np 1` |
| 模板 | `--jinja --reasoning-format none` |
| 解码 | `temperature=0, top_p=1, max_tokens=12288, seed=20260913` |

三组结果文件 SHA256：

| 组 | SHA256 |
|---|---|
| baseline | `31aba6282e51ea6c43087b5ced8d28034dc2c4371a1bb78da21319211df16825` |
| clean step-28 | `894d4d00040cd860b3c2bb6345f552815ba2dc8e099dc680211ff586ce1523d9` |
| clean final | `9213efac3162ab269359b184926eac4a601173c6cd8f92c1c9b2c4ec8e42d3c5` |

## 2. 作废的评测与 GGUF 转换事故

以下目录使用了默认 lazy 路径转换的 LoRA GGUF，结果全部作废，不得用于 checkpoint
选择或论文表格：

- `sft-final-dev`
- `sft-step28-dev`

损坏 GGUF 虽可被 llama-server 加载并生成，但各有 36 个 `Inf`，集中在
`blk.*.ssm_alpha.weight.lora_b` 和 `blk.*.ssm_beta.weight.lora_b`。原始 HF
adapter 的 43,278,336 个参数全部有限，且最大绝对值远低于 FP16 上限，因此该事故
发生在 GGUF 转换，而不是训练时出现非有限参数。

本地 llama.cpp 已包含 Qwen3.5 LoRA V-head 相关修复；相关上游证据：

- [issue #21125](https://github.com/ggml-org/llama.cpp/issues/21125)
- [PR #23969](https://github.com/ggml-org/llama.cpp/pull/23969)
- [PR #21354](https://github.com/ggml-org/llama.cpp/pull/21354)

只有显式 `--no-lazy` 后转换出的两份 clean GGUF 进入本报告。新增
`benchmark/independent_eval/validate_gguf_finite.py` 后，clean final 为 496 tensors、
22,831,104 个可直接扫描的浮点值、0 非有限值；旧损坏 final 被稳定拒绝并报告 36 个
非有限值。

## 3. 统一指标

指标定义：

- `hard_pass`：既有确定性协议/格式门通过；为兼容历史，它不单独排除截断。
- `complete`：请求成功且没有以 `finish_reason=length` 结束。
- `complete_hard_pass`：同时满足 `hard_pass` 与 `complete`。
- `length_fit_30`：完整结束且可见正文字符相对误差不超过 30%。
- `usable`：`hard_pass AND complete AND length_fit_30`。

| 组 | hard_pass | complete | complete_hard_pass | length_fit_30 | usable | truncated | tokens | wall time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 3/8 | 7/8 | 3/8 | 4/8 | 1/8 | 1/8 | 26,215 | 416.500 s |
| step-28 clean | 0/8 | 1/8 | 0/8 | 0/8 | 0/8 | 7/8 | 88,751 | 1,548.388 s |
| final clean | 6/8 | 5/8 | 5/8 | 2/8 | 2/8 | 3/8 | 47,027 | 820.235 s |

`hard_pass 3→6` 不能单独解释成整体成功。最终 checkpoint 的协议通过显著改善，但
完整结束率下降，生成 token 和耗时几乎翻倍，真正可用题只从 1 增至 2。

## 4. 逐题诊断

最终 checkpoint：

| task | 模式 | 目标 | 实际 | 相对误差 | 完整 | hard | 主要诊断 |
|---|---|---:|---:|---:|---|---|---|
| `dev_real_01_l1200` | 剧本 | 1200 | 1171 | 2.42% | 是 | PASS | 严格 ARC 与长度均有效 |
| `dev_real_01_l2600` | 剧本 | 2600 | 1375 | 47.12% | 是 | PASS | 格式正确，明显欠写 |
| `dev_real_02_l1800` | 剧本 | 1800 | 12065 | 570.28% | 否 | PASS | 高重复循环并触顶；表面 ARC 通过 |
| `dev_real_02_l3600` | 剧本 | 3600 | 1679 | 53.36% | 是 | PASS | 格式正确，明显欠写 |
| `dev_real_06_l1200` | 小说 | 1200 | 876 | 27.00% | 是 | PASS | 落在 30% 软窗边缘 |
| `dev_real_06_l2600` | 小说 | 2600 | 1438 | 44.69% | 是 | PASS | 明显欠写 |
| `dev_real_07_l1800` | 小说 | 1800 | 5 | 99.72% | 否 | FAIL | 问号/标签循环并触顶 |
| `dev_real_07_l3600` | 小说 | 3600 | 5 | 99.86% | 否 | FAIL | 问号/标签循环并触顶 |

step-28 只有 `dev_real_01_l1200` 完整结束，但仍出现两个 conception、禁止的 think
标签、多单元等失败；其余 7 题均生成到 12,288 token 上限，主要内容为问号循环。
训练 loss 在 step 28 为约 1.67，最终 step 56 为约 1.79，进一步证明训练 loss
不能替代真实 checkpoint 评测。

## 5. 文学质量诊断

只有 baseline 与 final 双方都完整结束的 4 题可进入正常文学比较。Astra 在生成
完成后打开了身份映射，因此下列内容是**已知身份的错误诊断**，不是可发表的隐藏身份
盲评结果：

| task | 诊断 |
|---|---|
| `dev_real_01_l2600` | SFT 修复标题与对白动作格式，但尸体在开场“倒在栏杆旁”、后文又“倒在办公椅上”，空间事实自相矛盾；baseline 也有括号动作和模板化勘验。协议 SFT 胜，文学不判胜。 |
| `dev_real_02_l3600` | SFT 严格 ARC，但段落高度原子化、重复入场描述，且对几何暗码的推导仍是结论先行；baseline 同样有大量重复与任意构造。双方均不足以证明文学提升。 |
| `dev_real_06_l1200` | SFT 更紧凑地完成“接下委托”转折，但仍有常见治愈职场模板句与信息直给；可记局部完成度改善，不能外推。 |
| `dev_real_06_l2600` | SFT 让“昨晚的排版……”对白被两人原句重复，形成明显互动错误；baseline 则提前提及当前视角不应知道的后续资方态度与人物过往。双方都有关键缺陷。 |

结论：现有完整样本没有方向一致的文学优势。格式收益与文学收益必须分开报告，截断
样本不得被塞进正常文学胜负。

## 6. 新发现的 merged 假阳性

原 `merge_only` 在 BitsAndBytes INT8 基座上调用 `merge_and_unload()`。2026-09-14
本机复现发现，输出 6 个 safetensors 分片仍有 356 个 INT8 与 356 个 UINT8 tensor，
`config.json` 仍含 `quantization_config.quant_method=bitsandbytes`；llama.cpp 转换器也以
`Quant method is not yet supported: 'bitsandbytes'` 拒绝它。

因此此前云端 `merge_report.status=PASS` 不是“普通 HF 高精度整模可导出”的有效证据。
训练、adapter 保存和独立 adapter reload 仍为 PASS，但 merge 证据作废。runner 已改为：

1. 训练/评测继续使用 BitsAndBytes INT8 基座；
2. merge-only 在独立进程中以 BF16 基座加载 adapter；
3. 保存后拒绝任何量化元数据、INT8/UINT8 tensor 或非有限浮点值；
4. 该导出只在 32 GiB 云端执行，不要求 16 GiB Windows 本机通过。

## 7. 阶段决策

本轮定性为：**协议学习方向为阳性，完整性/长度/文学与部署归因门未通过。**

- 保留最终 checkpoint，淘汰 step-28；最终 checkpoint 只能称“协议阳性诊断产物”，
  不能称候选发布模型。
- 不触碰冻结 blind，不进入 200 条扩产，不进入 DPO/RL，不迁移 27B。
- 不能简单追加 epoch：step-28 与 step-56 的非单调恢复、问号循环和三题截断说明
  checkpoint 行为不由 loss 单调决定。
- 不能立即把失败全归因于数据：当前只评测了“基座 GGUF + 独立 LoRA GGUF 挂载”，
  尚缺 HF adapter 和真正 BF16 merged→GGUF 对照。

下一次 AutoDL 开机首先完成最小归因，不先训练新模型：

1. 用最终 HF adapter 对一个已成功题和一个问号循环题做短上限诊断，确认 HF 路径是否
   同样崩坏；该诊断只定位故障，不进入正式成绩。
2. 用修复后的 BF16 merge-only 导出普通 HF merged，并通过 dtype/finite 门。
3. 在云端转 `Q8_0`、执行 GGUF finite 门，只下载 merged GGUF/报告后关机。
4. 本地对 true merged GGUF 跑同一 8 题 dev。若 true merged 与独立 LoRA 挂载一致，
   才把循环和欠写归因到训练；若 HF/true merged 正常，则修复 LoRA GGUF 部署链路。

只有上述归因完成后，才冻结第二轮小 SFT。若证实训练问题，第二轮仍是受控小试验：
增加独立项目覆盖与停止/长度对照，缩短 checkpoint 间隔，用 dev 选择而非 loss 选择；
具体样本数、学习率和 replay 比例另行预注册，不在本报告凭直觉锁死。
