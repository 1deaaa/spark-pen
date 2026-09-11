# Qwen 思考模板证据核验

核验日期：2026-09-11
执行角色：Luna（事实整理与确定性核验）

本文件只记录已核验事实、原始请求证据、差异、边界和待判断问题，不冻结研究路线，也不提供模型或训练方案推荐。目标模型分别为 `Qwen/Qwen3.5-9B` 和 `Qwen/Qwen3.8-27B`；两者不能合并为一套模板，也不能把 `Qwen3.8-27B` 替换为 `Qwen3.5-27B`。

## 1. 核验边界和证据等级

- **A：直接模型证据。** Hugging Face 官方模型仓库的固定 revision 文件或该仓库 README。
- **B：官方框架证据。** ms-swift 官方文档中的模板、参数和训练说明；它不替代目标模型仓库的实际模板。
- **C：待判断问题。** 由已记录事实暴露出的实现选择或验证缺口，不代表已经作出决策。

本次没有加载模型权重，没有执行真实模型生成，也没有运行本地 `apply_chat_template` 的端到端服务对照。thinking 块形态、历史 reasoning 行为和参数支持来自模板源码、模型 README 和官方框架文档的静态取证。

## 2. 原始抓取请求证据

### 2.1 Revision API 请求及真实返回

使用未认证的 HTTP `GET` 请求读取 Hugging Face revision API，PowerShell 请求形式为：

```powershell
Invoke-RestMethod -Uri 'https://huggingface.co/api/models/Qwen/Qwen3.5-9B/revision/c202236235762e1c871ad0ccb60c8ee5ba337b9a'
Invoke-RestMethod -Uri 'https://huggingface.co/api/models/Qwen/Qwen3.8-27B/revision/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0'
```

API 返回的关键字段如下，`sha` 是服务端真实返回值，而不是报告手填的别名：

```json
{
  "id": "Qwen/Qwen3.5-9B",
  "sha": "c202236235762e1c871ad0ccb60c8ee5ba337b9a",
  "lastModified": "2026-03-02T00:51:43Z",
  "private": false,
  "gated": false
}
```

```json
{
  "id": "Qwen/Qwen3.8-27B",
  "sha": "1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0",
  "lastModified": "2026-08-14T15:00:01Z",
  "private": false,
  "gated": false
}
```

`Qwen/Qwen3.8-27B-Base` 的模型 API 返回 401，因此本次没有把 Base 仓库当作目标模型，也没有从它推断 instruct/chat 模板。

### 2.2 原始文件入口

本次没有把模型权重或完整原始文件副本写入工作区；以下是固定 revision 的原始文件入口和可复核位置：

#### Qwen3.5-9B

- 模型仓库：[Qwen/Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)
- 固定 revision：`c202236235762e1c871ad0ccb60c8ee5ba337b9a`
- [tokenizer_config.json](https://huggingface.co/Qwen/Qwen3.5-9B/blob/c202236235762e1c871ad0ccb60c8ee5ba337b9a/tokenizer_config.json)
- [tokenizer.json](https://huggingface.co/Qwen/Qwen3.5-9B/blob/c202236235762e1c871ad0ccb60c8ee5ba337b9a/tokenizer.json)
- [config.json](https://huggingface.co/Qwen/Qwen3.5-9B/blob/c202236235762e1c871ad0ccb60c8ee5ba337b9a/config.json)
- [chat_template.jinja](https://huggingface.co/Qwen/Qwen3.5-9B/blob/c202236235762e1c871ad0ccb60c8ee5ba337b9a/chat_template.jinja)
- [README.md](https://huggingface.co/Qwen/Qwen3.5-9B/blob/c202236235762e1c871ad0ccb60c8ee5ba337b9a/README.md)

#### Qwen3.8-27B

- 模型仓库：[Qwen/Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B)
- 固定 revision：`1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0`
- 仓库 `lastModified`：`2026-08-14T15:00:01Z`
- [tokenizer_config.json](https://huggingface.co/Qwen/Qwen3.8-27B/blob/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0/tokenizer_config.json)
- [tokenizer.json](https://huggingface.co/Qwen/Qwen3.8-27B/blob/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0/tokenizer.json)
- [config.json](https://huggingface.co/Qwen/Qwen3.8-27B/blob/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0/config.json)
- [chat_template.jinja](https://huggingface.co/Qwen/Qwen3.8-27B/blob/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0/chat_template.jinja)
- [README.md](https://huggingface.co/Qwen/Qwen3.8-27B/blob/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0/README.md)

## 3. 两个模型的事实对照

| 项目 | `Qwen3.5-9B` | `Qwen3.8-27B` |
| --- | --- | --- |
| 固定 revision | `c202236235762e1c871ad0ccb60c8ee5ba337b9a` | `1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0` |
| thinking 默认状态 | 开启 | 开启 |
| `enable_thinking=false` | 输出空 thinking 块 | 输出空 thinking 块 |
| `reasoning_effort` | 模板中未发现 | 支持 `xhigh`、`medium`、`low`，默认 `xhigh` |
| `preserve_thinking` | 模板中未发现；历史思考默认不保留 | 支持；默认保留历史思考 |
| `/think`、`/nothink` 软开关 | README 明确不支持 | 本次未将软开关当作模板协议 |
| 直接证据等级 | A | A |

## 4. Qwen3.5-9B 直接事实

### 4.1 Tokenizer

证据等级：A。

- `tokenizer_class` 为 `Qwen2Tokenizer`。
- `<|im_start|>` token ID 为 `248045`，`special=true`。
- `<|im_end|>` token ID 为 `248046`，`special=true`。
- `<think>` token ID 为 `248068`，`special=false`。
- `</think>` token ID 为 `248069`，`special=false`。
- `<|im_start|>` 和 `<|im_end|>` 在 `additional_special_tokens` 中；`<think>` 和 `</think>` 不在其中。

### 4.2 Chat template

固定 revision 中的模板约 154 行、7756 字符。静态行为为：

- 未传 `enable_thinking` 时走 thinking 分支。
- `enable_thinking=false` 时生成空的 `<think>...</think>` 块，而不是完全删除 thinking generation prompt。
- 模板中未发现 `reasoning_effort` 或 `preserve_thinking` 参数。
- 历史 assistant 消息中的思考内容默认不保留，只保留最终答案内容。

Qwen3.5-9B README 说明默认启用 thinking，并说明不支持 Qwen3 的 `/think`、`/nothink` 软开关。

## 5. Qwen3.8-27B 直接事实

### 5.1 Config 和 tokenizer

证据等级：A。

- `architectures` 为 `Qwen3_5ForConditionalGeneration`，`model_type` 为 `qwen3_5`。这是仓库中的架构元数据，不等于模型仓库名称变成 Qwen3.5。
- `transformers_version` 为 `5.8.0.dev0`。
- `model_max_length` 为 `262144`。
- text config：hidden size `5120`、layers `64`、attention heads `24`、KV heads `4`、vocab size `248320`、最大位置 `262144`。
- vision config：hidden size `1152`、depth `27`、patch size `16`。
- `tokenizer_class` 为 `Qwen2Tokenizer`。
- `<|im_start|>` token ID 为 `248045`，`special=true`。
- `<|im_end|>` token ID 为 `248046`，`special=true`。
- `<think>` token ID 为 `248068`，`special=false`。
- `</think>` token ID 为 `248069`，`special=false`。
- `tokenizer.json` 包含 33 个 added tokens；`additional_special_tokens` 包含 `<|im_start|>`、`<|im_end|>`，不包含 `<think>`、`</think>`。

### 5.2 Chat template

固定 revision 中的模板共 170 行、8952 字符。`tokenizer_config.json` 内嵌的 `chat_template` 与外置 `chat_template.jinja` 内容一致，长度也为 8952 字符。

关键行为：

1. `enable_thinking` 未定义或为 `true` 时启用 thinking。
2. thinking 模式的 generation prompt 以以下前缀结束：

   ```text
   <think>
   ```

3. `enable_thinking=false` 时输出空 thinking 块：

   ```text
   <think>

   </think>

   ```

4. `reasoning_effort` 支持 `xhigh`、`medium`、`low`，默认值为 `xhigh`。`xhigh` 和 `low` 会向 system 注入对应 reasoning instruction；`medium` 不注入额外 instruction。
5. `preserve_thinking` 未定义或为 `true` 时，历史 assistant reasoning content 以 `<think>...</think>` 保留。
6. `preserve_thinking=false` 时，只保留最近一次用户请求之后的 thinking，历史思考内容会被去除。

Qwen3.8-27B README 说明 thinking 默认开启、`preserve_thinking` 默认开启，并可通过 API 参数关闭 thinking。

## 6. 官方框架交叉事实

来源：

- [ms-swift：Qwen3.5/Qwen3.6/Qwen3.8 Best Practices](https://swift.readthedocs.io/en/latest/BestPractices/Qwen3_8-Best-Practice.html)
- [ms-swift 官方源文档](https://swift.readthedocs.io/en/latest/_sources/BestPractices/Qwen3_8-Best-Practice.md.txt)

证据等级：B。

已确认的文档事实：

- ms-swift 为 Qwen3.8 使用独立的 `qwen3_8` 模板。
- ms-swift 文档记录 Qwen3.8 支持 `reasoning_effort`。
- ms-swift 文档区分历史 thinking 行为：Qwen3.8 默认保留，Qwen3.5/Qwen3.6 默认丢弃。
- 示例训练脚本包含 `--add_non_thinking_prefix true` 和 `--loss_scale ignore_empty_think`。

适用边界：该文档的主要训练示例使用 Qwen3.5-4B，并说明可以替换模型；它是框架级间接证据，不是 `Qwen3.8-27B` 的专属训练实测。

本次没有核验到 Unsloth 官方针对 `Qwen3.8-27B` 的专项模板文档。因此 Qwen3.5 Small/27B 的 Unsloth 默认值不能被记录为 Qwen3.8-27B 的直接事实。

## 7. 已观察差异和风险边界

以下内容是事实差异或验证缺口，不是优先级排序：

- 两个模型的 `<think>` / `</think>` 都是 `special=false`，因此 tokenizer special-token 标志不能单独作为 thinking 边界判据。
- Qwen3.5-9B 模板没有核验到 `reasoning_effort`、`preserve_thinking`；Qwen3.8-27B 模板明确包含这两个参数语义。
- 两个模板对历史 reasoning 的默认处理方向相反：9B 默认丢弃，3.8-27B 默认保留。
- Qwen3.8-27B 的配置元数据出现 `qwen3_5` 和 `Qwen3_5ForConditionalGeneration`，但模型仓库 API 的 `id` 和固定 revision 明确为 `Qwen/Qwen3.8-27B`。
- `enable_thinking=false` 仍保留空 thinking 块；空块与没有生成任何模板前缀不是同一行为。
- ms-swift 的训练脚本参数属于框架示例；当前证据没有证明所有参数在本地 Transformers、Unsloth 或 SparkPen 训练链路中行为完全相同。

## 8. 待 Astra 判断的问题

1. SparkPen 的模型配置是否为两个模型分别记录 `reasoning_effort`、`preserve_thinking` 的可用性和默认值。
2. 是否在当前目标环境中单独执行 `apply_chat_template`，保存渲染结果和 token 序列，补足静态模板证据与运行时证据之间的空缺。
3. 是否固定使用上述 revision，还是在上游更新后建立新的证据版本；若更新，需重新核验 tokenizer、内嵌模板和外置模板是否一致。
4. 是否把 ms-swift 的 `qwen3_8` 模板参数映射到当前训练框架；现有资料只确认框架文档事实，不包含 SparkPen 适配决定。
5. 是否需要将原始 JSON/模板文件以不含权重的方式保存到研究证据目录；本轮当前保留的是 API 请求、真实返回字段和固定原始文件链接。

## 9. 未完成验证

- 未加载 9B 或 27B 权重。
- 未执行真实生成、流式输出或历史多轮对话回放。
- 未测量显存、吞吐、质量、训练 loss 或量化性能。
- 未在本地 Transformers/Unsloth 版本中验证 `reasoning_effort` 和 `preserve_thinking` 的实际参数透传。
- 未将 ms-swift 的示例脚本标记为 `Qwen3.8-27B` 专属实验。
