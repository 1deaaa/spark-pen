# C-SFT56：开机后直接训练的执行单

> 2026-10-19：本单训练已完成，final本地比较未晋级。不得重跑本单；当前入口为
> `README.context-sft-followup.zh-CN.md`，只取回既存检查点与报告。

状态：2026-10-18本地前置完成。此单不代表云端GPU已加载或新模型已有收益。

## 冻结输入与身份

- 数据根：`artifacts/context-creation-20261018/csft56-frozen/`。
- 24条新条件正文，小说/ARC各12条、各三个完整项目；32条B1逐字回放，共56条。
- 新正文98943个可见字母数字字符，完整序列7934–16220 tokens；56/56确定性、结构、
  prompt mask、非空target和EOS监督通过，零超过16384、零正文截断。
- history整组预算隔离；fantasy整组来源安全隔离，不因失败已写出文件而纳入训练。
  原因与固定抽样原文依据见`reports/context-sft64-data-production-20261018.md`。
- 真实基座仍为未训练Qwopus3.5-9B-v3，不续训B1/B10；配置中的继承模型名称不能替代
  已核验权重hash。不得改冻结tokenizer的regex开关。

当前上传包：`artifacts/context-creation-20261018/sparkpen-csft56-upload-20261018.tar.gz`，
1646907字节，约1.57MiB，SHA256：

```text
2e11da57965619d3c22320247463b045c3be2c455253138907be6202589b2167
```

包内91份文件已逐一核验：训练与评测源码、实际解析真相源、冻结数据和v2评测输入。
不含模型、生产用户目录、凭据、被隔离原稿或AGY完整会话。实际目录为
`sparkarc/!spark-pen/`及兄弟`server/`，后者仅为只读解析真相源；不是启动SparkArc生产服务。
从独立包目录执行数据审计亦为56/56，不依赖原工作区父项目路径。

## 固定配方

BitsAndBytes INT8 LoRA、BF16 compute、r16/alpha16、AdamW8bit、standard GC、
16384训练窗口、batch1、seed3407、lr1e-4、56 optimizer steps/1 epoch、checkpoint32。
零CPU权重offload，零静默截断。保持原已验证配方，不在本轮搜索学习率、EOS权重或batch。

与旧B1相比，当前完整序列token总量638689、监督target 168826；B1原32条两轮按相同
tokenizer计为623992、153820，分别相差约2.36%与9.76%。训练量接近，但数据构成、
epoch与监督总量不同，不能称严格等token算法消融。

## 开机动作

当前需要负责人开启32GB实例并提供本次SSH端口。随后主Agent上传上述小包并校验hash，
解压到新的隔离目录，例如`/root/autodl-tmp/csft56-job-20261018`，不覆盖旧run。
只核对已配置解释器与模型缓存，不安装新大版本、不下载模型或27B。

历史已验证解释器为`/root/.unsloth/studio/unsloth_studio/bin/python`，缓存模型为
`/root/autodl-tmp/unsloth/models/qwopus-v3`。开机时须核对路径、单GPU与实际显存；若路径
不存在，停止并报告，不能在计费实例临时长时间研究环境。训练数据实测窗口通过不等于
新一轮GPU峰值已测，实际峰值仍由既有训练器逐批记录，OOM必须明确失败，不能回退CPU。

以下命令从解压后的SparkPen根目录执行。第一条不加载GPU权重；第二条才真实训练：

```bash
PY=/root/.unsloth/studio/unsloth_studio/bin/python
FREEZE=artifacts/context-creation-20261018/csft56-frozen
MODEL=/root/autodl-tmp/unsloth/models/qwopus-v3
OUT=/root/autodl-tmp/unsloth/outputs/sparkpen-csft56-20261018

"$PY" autodl/run_context_sft64.py --freeze-root "$FREEZE" --model "$MODEL" --output "$OUT"
"$PY" autodl/run_context_sft64.py --freeze-root "$FREEZE" --model "$MODEL" --output "$OUT" --execute
```

脚本名保留最初64条方向批的来源；实际数目只能从冻结manifest读取，本包为56。入口先验
文件hash、末32行回放字节和配方，接已有formal runner prelaunch→training→独立重载。
不传`--eval-data`，不跑baseline/dev、blind、merge/Q8或AGY，不自动开机/关机。

## 阻塞监控、同步与关机

正常状态每5秒静默读取本run的`terminal.json`与受管进程；不委派监控子Agent、不重复
启动。工具等待超时只续接原会话。原子终态为`COMPLETED`或`FAILED`；进程消失但无
终态亦交回主Agent，不能根据一段时间无日志、GPU波动或单次loss判断卡死。

`COMPLETED`必须包含实际56步、56样本、step32/final adapter、重载PASS与训练批峰值。
先同步final和step32两份adapter，以及完整训练/重载/终态/显存/输入身份报告；远本文件数
与SHA核验后按用户关机授权执行shutdown，确认SSH不再接受连接，不让云端等文学审阅。
每份adapter约173MB，默认取回两份以免再为漏同步开机；不下载9B整模或不需恢复的优化器
状态。传输或训练失败保留证据，有限恢复失败由主Agent决定，不无限空等。

## 训练后的匹配比较

本地复用既有基座GGUF Q8_0，将本轮adapter按已验证CPU转换链转独立LoRA GGUF，执行
类型/源张量覆盖/有限性/真实加载门。原版、真实B1和新候选均使用同一后端、空思考边界、
64K总窗口、12288 completion、既有显式解码和逐题seed。正式输入只用
`captured-v2-package/`，各候选8项目×双seed共16次；v1分数不与v2相减。

原版/B1的v2对照尚未运行，可与云端训练并行安排在本地，不占计费GPU，也不重复v1矩阵。
候选比较前补齐这些匹配对照。当前runner仍锁定B1身份，新adapter入口需显式扩展并测试，
不能用B1标签伪装新候选。独立LoRA路径只作方向比较，不冒充最终true merge成品验收。
效果门仍为主工作单L4；内容无跨项目增益时不自动扩200、DPO/RL或27B。
