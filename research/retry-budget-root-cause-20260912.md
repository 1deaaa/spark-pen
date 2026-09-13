# AGY 跨 run 修订额度根因诊断（2026-09-12）

## 结论

`MaxRepairRounds=1` 当前约束的是一次 `run-agy-data-gen.ps1` invocation，而不是一个
`commission_id` 的完整生命周期。每次重新调用 runner 都会生成新的 `run_id`、新的候选目录、
新的内存修订列表，并从 `round=0` 重新开始。因此，同一委任只要使用新目录重跑，就可以再次获得
一次 generation 后的 repair 配额。

这不是单次 runner 内部循环失控，而是跨 run 没有共享修订账本，外层重试编排又允许为同一
`commission_id` 创建新候选目录。

## 代码核验

核对文件：`!spark-pen/sft-data-gen/run-agy-data-gen.ps1`

- `CommissionId` 在第 14-15、66-68 行被作为当前 invocation 的筛选条件；没有看到按
  `commission_id` 查询历史运行或历史修订的逻辑。
- `MaxRepairRounds` 默认值为 `1`（第 25-26 行）。
- 每次 invocation 在第 71-88 行生成独立 `run_id`，并重新初始化
  `$SparkPenTurnSummaries`、`$SparkPenAuditReports`、`$SparkPenRepairSummaries`。
- 第 125-128 行只拒绝复用已存在的候选目录。它保护的是“新目录必须为空”，并不阻止同一
  `commission_id` 换一个新目录再次运行。
- 第 582-637 行的 `Save-SparkPenRunManifest` 只把本次运行的 `repairs` 写入 manifest；
  没有 `prior_repairs`、`remaining_repairs` 或跨 run ledger。
- 第 832-858 行按当前 invocation 的 `round` 执行审计，并在达到当前 invocation 的上限后
  停止；第 862-906 行的 repair 结果也只追加到当前 run 的
  `$SparkPenRepairSummaries`。

因此，`MaxRepairRounds=1` 的实际语义是：

```text
每个 run 最多 repair 1 次
```

而不是：

```text
每个 commission_id 的整个生命周期最多 repair 1 次
```

## 跨 run 证据

本次 orchestration 使用相同的 `-CommissionId`，但给 retry 使用了新目录。典型目录关系为：

| commission_id | 第一次候选目录 | retry 候选目录 |
| --- | --- | --- |
| `w200_train_novel_mystery_001_u02` | `...u02_finalonly_20260912` | `...u02_finalonly_retry_20260912` |
| `w200_train_novel_mystery_001_u04` | `...u04_finalonly_20260912` | `...u04_finalonly_retry_20260912` |
| `w200_train_novel_historical_007_u01` | `...u01_finalonly_20260912` | `...u01_finalonly_retry2_20260912` |

运行 manifest 进一步证明这些是不同 run，而不是同一 run 的重复记录：

- `!spark-pen/.tmp/antigravity/20260912-025249813/run-manifest.json`：
  `mystery_001_u02`，原目录，`decision=blocked`。
- `!spark-pen/.tmp/antigravity/20260912-025747925/run-manifest.json`：
  同一 `mystery_001_u02`，retry 目录，`decision=hard_gate_pass`、`audits=2`、`repairs=1`。
- `!spark-pen/.tmp/antigravity/20260912-025309904/run-manifest.json`：
  `mystery_001_u04` 原目录，`decision=blocked`。
- `!spark-pen/.tmp/antigravity/20260912-030041276/run-manifest.json`：
  同一 `mystery_001_u04` retry 目录，`decision=hard_gate_pass`、`audits=2`、`repairs=1`。
- `!spark-pen/.tmp/antigravity/20260912-031917508/run-manifest.json`：
  `historical_007_u01` 运行 A，`decision=blocked`、`audits=2`、`repairs=1`。
- `!spark-pen/.tmp/antigravity/20260912-032738680/run-manifest.json`：
  同一 `historical_007_u01` 运行 B，`decision=hard_gate_pass`、`audits=2`、`repairs=1`。

批次报告 `!spark-pen/.tmp/w200-v3-assembled/w200_train_20260912_batch_report.zh-CN.md:37-39`
给出了写入结果：

- `mystery_001_u02`：原 generation `4688/2600`；retry generation `4379/2600`，再 repair
  到 `2329/2600`。
- `mystery_001_u04`：原 generation `1605/1200`；retry generation `1836/1200`，再 repair
  到 `1114/1200`。
- `historical_007_u01`：运行 A 为 generation `3160/1800` + repair `1248/1800`，运行 B
  又 generation `3024/1800` + repair `1686/1800`；合计 `2 次 generation + 2 次 repair`。

这与 `!spark-pen/research/w200-batch-literary-review-20260912.md:9` 的审计提醒一致：最终
`32/32` 只说明最终选稿通过机器门禁，不代表跨 run 的修订额度合规。

## 现有测试覆盖缺口

`!spark-pen/sft-data-gen/tests/run-agy-data-gen.Tests.ps1:461-496` 只验证单次 runner 调用
内的行为：一次 repair 被记录为 `unchanged`，并且前后文件字节数和 SHA256 相同。

当前没有测试以下协议：两个独立 runner invocation 使用相同 `commission_id`、不同候选目录、
共享一个跨 run 账本时，第二次 repair 应被拒绝。因此现有测试通过不能证明生命周期级额度满足。

## 最小修复边界

建议把跨 run 额度收口在现有 runner/编排边界，不新增平行生成管线：

1. 增加显式 `-RepairLedgerPath`（或等价的显式 ledger 参数），不要隐式扫描整个 `.tmp`。
2. ledger key 至少使用 `project_seed_id + commission_id`，避免不同项目同名委任互相消耗额度。
3. 记录 generation 次数、repair 次数、`run_id`、候选路径、repair 前后 SHA256，以及
   `blocked` / `interrupted` / `failed` 状态。
4. 新 run 可以继续执行新的 generation retry；但进入 repair 前必须读取 ledger。若
   `repair_count >= 1`，默认禁止再次 repair；显式越限必须记录
   `protocol_deviation` 或 override 原因。
5. 当前 run manifest 增加 `prior_repairs`、`current_repairs`、`remaining_repairs`、
   `ledger_path`、`cross_run_budget_enforced`，让单 run 结果不会被误读为全生命周期结果。
6. ledger 更新使用原子写入并配合 Windows 级锁，防止并行 run 同时看到旧计数而重复消耗额度。
7. 未提供 ledger 时，明确记录“跨 run 额度未启用”，不能静默宣称已限制。

## 建议回归测试

- 相同 `commission_id`、不同候选目录、共享 ledger 的两次独立调用：第二次 repair 必须拒绝。
- 第一次只有 generation 失败或 blocked 时，第二次 generation retry 仍允许。
- 不同 `commission_id` 不互相消耗 repair 配额。
- 网络中断、blocked、CLI 失败不误增 repair 计数。
- manifest 正确记录 `prior/current/remaining`。
- 并行 ledger 更新不会重复消耗额度。
- 旧调用未提供 ledger 时，兼容行为明确且标记跨 run 约束未启用。

本次诊断未修改生产代码，未启动 AGY 生成，未重复批次审计，也未执行新增测试。
