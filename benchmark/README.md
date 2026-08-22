# SparkPen benchmark（v0 · length_smoke）

无模型确定性评测基础设施：prompt 组装镜像 SparkArc 真相源（hash 快照防漂移），正文解析与计数只读复用 SparkArc 实现，验证器只判格式/长度/终止/重复/边界等客观事实，不判文学质量——文学质量由人类盲评承担（`run --sample N` 导出随机抽样）。

## 结构

```text
benchmark/
  sparkbench/            # 包：contract / prompts / seeds / tasks / client / validators / runner / report
  fixtures/outputs/      # 人工构造正反例（validator 单元测试与 selfcheck 共用）
  tasks/                 # length_smoke 清单为生成物（git 忽略 *.jsonl）；冻结由 length_smoke.manifest.json 的 sha256 保证
  tests/                 # 正式回归测试（pytest，不联网不调模型）
  reports/               # 运行产物（git 忽略）：raw / results.jsonl / summary.md / human_review / contract_snapshot.json
```

## 命令

```bash
# 环境用 unsloth conda 解释器（只为复用其依赖，不触碰训练栈）
cd !spark-pen

python -m sparkbench.runner build-tasks   # 生成 24 题清单（benchmark 目录下执行需 PYTHONPATH=benchmark）
python -m sparkbench.runner selfcheck     # 无模型验收：任务渲染 + fixture 门禁
python -m sparkbench.runner run --endpoint http://127.0.0.1:8080/v1 --model qwopus-v3-q8_0 --sample 6
python -m pytest benchmark/tests -q       # 正式回归
```

注：模块从 `benchmark/` 目录运行（`cd benchmark && python -m sparkbench.runner ...`），或设置 `PYTHONPATH=benchmark`。

## length_smoke 矩阵（冻结）

- 小说/剧本各 12 题；
- 显式目标 300–5000 字符分层 + 项目 `scene_target_chars` + 三档软目标；
- 反差题 ≥6（长篇×精简过场 / 短篇×充实高潮）；
- 优先级冲突题（ns10 / sc10）：本轮显式目标覆盖项目默认。

## 验证器硬门禁

thinking 存在；conception 唯一（剥离 think 后）；剧本：单一场景标题、ARC 严格解析非空、说话人白名单、choice/opt 闭合；小说：正文非空；通用：无代码围栏、无开场确认话术、正文非空。

截断（finish_reason=length）标记 `infrastructure_censored`，不计入长度均值。注水/复读只进诊断（dup_para_ratio / ngram_repeat），不作硬失败。

## 已知边界（benchmark-v1 待办）

- 工具轨迹门禁（PreWrite → create_chapter → create_or_rewrite_script 顺序、参数一致、真实 status=saved、伪保存检测）未实现，需接入 chat/pipeline 模态 + 工具 schema 真相源；
- 小说跨单元泄漏仅有软诊断（章节标题模式）；
- `contract_snapshot.json` 随每次 run 落盘，漂移对比脚本待加。
