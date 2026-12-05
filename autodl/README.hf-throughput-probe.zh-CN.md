# HF 推理吞吐修复操作单

## 范围与状态

本轮只诊断现有 9B 基座的推理瓶颈，不训练、不下载模型、不合并权重、不读取 blind。
本地代码和测试完成不代表 GPU 性能已修复。新包是隔离部署包，不覆盖旧运行证据。

保留 `dev_real_07_l3600` 的完整真实上下文，两次请求共享实际 seed；256 tokens 仅为
计时探针，不是正式输出上限。BF16 和 BitsAndBytes INT8 在独立进程各执行冷/热两次。
每种精度的加载与生成合计限时 420 秒，超时最多再等待 30 秒强制退出；整个探针约
15 分钟上界。任一路失败都继续另一精度并保存部分证据，最终非零退出。

## 开机后执行

本地部署包位于：
`artifacts/measurement-review-20261004/hf-matched/hf-throughput-code-20261004.tar.gz`。
包包含实际 runner、其依赖、测量契约、冻结 tasks 与阻塞脚本，不包含权重。

1. 连接用户本次提供的 SSH 端口，检查 GPU 空闲、磁盘和旧任务终态。已有受管任务时先
   续接，不重复启动。保持现有 Torch/Transformers/Unsloth 环境，不用系统 Python。
2. 上传并解压到新的 `/root/sparkpen-hf-throughput-code-20261004`；若已存在，先核对
   包指纹与进程，不覆盖。上传包 SHA256 需与本地相同。
3. 指定以下环境后启动脚本，记录真实 PID，将 stdout/stderr 写独立 driver.log：

```bash
export SPARKPEN_REPO=/root/sparkpen-hf-throughput-code-20261004
export SPARKPEN_PROBE_TASKS="$SPARKPEN_REPO/artifacts/measurement-review-20261003/m1-package/tasks.jsonl"
export SPARKPEN_OUTPUT=/root/sparkpen-hf-throughput-probe-20261004
export SPARKPEN_PYTHON=/root/.unsloth/studio/unsloth_studio/bin/python
export SPARKPEN_MODEL=/root/autodl-tmp/unsloth/models/qwopus-v3
nohup bash "$SPARKPEN_REPO/autodl/run_hf_throughput_probe.sh" > /root/sparkpen-hf-throughput-probe-20261004.driver.log 2>&1 < /dev/null &
probe_pid=$!
bash "$SPARKPEN_REPO/autodl/wait_process_terminal.sh" "$probe_pid" "$SPARKPEN_OUTPUT/terminal.exit"
```

4. 在同一工具会话阻塞等待，内部每 5 秒静默检查。断线先检查 PID 和 terminal.exit，
   不重跑。正常状态不委派子 Agent、不输出逐次进度。
5. 终态后同步输出目录和 driver.log，核对压缩包指纹，再由主 Agent判断后续分支。
   不能留下空闲付费实例等待用户审美验收；无即时可执行分支时按已有授权关机。

## 判读与行动

- `inference_runtime.json` 记录实际函数绑定；绑定到快实现不等于已证明内核实际命中。
  结合首 token、冷/热差异和吞吐证据判断，必要时做有边界的 profiler，不升级全环境。
- `first_token` 日志把首轮上下文计算与后续解码分开；`request_observations.jsonl`
  和逐题响应即时保存，整组超时不会抹掉已经完成的请求。
- 查看两种精度是否加载成功、是否全部 CUDA、首 token 延迟、热请求解码速度、峰值
  allocated/reserved。不得以“无 OOM”证明高效，也不得把 reserved 当权重大小。
- BF16 若安全且明显更快：主 Agent 可冻结三模型统一 BF16 的方向筛选，另立报告；
  不与历史 INT8/Q8 相减，也不视为最终 Q8 部署验收。先根据实测速率估算 24 次成本，
  不机械放大旧时限。
- INT8 若更合适：保留 INT8，复用完整相同配置做矩阵。若两者仍慢，先查实际慢路径
  与上下文计算/解码占比，不继续整题慢跑。causal-conv1d 若需编译，必须使用与 Torch
  CUDA 13 匹配的隔离工具链；当前 nvcc 12.8 不满足，禁止伪装版本。
- 有效性阈值由方向实验决定；本探针没有篇幅、文学或产品门结论。256-token 触顶是
  探针设计预期，不计作模型循环或正式生成失败。

## 官方资料与适用边界

- [Unsloth 2026.8.19 发行页](https://pypi.org/project/unsloth/2026.8.19/)：本次查阅
  精确发行 wheel 的 `unsloth/models/vision.py`，generate 包装自动调用推理模式。
  所以不能把“漏调 for_inference”当作已确认根因。参考 wheel 未安装。
- [Hugging Face BitsAndBytes 集成说明](https://huggingface.co/blog/hf-bitsandbytes-integration)：
  INT8 可能有量化及 outlier 路径成本，只支持待验证假设，旧模型速度数字不能迁移到
  本项目 Qwen3.5 混合架构。

查阅日期：2026-10-04。核心环境未升级；GPU 探针执行前不宣称任何固定加速比例。
