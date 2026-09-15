# 首轮 true merged Q8_0 评测与第二轮决策

> 日期：2026-09-14  
> 结论等级：工程晋级证据，不是统计学最终结论  
> 当前决定：首轮证明协议学习有效，但未过第一产品价值门；进入 B1 单错误桶小 SFT，不扩容、不扩到 200 条、不进入 DPO/RL 或 27B。

## 1. 受控对象

- 基座：`Jackrong/Qwopus3.5-9B-v3`。
- 训练：27 条探索性 `final_only_v1`，BitsAndBytes INT8 LoRA，2 epoch/56 steps，
  `max_seq_length=16384`，batch 1，标准 gradient checkpointing。
- 部署：BF16 真 merge 后转 GGUF `Q8_0 --no-lazy`。
- 评测：冻结 dev 8 题；4 个剧本、4 个小说，覆盖 1,200/1,800/2,600/3,600 字符。
- 对照：同一基座、任务、llama.cpp、64K context、chat template 和解码配置的本地冻结 baseline。
- 冻结 blind 未读取，也未用于诊断或选 checkpoint。

## 2. 导出完整性事件

云端首份 Q8_0 的 SHA256 为
`2cfd48d42d6f223d38e150d436db81160d3ff4d078dd0ec1cba79dcb7edaa3d1`。数值扫描没有
NaN/Inf，但 llama.cpp 无法加载。根因不是训练权重损坏，而是 Transformers/PEFT 保存
merged HF checkpoint 时漏掉了冻结、未参与 LoRA 的 15 个 `mtp.*` tensor：HF 基座有
775 个 tensor，merged 只剩 760 个；转换器仍写入 `qwen35.block_count=33`，因此运行时
要求末尾 MTP block。

把 block count 强改为 32 不成立，因为 llama.cpp 会将新的末层误解释为 MTP。正确处理
是在 BF16 merge 保存阶段保留同一冻结基座的 `mtp.*`，并保持 33 blocks。对既有产物，
从同一基座 Q8_0 补回 15 个 `blk.32.*` tensor，得到最终文件：

- 路径：`D:\unsloth-workspace\runs\adapter-deployment-final-20260914\sparkpen-final-q8_0-complete.gguf`
- SHA256：`fd2993207551d9dae7454bdc0edab6a72fd4ee8daae83cad7a741996a34c78a1`
- 结构：442 tensors，33 blocks，15 个 MTP tensor 齐全；258 Q8_0 + 184 F32。
- 数值：非有限值 0；integrity v2 PASS；llama.cpp build 10566 成功加载。

源头修复已进入 `sft-data-gen/p3_training_smoke.py`；后续 BF16 merge 会单独保存冻结 MTP
分片并更新 index。`validate_gguf_finite.py` 已升级为数值有限性与 Qwen3.5 结构完整性双门，
云端转换后还必须通过真实 `llama-server /health` 加载门。仅有 finite PASS 不再足以放行。

## 3. 完整 dev 结果

| 指标 | baseline | 首轮 SFT | 价值门 | 结果 |
|---|---:|---:|---:|---|
| hard pass | 3/8 | 6/8 | 观察项 | 明显改善 |
| 剧本严格 ARC | 0/4 | 2/4 | 4/4 | 未通过 |
| 小说格式 | 3/4 | 4/4 | 不退化 | 通过 |
| 自然完成 | 7/8 | 7/8 | 至少 7/8 | 通过 |
| 触顶 | 1/8 | 1/8 | 至多 1/8 | 通过 |
| 长度 ±30% | 4/8 | 4/8 | 至少 4/8 | 通过但无净增益 |
| usable | 1/8 | 2/8 | 至少 3/8 | 未通过 |

确定性协议收益是真实的：hard pass 从 3/8 到 6/8，剧本 ARC 从 0/4 到 2/4，小说格式
从 3/4 到 4/4。失败也同样真实：一条 1,200 字符剧本漏场景标题，一条 3,600 字符剧本
泄漏 `</think>`、重复 `<conception>` 并跨出单场边界；一条 2,600 字符剧本触及生成上限。
长度命中没有优于 baseline。

## 4. 文学快评

在揭示模型身份前，分层抽取四对作方向性快评：

- 1,200 剧本：SFT 胜，修复 baseline 无限复读，但仍漏 `# 场景标题`。
- 3,600 剧本：baseline 胜；SFT 有 thinking 泄漏、重复 conception 和跨场正文。
- 1,800 小说：baseline 胜；SFT 更模板化、用力过度。
- 3,600 小说：SFT 胜；避免 baseline 提前引入下一单元人物，但仍略有提前切出。

结果为 SFT 2 胜、2 负。小样本只能支持“没有明确文学净退化，也没有文学净提升”，不能
宣称通用写作能力增强。首轮的阳性结论限于 SparkArc 协议学习。

## 5. 算力与扩容决定

首轮 9B 训练在单张 32,760 MiB vGPU 上完整结束：

- `peak_allocated=25.415 GiB`；
- `peak_reserved=30.672 GiB`；
- 训练 543.93 秒，处理 558,972 tokens；
- batch 1，无 CPU/smart offload。

因此当前 9B、16K 上限、batch 1 的第二轮不推荐扩容。reserved 接近物理上限意味着也不应
把 batch 改为 2；gradient accumulation 可增加有效 batch，但不会降低单个长样本的峰值。
当前数据完整序列均低于 16K，部署仍使用 64K context；没有为了训练而削弱模型的 64K
推理能力。

只有进入 27B INT8/FP8 LoRA 资格试验或训练样本真实超过当前 16K 上限时重新测算。27B
路线的最低申请档为 48GB，但若坚持较长上下文 INT8 LoRA，64GB 才是更实际的目标；在
32GB 上应改走 Q4 QLoRA，而不是强行把 INT8 权重分页到主存。该未来条件不构成当前扩容
理由。

## 6. 第二轮唯一主变量

A3 未过门，A4 将问题归入训练收益不足。B1 的单一主错误桶冻结为“长度/停止稳定性”，
其中包含复读、thinking 泄漏、重复 conception、跨 `story_unit` 和触顶；保留旧协议样本
replay，防止 ARC 回退。

首轮 27 条的目标分布是 1,200×7、1,800×6、2,600×7、3,600×7，不能把失败解释为
“没有长样本”。第二轮新增 24--48 条多样化定向样本，重点为 1,800/2,600/3,600，保留
少量 1,200 作为短输出切换护栏，并同时覆盖小说与剧本。必须满足唯一 conception、正确
ARC 标题、自然 EOS 和单 `story_unit` 停止边界。

训练时保持基座、rank/alpha、学习率、模板、batch 和主要运行配置不变；不靠把原 27 条
多训几轮赌反弹。数据冻结与本地 B3 门禁全部通过后，才通知用户重新启动原 32GB AutoDL。
