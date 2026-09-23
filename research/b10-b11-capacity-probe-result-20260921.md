# B10/B11 高内容容量长题快筛结果

## 实验目的

低张力、单人静态勘验题 `dev_real_02_l3600` 无法区分模型欠写与任务内容容量不足。本轮改用
公开小说题 `dev_real_07_l3600`。该 Story Unit 包含现实坐标脱落、60Hz 认知污染、生理与
环境自检、机械表计时锚定、物理常数记录和探索纪律建立，事件链比原题更长。

实验固定同一任务、prompt、sampling、seed、上下文和生成预算，只比较两个既有 adapter：

- B10：普通 token-level mean CE，EOS×1；
- B11：相同 112 条数据与训练配置，EOS×16；
- 解码：`temperature=0.6 / top_p=0.95 / seed=3407`；
- 预算：`65,536` context、`12,288` max new tokens、batch 1；
- 只运行公开 dev，不训练、不读取 blind、不 merge/Q8。

## 机器结果

| 指标 | B10 EOS×1 | B11 EOS×16 |
|---|---:|---:|
| 结束方式 | 自然 EOS | 触及生成上限 |
| 正文字符 | 2,204 | 14,955 |
| 目标字符 | 3,600 | 3,600 |
| 相对误差 | 38.78% | 315.42% |
| Hit@30% | FAIL | FAIL |
| 格式 | PASS | PASS |
| n-gram 重复 | 0.0041 | 0.8320 |
| 可见正文段落重复 | 0.0833 | 0.8738 |
| 反退化门 | PASS | FAIL |
| 产品质量门 | FAIL | FAIL |
| completion tokens | 2,647 | 12,288 |
| 单批耗时 | 619.53s | 2,649.77s |
| 峰值 allocated | 15,414,872,064 B | 15,415,064,064 B |
| 峰值 reserved | 15,862,857,728 B | 15,862,857,728 B |

入口正常结束，`comparison.status=COMPLETE`，`three_seed_authorized=[]`。B10 距 Hit@30% 下界
2,520 字符还差 316 字；预注册门不能在看到结果后放宽。B11 的 `score.status=PASS` 只表示评分
文件成功生成：它无 EOS、触顶且严重复读，候选门明确失败。

## 结论

B11 EOS×16 淘汰。它在 `dev_real_02_l3600` 的 sampling 下自然结束但严重欠写，在本轮高容量
题上又触顶并机械循环；EOS 单点高权重没有建立稳定的长输出控制。

B10 保留为当前最优候选，但不晋级。它在两个 sampling 题上都自然结束且无严重重复，本轮从
低容量题的 1,250 字增加到高容量题的 2,204 字，说明输出长度至少会响应任务事件容量；这仍不
等于通过 3,600 字产品门，也不能仅凭字符数证明文学质量或协议收益。

## 未完成的人工验收

监控执行者在关机前核验了 `comparison.json`、两侧 gate、score 和 eval report，但没有读取或
拉回 `sft_generations.jsonl`。因此以下项目均为 `unknown`：

- B10 是否完整兑现当前 Story Unit 的全部事件与离场状态；
- 第二人称是否稳定，是否出现视角或事实漂移；
- 2,204 字是有效展开、过早收束，还是感官堆叠和软性复述；
- B11 循环前是否出现可复用的正常前缀。

远端证据位于：

```text
/root/autodl-tmp/unsloth/outputs/
  sparkpen-b10-b11-capacity-probe-seed3407-20260920/
```

实例已经关机。下次必要开机首先同步两份原始生成及轻量报告；在 Astra 完成全文文学验收前，
不启动新训练、扩数据、三 seed、blind、merge/Q8、DPO/RL 或 27B。

