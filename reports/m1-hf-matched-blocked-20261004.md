# HF 匹配评测未完成记录

本次用户取消了前置两候选转换与扩盘，授权复用现有云端 HF INT8 环境比较基座/B1/B10。
目标为冻结四题、repeat seeds 3407/3408、三模型共 24 次；batch 1，每题稳定派生并
重置随机种子，65,536 总窗口，12,288 completion，t=.6/p=.95/k40/min_p=.05。
没有训练、转换、访问 blind 或改变题面。矩阵未完成，不产生候选排序。

## 实际运行

代码上传到新隔离目录 `/root/sparkpen-m1-hf-code-20261004`，未覆盖旧代码或成果。
复用正式 `formal_sft_runner.py evaluate` 和 `offline_compare.py`；代码包含最新逐题
seed 与显式解码修复。基座逐文件和 adapter 输入清单均验证通过。

实际 Python 为 `/root/.unsloth/studio/unsloth_studio/bin/python`：Torch 2.11.0+cu130、
Transformers 5.5.0、Unsloth 2026.8.19、flash-attn 2.8.1。
安装两个已确定的小依赖 `flash-linear-attention==0.5.2` 与 `fla-core==0.5.2`，核心版本
未升级。causal-conv1d 未安装；官方 v1.7.0 资产没有找到 Torch 2.11 对应 wheel，
系统 nvcc 是 12.8，不冒险安装不匹配二进制或升级整套 CUDA。

参考安装资料：

- https://github.com/fla-org/flash-linear-attention （查阅日期 2026-10-04）
- https://github.com/Dao-AILab/causal-conv1d/releases/expanded_assets/v1.7.0
- 远端当前 Transformers Qwen3.5 实现显示 FLA 和卷积函数分别选择可用实现，完整
  fast-path 标记要求两类函数齐全。没有将该标记等同于所有函数都走 torch。

worker 开始第一组时间为 2026-10-04 17:33:44（北京时间）。模型加载约 31 秒。
编排的单组 30 分钟超时最终返回 124；属于成本止损中断，不是进程崩溃或 OOM。

| 完整保存的题目 | completion tokens | 终态 | 实际 seed |
|---|---:|---|---:|
| dev_real_02_l3600 | 2741 | natural_eos | 1950198103 |
| dev_real_07_l3600 | 3977 | natural_eos | 499733964 |

第一组第三题没有保存的完整响应，不能推测它是循环、卡死或正常结束。
后续题/组及 B1/B10 均未开始。由于组报告未进入 finally 完成输出，没有逐题耗时证据，
不能根据终态两行计算精确 tok/s，也不能形成完整评分。
已保存两题的 PyTorch peak_allocated 为约 15.47GB 和 15.24GB（十进制），不是 nvidia-smi
总显存峰值。日志仍提示 fast path 不完整，不宣称加速解决了吞吐。

## 监控与收尾

用户要求不委派子 Agent 监控。本轮委派已中止，没有子 Agent 执行生成；受管 worker PID
1799，SSH 阻塞等待 `wait_process_terminal.sh` 每 5 秒检查进程/原子终态文件，正常静默。
已验证不存在进程且无终态时返回 3，实际阶段超时返回终态 124。
本地独立测试另确认成功返回 0、失败终态返回 124、非法终态返回 2、进程不存在且缺
终态返回 3，四项通过。临时测试脚本已清理；运行编排脚本与代码压缩包保留在本地
证据目录，方便离线复核，不进入训练数据。

原始产物同步到 `artifacts/measurement-review-20261004/hf-matched/`；压缩包去除编译缓存，
约 206KiB。远端与本地 SHA256 一致：
`60b484d50f4d8b84166d3d00e50c6d487abc6393e3c6e8f13edc93e0708d165d`。
worker 无残余评测进程，GPU 占用回到 0。同步校验后执行 `shutdown -h now`，SSH 已关闭。
计费停止状态最终由 AutoDL 平台确认。

下一步是本地排查并准备推理快路径，不自动重复付费慢速矩阵；没有证据支持训练收益或
候选排序。阶段超时不是作品长度条件，不应把它拿来判定文学能力。
