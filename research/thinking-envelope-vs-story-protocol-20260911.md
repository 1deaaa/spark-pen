# 思考模板与作品协议：专项复核

日期：2026-09-11；研究角色：Astra。触发：单委任幻想样本无think/conception且修订未写入；新作者输入包错误声称真实system定义了think。

## 已证实的本地事实

`server/agents/prompts/scriptwriter.yaml` 的 `base.conception_spec` 要求一个简短的成品设计说明，内部推理留在模型内部。真实小说renderer输出没有要求非空think。`sft-data-gen/data_audit.py` 却把正文样本没有非空think记为 `no_think`。这是SparkPen旧附加训练要求，不是SparkArc作品文件格式。

人工让教师补一段文字放进think标签，不等于采集教师原生推理，也不能证明能增强学生推理。AGY有原生thinking的usage，但实际原始教师消息信封不可见，不得把生成的设计说明冒充原生思维轨迹。

旧 `assistant_labels()` 要求分别渲染的prompt token为完整序列前缀。空think时模板/换行分词可能导致该断言失败。它说明当前标注实现未覆盖这个模板状态，不说明只有提供非空思维链才能训练Qwen3.5。

## 检索与原始依据

检索日期均为2026-09-11。采用Context7框架文档优先，并用Tavily定位Qwen3.5具体例子；没有把搜索摘要当成本项目的效果实验。

1. ModelScope ms-swift Qwen3.5最佳实践（维护方文档，工程配置证据）：
   https://github.com/modelscope/ms-swift/blob/main/docs/source_en/BestPractices/Qwen3_5-Best-Practice.md

   Context7返回的Qwen3.5-4B LoRA示例同时包含 `--add_non_thinking_prefix true` 和 `--loss_scale ignore_empty_think`。这支持无外部推理文本的数据可被明确模板化及掩码处理；不证明Unsloth同名参数存在，也不证明Qwopus文学收益。

2. ms-swift实际Qwen3.5 FP8示例（直接读取raw源码确认）：
   https://raw.githubusercontent.com/modelscope/ms-swift/main/examples/models/qwen3_5/fp8.sh

   原始关键行：

   ```text
   --model Qwen/Qwen3.5-4B
   --add_non_thinking_prefix true
   --loss_scale ignore_empty_think
   ```

   此例是Megatron FP8/全参配置，只引用模板和监督处理的存在性，不迁移其算力、精度或学习率。

3. ms-swift Qwen3最佳实践及参数文档（相关架构处理原则，不直接等同3.5）：
   https://github.com/modelscope/ms-swift/blob/main/docs/source_en/BestPractices/Qwen3-Best-Practice.md
   https://github.com/modelscope/ms-swift/blob/main/docs/source_en/Instruction/Command-line-parameters.md

   Context7说明：没有思维链的数据可屏蔽空思考段损失；`add_non_thinking_prefix`负责模板前缀，`ignore_empty_think`负责损失，两者不是同一机制。是否保留能力仍须实际回归，不采纳“设置参数即可保证不退化”的强断言。

4. Unsloth Qwen3.5页面（维护方使用说明）：
   https://unsloth.ai/docs/models/qwen3.5

   检索确认同时支持thinking/non-thinking，使用`enable_thinking`切换；只能说明接口模式存在。没有从该页面取得本地Unsloth版本的空思考段loss mask保证。

5. 社区问题（问题线索，非控制实验）：
   https://github.com/modelscope/ms-swift/issues/8203
   https://discuss.huggingface.co/t/qwen3-5-4b-loss-exploding/174057/2

   检索片段讨论空思考掩码、非思考前缀以及训练后模式混乱，未完成原始实验复现，不能据此推导失败率或归因。YouTube二手讲解未作为决策依据；旧Qwen3的`/no_think`用法不直接复制到本地Qwen3.5配置。

## 研究判断与实施边界

应拆分作品语义资格、教师原稿、学生模板和loss四层。W200检验正文能力，并无必要把未知真实性的人工think作为作品合格条件。可研究仅监督真实conception与正文的配方，但不能用删除标签的文本替换冒充已经验证的训练迁移。

当前仅授权离线fixture实验：本地tokenizer的非空think、空think、仅conception+正文三种输入，默认/明确关闭thinking下的渲染、offset、EOS与监督区。先保留旧候选和旧审计状态，不改正式训练、部署模式或默认validator。下一决定需以离线边界结果明确选定训练模板、掩码规则、推理对照及新数据版本；不能边生成边猜。无论选何配方，完整上下文、非空conception和单story_unit要求不变。

## 本地补证与后续离线授权

`workspace/reports/w200_v3_specialized_protocol_think_diagnostic_20260911.md`证明本地Qwopus模板没有enable_thinking变量，False无效；非空think的prompt/full为28/51 tokens，空think与仅成品均28/46，前缀在27处分词不同。不能把官方Qwen3.5接口存在性外推至该蒸馏模型本地模板。

Astra据此授权独立opt-in `final_only_v1`离线资格实现：不改原模板，只监督成品文本和EOS；空思考前缀全部忽略。使用完整渲染的一次分词offset与模板原token对齐，跨边界不明即拒绝。仅支持明确system/user/assistant无tools记录，默认旧路径不变，配置由实验指定而非样本自报。全部测试和四真实上下文的短fixture通过后再审阅是否生成最多两条新稿。该方案避免合成伪思维链，但训练仍在空思考上下文条件下，是否影响推理模式及文学质量必须后续实测，不能许诺无退化。
