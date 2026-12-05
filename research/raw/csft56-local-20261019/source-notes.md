# 本地部署差异复核资料

检索日期：2026-10-19。

- 官方源码：https://raw.githubusercontent.com/ggml-org/llama.cpp/bb4caa754/tools/server/server-context.cpp
  使用本地已有llama.cpp二进制对应commit，而非默认最新源码。HTTP 200，正文221372字节。
  已核查cache_prompt分支及memory序列删除路径。存在公共前缀选slot的日志不等于实际
  复用了KV；请求中cache_prompt=false时不走同一缓存前缀重用分支。
- 搜索词：site:github.com/ggml-org/llama.cpp Qwen3.5 lora question marks recurrent cache；
  site:github.com/ggml-org/llama.cpp Qwen3.5 lora quantized adapter repetition。
  本轮web检索没有返回可核对的结果，不据此宣称社区确认了相同缺陷。

本轮证据优先级：冻结原文与有效请求参数、GGUF类型/源身份、GPU加载日志、同题精度
对照。没有通过改上游源码或更换引擎版本追分；源码检查不能替代冷启动复现。

## 本地合并与低成本取回

- PEFT官方v0.20.0源码：
  https://raw.githubusercontent.com/huggingface/peft/v0.20.0/src/peft/tuners/tuners_utils.py
  HTTP200，108306字节，完整保存为`peft-v0.20.0-tuners_utils.py.txt`。核实
  `merge_and_unload(safe_merge=True)`返回新模型及安全有限性检查语义。实际本机PEFT为
  0.20.0，Transformers5.5.0、torch2.11.0+cu130；使用已有MTP补回与导出门，未改云环境。
- AutoDL官方省钱说明：https://www.autodl.com/docs/save_money/
  HTTP200，47223字节，保存为`autodl-save-money.html`。无卡0.5核/2GB、0.1元/小时，
  用于传输数据；它会释放GPU占位，后续可能无空闲GPU。只据此安排低成本取回，
  不把它描述成免费模式或自动开机权限。

web工具未提供可引用正文；随后直接请求上述官方页面/固定tag源码取得HTTP200并归档。
未把检索中断写成资料不存在，未据此替换软件版本或声称找到相同上游bug。
