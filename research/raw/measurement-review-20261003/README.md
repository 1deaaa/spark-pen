# 测量与路线复核的原始来源

检索日期：2026-10-03。两份模型卡由原始 README 地址读取，保存的是本次访问文本，换行归一化为 LF；不是 2026-09 历史版本快照。

- `qwen35-9b-model-card.md`：https://huggingface.co/Qwen/Qwen3.5-9B/raw/main/README.md
- `qwopus35-9b-v3-model-card.md`：https://huggingface.co/Jackrong/Qwopus3.5-9B-v3/raw/main/README.md
- Transformers 官方文档经 Context7 查询，入口：https://huggingface.co/docs/transformers/main/en/main_classes/text_generation 。本次的版本默认值以本地安装的 5.5.0 源码和无模型加载的配置构造验证为准，不用 main 分支覆盖历史环境。

## 本地版本证据摘录

`D:/APP/conda/envs/unsloth/Lib/site-packages/transformers/generation/configuration_utils.py`：

```python
# _get_default_generation_params() 内的默认项
"top_k": 50,
"repetition_penalty": 1.0,
```

构造函数的 `top_k=None` 不代表生成时禁用；`generation/utils.py` 的配置准备阶段按以下优先级回填：调用 kwargs / 显式 generation_config > model.generation_config > 全局默认。实际本地 Qwopus 配置未给 top_k/min_p/repetition_penalty，模型目录没有 generation_config.json。本地 5.5.0 的标准生成处理器未实现 presence_penalty；不能把它作为同义的 repetition_penalty 直接传入并声称已生效。

实际执行 `llama-server.exe --help` 得到：

```text
--top-k N              top-k sampling (default: 40, 0 = disabled)
--top-p N              top-p sampling (default: 0.95, 1.0 = disabled)
--min-p N              min-p sampling (default: 0.05, 0.0 = disabled)
--repeat-penalty N     repeat sequence penalty (default: 1.00)
--presence-penalty N   repeat alpha presence penalty (default: 0.00)
--dry-multiplier N     DRY multiplier (default: 0.00)
```

这些是当前二进制默认，不是所有历史服务的实际参数证明。历史启动参数未完整留档时必须保留 unknown。当前模型卡没有提供 Qwopus 独立文学采样配方；Qwen 官方配方只作为后续部署解码实验的参考。
