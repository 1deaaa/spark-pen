# C-SFT56失败后的有界取证单

状态：2026-10-19。final的16次F32评测和两道真合并哨兵均未放行。此单不启动训练，
不重新合成，不读blind，不运行云端benchmark。

## 当前为什么需要重新访问实例

本机已有final adapter、训练指标与终态，但没有step-32或完整training_report。原训练
入口的成功门要求step-32存在；它目前是否仍留在数据盘，须重连后检查，不保证文件尚存。
只下载这些小产物，不下载9B权重、优化器状态或27B。

优先使用AutoDL无卡模式。2026-10-19核对官方`https://www.autodl.com/docs/save_money/`：
无卡模式为0.5核/2GB/无GPU，标价0.1元/小时，适合上传下载；会释放GPU占位，后续正常
开机可能没有空闲GPU。不是免费模式，也不由Agent替用户切换实例配置。原始HTML保存在
`research/raw/csft56-local-20261019/autodl-save-money.html`。

负责人开启相应模式并提供当前SSH端口后，沿已配置公钥登录。不要假定历史端口仍有效。

## 取回与核验

远端根固定为`/root/autodl-tmp/unsloth/outputs/sparkpen-csft56-20261018/sft`。
先只读检查下列路径，缺失即留证，不重新训练补产物：

- `checkpoints/step-000032/adapter_model.safetensors`
- `checkpoints/step-000032/adapter_config.json`
- `training_report.json`
- `logs/training_metrics.jsonl`
- 若存在，训练器保存的输入/tokenization/环境身份报告；不扫描用户其他目录。

在新的本机`artifacts/context-creation-20261018/csft56-step32-remote-<日期>/`接收，不覆盖
final。记录远本各文件字节与SHA256并逐项比较；training_report必须与本轮56步/56条、
冻结数据身份及final adapter匹配。将终态、错误和实际取回清单写入运行报告。
复制完成或发现文件缺失后，按本次有效关机授权关闭实例并确认连接退出；不能让云端等
本地推理/审阅。若本次没有关机授权，须先明确该外部动作，不凭本单扩大权限。

## 本地唯一后续检查

1. step-32先过源身份、496张量、finite与standalone LoRA类型门，转换F32 LoRA。
2. 仍使用captured-v2、train-empty-think、64K、既有显式解码与派生seed。12,288是历史
   比较预算，不是永久输出限制。新诊断先显式冻结可配置生成预算；不得只因碰到旧上限
   淘汰仍有效展开的稿件。新预算的对照须匹配，不回改旧结果或把扩预算当训练收益。
3. 仅跑`cc_observatory_u02/3407`、`cc_theater_u02/3407`；两题是已知失败的诊断样本，
   不是无偏新benchmark，也不用于偏好训练。全GPU须包括embedding与LoRA buffer。
4. 任一结构失败或重复警戒达到0.30且主Agent确认原文机械循环：结束本批checkpoint核验。
   单独触顶只记预算截断；没有循环证据时先处理预算，不直接断言模型不会结束。不挑更多步数、
   不重训、不换题、不开新超参搜索。该结果不能证明所有中间权重均无效。
5. 两题均自然EOS、结构通过且无重复警戒，才跑一次完整8项目双seed矩阵；保持原方向门，
   由主Agent做必要事实审阅，不把两题成功直接升级为模型收益。
6. 若文件确实缺失，记录无法检验的曝光量分支，转对比监督的本地可行性设计；不为补
   一份中间权重重训整批。只有32对事实可核实偏好、reference和显存方案冻结，才另行
   申请一次C-DPO训练。

## 后续云端同步修正

今后一个小批训练只保存step32与final时，应默认同步两份adapter及完整training_report，
再关机。每份adapter约173MB，远小于整模；不再因省略廉价中间产物迫使负责人再次开机。
优化器状态只在确需恢复训练时同步。此规则不允许增加checkpoint频率或保留无限权重。
