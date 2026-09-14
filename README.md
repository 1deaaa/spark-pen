# SparkPen

SparkPen 是面向 SparkArc Scriptwriter harness 的专属模型层项目。当前阶段聚焦 Qwen3.5-9B 的后训练、确定性协议评测、单个 `story_unit` 的篇幅控制与量化部署验证；9B 路线验证有效后，再将工作流扩展到 27B。

完整小说或剧本对应一个 SparkArc 项目；Scriptwriter 每次只生成一个 `story_unit`（剧本场景或小说章节），不会在一次 completion 中生成整部作品。

## 仓库入口

- [AGENTS.md](AGENTS.md)：所有 Agent 必须遵守的项目协议。
- [HANDOFF.md](HANDOFF.md)：动态进度、依赖关系、耗时/人工成本和下一工作包的唯一真相源。
- [execution-plan.md](execution-plan.md)：当前结果优先任务顺序、阶段门和分支决定。
- [sft-data-gen/agents.md](sft-data-gen/agents.md)：数据合成 Agent 工作契约（文学与工具轨迹数据合成指令 v4）。
- [sft-data-gen/production-guide.md](sft-data-gen/production-guide.md)：逐步合成手册（每步输入、输出、真实工具轨迹和具体样例）。
- [workflows.md](workflows.md)：训练、评测和迭代执行流程。
- [windows.md](windows.md)：Windows 本地 Unsloth 环境手册。
- [autodl.md](autodl.md)：AutoDL 环境与镜像手册。
- [research/README.md](research/README.md)：总体研究方案。
- [research/sources.md](research/sources.md)：研究来源台账。
- [research/length-benchmark.md](research/length-benchmark.md)：篇幅控制基准。
- [research/results-first-workflow-audit-20260914.md](research/results-first-workflow-audit-20260914.md)：从首轮试验复盘出的效率原则和新关键路径。
- [research/human-grounded-vs-synthetic-literary-data.md](research/human-grounded-vs-synthetic-literary-data.md)：`S200/HV200/HG200`、真人原文、结构蒸馏与参考注入式 RL 路线。

模型权重、训练数据、缓存和运行产物不进入 Git。
