# 研究范围与取证协议

问题：对SparkArc的4–32B端侧Scriptwriter，哪些高价值能力存在可复现短板，并有实验证据支持低成本后训练改善？

纳入：优先2025–2026，包含SFT/偏好/轨迹蒸馏或明确对照的harness方法；给出模型尺寸、任务、结果和训练细节。一手论文/代码。2024基础工作可作机制补充。
排除：只有大于32B结果却声称小模型有效；只有格式漂亮样例；只报数学/代码提升便直接外推中文文学；AI文本检测器当文学评分；无数据的营销。

方法：有边界的应用研究综述，非PRISMA系统综述。用户已授权自主探索，无需为筛选口径反复停下来确认。原版诊断先于最终路线选择，检索可以在GPU运行时进行。
每篇记录全文/摘要阅读深度、可定位结果、反例和限制；先有证据再推荐训练。正文质量由主Agent审核，脚本只检查可确定事实。

本地测试：12个独立微型项目，四上下文、四修改、四工具；每题双seed。为诊断构造的精简协议任务，不能冒充完整生产harness评测。新任务不读取blind、旧dev不改分。

检索日志随后追加，原始响应与论文保存在本目录。

## 2026-10-18 检索和获取记录

首轮网页查询：2025/2026 small-model context grounded instruction following narrative revision；text revision Qwen；ToolACE-2；APIGen-MT；FineEdit；Writing-Zero；Writer-R1；long-form story generation 7B。以arXiv一手页面和作者原文为取证对象，网页结果为发现入口，不把搜索排序当证据强度。

arXiv API定向批次1：id_list=2412.15280,2502.13358,2504.03601,2601.05808,2506.00103，total/returned=5/5。
批次2：id_list=2503.22828,2503.05244,2603.15061，total/returned=3/3。两份原始XML与脚本解析JSON保留；由build_corpus.py去重得到8篇。

全部8篇HTML原文、文本和结构化表格已获取，版本取API最近记录；WritingBench只作背景，不作为本轮训练机制证据。误输入2604.04975经全文核对是组合数学论文，排除，不进入corpus或引用；不能仅根据ID/检索摘要采信。

## 运行中预先登记的测量纠偏

原版首条工具轨迹把“分卷归途”整体当作chapter_name，并把正文事件名当scene_name；模拟器严格拒收，模型随后重复准备。原题没有把名称边界标清。因此工具原批只证明该精简接口下的失败，不能解释成真实harness固有失败率。

原版批原计划24次；实际保留16次上下文与修改、2次normal工具结果，共18次完成。停止尚有歧义的其余工具原题；一个preissued在途请求已取消，没有完整样本，不计完成。16次追加预算调整为8次context的boundary对照和8次tools的tool-identity对照。后者仅在动态尾部明确两个名称与对应字段，不改变模拟器、工具返回、采样或每轮seed。grounded-plan代码保留但本轮不运行，不追加第三臂。这样优先消除测量歧义，同时检查廉价harness干预，避免看到失败就直接安排训练。新增运行记录完整消息和实际输入指纹；原批运行时已加载旧脚本，不被文件更新改变。首条工具normal的失败来自分卷和单元名称错误，不能把随后复读另当多个独立能力失败。

技能兼容：search_arxiv.py依赖fcntl，Windows不可直接运行；read_paper.py缺pymupdf4llm。改用paper-lookup标准库Atom解析器，并保存arXiv HTML。verify_citations.py可在WSL运行，但OpenAlex返回429并持续退避；有限等待后终止，未报告脚本通过。所有8篇的题名/ID由独立的官方Atom元数据逐项确认（identity-verification.json），跨库撤稿核查未完成。这是明确的工具覆盖缺口，不是引用凭空成立。

### 后续核验与全文纠偏

上述跨库缺口已补齐：Windows使用msvcrt提供真实文件锁兼容，原技能verify_one逐条核验DOI与题名，8/8 verified，Crossref检查均返回retraction_checked=true，包装器退出0。只改变网络超时/重试与跨平台文件锁，不改匹配和撤稿判定。输入、原始核验字段和实现分别见refs-with-identifiers.json、cross-database-verification.json、verify_known_refs.py。WSL第二次等待也已终止，未把未完成进程当作成功。

补读WritingBench §3.3、§4.1/4.4和Table5/6，确认其有7B/8B同基座、24K/12K直接写作SFT消融；从背景提升为证据，更新notes与corpus。不能仅因论文标题是benchmark而漏掉训练结果，也不能把作者的机器分数直接当文学真值。

## 现有B1的追加检查（结果生成前登记）

本地实际存在真正32条B1的173188512-byte adapter，SHA256为29c1ff48298eb09616487a921decfdf8a220ded7212835875bcf11ea0e6cedf5。纠正旧摘要中“B1只在云端”的信息。不重训或下载模型，只尝试一次CPU eager/F32 LoRA GGUF转换，须过finite/基本张量覆盖/真实加载门；不为工具链问题无限打补丁。

若检查通过，复用同一基座Q8与llama.cpp、boundary题面、默认thinking、采样和逐题seed，追加8次B1诊断，不再增加prompt臂。它只测“量化基座+独立LoRA”这一实际路径，不能冒充BF16 true merge后Q8的正式产品收益，更不能与历史HF分数直接相减。完整原文和部署身份需保留。

分支：B1若已稳定满足这些任务，则先复用候选、做真实隔离harness验证，不默认增加训练；若仍有跨项目事实/边界错误，才冻结上下文条件创作SFT小实验；若转换或加载失败，保留失败证据，下一步准备已验证后端的必要复测，不把故障判成B1内容能力退化。本轮不自动训练、AGY扩产、DPO/RL或开启付费云。
