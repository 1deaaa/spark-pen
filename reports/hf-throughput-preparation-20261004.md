# HF 吞吐修复准备记录

日期：2026-10-04。当前结论：本地修复准备通过，真实 GPU 吞吐尚未验证。

## 实际改动

- runner 在每批完成时立即保存耗时与显存记录，探针首 token 到达时立即输出事件。
- 记录生成包装和线性注意力函数绑定来源；独立 evaluate 可显式使用 BF16，默认 INT8
  与训练配置保持原样。性能探针不授权质量比较。
- 有限探针保留 07_l3600 完整上下文，BF16/INT8 各两次冷/热请求，256 tokens、batch1，
  每种精度最多 420 秒。某精度失败不阻止另一精度，失败与部分响应均汇总留证。
- 当前计划、交接、工作流与决策入口已覆盖历史转换顺序，避免重新启动旧慢速脚本。

## 本地验证

使用 `D:/APP/conda/envs/unsloth/python.exe` 执行六组定向测试：formal runner、measurement、
offline compare inputs、P3 smoke、independent eval summary、HF throughput probe。
结果为 **50 passed in 6.88s**。新增三项探针脚本测试通过实际 Bash 启动，分别验证 BF16
失败、INT8 失败和全部成功的双精度产物、汇总、退出码与原子终态；模型执行为 fake。
Git Bash `bash -n` 通过。部署包解压后的 `formal_sft_runner.py evaluate --help` 成功。
未运行真实模型、未进行训练，也未升级任何核心依赖。没有修改主项目或执行 Git 写操作。

## 部署包

路径：`artifacts/measurement-review-20261004/hf-matched/hf-throughput-code-20261004.tar.gz`

- 尺寸：240,036 bytes。
- SHA256：`c038851eb8e93dd18bee483061aee5867c2b87e4cd62aa417a38d3cc3d862ad0`。
- 包内为最小 runner 依赖、测量模块、冻结 tasks 与两个脚本，不包含模型/adapter。
- tasks 指纹保持 `0c7c972af471db83c4e47212665581600cf4a87f7d3e1a1d2839dda327bc25b3`。

## 尚未完成

最后 SSH 检查返回 `Connection closed`，无法执行远端探针。这与先前已执行关机的状态
相符，但 SSH 结果本身不能证明平台计费状态。需要实例重新可连接后，才能核验真实
streamer 兼容性、内核路径、BF16 容量及两种精度速度。现有测试不证明加速已解决。
下一步按操作单开跑有限探针、阻塞等待、接手修复与验收；不把工程排错交给用户。
