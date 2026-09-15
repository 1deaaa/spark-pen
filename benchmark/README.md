# SparkPen benchmark（v0 已完成；v1 核心实现完成）

> 全局优先级、依赖和阶段状态以根目录 `HANDOFF.md` 为准。v1 的渲染器、工具 schema 镜像和轨迹审计核心已经实现；P1 真实运行态抽样已通过，下一步等待 R1 旗舰复核。

无模型确定性评测基础设施：prompt 组装镜像 SparkArc 真相源（hash 快照防漂移），正文解析与计数只读复用 SparkArc 实现，验证器只判格式/长度/终止/重复/边界等客观事实，不判文学质量——文学质量由人类盲评承担（`run --sample N` 导出随机抽样）。

## 结构

```text
benchmark/
  sparkbench/            # 包：contract / prompts / seeds / tasks / client / validators / runner / report / real_audit
  fixtures/outputs/      # 人工构造正反例（validator 单元测试与 selfcheck 共用）
  tasks/                 # length_smoke 清单为生成物（git 忽略 *.jsonl）；冻结由 length_smoke.manifest.json 的 sha256 保证
  tests/                 # 正式回归测试（pytest，不联网不调模型）
  reports/               # 运行产物（git 忽略）：raw / results.jsonl / summary.md / human_review / contract_snapshot.json
```

## 命令

```bash
# 环境用 unsloth conda 解释器（只为复用其依赖，不触碰训练栈）
cd !spark-pen/benchmark

python -m sparkbench.runner build-tasks   # 生成 24 题清单
python -m sparkbench.runner selfcheck     # 无模型验收：v0 任务、fixture 与 v1 运行态 demo
python -m sparkbench.runner run --endpoint http://127.0.0.1:8080/v1 --model qwopus-v3-q8_0 --sample 6
python -m pytest tests -q                  # 正式回归

# P1 真实运行态审计（路径按本机证据替换；判定 REJECT 时命令返回 1）
python -m sparkbench.real_audit --progress <auto-write-progress.sse> --state <auto_write_state.json> \
  --arc <saved.arc> --novel <saved.md> -o reports/P1-<date>/contract_drift_report.md
```

注：上面命令应在 `!spark-pen/benchmark/` 目录运行；若从 `!spark-pen/` 运行，请先设置 `PYTHONPATH=benchmark`。

## length_smoke 矩阵（冻结）

- 小说/剧本各 12 题；
- 显式目标 300–5000 字符分层 + 项目 `scene_target_chars` + 三档软目标；
- 反差题 ≥6（长篇×精简过场 / 短篇×充实高潮）；
- 优先级冲突题（ns10 / sc10）：本轮显式目标覆盖项目默认。

## 验证器硬门禁

thinking 存在；conception 唯一（剥离 think 后）；剧本：单一场景标题、ARC 严格解析非空、说话人白名单、choice/opt 闭合；小说：正文非空；通用：无代码围栏、无开场确认话术、正文非空。未知 Markup（如 `</div>`）和失衡标签直接拒收；工具已承载正文时不得在 assistant `content` 重复完整正文。

截断（finish_reason=length）标记 `infrastructure_censored`，不计入长度均值。注水/复读只进诊断（dup_para_ratio / ngram_repeat），不作硬失败。

## benchmark-v1 验收范围与当前状态

- ✅ 真实渲染器覆盖 pipeline/chat 两种模态、小说/剧本两种格式，包含 tool reference、tool_rules 和 registry 工具 schema；20 个回归测试与 selfcheck 已通过。
- ✅ 工具轨迹门禁已实现：PreWrite → create_chapter → create_or_rewrite_script 顺序、参数和名称一致性、真实 `status=saved`、回执逐字段核验以及伪成功拦截均有 fixture 覆盖。
- ✅ P1 真实证据审计已实现：物理文件正文计数、未知/失衡 Markup、Auto-Write SSE 与 `writeStarted` 状态对照、工具正文重复检测。
- ✅ P1 真实验收已通过：Director 与 Auto-Write 均有完整 capture、失败回执后的重试、真实保存回执、物理文件和 StoryMemory；审计器拒绝多个成功保存。
- ⚠️ `contract_snapshot.json` 会随每次 run 落盘；历史快照自动比较命令尚未提供，当前用人工审阅快照完成漂移门。
- R1 旗舰复核完成前，工具绑定类训练数据保持冻结；不绑定工具的专有模式试批仍需按 HANDOFF 的授权范围执行。

## 最终发布报告（计划）

benchmark 的最终发布产物不是单一“格式通过率”，而是由冻结结果自动生成的原版 Qwen 与
SparkPen 对比图。主图覆盖协议、真实工具闭环、上下文遵循、长度/停止、文学盲评和端到端
可用率；另附 `模型 × harness` 2x2 交互效应图与长度响应曲线。所有图必须显示样本量、
项目级 95% 置信区间、评测版本和生成命令，并能回溯到机器可读结果。当前 8 题 dev 结果只
属于 pilot/diagnostic，在匹配后端、真实工具任务、盲评和 2x2 完成前不得用作 README 最终主图。
