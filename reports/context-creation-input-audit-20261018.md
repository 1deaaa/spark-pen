# 真实上下文输入核验与生产阻塞

## 范围与事实

本轮是 L1 残余能力核验。八个新评测项目各一个 u02，小说/ARC各四个，每题双seed。
事实卡在看到任何输出之前冻结，记录作者独知、人物知情、物件/身体状态和单元落点；
没有标准文学答案，程序不按措辞或“AI味”判文学质量。新训练项目与之分离。

新输入复用 `sparkarc_scriptwriter_context.build_scriptwriter_input()`。新增的可选
`request_context` 默认为空，旧调用行为不变；新任务通过真实生产端的 `context` 参数传入
手动附带前文。前文是本轮原创测试现场，不冒充经过LLM吸收的 StoryMemory。
StoryMemory无历史、Muse为空、Critic为空和风格缺省均照真实函数保留。

## 协议差异

与 `agents.agent_utils.load_prompt()` 实际结果对照，旧 `sparkbench.prompts.build_messages()`
有两处可解释差异：没有语言策略前缀；默认质量偏好没有像生产加载器一样去掉末尾空白。
本轮新任务直接取真实加载器返回值，逐字核对除这两项外相同。未改旧renderer或冻结数据，
不能把新题分数直接减去旧题分数归因为模型改进。新基座与B1在相同新输入下配对。

本轮是专有工作模式，无工具schema；不代表当前自动写作PreWrite/导演链已经完整评测。
前文、角色、世界观、大纲、梗概/节拍叙事记忆、当前契约和缺省字段都有明确来源。

## 执行方式与边界

当前运行 llama.cpp build10566/bb4caa754，GGUF Q8_0基座与已核验的B1独立F32 LoRA。
同一个引擎按请求设置LoRA scale=0/1，避免重复载入和不同权重放置产生的混杂；保留原始
response中的实际LoRA与解码参数。此为独立LoRA诊断，不把它升级为true merge等价证明。
既有 `train-empty-think` 前缀和逐题派生seed保持一致，没有再做新前缀搜索。

首题的HF tokenizer token IDs经服务器detokenize后与完整渲染文本一致；模板警告没有
被当成“24B模型”或自动修改tokenizer的理由。首条实际解码与请求一致，浮点参数只存在
float32表示误差。完整运行结束后再核对全量，当前不预填终态分数。

## AGY阻塞与处置

`agy models`成功列出 `gemini-3.8-flash-high`，版本1.4.2。两路种子初始请求分别返回
`User location is not supported for the API use` 和多个工具 `enum ... cannot be empty`。
请求均在文学创作之前失败，usage为0，未交付任何新种子或正文。最小只读请求复现地区错误。

遵循已有授权，仅将AI网站组从原选择切至新加坡节点重试一次，仍地区不可用，已恢复原选择。
未修改全局代理模式、账号、凭据或计费渠道，不把HTTP 400写成文学质量失败。
官方局部Agent工具白名单探针也未给出可验证的有效工具缩减，因此没有将其接入生产runner，
其未生效的源配置已移除，只保留隔离诊断材料。没有修改用户文件。

原始seed manifest/NDJSON见HANDOFF所列三个运行目录；不无限重试、不静默换教师。
下一步外部生产确实需要AGY恢复，但此前继续完成不依赖它的本地评测与回放准备。

## 可复现验证

服务端依赖使用 `D:/APP/conda/envs/llm/python.exe`，本轮新上下文13项与旧装配/种子10项通过。
`unsloth/python.exe`运行标注、formal runner和旧路线61项通过，共84 passed。
unsloth环境没有FastAPI；未为一次输入核验向训练环境混装服务依赖。

原样B1回放对齐云端gate的 `acab25eb…`，32条deterministic和structure全通过，完整序列
7934–11847 tokens、零超过16384。未生成新32条，不把准备包标成已可训练。

## 接口资料

以下是本轮工程核验使用的一手文档，不作为训练效果的学术证据。原始页面已保存到
`research/raw/context-creation-20261018/`：

- llama.cpp固定版本server接口：`https://raw.githubusercontent.com/ggml-org/llama.cpp/bb4caa754/tools/server/README.md`，用于token-ID输入、每请求LoRA和stop_type的语义核验。
- Antigravity局部Agent配置：`https://antigravity.google/docs/subagents`，本机探针未证明白名单生效。
- Mihomo API：`https://wiki.metacubex.one/api/`，用于受控选择与恢复AI网站代理组。

后续结论应引用运行原文与事实卡，不引用本报告的中间进度作为最终结果。
