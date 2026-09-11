# P3 本机资格结果的迁移风险审计

日期：2026-09-11  
角色：Luna（执行审计）/ Astra（验收）

## 结论先行

本轮没有再次加载模型或运行长序列 GPU。基于 P3 脚本、已有 run 产物、安装环境源码、现有 tokenizer/config 和 8 条固定材料，得到以下结论：

1. 当前 `merge_export=PASS` 只表示 LoRA 合并后的权重能够通过 `save_pretrained()` 序列化并写出 6 个 safetensors 分片，**不等于 merged 模型可部署**。
2. 现有合并路径先用 `load_in_8bit=True` 加载基座，再在 BitsAndBytes INT8 线性层上执行 `PeftModel.merge_and_unload()`；PEFT 已明确警告这种合并可能因量化舍入产生不同生成结果。
3. merged 产物实际是 BF16、F32、I8、U8 混合文件，并且 `config.json` 仍带 `quantization_config.load_in_8bit=true`。它不是已验证的 BF16/F16 全精度导出，也没有完成从 merged 目录独立加载和生成。
4. 已有 `reload=PASS` 只覆盖“重新加载 INT8 基座 + adapter”的路径；`reload_only` 没有读取 `checkpoints/merged`。因此当前 merged 部署状态必须记为 **`NOT_PROVEN`**。
5. tokenizer 的 Mistral regex 警告对当前 Qwen3.5 tokenizer 不应直接解释为真实 tokenizer 错误。Qwen3.5 源码正则与本地 `tokenizer_config.json` 完全一致；本轮不启用 `fix_mistral_regex=True`，不重算历史 token 统计。
6. `p2_script_001` 的 `2822` 是 assistant 原始字符串字符数，`1918` 是 SparkArc `count_story_body_chars` 的 ARC 正文字符数；两者统计对象不同，源文本没有被修改。

## 1. 合并实现与初次失败

### 1.1 实际执行链路

代码真相源：`sft-data-gen/p3_training_smoke.py`。

- `load_model()`（约第 480 行）固定使用 `FastVisionModel.from_pretrained()`，参数包含 `load_in_8bit=True`、`load_in_4bit=False`、`dtype=torch.bfloat16`、`device_map={"": 0}`、`full_finetuning=False`。
- `merge_only()`（约第 979 行）重新加载同一个 INT8 基座，然后调用 `PeftModel.from_pretrained(..., is_trainable=False)` 加载 adapter。
- 随后直接调用 `model.merge_and_unload()`，没有先把基座反量化到 BF16/F16，也没有单独构造“全精度合并”分支。
- `sanitize_config_object(merged.config)` 只在保存前递归处理 `merged.config` 中的 callable、dict、list、tuple 和对象属性；它把 callable 替换成可追溯字符串，**没有删除整个 quantization_config，也没有改变模型 tensor dtype**。
- 最后执行 `merged.save_pretrained(..., safe_serialization=True, max_shard_size="2GB")`，再执行 `processor.save_pretrained()`。

因此，当前逻辑是“在 INT8 权重上合并 LoRA 并序列化”，不是“合并到 BF16/F16 后验证可部署导出”。

### 1.2 初次失败的原始证据

初次失败：

```text
D:\unsloth-workspace\runs\20260910-p3-qwopus-int8-smoke-20260910-150000\merge_report_initial.json
```

错误为：

```text
TypeError: Object of type function is not JSON serializable
```

堆栈落在 `merged.save_pretrained()` -> `model.config.save_pretrained()` -> `json.dumps()`，具体是量化配置树中的 `get_loading_attributes` callable（Unsloth 加入的 lambda）无法 JSON 序列化。

修复后的有限重试只增加了配置树清理：

```text
sanitize_config_object(merged.config)
```

它解决的是“配置能否写成 JSON”的工程问题，不是量化合并误差、部署兼容性或生成质量问题。当前安装源码中的清理范围不应被描述为“删除 function 字段”；准确说法是：**递归将 `merged.config` 里的 callable 替换为 `<callable:...>` 字符串**。

## 2. merged 文件的实际 dtype 与量化元数据

证据目录：

```text
D:\unsloth-workspace\runs\20260911-p3-length-qualification-int8-standard-gc-script001-lifecycle\checkpoints\merged
```

本轮只读取 safetensors header，不加载 tensor payload，也没有加载模型。6 个分片合计 1472 个 tensor：

| header dtype | tensor 数量 | 解释 |
| --- | ---: | --- |
| `BF16` | 189 | embedding、lm_head 和部分非量化参数 |
| `F32` | 571 | norm、偏置以及 `SCB` 量化辅助张量等 |
| `I8` | 356 | 356 个量化线性权重 |
| `U8` | 356 | 356 个 `.weight_format` 元数据 |

量化辅助键的精确统计：

- 356 个 `*.weight`，header dtype 为 `I8`；
- 356 个同名 `*.SCB`，header dtype 为 `F32`，形状随线性层而变；
- 356 个 `*.weight_format`，header dtype 为 `U8`，形状为空标量。

merged `config.json` 的关键字段为：

```json
{
  "model_type": "qwen3_5",
  "torch_dtype": null,
  "quantization_config": {
    "load_in_8bit": true,
    "load_in_4bit": false,
    "quant_method": "bitsandbytes",
    "llm_int8_enable_fp32_cpu_offload": false,
    "get_loading_attributes": "<callable:FastBaseModel.from_pretrained.<locals>.<lambda>"
  }
}
```

这证明 merged 文件保留了 BitsAndBytes INT8 语义，并且 `torch_dtype` 没有被写成全局 BF16。保存成功不代表下游 runtime 一定能按期望解析这些量化字段。

同时，PEFT merge 日志明确出现：

```text
Merge lora module to 8-bit linear may get different generations due to rounding errors.
```

所以当前报告必须采用以下表述：

| 项目 | 状态 | 含义 |
| --- | --- | --- |
| INT8 基座 + adapter 推理 | `PASS` | `reload_only` 独立进程加载并生成 32 tokens |
| INT8 基座上的 LoRA 合并调用 | `PASS` | `merge_and_unload()` 返回并完成序列化 |
| merged 文件结构可读 | `PASS` | safetensors/config/index 已写出 |
| merged 目录独立加载 | `NOT_RUN` | 当前脚本没有执行该路径 |
| merged 目录独立生成与质量等价 | `NOT_PROVEN` | 没有证据，且存在 INT8 rounding 警告 |
| merged 文件可直接部署 | `NOT_PROVEN` | 不能从 `merge_report=PASS` 推出 |

## 3. 独立 reload 到底验证了什么

`reload_only()`（约第 949 行）的实际参数链为：

1. `load_model(args.model, ...)`：加载原始 HF checkpoint，仍然是 `load_in_8bit=True`；
2. `PeftModel.from_pretrained(model, args.adapter, is_trainable=False)`：把 adapter 挂回 INT8 基座；
3. 对 adapter-wrapped 模型生成 32 tokens。

已有 `reload_report.json` 的证据是：

```json
{
  "load_in_8bit": true,
  "is_loaded_in_8bit": true,
  "generated_token_count": 32
}
```

报告中没有 `merged_path`，也没有从 `checkpoints/merged` 加载。当前 8080 `llama-server` 使用的仍是原始 `qwopus-v3-q8_0.gguf` 基线，不是该 merged 目录。因此不能把 adapter reload、merge serialization 或 8080 基线服务混写成“merged 模型已经部署验证”。

## 4. Mistral regex 警告审计

### 4.1 警告来源

安装环境：Transformers `5.5.0`。

`transformers/tokenization_utils_tokenizers.py` 的通用逻辑在 vocab 大于 100000 且存在 pre-tokenizer 时进入 `_patch_mistral_regex()`。本地模型配置没有 `transformers_version` 字段，于是该通用分支把本地 tokenizer 视为需要检查的对象，并发出 Mistral-Small 链接警告。它不是根据 `model_type == "mistral"` 才触发的严格判断。

### 4.2 Qwen3.5 本地事实

- `config.json` 的 `model_type` 是 `qwen3_5`；
- tokenizer 类是 `TokenizersBackend`，vocab size 为 `248077`；
- `tokenizer_config.json` 的 `pretokenize_regex` 与 Transformers `qwen3_5/tokenization_qwen3_5.py` 的 `PRETOKENIZE_REGEX` **逐字一致**；
- Qwen3.5 tokenizer 的后处理是 `Split(Qwen3.5 regex) + ByteLevel(use_regex=False)`；
- tokenizer-only 加载得到的 `fix_mistral_regex` 属性为 `null`；
- 本轮 8 条材料均能正常编码，未出现 tokenizer 初始化或编码异常。

Mistral 修复分支会把第一段 Split 替换成 Mistral 专用大小写/词形正则。对当前 Qwen3.5，这会改变既有 tokenizer 行为，不能把通用 warning 当作授权去修 tokenizer。

### 4.3 当前决策

本轮没有传 `fix_mistral_regex=True`，没有改 tokenizer 文件，没有重算历史 token 统计。未来若升级 Transformers 或重新生成数据，应固定同一 tokenizer 版本做对照，并单独记录“原正则 / 显式 Mistral 修复”两组 token 统计；两组不能混入同一训练或 benchmark 比较。

## 5. `2822` 与 `1918` 的计数差异

P3 `assistant_content_chars` 来自 `p3_training_smoke.py` 的原始 assistant 字符串长度（`len(content)`），它包括：

- `<think>...</think>`；
- `<conception>...</conception>`；
- ARC 的标题、场景标记、角色标记和其他 Markup；
- 可见正文。

P2 的 `length_spec.actual=1918` 和审计报告的 `actual_chars=1918` 使用 SparkArc 真相源 `server/story/text_metrics.py::count_story_body_chars(content, "arc")`：

1. 解析 ARC 场景；
2. 只收集 `intro` 和对白/旁白正文；
3. 排除思考块、构思块和格式标记；
4. 只统计 Unicode 字母与数字。

对同一条 `p2_script_001` 做 tokenizer-only / parser-only 核对：

| 口径 | 数值 |
| --- | ---: |
| assistant 原始字符串字符数 | 2822 |
| `count_story_body_chars(raw, "arc")` | 1918 |
| `length_spec.actual` | 1918 |
| ARC assistant target tokens（含 EOS 监督区） | 2000 |

原始 JSONL assistant content 与候选 `.arc` 的规范化文本相同；没有发生“2822 正文被改成 1918”的数据修改。差异是 raw metadata 与产品正文口径不同。未来 P3 报告应同时标注 `raw_chars` 和 `body_chars`，避免把 raw 字符数写成文学正文长度。

### 8 条材料的 tokenizer-only 核对

以下数据只使用现有 tokenizer 和 `count_story_body_chars`，没有加载模型：

| 样本 | 模式 | raw chars | body chars | raw assistant tokens | length_spec.actual |
| --- | --- | ---: | ---: | ---: | ---: |
| `p2_novel_001` | novel | 2550 | 2010 | 1778 | 1771 |
| `p2_novel_004` | novel | 3776 | 3126 | 2438 | 2788 |
| `p2_novel_008` | novel | 4930 | 4165 | 3293 | 3850 |
| `p2_novel_014` | novel | 1850 | 1449 | 1229 | 1139 |
| `p2_script_001` | script | 2822 | 1918 | 2000 | 1918 |
| `p2_script_004` | script | 4138 | 2836 | 2883 | 2836 |
| `p2_script_008` | script | 4974 | 3428 | 3331 | 3428 |
| `p2_script_014` | script | 1837 | 1020 | 1310 | 1020 |

## 6. 本轮代码与回归验证

### 代码变更

- `sft-data-gen/p3_training_smoke.py`：修复资格报告重复 checkpoint 行；OOM 报告现在同时识别 `OOM` 状态、`OutOfMemoryError`、`CUDAOutOfMemoryError` 和错误文本，并写出资源边界说明。
- `benchmark/tests/test_p3_training_smoke.py`：新增不加载模型的纯函数回归，覆盖 OOM 不误标 PASS、静默截断边界、checkpoint 字段唯一性和完整生命周期保存/重载/合并字段。

### 验证结果

```text
& 'D:\APP\conda\envs\unsloth\python.exe' -m py_compile 'D:\Desktop\sparkarc\!spark-pen\sft-data-gen\p3_training_smoke.py' 'D:\Desktop\sparkarc\!spark-pen\benchmark\tests\test_p3_training_smoke.py'

& 'D:\APP\conda\envs\unsloth\python.exe' -m pytest -q 'D:\Desktop\sparkarc\!spark-pen\benchmark\tests'
29 passed in 0.19s
```

本轮没有重新执行 P3 GPU、adapter reload 或 merge；29/29 是现有 benchmark 加新增纯函数回归。

## 7. 迁移清单

### 7.1 必须迁移的项目文件

- `!spark-pen/sft-data-gen/p3_training_smoke.py`
- `!spark-pen/sft-data-gen/data_audit.py`
- `!spark-pen/benchmark/sparkbench/`（数据闸机依赖的 SparkArc 合同镜像）
- `!spark-pen/benchmark/tests/`，包括新增 `test_p3_training_smoke.py`
- `!spark-pen/sft-data-gen/workspace/candidates/p2_medium_long_v1_20260910.jsonl`
- `!spark-pen/sft-data-gen/workspace/manifests/commissions_p2_medium_long_v1_20260910.jsonl`

### 7.2 必须单独准备的外部资产

- HF Transformers checkpoint：`D:\unsloth-workspace\models\qwopus-v3`，模型识别为 `unsloth/Qwen3.5-9B`；云端迁移必须重新核对完整文件、config、tokenizer 和 SHA256。
- adapter：当前 run 的 `checkpoints/adapter`；只把它视为 adapter 推理输入，不把它当 merged 模型。
- merged：当前 run 的 `checkpoints/merged`；结构已记录，但部署仍为 `NOT_PROVEN`。
- GGUF：`qwopus-v3-q8_0.gguf` 只用于 8080 推理基线，不作为训练输入，也不是本轮 merged 产物。

### 7.3 已验证环境版本

```text
Python: D:\APP\conda\envs\unsloth\python.exe
torch: 2.11.0+cu130
transformers: 5.5.0
trl: 0.24.0
peft: 0.20.0
bitsandbytes: 0.50.1
unsloth: 2026.8.19
GPU: NVIDIA GeForce RTX 4070 Ti SUPER, 15.992 GiB, Windows
```

这些是本机观察版本，不等价于 Linux/AutoDL 已验证环境。迁移时必须把实际版本写入新 run，不得只复制这段文字。

### 7.4 现有完整命令

生产长度资格命令（会加载模型；本轮未重跑）：

```powershell
& 'D:\APP\conda\envs\unsloth\python.exe' 'D:\Desktop\sparkarc\!spark-pen\sft-data-gen\p3_training_smoke.py' `
  --qualification-only `
  --qualification-id p2_script_001 `
  --data 'D:\Desktop\sparkarc\!spark-pen\sft-data-gen\workspace\candidates\p2_medium_long_v1_20260910.jsonl' `
  --commissions 'D:\Desktop\sparkarc\!spark-pen\sft-data-gen\workspace\manifests\commissions_p2_medium_long_v1_20260910.jsonl' `
  --model 'D:\unsloth-workspace\models\qwopus-v3' `
  --run-dir 'D:\unsloth-workspace\runs\<new-run-id>' `
  --max-seq-length 16384
```

已有 run 的 adapter-only reload：

```powershell
& 'D:\APP\conda\envs\unsloth\python.exe' 'D:\Desktop\sparkarc\!spark-pen\sft-data-gen\p3_training_smoke.py' `
  --reload-only `
  --model 'D:\unsloth-workspace\models\qwopus-v3' `
  --adapter 'D:\unsloth-workspace\runs\<run-id>\checkpoints\adapter' `
  --run-dir 'D:\unsloth-workspace\runs\<run-id>' `
  --max-seq-length 16384
```

已有 run 的 INT8 merge serialization：

```powershell
& 'D:\APP\conda\envs\unsloth\python.exe' 'D:\Desktop\sparkarc\!spark-pen\sft-data-gen\p3_training_smoke.py' `
  --merge-only `
  --model 'D:\unsloth-workspace\models\qwopus-v3' `
  --adapter 'D:\unsloth-workspace\runs\<run-id>\checkpoints\adapter' `
  --run-dir 'D:\unsloth-workspace\runs\<run-id>' `
  --max-seq-length 16384
```

以上两个子命令都从原始 INT8 HF 基座开始。当前脚本没有“从 merged 目录加载并生成”的命令，这正是迁移前的缺口，不能用 `--reload-only` 代替。

### 7.5 迁移前必须补齐的验证

1. 在隔离目录从 `checkpoints/merged` 独立加载，并记录实际加载 dtype、量化 config 和设备映射。
2. 用同一固定 probe 比较 adapter-wrapped 输出与 merged 输出；记录生成文本、token ids 和差异，不把合并警告忽略为“可接受”。
3. 在目标 Linux runtime 或 llama.cpp 转换链路中验证 merged artifact 的兼容性；当前 8080 服务验证的是原始 GGUF，不能替代这一项。
4. 迁移 tokenizer 时维持同一 `tokenizer.json`、`tokenizer_config.json`、Transformers 版本和 chat template；如需升级，另开 tokenizer 对照 run。
5. 正式训练前在目标云端重新测量真实物理显存、峰值 reserved、吞吐、多步 loss、保存/重载和异常恢复；Windows WDDM 数字不可直接迁移。

## 8. 仍未覆盖的问题

- 没有从 merged 目录独立加载和生成；这是当前最高优先级的迁移风险。
- 没有量化合并前后的 logits/生成等价性测试；已有 PEFT rounding warning。
- 没有验证 merged 目录被目标推理后端直接接受，也没有把 merged 目录转换成新的 GGUF。
- 没有在 Linux/AutoDL 重做 P3 长度资格；本轮不据 Windows WDDM 统计推断云端显存。
- 没有运行多步训练、正式 SFT、DPO、RL 或文学质量评估。
- tokenizer warning 的通用检测逻辑可能随 Transformers 版本变化；当前结论只针对已记录的 tokenizer 文件和 Transformers `5.5.0`。
