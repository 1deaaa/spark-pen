# B1 推理前缀边界筛选操作单

这是一次已冻结的 8 次 BF16 推理，不是训练。服务器只负责生成，主 Agent 在本地完成
同步校验、评分和研究判读。禁止在云端临时改题、改解码、改上下文、安装依赖、重训、
扩产、读取 blind 或做 Q8 转换。

## 运行内容

- 模型：现有 `qwopus-v3` 基座与真实 B1 adapter。
- 题目：`dev_real_01_l2600`、`dev_real_02_l1800`、`dev_real_06_l1200`、
  `dev_real_07_l3600`。
- seeds：3407、3408；每题逐题稳定派生，合计 8 行。
- BF16 推理、batch 1、总窗口 65,536、最大生成 12,288；采样
  `temperature=0.6/top_p=0.95/top_k=40/min_p=0.05`。
- 唯一变量：`eval_prefix_mode=train-empty-think`，即 generation prompt 后预填
  `\n</think>\n\n`。不能把它称为模型生成的思考或后处理修复。

## 上传与启动

把代码包解压到远端后，先确认模型和 adapter 的既有路径及 SHA，不下载新权重。建议用
独立目录，避免覆盖旧运行：

```bash
export SPARKPEN_REPO=/root/sparkpen-prefix-code-20261006
export SPARKPEN_OUTPUT=/root/autodl-tmp/unsloth/outputs/b1-prefix-boundary-20261006
nohup bash "$SPARKPEN_REPO/autodl/run_b1_prefix_boundary.sh" \
  > /root/b1-prefix-boundary-20261006.driver.log 2>&1 < /dev/null &
task_pid=$!
bash "$SPARKPEN_REPO/autodl/wait_process_terminal.sh" "$task_pid" "$SPARKPEN_OUTPUT/terminal.exit"
```

正常状态保持阻塞且静默，每 5 秒检查一次。工具会话超时只表示进程仍在运行，不能重启
第二份任务；连接中断时先检查真实 PID 和 `terminal.exit`，再续接等待。

## 终态和关机

必须同步整个 `SPARKPEN_OUTPUT`、driver 日志和代码包；至少核对：两个 seed 各 4 行、
`eval_report.json`、`run_config.json`、`environment.json`、原文 JSONL、`terminal.exit`。
远端压缩包哈希在本地重算并确认一致后，才执行本次授权的 `shutdown -h now`。质量失败
不是基础设施失败，不提前停止余题。

## 本地合并与验收

```powershell
& D:/APP/conda/envs/unsloth/python.exe benchmark/independent_eval/prefix_boundary_probe.py compare `
  --package artifacts/prefix-boundary-20261006/package-ready `
  --result artifacts/prefix-boundary-20261006/result `
  --output artifacts/prefix-boundary-20261006/comparison
```

比较器会拒绝消息、seed、模板、解码、模型/adapter、预算、环境或前缀差异漂移，并复用
真实 parser/validator。它不补标题、不删除第二套 conception、不截短正文。结果先作为
方向诊断；只有达到 `research/b1-prefix-boundary-design-20261006.md` 的方向门，才设计
同模式基座对照和公开回归。

