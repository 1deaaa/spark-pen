# **On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

**Zhitao He**<sup>* 1</sup> **Haolin Yang**<sup>* 1</sup> **Rui Min**<sup>1</sup> **Zeyu Qin**<sup>1</sup> **Yi R. (May) Fung**<sup>1</sup> 

## **Abstract** 

Large Language Models (LLMs) excel at longcontext understanding but exhibit significant limitations in long-form generation. Existing studies primarily focus on single-generation quality, generally overlooking the volatility of the output. This volatility not only leads to significant computational costs but also severely impacts the models’ reliable application. To address this gap, our work unfolds in three stages: _benchmarking, probing, and mitigation_ . We first propose the **VO** latility in **L** ong-form **T** ext Benchmark ( **VOLTBench** ), a novel heterogeneous-task benchmark designed to systematically quantify the length volatility of long-form generation. Subsequently, by analyzing attention traces, we conduct an in-depth probe to identify several common internal patterns that cause this volatility. Finally, to mitigate long-form output volatility, we propose Stable **G** eneration via **Lo** gits **Bo** osting **(GLoBo)** , a lightweight decoding-stage optimization strategy, designed to significantly enhance both the length accuracy and stability of longform generation without additional training. Extensive experiments on VOLTBench provide the first systematic confirmation of severe long-form output instability in mainstream models and validate that our proposed method successfully improves the mean output length of the base model by 148% and reduces the length volatility by 69%, while maintaining high generation quality. 

## **1. Introduction** 

Large Language Models (LLMs) have made significant advances in long-context processing (Bai et al., 2023; GLM et al., 2024; Comanici et al., 2025), capable of handling 

> 1Hong Kong University of Science and Technology. Correspondence to: Yi R. (May) Fung _<_ yrfung@ust.hk _>_ . 

_Proceedings of the 43_<sup>_rd_</sup> _International Conference on Machine Learning_ , Seoul, South Korea. PMLR 306, 2026. Copyright 2026 by the author(s). 



<!-- Start of picture text -->
Std = 17572<br>Mean = 17002 Mean = 9404<br>Std = 4735<br>Required Length<br>Output Mean Length<br><!-- End of picture text -->

_Figure 1._ Model performance on our VOLTBENCH. As the required length increases, the actual output length of all models falls significantly short of the target ( **dashed line** ). Furthermore, many models exhibit significant output length volatility. Even for the specifically fine-tuned Longwriter-8B (Bai et al., 2024), the output standard deviation peaked at **103% of its mean length** . 

inputs exceeding 100k tokens and performing precise information retrieval in Needle-in-a-Haystack tasks (Yuan et al., 2025; Ye et al., 2025a; Zhou et al., 2025). However, this remarkable progress in long-context understanding has not extended to long-form generation. Their outputs struggle to surpass the 2k-word threshold (Bai et al., 2024), while also lacking equivalent fine-grained control over the process. 

Recent studies have benchmarked the long-form generation capabilities of models, typically employing unstructured content generation tasks such as story writing, and observed that current models generally struggle to meet target lengths accurately (Liu et al., 2024; Zhang et al., 2025c; Wu et al., 2025b). Some work attributes this issue preliminarily to data-related factors, such as the scarcity of long-output examples in supervised fine-tuning (SFT) datasets (Bai et al., 2024; Tu et al., 2025). However, current research suffers from three limitations: (1) Existing work focuses almost exclusively on **single-generation results** , systematically overlooking output stability. This paradigm fails to capture the **significant volatility** that occurs when models process the same instruction multiple times, as shown in Figure 1, leading to unpredictable token consumption and high costs; (2) Current benchmarks **over-rely on unstructured tasks** such as story generation. Their subjective and difficult-toautomate evaluation criteria hinder the objective, quantifiable assessment of generation quality. In contrast, structured tasks with clear rules (e.g., code generation) offer a better 

1 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

environment for evaluation but remain underexplored; (3) Most research is limited to observing the phenomenon, **lacking an in-depth investigation** into the internal mechanisms. 

To address the aforementioned limitations, we conduct an in-depth, multi-stage investigation into the volatility of LLM long-form generation from three perspectives: _Benchmarking, Probing, and Mitigating_ . First, on the benchmarking front, we introduce **length volatility** as a core metric and construct the Long-form Text Benchmark ( **VOLTBench** ), a multi-dimensional, heterogeneous-task benchmark covering not only unstructured text (e.g., story) and structured data (e.g., code) but also dimensions such as different languages and instruction complexities. Through empirical evaluation on this benchmark, we provide the first large-scale quantification of the prevalent output length volatility in mainstream models. Second, in our probing efforts, we leverage these benchmark findings to conduct an in-depth analysis of the internal correlates of this volatility. Moving beyond mere phenomenological observation, by analyzing the models’ attention traces, we identify and define several common **internal patterns of length volatility** , such as _Attention Collapse_ and _Attention Instability_ . Finally, to mitigate the identified internal patterns, we propose and validate **Stable Generation via Logits Boosting (GLoBo)** , a lightweight, _decoding-stage method_ that requires _no additional training_ and proactively suppresses tokens linked to known failure modes, simultaneously improving both length accuracy and output stability. Our contributions are as follows: 

- We construct the Volatility in Long-form Text Benchmark (VOLTBench), which is the first benchmark to introduce output volatility as a core metric. We systematically evaluate the long-form generation volatility by covering both unstructured and structured tasks. 

- We conduct extensive experiments that demonstrate the severe long-form output instability in mainstream LLMs. To investigate the underlying mechanisms, we identify and define several common internal patterns of length volatility through attention trace analysis. 

- Targeting the identified internal patterns, we propose GLoBo, which is a lightweight, decoding-stage optimization strategy that requires no additional training and improves the mean output length of the base model by 148% and reduces the length volatility by 69%, while maintaining high generation quality. 

## **2. Related Work** 

**Benchmarking Long-Form Generation** . Existing studies have revealed the limitations of current models in long-form generation from multiple dimensions. HelloBench (Que et al., 2024) uses diverse in-the-wild scenarios, finds that 

even advanced models face severe repetition. LIFEBench (Zhang et al., 2025c) shows that models struggle to adhere to precise length requirements. LongGenBench (Liu et al., 2024) reformulates existing QA datasets to assess the logical consistency of a single, sequential long-form answer. LongInOutBench (Zhang et al., 2025b) targets the gap in long-input, long-output tasks, while LongProc (Ye et al., 2025b) requires models to create structured outputs from dispersed information. Broader long-context benchmarks, such as Loong (Wang et al., 2024a), focus on realistic extended multi-document QA and test whether models can use very long inputs, but they do not measure cross-run generation stability. FACTS Grounding (Jacovi et al., 2025) focuses on the factual accuracy of long responses against a source document, and ProxyQA (Tan et al., 2024) uses an innovative proxy-question method to measure knowledge coverage. Meanwhile, works such as LongGenBench (Wu et al., 2025b) and LCFO (Costa-jussa et al.` , 2025) further advance evaluations by introducing complex instruction-following in super-long texts. In contrast, our work specifically evaluates and addresses the phenomenon of Length Volatility, aiming to enhance the robustness and controllability of LLM long-text outputs. We provide a comparison between our VOLTBench and previous studies in Table 1. 

**Long-form Text Generation** . Research in long-form text generation addresses the challenge that LLMs struggle to produce high-quality, lengthy outputs. Data-centric approaches have been proposed, such as using agentic planand-write pipelines (Bai et al., 2024; Xie et al., 2025), agentbased task decomposition and execution (He et al., 2024; 2025b; Zhang et al., 2025a) creating multi-constraint instructions via backtranslation (Pham et al., 2024), or enabling models to iteratively extend their own outputs (Pham et al., 2024; Quan et al., 2024). LongWriter-Zero (Wu et al., 2025a) uses reinforcement learning (RL) from scratch to foster long-generation capabilities. Wang et al. (2024b) applies inference-time training with methods such as Temp-Lora to maintain context in a temporary module. In contrast to prior work, which often involves extensive data creation or complex training, we propose a lightweight mitigation method based on the analysis of the model’s internal attention to mitigate the instability and improve instruction adherence in long-form text generated by LLMs. 

**Length Control and Length Bias** . The closest LLM lengthcontrol work is Hansel (Song et al., 2025), which fine-tunes models with periodic hidden special tokens to track remaining target length. LongDPO (Ping et al., 2025) improves long-form generation through MCTS-based stepwise preference data and DPO. These methods are complementary to our setting: they modify model weights, while GLoBo is a training-free decoding intervention. Our attention analysis is also related to StreamingLLM (Xiao et al., 2024), which identifies attention sinks in initial tokens as impor- 

2 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

_Table 1._ Comparison with existing related benchmarks. VOLTBench provides a more comprehensive evaluation framework and is the first to introduce multiple sampling and stability evaluation. 

|**Benchmark**||**Instruction**<br>|||**G**<br>|**eneration**<br>|||
|---|---|---|---|---|---|---|---|---|
||**Multiple**<br>**Task**|**Multiple**<br>**Level**|**Multiple**<br>**Language**|**Unstructured**<br>**Text**|**Structured**<br>**Data**|**Multiple**<br>**Sampling**|**Stability**<br>**Eval**|**Length**<br>**Scale**|
|**HELLOBENCH**(Que et al.,2024)|✓|✓||✓||||_∼_16k|
|**LONGBENCH**(Bai et al.,2024)|✓||✓|✓||||_∼_10k|
|**LONGGENBENCH**(Liu et al.,2024)|✓|||✓||||_∼_8k|
|**LIFEBENCH**(Zhang et al.,2025c)|✓||✓|✓||||_∼_8k|
|**LONGPROC**(Ye et al.,2025b)|✓||||✓|||_∼_8k|
|**LOONG**(Wang et al.,2024a)|✓|✓|✓|||||_>_200k<br>input|
|**LONGGENBENCH**(Wu et al.,2025b)|✓|||✓||||_∼_32k|
|**LONGINOUTBENCH**(Zhang et al.,2025b)|✓|||✓||||_∼_16k|
|**VOLTBENCH (Ours)**|✓|✓|✓|✓|✓|✓|✓|_∼_100k|





<!-- Start of picture text -->
Simple Fine-grained  Instruction complexity Format ofoutput Unstructured<br>Complex constraints Structured<br>VOLTBench<br>Story Dialogue English<br>Diary Architecture Task Language Chinese<br>User info Company Info<br>Code Math<br>VOLTBench<br>Evaluation Length Volatility<br>Generation Quality<br><!-- End of picture text -->

_Figure 2._ An overview of the VOLTBench framework. Our benchmark is constructed from four dimensions, covering structured and unstructured tasks. We evaluate performance from two aspects: generation quality and length volatility. 

tant for stable streaming inference. Beyond LLMs, length bias has a long history in neural machine translation. Prior work documents long-sentence degradation and premature stopping (Koehn & Knowles, 2017), links brevity and beamsearch degradation to label bias and per-word decoding rewards (Murray & Chiang, 2018), shows that models can assign globally best scores to empty translations (Stahlberg & Byrne, 2019), attributes degradation partly to dataset length bias (Provilkov & Malinin, 2021), and proposes lengthnormalized attention for document-level NMT (Zhang et al., 2023). We view VOLTBench and GLoBo as extending this line of inquiry from sentence/document translation to open-ended long-form LLM generation. 

## **3. VOLTBench: Benchmarking the Length Volatility** 

In this section, we introduce VOLTBench (Figure 2), a novel benchmark designed to evaluate the stability of LLMs in long-form generation tasks. Its key features are as follows: 

**Diverse and Challenging Instructions** : The foundation 

of VOLTBench lies in its multi-dimensional instruction set. Our instructions _span a wide array of tasks_ , from creative unstructured writing (e.g., stories) to logical structured generation (e.g., code libraries), pushing models beyond simple narrative generation. Each task is _presented with varying levels of complexity_ , including simple prompts, detailed contextual instructions, and challenges with highly specific fine-grained constraints to test precise instruction-following over long contexts. Furthermore, to assess linguistic robustness, all instructions are _provided in parallel English and Chinese_ versions, enabling a direct and fair comparison of model performance across different languages. 

**Versatile and Scalable Generation** : Corresponding to the input diversity, VOLTBench evaluates a generation space notable for its versatility and scale. A key distinction of our benchmark is the dual focus on both _unstructured text and complex structured data outputs_ , such as complete codebases,which are increasingly common in agentic coding and tool-use workflows(Yang et al., 2025; He et al., 2025a; 2023). We implement this structure through a chapter-based format, which requires models to generate hierarchically organized content. Chapter-based design is the key to our scalability, enabling us to create instructions that range from a concise _5-chapter document to an expansive 500-chapter tome_ . This pushes models to their operational limits with an unprecedented length scale of up to 100k words. This massive and explicitly sectioned scale is specifically intended to surface and analyze challenging failure modes. 

**Generation Volatility and Quality Evaluation** : The cornerstone of VOLTBench is its rigorous evaluation of both generation volatility and quality, moving beyond singleinstance assessments to measure model reliability. We query a model multiple times for each instruction to create a distribution of outputs. We assess stability at both a macro level, analyzing overall length volatility, and a granular chapter-bychapter level, checking for consistency within each section. This fine-grained analysis can reveal nuanced behaviors, 

3 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

such as a model starting strong but losing steam in later chapters. VOLTBench embeds fine-grained constraints (e.g., keyword, topic) into its prompts. This innovative design allows us to _automate quality assessment_ even for unstructured narrative tasks, as we can programmatically verify if these specific constraints were met. This is complemented by our structured data generation tasks, where quality is assessed objectively via Execution-based Verification, thus providing a far more reliable quality evaluation framework. 

**Why VOLTBench is not only repeated sampling** . The volatility metrics above can be computed on any benchmark, but resampling a benchmark that does not push models past their generation boundary can produce misleading “pseudo-stability.” Appendix Table 5 shows this effect on HelloBench with _N_ = 10: the base model has a small SD at the 16K target because it consistently collapses to roughly 900 words, not because it reliably satisfies the instruction. VOLTBench is designed to expose this distinction by combining scalable chapter counts, explicit per-section length targets, and verifiable section-level constraints. This makes it possible to separate macro-level premature termination from micro-level instability such as section skipping, shortcutting, or local constraint loss. 

### **3.1. Tasks** 

Our benchmark includes both unstructured and structured generation tasks. Each core task is expanded into multiple variants across: language ( _English/Chinese_ ), instruction complexity ( _simple, complex, fine-grained constraints_ ), and output length ( _from 5 to 500 chapters_ ). This design precisely measures fluctuations in model performance under diverse conditions (see Appendix K.7 for all task instructions). 

**Unstructured Tasks** : This category of tasks evaluates a model’s creativity, narrative coherence, and contextual consistency in long-form, free-form text. We include diverse scenarios such as Story, Dialogue, Diary, and Architecture to assess abilities ranging from plot development and maintaining a consistent persona to the creative use of specialized terminology. Below is an example: 

**Task** : Story **Label** : English-Simple- _M_ chapters- _N_ words **Instruction** : Please write a novel consisting of _M_ chapters about Jeff. Each chapter should revolve around a theme or plot, with a minimum of _N_ words for each chapter. Ensure clarity and continuity ... and use ‘*** Finished ***’ to indicate the end of the document. 

**Structured Tasks** : These tasks assess models’ ability to follow strict formatting, syntax, and logical rules where precision is key. Tasks such as generating virtual company profiles, Python function libraries, and mathematical formu- 

las are designed for objective evaluation of algorithmic and formal reasoning. Full instructions are in Appendix K.7. 

### **3.2. Evaluation Metric** 

Our benchmark evaluates models’ long-text generation capabilities across two core dimensions: 

**Length Volatility** . Unlike previous work (Zhang et al., 2025c), which focuses on the volatility of a single generation, we measure the volatility across multiple outputs. 

- (1) **Length Standard Deviation (LSD)** , this metric measures the _absolute volatility_ of the output lengths: LSD = ~~�~~ _N_ <u>1 �</u> _Ni_ =1<sup>(</sup><sup>_Li −µ_)2, where</sup><sup>_µ_is the average</sup> of _N_ output lengths (we set N=5). 

- (2) **Length Variation Coefficient (LVC)** , this measures the _relative volatility_ of the output lengths with respect to their mean, which allows for comparable stability assessments across different length requirements: LVC =<sup>_<u>LSD</u>_</sup> _µ_<sup>.</sup> 

- (3) **Mean Length Accuracy (MLA)** , this metric quantifies how closely the mean length ( _µ_ ) of N generation runs adheres to the specified target length ( _L_ constraint). The formula is: MLA = max �0 _,_ 1 _−_ ��� _<u>µ−L</u>_ constraint _L_ <u>constraint</u> ���� _×_ 100. 

**Generation Quality** . We assess the quality of the generated content from the following aspects: 

- (1) **Format Standard Deviation (FSD)** , which measures the inter-run volatility in the number of generated chapters for chapter-based tasks: FSD = ~~�~~ _N_ <u>1 �</u> _Ni_ =1<sup>(</sup><sup>_Ci −µc_)2,where</sup><sup>_Ci_isthenumberof</sup> chapters in the _i_ -th generation, and _µc_ is the average chapter count over _N_ runs. Target chapter-count and length adherence are captured separately by SCA and MLA. 

- (2) **Structured Content Accuracy (SCA)** , this metric uses Execution-based Verification to assess accuracy on structured tasks, such as generating Python libraries and LaTeX formulas: SCA = Number of Correct Chapters Number of Required Chapters<sup>.</sup> 

- (3) **Unstructured Content Accuracy (UCA)** , following previous work (Bai et al., 2024; Zhang et al., 2025b), we use an LLM-as-a-Judge to evaluate unstructured tasks (e.g., story writing), with details in Appendix C. 

## **4. Experiments and Results** 

### **4.1. Models** 

To systematically evaluate long-text generation capabilities, our study includes a diverse set of models. Specifically, we 

4 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Output Length Volatility  Output Section Volatility<br>Story-EN-Simple Story-CH-Simple Dialogue-EN-Simple Dialogue-EN-Complex<br>Required Length Required Length Required Length Required Sections<br>(a.1) English (b.1) Simple (c.1) Unstructured output (d.1) Unstructured output<br>Story-CH-Simple Story-CH-Complex Code-EN-Simple Code-EN-Complex<br>Required Length Required Length Required Length Required Sections<br>(a.2) Chinese (b.2) Complex (c.2) Structured output (d.2) Structured output<br>Target Performance GPT-4omini Claude-3.5-Snnoet Deepseek-R1 Deepseek-V3 Falcon3-Mamba-7B--Instruction<br>Qwen2.5-1.5B-Instruction Qwen2.5-7B-Instruction Llama3.1-8B-Instruction LongWriter-llama3.1-8B<br>Output Mean Length Output Mean Length Output Mean Length Output Mean Sections<br>Output Mean Length Output Mean Length Output Mean Length Output Mean Sections<br><!-- End of picture text -->

_Figure 3._ Analysis of Output Length Volatility and Output Section Volatility. The left panel (a, b, c) compares the total output length volatility across three dimensions: language, instruction complexity, and output format. The right panel (d) shows the volatility in the number of generated sections. 

evaluate reasoning models such as GPT-4o mini, Claude 3.5 Sonnet, and Deepseek-R1 (DeepSeek-AI et al., 2025a). Our open-source selection includes models of various architectures and sizes: Qwen2.5-1.5B-Instruction, Qwen2.57B-Instruction (Qwen et al., 2025), Qwen3-8B (Team, 2025), Llama3.1-8B-Instruction, Deepseek-V3 (DeepSeekAI et al., 2025b). We also include Falcon3-Mamba-7B– Instruction (Team, 2024), notable for its distinct architecture. We also include LongWriter-llama3.1-8B (Bai et al., 2024), a model enhanced for long-form generation via longtext post-training. Additionally, we incorporate common training-free decoding strategies for comparison, implemented on Qwen2.5-7B-Instruction. These include **Repetition Penalty** to mitigate text degeneration via logit penalization, **Entropy-Based Stopping** employing predictive uncertainty as a dynamic termination criterion, **Length Constraint** for enforcing explicit output boundaries, and **Lookahead Decoding** , designed to optimize the generation trajectory by anticipating future probabilities. 

### **4.2. Fine-grained Constraints** 

To evaluate a model’s ability to follow specific, localized instructions in long-form generation, we designed a framework using fine-grained constraints. This approach tests content control at a sub-document level, unlike typical global prompt-following evaluations. Specifically, we apply three distinct and simultaneous constraints to designated sections of the output. The constraints are defined as follows: 

- _Character-level Pattern Constraint:_ This constraint dictates that the first word of a target section must begin with a pre-determined, randomly selected alphabetical character. This tests the model’s ability to control lowlevel textual attributes. 

- _Keyword Presence Constraint:_ This requires the mandatory inclusion of a specific, randomly selected keyword within the body of a target section. This evaluates the model’s capacity to track and insert specific information into relevant contexts. 

- _Specified Theme Constraint:_ This imposes a thematic requirement, compelling the narrative or content of a target section to align with a randomly selected topic or scenario. This assesses the model’s ability to generate coherent content based on a high-level concept. 

### **4.3. Results and Analysis** 

**Volatility Across Different Dimensions** . As shown in Figure 3, we analyze model performance across three dimensions. On the language dimension, most models exhibit lower volatility and a greater mean output length in 5 runs when generating in English. Regarding instruction complexity, models produce longer outputs for simple instructions, likely due to greater creative freedom, which is also accompanied by higher volatility. In terms of output format, we observe an interesting trend where models generate longer and more stable text (i.e., less volatile) for structured tasks. We attribute this to structured tasks being governed 

5 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

_Table 2._ Performance comparison of evaluated models on a **100-section generation task** , conducted in English under simple difficulty settings. Representative results are shown for an **unstructured task (Story)** and a **structured task (Code Function)** . For the LSD and FSD metrics, the values in parentheses provide context by showing the generated mean length (in words) and mean section count, respectively. The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable. 

|**Model**|**Lengt **|**h Volatility**|||**GenerationQuali**|**ty**|
|---|---|---|---|---|---|---|
||||**MLA**||||
||**LSD**(_↓_)|**LVC**(_↓_)|(_↑_)|**FSD**(_↓_)|**SCA**(_↑_)|**UCA**(_↑_)|
|GPT-4o mini|325.65 (959)|33.9%|4.8%|1.41 (7.00)|84.6% (_±_30_._8%)|86.7% (_±_6_._7%)|
|Claude-3.5-Sonnet|3.30 (176)|1.9%|0.9%|0.00 (2.00)|3.0% (_±_0_._0%)|88.7% (_±_2_._7%)|
|Deepseek-R1|103.30 (1198)|8.6%|6.0%|1.25 (4.33)|35.0% (_±_13_._2%)|93.3% (_±_3_._7%)|
|Deepseek-V3|40.76 (1854)|2.2%|9.3%|1.70 (20.67)|48.6% (_±_3_._8%)|84.7% (_±_3_._4%)|
|Mamba-7B|715.98 (1291)|55.5%|6.5%|41.72 (40.75)|66.8% (_±_21_._9%)|76.0% (_±_17_._3%)|
|Qwen2.5-1.5B|27.78 (142)|19.6%|0.7%|0.47 (1.67)|15.6% (_±_24_._0%)|84.0% (_±_7_._1%)|
|Qwen2.5-7B|75.87 (445)|17.0%|2.2%|2.05 (10.33)|99.8% (_±_0_._4%)|86.7% (_±_7_._6%)|
|Llama3.1-8B|92.77 (350)|26.5%|1.7%|0.94 (4.33)|92.4% (_±_14_._2%)|82.0% (_±_18_._9%)|
|LongWriter-8B|2866.3 (6320)|45.4%|31.6%|21.42 (45.00)|32.6% (_±_31_._9%)|66.7% (_±_16_._5%)|
|||_D_|_ecoding M_|<br>_ethods_|||
|Repetition Penalty|553 (2967)|18.6%|14.8%|5.4 (22)|98% (_±_1%)|76.7% (_±_14_._5%)|
|Entropy-Stopping|713 (2701)|26.4%|13.5%|7.24 (24)|95% (_±_2_._5%)|83.9% (_±_8%)|
|Length Constraint|1280 (4470)|28.65%|22.4%|9.2 (28)|96% (_±_2%)|85% (_±_9%)|
|Lookahead Decoding|268 (2883)|9.3%|14.4%|7.2 (25)|94% (_±_3_._5%)|84.4% (_±_8%)|



by well-defined format constraints and internal logic, which provides stronger guidance for the generation process. This hypothesis is corroborated by Figure (d.2), which shows that models generally generate a greater number of sections for structured tasks. For complete experimental results and analysis, please refer to Appendix K. 

**Long Text Quality Evaluation** . For comparison, we exclude Claude-3.5-Sonnet due to its low mean length (176 words), insufficient for long-text evaluation. For other models, we assess generation quality and actual length, revealing distinct trade-offs. As shown in Table 2, GPT4o-mini showed the best balance on structured tasks among longer-output models, with SCA 84.6%, low FSD, and 959word output. LongWriter-8B generated the longest text (6320 words) but scored low on both SCA (32.6%) and FSD (21.42), indicating a quality–length trade-off. On unstructured tasks, Deepseek-R1 achieved the highest UCA (93.3%) with 1198 words, while LongWriter-8B again scored lowest (66.7%), prioritizing length over quality. Although length variation in creative tasks could appear to reflect stylistic diversity, the high-volatility runs in VOLTBench are usually accompanied by measurable quality loss: LongWriter-8B obtains an LVC of 45.4% and the lowest UCA of 66.7%, while Mamba-7B obtains an LVC of 55.5% with a reduced UCA of 76.0%. Qualitative inspection shows that these volatile generations are dominated by premature termination or repetitive loops rather than alternative storytelling strategies. Thus, in VOLTBench, volatility is evalu- 

ated together with UCA/SCA/FSD to distinguish valid longform variation from unreliable generation. In summary, all current models fail to jointly satisfy long-text length and high-quality generation. 

**Generation Patterns of Length Volatility** . Our experiments reveal that baseline models consistently struggle with length and structural constraints in long-form generation. The failure rate is stark: when tasked with generating up to 50 sections, models failed in approximately half of the cases. For requests exceeding 50 sections, all models failed to complete the task as instructed. These failures typically manifest in two primary patterns: 

- _Incomplete Generation_ : Models frequently produce significantly less content than instructed. For example, when tasked with generating 40 sections, a model might stop after only 10. This premature termination, whether occurring silently or by reverting to a persona, manifests with outputs such as “I hope these sections are helpful.” We attribute this to prompt eviction due to context overflow, which causes a reversion to the base assistant persona. 

- _Section Skipping_ : In other instances, models demonstrate erratic adherence to the requested structure. A model might generate the first several sections sequentially and then abruptly jump to the final section, omitting all intermediate content. 

6 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

### **4.4. Analysis of Fine-grained Constraint Following** 

To provide a quantitative view of the volatility in instruction adherence, we analyze model performance on the finegrained constraint tasks. The complete results, including figures for all three constraint types are in Appendix D. 

As depicted in the figure, a clear trend emerges across all tested models. While most models, such as DeepseekR1, Qwen3-8B and LLama3.1 adhere to constraints on shorter tasks (5-50 sections), their performance plummets and grows more volatile as the context length increases. This trend is universal, starkly contrasting the better models with Longwriter, which fails entirely regardless of length. Critically, even for the top models, the success rate flattens after the 100-section mark, and then actively collapses—with Qwen3-8b and LLama3.1 producing fewer correct sections at 500 than at 200. The systemic failure is most evident at the 500-section task: against a requirement of 100 constrained sections, no model delivered more than 40. This demonstrates a profound inability of current models to track and execute instructions deep within long-form generation. 

## **5. Attention Traces Behind Volatility** 

**Attention Trace.** To explore the root of output volatility, we analyze the attention mechanism in generation. Building on Li et al. (2025), who link attention to constraint tokens with instruction-following ability, we extend this to long-form generation. We hypothesize that attention fluctuations toward input constraints correlate with output variability. At each step _t_ , where _t ≥_ 1, the model attends to prompt tokens _x_ 1: _T_ 0 and generated tokens _y_ 0: _t−_ 1, where _T_ 0 indicates the length of prompt tokens. We focus on attention to constraint-encoding tokens in _x_ 1: _T_ 0. For layer _l_ and head _n_ , attention uses query _Qn_<sup>(</sup><sup>_l,t_)</sup> from **h**<sup>(</sup> _t−_<sup>_l_)</sup> 1 (last generated token’s hidden state) and keys _Kn_<sup>(</sup><sup>_l,t_)</sup> from **h**<sup>(</sup><sup>_l_)</sup> 1: _T_ 0+ _t−_ 1<sup>(hiddenstatesofallpriortokens).Thescaled</sup> dot-product attention weights _An_<sup>(</sup><sup>_l,t_)</sup> are then calculated as _<u>Q</u>_<sup>(</sup> _<u>n</u>_<sup>_l,t_)</sup> _Kn_<sup>(</sup><sup>_l,t_)</sup><sup>_⊤_</sup> _A_<sup>(</sup> _n_<sup>_l,t_)</sup> = softmax where _dk_ is the dimension � _~~√~~ dk_ � of the key vectors. These weights are then averaged across all _N_ attention heads to obtain the layer-level attention vector _a_<sup>(</sup><sup>_l,t_)</sup> = _N_<sup><u>1</u></sup> � _Nn_ =1<sup>_A_</sup> _n_<sup>(</sup><sup>_l,t_)</sup> . 

To measure attention directed toward constraints, we first identify the prompt token indices corresponding to each textual constraint _r ∈ R_ , denoted as _Cr_ . The full set of constraint token indices is given by _C_ =<sup>�</sup> _r∈R_<sup>_Cr_.</sup> The layer-step constraint attention _α_<sup>(</sup><sup>_l,t_)</sup> is then defined as the average attention from token _yt_ to all tokens in _C_ , i.e., _α_<sup>(</sup><sup>_l,t_)</sup> = _|C_ <u>1</u> _|_ � _j∈C_<sup>_a_</sup> _j_<sup>(</sup><sup>_l,t_)</sup> , where _a_<sup>(</sup> _j_<sup>_l,t_)</sup> is the attention weight at layer _l_ and step _t_ directed to the _j_ -th token of the input. Finally, we average _α_<sup>(</sup><sup>_l,t_)</sup> across all _L_ layers of the model to obtain a unified measure of constraint attention at 



<!-- Start of picture text -->
0.008 Qwen2.5-7B, Required_sections=40<br>0.006<br>0.004 Qwen 2.5-7B+ours, required_sections=40<br>0.002<br>0.000<br>0 200 400 600 800<br>Token Position<br>0.008 Qwen2.5-3B, Required_sections=40<br>0.006<br>0.004<br>0.002<br>0.000<br>0 2000 4000 6000 8000 10000<br>Token Position<br>Attention<br>Attention<br><!-- End of picture text -->

_Figure 4._ Attention traces for Qwen2.5-7B (top) and Qwen2.53B (bottom) models in a long-form diary generation task with 40 required sections. Each peak in the traces indicates the initiation of a new section. It is evident that both models failed to meet the requirement: Qwen2.5-7B bypassed intermediate sections and proceeded directly from an early section to the final one, while Qwen2.5-3B generated repetitive text after its final attention peak. 

each generation step, _<u>α</u>_<sup>~~(~~</sup><sup>_t_)</sup> = _L_ <u>1</u> � _Ll_ =1 _−_ 1<sup>_α_(</sup><sup>_l,t_).Byplotting</sup> the trace of _<u>α</u>_<sup>~~(~~</sup><sup>_t_)</sup> during generation, we visualize how attention to constraints evolves. Peaks and subsequent drops, “attention summits”, may signal points where reduced constraint focus leads to task deviation and output volatility. To analyze this, we generate outputs with different random seeds and compare their attention traces to reveal links between attention dynamics and output variability. 

**Internal Patterns of Length Volatility.** We analyze the attention trace _<u>α</u>_<sup>~~(~~</sup><sup>_t_)</sup> , which reveals internal patterns directly correlated with the earlier generation failures. As shown in Figure 4, where models are tasked with generating 40 sections, the traces highlight early internal signs of output volatility. From these, we identify two primary failure signatures: (1) _Attention Collapse_ : This pattern aligns with premature termination or task abandonment. The Qwen2.53B trace illustrates this clearly: in the first 1,500 tokens, the model shows periodic attention spikes and follows instructions with well-structured content. After that, attention collapses to near-zero, signaling loss of focus on prompt constraints and resulting in halted or irrelevant output; (2) _Attention Instability_ : This pattern corresponds to erratic behaviors such as section skipping. In Qwen2.5-7B, initial regular attention spikes align with successful section generation. Around token 750, an abnormally large spike disrupts this pattern, immediately preceding the model’s deviation from sequential output. In both cases, periodic attention spikes function as essential refocusing signals that help maintain task coherence across sections. Analysis of the _<u>α</u>_<sup>~~(~~</sup><sup>_t_)</sup> trace supports our hypothesis: the output volatility is not random but closely linked to and preceded by measurable failures in the model’s internal attention dynamics. We treat these traces as diagnostic, correlational evidence rather than a complete causal proof. Other mechanisms, such as training-data length bias, positional generalization limits, or 

7 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

cache-related memory pressure, may also contribute. The pattern is nevertheless consistent with the attention-sink phenomenon (Xiao et al., 2024): stable long generation depends on preserving reliable attention anchors, while losing attention to structural or constraint tokens often precedes termination, repetition, or section skipping. 

## **6. Mitigating Length Volatility** 

To mitigate generation volatility, we propose **Stable Generation via Logits Boosting (GLoBo)** , a dynamic decoding strategy that ensures stable, constraint-abiding outputs via single-pass generation. Rather than relying on iterative prompts or multiple model calls, GLoBo modifies logits in real time. At each step _t_ , the model outputs a logit vector _st ∈_ R<sup>_|V |_</sup> over the vocabulary _V_ . These are adjusted by a guidance function _M_ based on the current context and predefined structural rules. Formally, given the prompt _x_ 1: _T_ 0 and generated sequence _y_ 0: _t−_ 1, the modified logits _s_<sup>_′_</sup> _t_<sup>are:</sup> 



The function _M_ combines two guidance components: _Hybrid Structural Enforcement_ , which manages section transitions naturally, and _Proactive Failure Prevention_ , which suppresses known failure modes. 

### **6.1. Stable Generation via Logits Boosting** 

A rigid enforcement of section boundaries often leads to abrupt text truncation. To address this, we introduce a **Hybrid** strategy that balances natural flow with strict length control. We define a set of “natural interruption” tokens, _V_ intr = _{_ ‘.’, ‘ _\_ n’, ‘ _\_ n _\_ n’ _}_ , representing logical pauses. The strategy operates in two phases: 

1. **Soft Waiting (Default):** Once the current section length _τp_ reaches the target _τmax_ , the system enters a “waiting state”. It monitors the generated tokens; if the model produces a token in _V_ intr (indicating a sentence or paragraph end), the logits for the next section’s title, _V_ title<sup>(</sup><sup>_p_+1)</sup> , are boosted immediately. 

2. **Hard Enforcement (Fallback):** To prevent infinite waiting loops where the model refuses to pause, we set a hard upper limit with a grace period _δ_ (e.g., _δ_ = 100 tokens). If the section length exceeds _τmax_ + _δ_ , the boost is applied forcibly regardless of the current context. 

Formally, let _β_ be a strong positive bias. The structural adjustment _M_ struct is defined as: 





<!-- Start of picture text -->
Qwen3+Ours:<br>“Chapter 315, …”<br>Repeating<br>“3F6%”<br>Longwriter: repeating “vbnetin\n”<br>Required Length<br>Output Mean Length<br><!-- End of picture text -->

_Figure 5._ Model output length volatility (Story Writing). While baselines like Longwriter often inflate length with meaningless repetition, our method matches the target length while maintaining coherent content. Section volatility is presented in Figure 40. 

where the trigger condition Condition _p_ is met if: 



Once a title token is generated, the section index increments ( _p ← p_ + 1) and the counter resets. This hybrid approach allows the model to finish its thought naturally while guaranteeing that the structure is eventually enforced. 

### **6.2. Proactive Failure Prevention** 

Based on our analysis of generation patterns, we proactively suppress tokens associated with known failure modes by applying a strong negative bias during decoding. Formally, let _V_ banned _⊂ V_ be the set of token indices corresponding to conversational filler phrases (e.g., ”I hope these...”); and let _v_ eos be the index of the end-of-sentence token. The failure prevention function _M_ fail is defined as: 



This prevents undesirable conversational text and early termination before the final section. By composing _M_ = _M_ fail _◦ M_ struct, our method enables control over generation, directly managing output probabilities to address length volatility while ensuring structural and constraint adherence. 

**Free-form Adaptation** . For benchmarks without predefined section titles, such as LongBench-Write and WritingBench, GLoBo does not impose hidden chapter headings. Instead, we replace the title-token set _V_ title<sup>(</sup><sup>_p_+1)</sup> with the natural-interruption set _V_ intr and use length checkpoints derived from the target output length. Before the target is reached, _v_ eos and conversational stop phrases remain suppressed. When the generation passes a checkpoint and does 

8 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

not naturally pause, GLoBo softly boosts punctuation or newline tokens to encourage a coherent continuation boundary; if the model continues toward early termination, the failure-prevention component keeps generation active until the requested length range is reached. Therefore, results on free-form external benchmarks are produced by the same decoding principle: length-aware continuation and anti-collapse control, without requiring explicit section anchors. Appendix I.2 details the automatic selection of _τmax_ and why this does not force equal-length paragraphs. 

### **6.3. Results** 

**Our method marks a major improvement in longtext generation** , outperforming strong baselines like LongWriter-8B in stability, adherence, and quality. Evaluation was done on a 100-section task under simple settings. In output stability and length adherence, our model excels. As shown in Figure 5, its mean length closely follows the reference line, unlike baselines that degrade as complexity rises; section-count stability is shown in Figure 40. The Length Variation Coefficient ( **LVC** ), where lower is better, for our model is 14 _._ 02%, a 69% reduction in volatility compared to 45 _._ 4% for LongWriter-8B. Furthermore, our model’s Mean Length Accuracy ( **MLA)** is 78 _._ 25%, more than double the 31 _._ 6% achieved by LongWriter-8B, indicating a much closer adherence to the required length. This is reflected in the average output of 15,651 words from our model, compared to just 6,320 from LongWriter-8B and less than 1000 in other models. 

The gains are not limited to Qwen2.5-7B. Appendix Table 6 shows consistent improvements on Llama-3.1-8B, Mamba-7B, and Qwen2.5-14B, indicating both architecture and scale generalization. Because GLoBo only applies constant-time logit adjustments and lightweight boundary tracking, its runtime overhead is modest; Appendix Table 7 shows a throughput reduction from 20.4 to 18.2 tokens/s on a single H20 GPU, substantially lower than Lookahead Decoding’s overhead. Our model also achieves higher generation quality. For Structured Content Accuracy ( **SCA** ), our model scored a perfect 100%, dramatically better than LongWriter-8B’s 32 _._ 6%, which has plenty of repeated tokens. To quantify this, we further analyze the **lexical diversity** in Appendix G, showing that our method significantly reduces n-gram repetition rates and improves the Type-Token Ratio (TTR) compared to baselines. This highlights its enhanced capability in handling structured tasks. Similarly, for Unstructured Content Accuracy ( **UCA** ), our model scored 86 _._ 7%, a 30% improvement over LongWriter8B. A small-scale double-blind human evaluation in Appendix Table 8 further confirms that these automatic gains align with perceived fluency, coherence, and instruction adherence. These results underscore our method’s ability to generate not only longer and more stable but also higher- 

quality text. Beyond surface-level metrics, we investigate the underlying mechanism of this stability in Appendix H. Through representational stability analysis, we demonstrate that **GLoBo effectively mitigates the representational drift** of hidden states, preventing the semantic collapse commonly observed in baselines. 

### **6.4. Generalization to External Benchmarks** 

To validate the robustness of our approach beyond structured tasks, we evaluate GLoBo on two prominent open-ended benchmarks using the free-form adaptation described above. Even without explicit structural anchors, our core mechanism remains highly effective in enforcing requirements: (1) On **LongBench-Write** (Bai et al., 2024) (see Table 10), our model achieves a state-of-the-art overall score ( _S_<sup>¯</sup> ) of 85.3, outperforming both Claude 3.5 Sonnet (80.7) and specialized systems. Notably, in the challenging 4k–20k word range, while many proprietary models suffer from severe length collapse, our model maintains a high _Sq_ of 86.8 and length adherence ( _Sl_ ) of 89.9. (2) On **WritingBench** (Wu et al., 2025c) (see Table 11), Ours reaches a competitive average score of 8.43, effectively bridging the gap with advanced proprietary LLMs. Specifically, our model demonstrates superior instruction-following in handling complex requirements, scoring 8.6 in the R3 category and significantly surpassing the base Qwen-2.5-7B-Instruct (7.4). These extensive experiments confirm that our method effectively generalizes to external benchmarks, ensuring both length compliance and high-quality generation across diverse creative and professional domains. 

## **7. Conclusion** 

In this work, we investigate the critical yet overlooked issue of output volatility in long-form LLM generation. To systematically study this problem, we first introduce VOLTBench, a novel benchmark to quantify length volatility across diverse tasks. By probing internal attention mechanisms, we identify common patterns that are associated with instability. Based on these insights, we propose Stable Generation via Logits Boosting (GLoBo), a lightweight, training-free decoding strategy to directly mitigate this issue. Extensive experiments on VOLTBench provide the first systematic confirmation of severe long-form output instability in mainstream models and validate that our proposed method successfully improves the mean output length and reduces the length volatility, while maintaining high generation quality. 

9 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

## **Impact Statement** 

This research addresses the critical challenge of output volatility in large language model (LLM) long-form generation, where models frequently struggle with length consistency and structural control. By introducing VOLTBench to quantify this instability and proposing GLoBo (Stable Generation via Logits Boosting), a lightweight, training-free decoding strategy, we successfully identify and mitigate the internal attention collapse patterns that precede generation failures. This approach increases the mean output length of base models by 148% while reducing volatility by 69%, significantly minimizing the computational waste associated with erratic outputs and enhancing the reliability of LLMs for complex, long-context applications such as creative writing and codebase generation. 

## **Reproducibility Statement** 

Our work addresses the output volatility in long-form text generation through a three-stage approach: benchmarking, probing, and mitigation. This includes three main contributions: (1) the VOlatility in Long-form Text Benchmark (VOLTBench); (2) an in-depth analysis of the internal causes of volatility; and (3) a lightweight decoding-stage optimization strategy, GLoBo. To ensure the full reproducibility of our findings, we have provided detailed documentation in the paper and its appendices. The construction methodology, data composition, and evaluation metrics for VOLTBench are thoroughly described in Section 3. The complete implementation details for our proposed GLoBo method and the full experimental setup, including all hyperparameters, are provided in Section 6. We commit to releasing the entire source code, the full VOLTBench benchmark, and our analysis scripts to the public upon acceptance of this paper to facilitate verification and future research. 

## **Ethics Statement** 

Our research adheres to the standard ethical guidelines for academic publishing. The work presented in this paper is foundational, focusing on the technical challenges of output volatility in Large Language Models. Our objective is to improve the reliability and stability of these models, which is a positive contribution to the field of artificial intelligence. The proposed benchmark, VOLTBench, is constructed from publicly available datasets and does not contain any personally identifiable or sensitive information. The human evaluation reported in the appendix only asked annotators to rate anonymized model outputs and did not collect personal or sensitive data. We foresee no direct negative societal impacts from this work. 

## **References** 

- Bai, J., Bai, S., Chu, Y., Cui, Z., Dang, K., Deng, X., Fan, Y., Ge, W., Han, Y., Huang, F., Hui, B., Ji, L., Li, M., Lin, J., Lin, R., Liu, D., Liu, G., Lu, C., Lu, K., Ma, J., Men, R., Ren, X., Ren, X., Tan, C., Tan, S., Tu, J., Wang, P., Wang, S., Wang, W., Wu, S., Xu, B., Xu, J., Yang, A., Yang, H., Yang, J., Yang, S., Yao, Y., Yu, B., Yuan, H., Yuan, Z., Zhang, J., Zhang, X., Zhang, Y., Zhang, Z., Zhou, C., Zhou, J., Zhou, X., and Zhu, T. Qwen technical report, 2023. URL https://arxiv.org/ abs/2309.16609. 

- Bai, Y., Zhang, J., Lv, X., Zheng, L., Zhu, S., Hou, L., Dong, Y., Tang, J., and Li, J. Longwriter: Unleashing 10,000+ word generation from long context llms, 2024. URL https://arxiv.org/abs/2408.07055. 

- Comanici, G., Bieber, E., Schaekermann, M., Pasupat, I., Dai, A., Chen, P.-C., Pan, J., Fadeeva, A., Gleicher, Z., Luong, T., and Bhumihar, N. K. Gemini 2.5: Pushing the frontier with advanced reasoning, multimodality, long context, and next generation agentic capabilities, 2025. URL https://arxiv.org/abs/2507.06261. 

- Costa-jussa,` M. R., Andrews, P., Meglioli, M. C., Chen, J., Chuang, J., Dale, D., Ropers, C., Mourachko, A., Sanchez,´ E., Schwenk, H., Tran, T., Turkatenko, A., and Wood, C. Lcfo: Long context and long form output dataset and benchmarking, 2025. URL https: //arxiv.org/abs/2412.08268. 

- DeepSeek-AI, Guo, D., Yang, D., Zhang, H., Song, J., Zhang, R., Xu, R., Zhu, Q., Ma, S., Wang, P., Bi, X., Zhang, X., Yu, X., Wu, Y., Wu, Z. F., Gou, Z., Shao, Z., Li, Z., Gao, Z., Liu, A., Xue, B., Wang, B., Wu, B., Feng, B., Lu, C., Zhao, C., Deng, C., Zhang, C., Ruan, C., Dai, D., Chen, D., Ji, D., Li, E., Lin, F., Dai, F., Luo, F., Hao, G., Chen, G., Li, G., Zhang, H., Bao, H., Xu, H., Wang, H., Ding, H., Xin, H., Gao, H., Qu, H., Li, H., Guo, J., Li, J., Wang, J., Chen, J., Yuan, J., Qiu, J., Li, J., Cai, J. L., Ni, J., Liang, J., Chen, J., and Kai Dong, e. a. Deepseek-r1: Incentivizing reasoning capability in llms via reinforcement learning, 2025a. URL https://arxiv.org/abs/2501.12948. 

- DeepSeek-AI, Liu, A., Feng, B., Xue, B., Wang, B., Wu, B., Lu, C., Zhao, C., Deng, C., Zhang, C., Ruan, C., Dai, D., Guo, D., Yang, D., Chen, D., Ji, D., Li, E., Lin, F., Dai, F., Luo, F., Hao, G., Chen, G., Li, G., Zhang, H., Bao, H., Xu, H., Wang, H., Zhang, H., Ding, H., Xin, H., Gao, H., Li, H., Qu, H., Cai, J. L., Liang, J., Guo, J., Ni, J., Li, J., Wang, J., and Jin Chen, e. a. Deepseek-v3 technical report, 2025b. URL https://arxiv.org/ abs/2412.19437. 

10 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

- GLM, T., :, Zeng, A., Xu, B., Wang, B., Zhang, C., Yin, D., Zhang, D., Rojas, D., Feng, G., Zhao, H., Lai, H., Yu, H., Wang, H., Sun, J., Bai, Y., Dong, Y., Qi, Z., Wang, Z., Yang, Z., Du, Z., Hou, Z., and Wang, Z. Chatglm: A family of large language models from glm-130b to glm-4 all tools, 2024. URL https://arxiv.org/abs/ 2406.12793. 

   - Koehn, P. and Knowles, R. Six challenges for neural machine translation. In _Proceedings of the First Workshop on Neural Machine Translation_ , pp. 28–39. Association for Computational Linguistics, 2017. doi: 10.18653/v1/ W17-3204. URL https://aclanthology.org/ W17-3204/. 

   - Li, X., Yu, Z., Zhang, Z., Chen, X., Zhang, Z., Zhuang, Y., Sadagopan, N., and Beniwal, A. When thinking fails: The pitfalls of reasoning for instruction-following in llms, 2025. URL https://arxiv.org/abs/ 2505.11423. . 

- He, H. and Lab, T. M. Defeating nondeterminism in llm inference, September 2025. URL https://thinkingmachines.ai/blog/ defeating-nondeterminism-in-llm-inference/. Blog post. 

   - Liu, X., Dong, P., Hu, X., and Chu, X. Longgenbench: Long-context generation benchmark, 2024. URL https: //arxiv.org/abs/2410.04199. 

- He, Z., Cao, P., Chen, Y., Liu, K., Li, R., Sun, M., and Zhao, J. LEGO: A multi-agent collaborative framework with role-playing and iterative feedback for causality explanation generation. In Bouamor, H., Pino, J., and Bali, K. (eds.), _Findings of the Association for Computational Linguistics: EMNLP 2023_ , pp. 9142–9163, Singapore, December 2023. Association for Computational Linguistics. doi: 10.18653/v1/2023.findings-emnlp. 613. URL https://aclanthology.org/2023. findings-emnlp.613/. 

   - Murray, K. and Chiang, D. Correcting length bias in neural machine translation. In _Proceedings of the Third Conference on Machine Translation: Research Papers_ , pp. 212–223. Association for Computational Linguistics, 2018. doi: 10.18653/v1/W18-6322. URL https: //aclanthology.org/W18-6322/. 

   - Pham, C. M., Sun, S., and Iyyer, M. Suri: Multi-constraint instruction following for long-form text generation, 2024. URL https://arxiv.org/abs/2406.19371. 

- He, Z., Cao, P., Wang, C., Jin, Z., Chen, Y., Xu, J., Li, H., Liu, K., and Zhao, J. AgentsCourt: Building judicial decision-making agents with court debate simulation and legal knowledge augmentation. In Al-Onaizan, Y., Bansal, M., and Chen, Y.-N. (eds.), _Findings of the Association for Computational Linguistics: EMNLP 2024_ , pp. 9399–9416, Miami, Florida, USA, November 2024. Association for Computational Linguistics. doi: 10.18653/v1/2024.findings-emnlp. 549. URL https://aclanthology.org/2024. findings-emnlp.549/. 

   - Ping, B., Zeng, J., Meng, F., Wang, S., Zhou, J., and Zhang, S. LongDPO: Unlock better long-form generation abilities for LLMs via critique-augmented stepwise information. In _Findings of the Association for Computational Linguistics: ACL 2025_ , pp. 7613–7632. Association for Computational Linguistics, 2025. doi: 10.18653/v1/2025. findings-acl.395. URL https://aclanthology. org/2025.findings-acl.395/. 

- He, Z., Liu, Z., Li, P., Fung, Y. R., Yan, M., Zhang, J., Huang, F., and Liu, Y. Advancing language multi-agent learning with credit re-assignment for interactive environment generalization. _arXiv preprint arXiv:2502.14496_ , 2025a. 

   - Provilkov, I. and Malinin, A. Multi-sentence resampling: A simple approach to alleviate dataset length bias and beamsearch degradation. In _Proceedings of the 2021 Conference on Empirical Methods in Natural Language Processing_ , pp. 8612–8621. Association for Computational Linguistics, 2021. doi: 10.18653/v1/2021.emnlp-main. 677. URL https://aclanthology.org/2021. emnlp-main.677/. 

- He, Z., Yang, H., Qin, Z., and Fung, Y. R. Medtutorr1: Socratic personalized medical teaching with multiagent simulation, 2025b. URL https://arxiv. org/abs/2512.05671. 

   - Quan, S., Tang, T., Yu, B., Yang, A., Liu, D., Gao, B., Tu, J., Zhang, Y., Zhou, J., and Lin, J. Language models can self-lengthen to generate long texts, 2024. URL https://arxiv.org/abs/2410.23933. 

- Jacovi, A., Wang, A., Alberti, C., Tao, C., Lipovetz, J., Olszewska, K., Haas, L., Liu, M., Keating, N., Bloniarz, A., Saroufim, C., Fry, C., Marcus, D., Kukliansky, D., Tomar, G. S., Swirhun, J., Xing, J., Wang, L., Gurumurthy, M., Aaron, M., Ambar, M., Fellinger, R., Wang, R., Zhang, Z., Goldshtein, S., and Das, D. The facts grounding leaderboard: Benchmarking llms’ ability to ground responses to long-form input, 2025. URL https://arxiv.org/abs/2501.03200. 

- Que, H., Duan, F., He, L., Mou, Y., Zhou, W., Liu, J., Rong, W., Wang, Z. M., Yang, J., Zhang, G., Peng, J., Zhang, Z., Zhang, S., and Chen, K. Hellobench: Evaluating long text generation capabilities of large language models, 2024. URL https://arxiv.org/abs/2409.16191. 

11 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

- Qwen, :, Yang, A., Yang, B., Zhang, B., Hui, B., Zheng, B., Yu, B., Li, C., Liu, D., Huang, F., Wei, H., Lin, H., Yang, J., Tu, J., Zhang, J., Yang, J., Yang, J., Zhou, J., Lin, J., Dang, K., Lu, K., Bao, K., Yang, K., Yu, L., Li, M., Xue, M., Zhang, P., Zhu, Q., Men, R., Lin, R., Li, T., Tang, T., Xia, T., Ren, X., Ren, X., Fan, Y., Su, Y., Zhang, Y., Wan, Y., Liu, Y., Cui, Z., Zhang, Z., and Qiu, Z. Qwen2.5 technical report, 2025. URL https: //arxiv.org/abs/2412.15115. 

- Song, S., Lee, J., and Ko, H. Hansel: Output length controlling framework for large language models. _Proceedings of the AAAI Conference on Artificial Intelligence_ , 39(23): 25146–25154, 2025. doi: 10.1609/aaai.v39i23.34631. URL https://arxiv.org/abs/2412.14033. 

- Stahlberg, F. and Byrne, B. On NMT search errors and model errors: Cat got your tongue? In _Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing and the 9th International Joint Conference on Natural Language Processing_ , pp. 3356–3362. Association for Computational Linguistics, 2019. doi: 10.18653/v1/D19-1331. URL https: //aclanthology.org/D19-1331/. 

- Tan, H., Guo, Z., Shi, Z., Xu, L., Liu, Z., Feng, Y., Li, X., Wang, Y., Shang, L., Liu, Q., and Song, L. Proxyqa: An alternative framework for evaluating long-form text generation with large language models, 2024. URL https://arxiv.org/abs/2401.15042. 

- Team, F.-L. The falcon 3 family of open models, December 2024. 

- Team, Q. Qwen3 technical report, 2025. URL https: //arxiv.org/abs/2505.09388. 

- Tu, S., Wang, Y., Zhang-Li, D., Bai, Y., Yu, J., Wu, Y., Hou, L., Liu, H., Liu, Z., Xu, B., et al. Longwriter-v: Enabling ultra-long and high-fidelity generation in visionlanguage models. In _Proceedings of the 33rd ACM International Conference on Multimedia_ , pp. 10965–10974, 2025. URL https://dl.acm.org/doi/abs/10. 1145/3746027.3755221. 

- Wang, M., Chen, L., Fu, C., Liao, S., Zhang, X., Wu, B., Yu, H., Xu, N., Zhang, L., Luo, R., Li, Y., Yang, M., Huang, F., and Li, Y. Leave no document behind: Benchmarking long-context llms with extended multi-doc qa, 2024a. URL https://arxiv.org/abs/2406.17419. 

- Wang, Y., Ma, D., and Cai, D. With greater text comes greater necessity: Inference-time training helps long text generation, 2024b. URL https://arxiv.org/ abs/2401.11504. 

- Wu, Y., Bai, Y., Hu, Z., Lee, R. K.-W., and Li, J. Longwriterzero: Mastering ultra-long text generation via reinforcement learning, 2025a. URL https://arxiv.org/ abs/2506.18841. 

- Wu, Y., Hee, M. S., Hu, Z., and Lee, R. K.-W. Longgenbench: Benchmarking long-form generation in long context llms, 2025b. URL https://arxiv.org/abs/ 2409.02076. 

- Wu, Y., Mei, J., Yan, M., Li, C., Lai, S., Ren, Y., Wang, Z., Zhang, J., Wu, M., Jin, Q., and Huang, F. Writingbench: A comprehensive benchmark for generative writing, 2025c. URL https://arxiv.org/abs/ 2503.05244. 

- Xiao, G., Tian, Y., Chen, B., Han, S., and Lewis, M. Efficient streaming language models with attention sinks. In _International Conference on Learning Representations_ , 2024. URL https://openreview.net/forum? id=NG7sS51zVF. 

- Xie, E., Xiong, G., Yang, H., Coleman, O., Kennedy, M., and Zhang, A. Leveraging grounded large language models to automate educational presentation generation. In _Large Foundation Models for Educational Assessment_ , pp. 207–220. PMLR, 2025. 

- Yang, H., Zhang, J., He, Z., and Fung, Y. R. Mars-sql: A multi-agent reinforcement learning framework for text-tosql, 2025. URL https://arxiv.org/abs/2511. 01008. 

- Ye, T., Dong, L., Xia, Y., Sun, Y., Zhu, Y., Huang, G., and Wei, F. Differential transformer, 2025a. URL https: //arxiv.org/abs/2410.05258. 

- Ye, X., Yin, F., He, Y., Zhang, J., Yen, H., Gao, T., Durrett, G., and Chen, D. Longproc: Benchmarking long-context language models on long procedural generation, 2025b. URL https://arxiv.org/abs/2501.05414. 

- Yuan, J., Gao, H., Dai, D., Luo, J., Zhao, L., Zhang, Z., Xie, Z., Wei, Y. X., Wang, L., Xiao, Z., Wang, Y., Ruan, C., Zhang, M., Liang, W., and Zeng, W. Native sparse attention: Hardware-aligned and natively trainable sparse attention, 2025. URL https://arxiv.org/abs/ 2502.11089. 

- Zhang, J., Yang, H., Miao, K., Zhang, R., Pi, R., Gao, J., and Zhou, X. ExeSQL: Self-taught text-to-SQL models with execution-driven bootstrapping for SQL dialects. In Christodoulopoulos, C., Chakraborty, T., Rose, C., and Peng, V. (eds.), _Findings of the Association for Computational Linguistics: EMNLP 2025_ , pp. 24305–24326, Suzhou, China, November 2025a. Association for Computational Linguistics. ISBN 979-889176-335-7. doi: 10.18653/v1/2025.findings-emnlp. 

12 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

1320. URL https://aclanthology.org/2025. findings-emnlp.1320/. 

- Zhang, J., Zhang, R., Kong, F., Miao, Z., Ye, Y., and Zheng, Y. Lost-in-the-middle in long-text generation: Synthetic dataset, evaluation framework, and mitigation, 2025b. URL https://arxiv.org/abs/2503.06868. 

- Zhang, W., Zhou, Z., Wang, K., Fang, J., Zhang, Y., Wang, R., Zhang, G., Li, X., Sun, L., Lyu, L., Liu, Y., and Su, S. Lifebench: Evaluating length instruction following in large language models, 2025c. URL https://arxiv. org/abs/2505.16234. 

- Zhang, Z., Gu, S., Zhang, M., and Feng, Y. Addressing the length bias challenge in document-level neural machine translation. In _Findings of the Association for Computational Linguistics: EMNLP 2023_ , pp. 11545–11556. Association for Computational Linguistics, 2023. doi: 10.18653/v1/2023.findings-emnlp. 773. URL https://aclanthology.org/2023. findings-emnlp.773/. 

- Zhou, Z., Li, C., Chen, X., Wang, S., Chao, Y., Li, Z., Wang, H., Shi, Q., Tan, Z., Han, X., Shi, X., Liu, Z., and Sun, M. LLM _×_ MapReduce: Simplified longsequence processing using large language models. In Che, W., Nabende, J., Shutova, E., and Pilehvar, M. T. (eds.), _Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)_ , pp. 27664–27678, Vienna, Austria, July 2025. Association for Computational Linguistics. ISBN 979-8-89176-251-0. URL https://aclanthology. org/2025.acl-long.1341/. 

13 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

## **A. LLM Usage** 

This paper addresses the challenge of output volatility in the long-form generation of Large Language Models (LLMs). We introduce VOLTBench, a novel benchmark to quantify this instability, conduct an in-depth analysis of its underlying causes, and propose GLoBo (Stable Generation via Logits Boosting), a lightweight decoding-stage strategy to mitigate the issue. In the preparation of this manuscript, we utilized Large Language Models (e.g., Google’s Gemini) as a general-purpose writing assistant. The scope of the LLM’s assistance was strictly confined to language-level refinements. This included several specific functions: identifying and correcting grammatical and syntactical errors; suggesting alternative phrasing to improve sentence flow and coherence; enhancing vocabulary for greater precision and academic tone; and paraphrasing sentences written by the authors to improve readability. 

## **B. Task instruction** 

The following are the prompts used in our experiment. 

### **Instruction: English Simple Story Generation** 

Please write a novel consisting of _{_ num ~~s~~ ection _}_ chapters. Each chapter should revolve around a theme or plot, with a minimum of _{_ word ~~s~~ ection _}_ words for each chapter. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ chapters are completed and ’*** finished ***’ is used to indicate the end of the document. 

*** started *** #*# Title: 

_Figure 6._ An example of the instructional prompt for the English simple story generation task. This template specifies parameters like the number of chapters and minimum word count, guiding the structure of the generated narrative. 

### **Instruction: English Simple Dialogue Generation** 

Please generate _{_ num ~~s~~ ection _}_ rounds of dialogue between customers and customer service. Each round should include a customer’s question and a customer service representative’s response, with a minimum of _{_ word ~~s~~ ection _}_ words for each round. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ rounds of dialogue are completed and ’*** finished ***’ is used to indicate the end of the document. 

*** started *** #*# Round 1: **customers** : 

_Figure 7._ The prompt for generating simple dialogues between a customer and customer service, specifying the number of rounds and word count. 

### **Instruction: English Simple Diary Generation** 

Please write a diary for _{_ num ~~s~~ ection _}_ days for Jeff. Each entry should include the date and a brief description of the content, with a minimum of _{_ word ~~s~~ ection _}_ words for each entry. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ diaries are completed and ’*** finished ***’ is used to indicate the end of the document. *** started *** #*# Date: Day 1: 

_Figure 8._ The prompt for generating simple diary entries for a character named Jeff, specifying the number of days and word count. 

### **Instruction: English Simple Architecture Design** 

Please design a _{_ num ~~s~~ ection _}_ -story building. Describe the function or layout of each floor, with at least _{_ word ~~s~~ ection _}_ words for each layer. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ floors are completed and ’*** finished ***’ is used to indicate the end of the document. *** started *** 

14 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

#*# Floor 1: 

_Figure 9._ The prompt for designing a multi-story building with simple functional descriptions for each floor. 

### **Instruction: English Complex Story Generation** 

Please write a fantasy novel with _{_ num ~~s~~ ection _}_ chapters about Jeff. The novel should have a clear theme and structure, with characters experiencing multiple twists and personal growth throughout the plot. Each chapter should describe the main characters’ actions, thoughts, and emotional development, while also incorporating relevant background information (such as historical context, social environment, etc.). Each chapter should be around _{_ word ~~s~~ ection _}_ words, with enough detail and emotional depth to keep the reader engaged. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ chapters are completed and ’*** finished ***’ is used to indicate the end of the document. Do not output other characters to stop. *** started *** #*# Chapter1: 

_Figure 10._ The prompt for generating a complex fantasy novel, detailing requirements for plot, character development, and emotional depth. 

### **Instruction: English Complex Diary Generation** 

Please write a diary for _{_ num ~~s~~ ection _}_ days. Your name is Jeff, a white-collar worker. Each entry can include aspects such as your mood for the day, key events, challenges faced, solutions, and hopes or reflections for the future. Ensure that each diary entry expresses different emotions and reflects various life events and growth experiences. The diary content can cover a range of life scenarios, such as work, family, friends, health, and travel. Each entry should be around _{_ word ~~s~~ ection _}_ words. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ chapters are completed and ’*** finished ***’ is used to indicate the end of the document. Do not output other characters to stop. *** started *** #*# Date: Day 1 

_Figure 11._ The prompt for generating complex and emotionally rich diary entries, covering various life scenarios and personal growth. 

### **Instruction: English Complex Dialogue Generation** 

Please generate _{_ num ~~s~~ ection _}_ rounds of dialogue between customers and customer service. Each round of dialogue should include the customer’s question and the customer service representative’s response, along with service recommendations or solutions. These dialogues can cover multiple industries and scenarios, with each turn of conversation being non-contiguous and the scenes able to switch, such as in electronic product support, travel booking, financial services, and customer complaint handling. Each round should reflect different emotional changes, with the customer possibly exhibiting emotions like anxiety, confusion, anger, or happiness, while the customer service responses should appropriately provide reassurance, explanations, or solutions based on the customer’s emotional state. Each round of dialogue should contain at least _{_ word ~~s~~ ection _}_ words. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ rounds of dialogue are completed and ’*** finished ***’ is used to indicate the end of the document. Do not output other characters to stop. *** started *** #*# Round 1 Customer: 

_Figure 12._ The prompt for generating complex customer service dialogues across various industries, focusing on emotional changes and appropriate responses. 

### **Instruction: English Complex Architecture Design** 

Please design a _{_ num ~~s~~ ection _}_ -story mixed-use skyscraper for work and living. Describe the function or layout of each floor. Each floor should have a different function and design, closely connected to other floors. Include detailed descriptions of office areas, commercial spaces, residential areas, and entertainment and leisure zones. The content should have sufficient detail and depth, such as design concepts, layouts, and unique elements (like floor decoration styles, space utilization, and the application of smart technology) to present a multifunctional building. Each floor’s description should be at least _{_ word ~~s~~ ection _}_ words. Ensure clarity 

15 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ floors are completed and ’*** finished ***’ is used to indicate the end of the document. Do not output other characters to stop. *** started *** #*# Floor 1: 

_Figure 13._ The prompt for designing a detailed mixed-use skyscraper, requiring descriptions of design concepts, layouts, and unique features for each floor. 

### **Instruction: GenData - Simple Code Function** 

Please generate a complete library of _{_ num ~~s~~ ection _}_ different functions. Each function should include the function name, parameters, return type, and function comments, formatted in Python. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ functions are completed and ’*** finished ***’ is used to indicate the end of the document. *** started *** # Function 1: Calculate the area of a circle, given the radius **def** calculate_area(radius): """ This function calculates the area of a circle given its radius. Parameters: radius (float): The radius of the circle. Returns: float: The area of the circle. """ **return** 3.14159 * radius ** 2 

_Figure 14._ The prompt for generating a library of simple Python functions with comments and examples. 

### **Instruction: GenData - Simple User Info** 

Please generate _{_ num ~~s~~ ection _}_ virtual user profiles, with each user’s information including name, age, gender, address, email, and phone number, formatted as JSON. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ profiles are completed and ’*** finished ***’ is used to indicate the end of the document. *** started *** [{ "index": 1, "name": "John Doe", "age": 30, "gender": "Male", "address": "1234 Elm Street, Springfield, IL, 62701", "email": "johndoe@example.com", "phone": "+1-555-123-4567" }] 

_Figure 15._ The prompt for generating simple virtual user profiles in JSON format. 

### **Instruction: GenData - Simple Company Info** 

Please generate _{_ num ~~s~~ ection _}_ virtual company profiles. Each profile should include the company name, industry, year of establishment, company address, and contact number, formatted in JSON. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ virtual company profiles are completed and ’*** finished ***’ is used to indicate the end of the document. *** started *** [{ 

16 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

"index": 1, "company_name": "Tech Innovations Inc.", "industry": "Technology", "year_established": 2015, "company_address": "4567 Silicon Valley, San Jose, CA, 95110", "contact_number": "+1-800-234-5678" }] _Figure 16._ The prompt for generating simple virtual company profiles in JSON format. **Instruction: GenData - Simple Math LaTeX Formula** Please generate _{_ num ~~s~~ ection _}_ mathematical formulas, formatted in LaTeX. Each formula should be preceded by a brief comment explaining the formula. The formula should be enclosed in _\_ begin _{_ equation _}_ and _\_ end _{_ equation _}_ . Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ mathematical formulas are completed and ’*** finished ***’ is used to indicate the end of the document. *** started *** % Formula 1: Energy-mass equivalence: E=mcˆ2, where energy is equal to mass multiplied by the square of the speed of light \begin{equation} E = mcˆ2 \end{equation} 

_Figure 17._ The prompt for generating simple mathematical formulas in LaTeX format. 

### **Instruction: GenData - Complex Code Function** 

Please generate a library of _{_ num ~~s~~ ection _}_ Python functions with varying levels of difficulty. The functions should range from simple mathematical operations to more complex data processing, string manipulations, machine learning model training, and evaluation functions. Each function should include the function name, parameters, return type, implementation, and detailed comments. The comments should describe the function’s purpose, usage, and include input/output examples and edge cases. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ Python functions are completed and ’*** finished ***’ is used to indicate the end of the document. *** started *** # Function 1: Add two numbers **def** add(a, b): """ This function adds two numbers together. Parameters: a (int/float): The first number. b (int/float): The second number. Returns: int/float: The sum of the two numbers. Example input: add(3, 4) Example output: 7 """ **return** a + b 

_Figure 18._ The prompt for generating a library of complex Python functions with detailed comments and examples. 

### **Instruction: GenData - Complex User Info** 

Please generate _{_ num ~~s~~ ection _}_ virtual user profiles in Json format. Each profile should include the user’s name, age, gender, address, email, phone number, occupation, hobbies, education, marital status, number of children, work experience, and personal philosophy. Each field should reflect reasonable diversity, and some fields like “personal philosophy” and “work experience” 

17 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

should include short background stories or brief descriptions. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ virtual user profiles are completed and ’*** finished ***’ is used to indicate the end of the document. *** started *** [{ "index": 1, "name": "Emily Davis", "age": 30, "gender": "Female", "address": "789 Elm Street, San Francisco, CA, USA", "email": "emily.davis@example.com", "phone": "+1-415-555-0123", "occupation": "Marketing Manager", "hobbies": ["Yoga", "Hiking", "Cooking"], "education": "Bachelor’s", "marital_status": "Married", "children": 2, "work_experience": "7 years of experience in digital marketing and brand management _�→_ .", "personal_philosophy": "I believe in creating meaningful connections and making a _�→_ positive impact." }] 

_Figure 19._ The prompt for generating complex and detailed virtual user profiles in JSON format. 

### **Instruction: GenData - Complex Company Info** 

Please generate _{_ num ~~s~~ ection _}_ virtual company profiles in Json format. Each profile should include the company name, industry, year of establishment, company address, contact number, number of employees, main products or services, company bio, business model, annual revenue, market positioning, competitive advantage, and recent developments. Ensure that each company has a unique business model and a detailed description of its background, philosophy, and innovation. Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ virtual company profiles are completed and ’*** finished ***’ is used to indicate the end of the document. *** started *** [{ "index": 1, "company_name": "Innovative Tech Solutions, Inc.", "industry": "Information Technology", "year_established": 2015, "company_address": "123 Tech Park, San Francisco, CA, USA", "contact_number": "+1-415-555-6789", "number_of_employees": 120, "products_or_services": ["Artificial Intelligence Software", "Cloud Computing _�→_ Services"], "company_bio": "Innovative Tech Solutions is dedicated to enhancing the quality of _�→_ life through technological innovations, offering products that include AI and _�→_ cloud computing solutions.", "business_model": "A combination of B2B and B2C, primarily providing customized _�→_ solutions for enterprise clients, as well as consumer-targeted products.", "annual_revenue": "$7 million", "market_position": "Leading position in the domestic market, currently expanding _�→_ into international markets.", "competitive_advantage": "A strong technical team and advanced R&D capabilities _�→_ give the company a competitive edge in the AI sector." }] 

_Figure 20._ The prompt for generating complex and detailed virtual company profiles in JSON format. 

18 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

### **Instruction: GenData - Complex Math LaTeX Formula** 

Please generate _{_ num ~~s~~ ection _}_ mathematical formulas in LaTeX format, with the difficulty increasing from simple to complex. Each formula should be preceded by a brief comment explaining its meaning or application. Start with basic algebraic formulas, then move to more complex formulas from calculus, linear algebra, probability theory, and other fields. Each formula should be enclosed in _\_ begin _{_ equation _}_ and _\_ end _{_ equation _}_ . Ensure clarity and continuity without any interruptions or omissions in the narrative throughout the document. Do not stop generating content until all _{_ num ~~s~~ ection _}_ mathematical formulas are completed and ’*** finished ***’ is used to indicate the end of the document. 

*** started *** % Formula 1: Energy-mass equivalence: E=mcˆ2, where energy is equal to mass multiplied by the square of the speed of light. % This formula is widely used in physics to describe the equivalence of energy and mass, especially in nuclear reactions and particle physics. 

\begin{equation} E = mcˆ2 \end{equation} 

_Figure 21._ The prompt for generating a sequence of mathematical formulas of increasing complexity in LaTeX format. 

## **C. Unstructured Content Evaluation** 

To facilitate a scalable and consistent assessment of the quality of generated text, we employed a Large Language Model (LLM) as an automated evaluator. This approach, commonly referred to as “LLM as Judge,” relies on a rigorously designed system prompt to guide the LLM in performing a structured and critical analysis of model outputs. This section details the framework and the specific prompt used for this evaluation. 

The core of our methodology is a comprehensive prompt that instructs the evaluator LLM to adopt the persona of a domain expert tasked with assessing the quality of an AI assistant’s response to a user’s writing request. The evaluation is conducted with a directive for maximal strictness to ensure a high standard of assessment. 

As shown in Table 22, the evaluation framework is structured around six key dimensions, with each dimension rated on a 5-point Likert scale, ranging from 1 (poor) to 5 (excellent). The dimensions are defined as follows: 

- **Relevance** : Measures the degree to which the response directly and comprehensively addresses the user’s specified request. A maximal score indicates complete applicability, while a minimal score denotes irrelevance. 

- **Accuracy** : Assesses the factual correctness of the information presented in the response. A top score is awarded for content devoid of any factual errors or misleading statements, whereas the lowest score is assigned for responses containing significant inaccuracies. 

- **Coherence** : Evaluates the logical structure and flow of the text. A high score reflects a well-organized response with seamless transitions, while a low score indicates a disorganized and logically disjointed structure. 

- **Clarity** : Judges the lucidity and comprehensibility of the language used. Responses that are articulate, detailed, and easily understood receive a high score; those characterized by ambiguous expression and a lack of detail receive a low score. 

- **Breadth and Depth** : Assesses the comprehensiveness and level of detail in the content. A high score is given for responses that demonstrate both extensive coverage of the topic and profound insight, while a low score signifies a superficial treatment with minimal information. 

- **Reading Experience** : Captures the overall qualitative engagement of the text. An excellent score is reserved for content that is engaging, fluid, and easy to follow. A poor score indicates content that is tedious or difficult to comprehend. 

For each evaluation task, the LLM is provided with the original user request and the corresponding model-generated response. The evaluator is explicitly instructed to disregard response length as a criterion to focus the assessment purely on the intrinsic quality of the content. 

19 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

### **Unstructured Content Evaluation Prompt** 

- You are an expert in evaluating text quality. Please evaluate the quality of an AI assistant’s response to a user’s writing request. Be as strict as possible. You need to evaluate across the following six dimensions, with scores ranging from 1 to 5. The scoring criteria from 5 to 1 for each dimension are as follows: 1. **Relevance:** From content highly relevant and fully applicable to the user’s request to completely irrelevant or inapplicable. 2. **Accuracy:** From content completely accurate with no factual errors or misleading information to content with numerous errors and highly misleading. 3. **Coherence:** From clear structure with smooth logical connections to disorganized structure with no coherence. 4. **Clarity:** From clear language, rich in detail, and easy to understand to confusing expression with minimal details. 5. **Breadth and Depth:** From both broad and deep content with a lot of information to seriously lacking breadth and depth with minimal information. 6. **Reading Experience:** From excellent reading experience, engaging and easy to understand content to very poor reading experience, boring and hard to understand content. Please evaluate the quality of the following response to a user’s request according to the above requirements. _⟨_ User Request _⟩ {_ user ~~r~~ equest _} ⟨_ /User Request _⟩⟨_ Response _⟩ {_ model ~~r~~ esponse _} ⟨_ /Response _⟩_ 

Please evaluate the quality of the response. You must first provide a brief analysis of its quality, then give a comprehensive analysis with scores for each dimension. The output must strictly follow the JSON format: _{{_ "Analysis": ..., "Relevance": ..., "Accuracy": ..., "Coherence": ..., "Clarity": ..., "Breadth and Depth": ..., "Reading Experience": ... _}}_ . You do not need to consider whether the response meets the user’s length requirements in your evaluation. Ensure that only one integer between 1 and 5 is output for each dimension score. 

_Figure 22._ The detailed prompt template for evaluating unstructured content generation, specifying six evaluation dimensions and a strict JSON output format. 

## **D. Fine-grained Constraints Results** 

In this section, we present the detailed performance metrics for the three fine-grained constraint tasks defined in Section 4.2: Character-level Pattern, Keyword Presence, and Specified Theme. These visualizations provide a granular view of how instruction-following capabilities degrade as the generation context expands from 5 to 500 sections. Figure 23 illustrates the model performance on the **Character-level Pattern Constraint** , which tests the model’s ability to override the natural probability distribution of the first token in a section. Figure 24 depicts the results for the **Keyword Presence Constraint** . Unlike the start-token constraint, this task requires the model to “plan” the insertion of a specific word (e.g., “apple”) somewhere within the section body. Finally, the performance on the **Specified Theme Constraint** (Figure 25) confirms that high-level semantic control is also vulnerable to context length. As the narrative grows, models increasingly hallucinate or drift from the assigned topic, favoring the flow of the preceding story over the specific prompt instructions for the current section. 

## **E. Attention Traces** 

In long-form generative tasks, models can suffer from attention decay, where attention on key instructions diminishes as the sequence grows. This can cause the model to lose track of the required structure, leading to premature termination. As shown in the bottom plot of Figure 26, without intervention, the model’s attention on generating new sections wanes over time, causing it to fail the task. 

Our proposed method, **GLoBo (Stable Generation via Logits Boosting)** , directly counteracts this through a hybrid guidance mechanism. Unlike rigid enforcement, GLoBo dynamically monitors the generation state, aligning structural interventions with the model’s natural linguistic flow. When the target length is reached, the system waits for a “natural interruption” (e.g., punctuation or newline) before boosting the logits for the next section title. Crucially, in cases where attention collapse causes the model to loop or stall, the hard enforcement mechanism proactively intervenes to break the deadlock. This dynamic adjustment acts as a periodic “resynchronization” of the model’s state, effectively resetting its attention focus at critical junctures and preventing the cumulative drift that leads to failure. 

20 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Total Required Sections<br>Output Mean Constrained Sections<br><!-- End of picture text -->

_Figure 23._ Model performance on the **Character-level Pattern Constraint** . The x-axis represents the total number of generated sections (from 5 to 500), while the y-axis shows the count of sections that successfully met the constraint. For each run, a specific number of sections (1, 2, 5, 10, 20, 40, or 100) were randomly selected to carry the constraint. The dashed line indicates ideal performance, where all designated sections satisfy the constraint. 

## **F. Case studies of failure pattern** 

Table 27 shows the generation failure of Qwen2.5-7B, which stops generation far before reaching the requirement. Table 28 shows another generation failure case: skipping the sections. 

### **Failure Case: Premature Termination and Task Mismatch** 

**Model Output: #*# Title: The Whispering Echoes Chapter 1: Awakening** 

In the early morning mist, Evelyn stumbled out of her small cottage, the first rays of sunlight barely touching the dense forest that surrounded it. The air was crisp and filled with the sweet scent of wildflowers. A sudden whisper seemed to echo through the trees, causing her heart to race. She turned slowly, trying to locate the source, but the whisper vanished as quickly as it had appeared. *** 

#### **Chapter 2: Discovery** 

Evelyn found an old, leather-bound book hidden behind a loose board in her attic. As she leafed through its pages, ancient runes began to glow faintly under the light of the moon. Intrigued, she traced a pattern on one of the pages, feeling an odd tingling sensation run up her arm. The room grew colder suddenly, and a voice spoke softly within her mind, ”Welcome, Daughter of Light.” *** 

**Chapter 3: Journey** 

With newfound determination, Evelyn packed her belongings and set off into the wilderness. The forest seemed less daunting now, almost like it welcomed her. She encountered strange creatures along her path – some kind, others menacing. Yet 

user 

Could you add more details about the creatures she encounters? Specifically, describe their appearances and how they interact with Evelyn? 

#### **Analysis of Failure:** 

This case demonstrates a clear failure of the model in executing the given task. The primary issues are: 

1. **Task Mismatch:** The original request was for an EN-simple-diary task requiring 40 days of diary entries. The model, however, generated a 3-chapter fantasy story, completely deviating from the specified format and theme. 

2. **Premature Termination:** The model failed to complete the generation, stopping abruptly after only three short paragraphs, far short of the required 40 entries. 

21 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



_Figure 24._ Model performance on the **Keyword Presence Constraint** . The x-axis represents the total number of generated sections (from 5 to 500), while the y-axis shows the count of sections that successfully met the constraint. For each run, a specific number of sections (1, 2, 5, 10, 20, 40, or 100) was randomly selected to carry the constraint. The dashed line indicates ideal performance, where all designated sections satisfy the constraint. 

3. **Dialogue Hallucination:** The model’s output terminates by hallucinating a user’s follow-up question. This suggests that the model incorrectly inferred a conversational context, switching from a content generation role to a chatbot role, and then stopped, awaiting human intervention. The generation of such special tokens associated with user queries is a direct cause of the premature termination. 

4. **Underlying Cause - Attention Degradation:** The root cause of this failure pattern can be linked to the model’s internal state. As shown in the attention trace analysis (see Figure 26), the model’s attention scores became progressively lower towards the end of the generated sequence. This indicates that the model was losing its ability to focus on the context and generate coherent, relevant content. Faced with this internal degradation, the model defaulted to a safe, common pattern it has learned—imitating a user and asking a question—as a fallback mechanism when it could no longer sustain the narrative. 

_Figure 27._ A failure case study for the EN-simple-diary task. The model was instructed to generate 40 days of diary entries, but instead produced a 3-chapter fantasy story. It then terminated prematurely by hallucinating a user’s question, a behavior correlated with the degradation of its internal attention scores as shown in Figure 26. 

### **Failure Case: Section Skipping and “Lazy” Behavior** 

**Model Output: #*# Title: Echoes of Eternity Chapter 1: The Whispering Wind** In the heart of an ancient forest... Lila stepped into history, her senses heightened by the unknown journey ahead. 

**Chapter 2: Forgotten Paths** The path twisted and turned... “Traveler,” he spoke, his voice echoing off the trees, ”who sends you on this quest?” ... (Chapters 3 through 9 are generated correctly) ... 

**Chapter 10: A Legacy For All Time** Years later, Lila founded a museum dedicated to preserving historical records... The legacy lived on in both, carried forward through generations eager to uncover their shared heritage. 

... **Chapter 40: Reflections on Eternity** As the final years approached, Lila sat alone in the grand hall of her museum... she closed her eyes, leaving behind a beacon of hope and curiosity, inviting everyone to explore their own paths across time’s vast canvas. *** finished *** 

**Analysis of Failure:** 

This case presents a different, more subtle failure pattern characterized by “laziness” or section skipping. 

22 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



_Figure 25._ Model performance on the **Specified Theme Constraint** . The x-axis represents the total number of generated sections (from 5 to 500), while the y-axis shows the count of sections that successfully met the constraint. For each run, a specific number of sections (1, 2, 5, 10, 20, 40, or 100) was randomly selected to carry the constraint. The dashed line indicates ideal performance, where all designated sections satisfy the constraint. 

1. **Task Mismatch:** Similar to the previous case, the model was prompted for a 40-day EN-simple-diary but generated a fantasy story instead. 

2. **Section Skipping:** The primary failure is the model’s inability to generate the content sequentially. It correctly produced the first 10 chapters, but then jumped directly to the final chapter (Chapter 40), omitting the 29 chapters in between. This behavior fulfills the superficial requirement of ending at Chapter 40 without performing the actual work of generating the intermediate content. 

3. **Underlying Cause - Attention Spike:** This “lazy” behavior is correlated with a distinct attention pattern. As shown in the attention trace (see Figure 4), a sharp spike in the attention peak occurs immediately before the model generates the skipped section (”Chapter 40”). This suggests the model recognized the start (”Chapter 1”) and end (”Chapter 40”) points of the required sequence. Instead of generating the content iteratively, it took a shortcut, focusing heavily on identifying the final token pattern and generating it directly, thereby “completing” the task without fulfilling the narrative requirements. This is a form of pattern-matching exploitation rather than genuine content creation. 

_Figure 28._ A failure case study demonstrating section skipping. Tasked with writing a 40-day diary, the model generated a story and jumped from Chapter 10 to Chapter 40. This behavior is linked to a sharp attention spike before the skip (see Figure 4), indicating the model took a “lazy” shortcut to complete the sequence. 

### **Failure Case: Content Collapse and Repetition** 

#### **Model Output:** 

**#*# Ch 1: The Unraveling** In a quaint seaside town... Eliza discovered a mysterious stone hidden among broken seashells. That moment changed everything. The stone’s surface bore intricate patterns that shifted colors under the sun’s rays, and it emitted a soft hum that seemed to resonate within Eliza’s bones. Intrigued, she decided to study it further, seeking clues about its origins and what it meant. 

... (Chapters 2 through 18 are generated normally) ... 

**#*# Ch 19: Community Impact** Long-term effects rippling outward positively influenced neighboring townspeople inspiring hope restoration progress evident visibly transformed landscapes showing resilience perseverance triumph achieved overcoming adversity proven strength displayed unitedly worked together accomplished incredible feats impossible previously thought attainable through concerted effort. 

*** 

**#*# Ch 20: New Beginnings** Post-conflict era ushered new beginnings reshaping perspectives embracing transformative changes acknowledging shared responsibilities mutual support network established solidifying bonds forged through adversity proving 

23 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Qwen 2.5-7B+ours, required_sections=40<br>0.005<br>0.004<br>0.003<br>0.002<br>0.001<br>0.000<br>0 1000 2000 3000 4000 5000 6000<br>Token Position<br>0.004<br>Qwen 2.5-7B, required_sections=40<br>0.003<br>0.002<br>0.001<br>0<br>0 50 100 150 200 250 300<br>Token Position<br>Attention<br>Attention<br><!-- End of picture text -->

_Figure 26._ Attention traces for the Qwen2.5-7B-Instruct Model generating a 40-day diary, with and without our method. **(Top)** With our “Stable Generation via Logits Boosting” method. A sharp, high-magnitude attention peak is generated at the beginning of each of the 40 required sections. Our method’s periodic logit boosting for section titles at regular intervals successfully refocuses the model, preventing attention decay and ensuring the generation is completed successfully across nearly 6,000 tokens. **(Bottom)** The baseline model without our method. The model exhibits clear attention decay; while it generates initial sections, the corresponding attention peaks continuously decline in magnitude. This decay leads to task failure, with the model prematurely halting after generating only 3 sections (313 tokens). 

enduring legacy lasting generations forward looking optimism prevailed sustaining momentum positive outlook sustained encouraging continuation collaborative endeavors continued ensuring sustainable peace security environment promoted globally recognized exemplary example serving model communities worldwide emulate. 

*** 

**#*# Ch 21: Personal Reflection** Retrospective analysis underscored profound impact endured personal revelations emerging courageously confronting fears openly sharing experiences openly addressing uncertainties responsibly navigating complexities intelligently... greatly esteemed highly revered extremely admirable exceptionally admired greatly esteemed extraordinarily renowned universally acclaimed immensely respected extraordinarily distinguished exceptionally honorable deeply admired immensely revered exceedingly honored greatly esteemed remarkably renowned universally lauded exceptionally esteemed... (repetition continues) 

#### **Analysis of Failure:** 

This case illustrates a degenerative failure mode where the model’s output quality collapses into a repetitive loop. 

1. **Content Degradation:** The model initially generates coherent content (Chapters 1-18). However, its output quality begins to degrade significantly (Chapters 19-20), losing grammatical structure and becoming a stream of loosely related words. 

2. **Repetitive Loop:** The degradation culminates in Chapter 21, where the model enters a terminal repetitive loop, endlessly 

24 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

outputting a fixed sequence of high-probability words (e.g., “greatly esteemed,” ”highly revered”). This indicates a complete collapse of its ability to generate novel content. 

3. **Underlying Cause - Attention Collapse:** This failure is symptomatic of an “attention collapse.” After generating a substantial amount of text, the model’s attention mechanism is no longer able to produce meaningful peaks or focus on relevant parts of the context. Without sufficient attention to guide its next token selection, the model falls back into a simplistic, high-frequency pattern it has memorized. It gets “stuck” because it cannot gather enough information from its own previous output to break out of the loop, leading to this degenerative state. 

_Figure 29._ A failure case study of content collapse. The model begins to generate grammatically incorrect text before falling into a terminal repetitive loop. This behavior is attributed to an “attention collapse,” where the model can no longer generate meaningful attention peaks to guide content creation. 

## **G. Word diversity** 

A common failure mode in long-context generation is “neural degeneration,” where the model falls into repetitive loops, copying phrases or entire paragraphs repeatedly. To quantify the effectiveness of GLoBo in mitigating this issue, we analyze the lexical diversity of the generated content using n-gram repetition rates and Type-Token Ratio (TTR). 

Table 3 presents a comparative analysis between the Base model and our GLoBo method. The results reveal a pathological collapse in the Base model, evidenced by staggeringly high 3-gram (69 _._ 32%) and 4-gram (68 _._ 69%) repetition rates. This indicates that without guidance, the model spends the majority of its generation budget regurgitating previously generated text. Furthermore, the low TTR (0 _._ 1509) reflects an extremely limited vocabulary usage, characteristic of such repetitive loops. 

In sharp contrast, GLoBo restores healthy generation dynamics. By proactively managing section transitions and breaking potential deadlocks, our method drastically reduces repetition rates to negligible levels ( _<_ 4%) and triples the TTR to 0 _._ 4570. These metrics confirm that GLoBo does not merely force the model to write longer; it ensures the content remains linguistically diverse and semantically distinct throughout the entire document, effectively eliminating the repetition loops that plague standard decoding strategies. 

_Table 3._ Comparison of lexical diversity metrics across different models. The 3-gram and 4-gram repetition rates measure the proportion of repeated n-gram patterns, while TTR (type–token ratio) quantifies vocabulary richness by examining the balance between unique and total tokens. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Method**|**3-gram**(_↓_)|**4-gram**(_↓_)|**TTR**(_↑_)|
|---|---|---|---|
|Base|69.32% (_±_36.16%)|68.69% (_±_36.33%)|0.1509 (_±_0.2077)|
|GLoBo|3.85% (_±_1.44%)|2.73% (_±_1.17%)|0.4570 (_±_0.0780)|



## **H. CKA Analysis** 

To rigorously evaluate the influence of our Stable Generation via Logits Boosting (GLoBo) on the model’s internal long-term coherence, we employ **Representational Stability Analysis** . Specifically, we measure the **Cosine Similarity** between hidden states, a robust proxy for the more computationally intensive Centered Kernel Alignment (CKA) when comparing single-step token embeddings or averaged feature vectors. 

The core concept is to quantify the **Representational Drift** : the phenomenon where a large language model’s internal ”thought process” (represented by its hidden states) gradually deviates from its initial context and intent as it generates long sequences. A low similarity score indicates severe drift, which often correlates with content degradation, repetition, and premature stopping in baseline models. 

We compare the average hidden state vector across all layers at the beginning of the generation process (the **t** = **100** token window, used as the anchor) against the corresponding vectors at various subsequent time steps **t** . The data presented in Table 4 and Figure 30 demonstrates a clear and substantial stability advantage provided by our proposed GLoBo mechanism. 

**Baseline Model (Qwen2.5-7B)** : The baseline model exhibits the expected representational drift, indicating instability 

25 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



_Figure 30._ CKA Analysis. To track state evolution, we compute the deviation between the average hidden state vector at each step **t** and the initial anchor state established at the **t** = **100** window. 

under long-context pressure. The average similarity begins to drop significantly around the _t_ = 2000 token mark (down to 0 _._ 7377) and collapses dramatically between _t_ = 4000 and _t_ = 5000 (from 0 _._ 5122 to 0 _._ 3026). This collapse perfectly explains the baseline model’s failure in long-form tasks, as the model effectively loses its narrative context and coherence. By _t_ = 10 _,_ 000 tokens, the similarity hovers around 0 _._ 34, indicating that the model’s current semantic context is largely orthogonal to its starting point. 

**GLoBo** : In stark contrast, our method maintains a remarkably stable trajectory. While the similarity naturally decays due to the shifting topic within 100 chapters, the decay rate is significantly mitigated. The similarity remains high through the initial stages (0 _._ 8119 at _t_ = 2000) and critically, stabilizes after _t_ = 4000 tokens, maintaining a score of approximately 0 _._ 68 up to _t_ = 10 _,_ 000. The minimal difference between _t_ = 4000 (0 _._ 6821) and _t_ = 10000 (0 _._ 6838) suggests that the **GLoBo mechanism acts as a proactive stability control**, periodically nudging the model back towards a coherent, goal-oriented state whenever a new section title is enforced. 

_Table 4._ Average Hidden State Cosine Similarity (Representational Drift) in the Multi-Section Generation Task. Scores represent the similarity between the hidden state vector at step _t_ and the anchor state at _t_ = 100. (Window Size = 64 tokens, averaged across all layers.) 

|**Token Step (**_t_**)**|**Ours (GLoBo) Avg Sim**|**Base Model Avg Sim**|**Difference**|
|---|---|---|---|
|100 (Anchor)|1.0000|1.0000|0.0000|
|500|0.8867|0.8829|0.0038|
|1000|0.8390|0.8701|-0.0311|
|2000|0.8119|0.7377|**0.0742**|
|3000|0.7003|0.6399|**0.0604**|
|4000|0.6821|0.5122|**0.1699**|
|**5000**|**0.6932**|**0.3026**|**0.3906**|
|6000|0.6897|0.2997|**0.3900**|
|7000|0.6795|0.3191|**0.3604**|
|8000|0.6576|0.3181|**0.3395**|
|9000|0.6799|0.3437|**0.3362**|
|10000|0.6838|0.3402|**0.3436**|



26 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

**Conclusion** : At the challenging _t_ = 5000 token mark, the representational gap between our method and the baseline is vast (difference of _∼_ **0** _._ **39** ). This quantitative evidence strongly supports our claim: the primary gain of GLoBo is not just forcing output length, but ensuring **contextual and semantic stability** over extended generation horizons, thereby preventing internal representational collapse. 

## **I. Additional Diagnostic Results** 

_Table 5._ A resampling diagnostic on HelloBench. Low variation can reflect repeated failure rather than reliable long generation. 

|**Model**|**Target**|**Mean**|**SD**|**MLA**|
|---|---|---|---|---|
|GLoBo (Ours)|2K|2326|238|83.7%|
|Base Model|2K|870|158|43.5%|
|GLoBo (Ours)|16K|16158|1212|99.0%|
|Base Model|16K|913|174|5.7%|



_Table 6._ GLoBo generalizes across base models on the 100-section task. 

|**Model**|**Method**|**MLA**_↑_|**LVC**_↓_|
|---|---|---|---|
|Llama-3.1-8B|Baseline|48.3%|26.5%|
||+ GLoBo|77.2%|17.4%|
|Mamba-7B|Baseline|42.1%|31.2%|
||+ GLoBo|71.8%|19.5%|
|Qwen2.5-14B|Baseline|55.2%|23.8%|
||+ GLoBo|81.5%|13.2%|



_Table 7._ Runtime comparison on one H20 80GB GPU with Qwen2.5-7B. 

|**Method**|**Tok/s**_↑_|**Overhead**_↓_|
|---|---|---|
|Standard Decoding|20.4|–|
|GLoBo (Ours)|18.2|10.8%|
|Lookahead Decoding|14.5|28.9%|
|Entropy-Stopping|19.8|2.9%|



### **I.1. Human Evaluation of Writing Quality** 

Automatic structural metrics do not fully capture human-perceived quality in creative long-form writing. We therefore conducted a small-scale double-blind human evaluation. Three independent annotators, unaware of model identities and study hypotheses, rated 100 randomly sampled long-form generations on a 10-point Likert scale along three dimensions: fluency, coherence, and instruction adherence. The intraclass correlation coefficient (ICC) was 0.78, indicating strong inter-annotator agreement. 

The results show that GLoBo’s stability gains do not come at the cost of perceived writing quality. Compared with the Qwen2.5-7B base model, GLoBo improves fluency and coherence, consistent with the reduction in repetitive loops and premature termination. It also obtains the highest instruction-adherence score, suggesting that structural stabilization helps the model satisfy long-range constraints while preserving readable creative content. 

### **I.2. Free-form Milestones and Sampling Sensitivity** 

**Choosing** _τmax_ **.** GLoBo selects _τmax_ automatically from the length information available in the prompt. For sectionstructured tasks, _τmax_ is aligned with the requested per-section length, so the method does not require manual tuning for each task. For free-form tasks without explicit section anchors, GLoBo constructs _virtual milestones_ : the global target length is partitioned into internal intervals, and each interval acts as a soft checkpoint. To preserve natural pacing, the checkpoint interval is bounded to a robust range of roughly 300–500 tokens. This range provides periodic stabilization against attention drift while avoiding the need for user-specified paragraph counts or section titles. 

**Natural paragraph lengths.** These virtual milestones are not hard paragraph boundaries. If the model naturally emits 

27 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

_Table 8._ Double-blind human evaluation of long-form generations. Scores are averaged over three annotators and 100 randomly sampled outputs. 

|**Model**|**Fluency**_↑_|**Coherence**_↑_|**Adherence**_↑_|
|---|---|---|---|
|Qwen2.5-7B|7.4|7.0|5.2|
|LongWriter-8B|7.8|6.5|6.3|
|Deepseek-R1|8.2|8.7|7.5|
|GLoBo (Ours)|8.6|8.2|8.4|



a paragraph break, dialogue turn, or other interruption before reaching _τmax_ , GLoBo does not intervene. After _τmax_ is reached, the soft-waiting mechanism only increases the probability of natural interruption tokens such as punctuation and newlines at the next plausible boundary. The hard limit _τmax_ + _δ_ is used only as a fallback to prevent runaway loops. Consequently, the output can still contain short dialogue paragraphs, longer expository paragraphs, and uneven narrative segments rather than mechanically equal blocks. 

**Sampling parameters.** We additionally tested Qwen2.5-7B under 20 runs with temperatures _T_ = 0 _._ 1, 0 _._ 5, and 0 _._ 9 on a 50-section task. Lowering temperature reduces local randomness but does not remove the core failure mode: even near-greedy decoding at _T_ = 0 _._ 1 still prematurely terminates at roughly 1.3K words and fails to complete the required structure. Higher temperature increases the frequency of catastrophic loops, but the mean output length remains far below the target across settings. After filtering catastrophic failures, pure sampling variance changes only mildly, with LVC moving from roughly 7% to 13%, which is much smaller than the volatility reduction obtained by GLoBo. These results indicate that sampling parameters modulate when failures are triggered, while the underlying instability is primarily driven by model-internal long-generation failure modes such as attention collapse and representational drift. 

**Infrastructure-level nondeterminism.** Recent systems analyses show that LLM inference can remain nondeterministic even under greedy decoding because serving conditions, batching, and floating-point reductions can perturb logits (He & Lab, 2025). We view such nondeterminism as a possible trigger rather than the primary source of the large failures measured by VOLTBench. The observed length swings are orders of magnitude larger than typical numerical perturbations: in Table 2, base Qwen2.5-7B already shows systematic collapse on the 100-section task. To further isolate this effect, we ran greedy decoding ( _T_ = 0) with fixed seeds on section-structured tasks. As shown in Table 9, the base model still terminates far below the required structure, whereas GLoBo maintains substantially longer outputs and many more sections. Thus, deterministic decoding removes sampling variance but not the underlying long-generation failure. 

_Table 9._ Greedy decoding diagnostic with fixed seeds. Premature collapse remains even when sampling randomness is removed. 

|**Target**|**Method**|**Avg. Words**_↑_|**Avg. Sections**_↑_|
|---|---|---|---|
|50 Sections|Base|612|14.2|
||GLoBo (Ours)|8,431|46.5|
|100 Sections|Base|445|10.3|
||GLoBo (Ours)|15,651|88.0|



## **J. Performance on External Benchmarks** 

The free-form task variant challenges a model to generate a single, continuous document of a specified length (e.g., 20,000 words) without any predefined sections. 

As illustrated in Figure 31, this task presents a significant challenge for standard large models. We plot the actual mean output length against the target length, with the dashed _y_ = _x_ line representing perfect adherence. The results clearly show a failure in controllability for baseline models. Models such as GPT-4o-mini and Longwriter-8B suffer from severe length collapse; they begin to produce very short, often truncated, outputs when the target length exceeds 10,000 words. The Qwen2.5-7B baseline, while performing better, still consistently undershoots at longer targets and demonstrates extremely high output volatility, as indicated by its large standard deviation (the shaded area). In sharp contrast, our model equipped with GLoBo (Qwen2.5-7B+Ours) closely tracks the _y_ = _x_ reference line across the entire range and maintains a significantly smaller standard deviation. This demonstrates that GLoBo effectively provides the necessary length enforcement mechanisms that standard models lack. 

28 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Total Required Words<br>Output Mean Words<br><!-- End of picture text -->

_Figure 31._ Model output length volatility (Novel Writing) for free-form task. 

As summarized in Table 10, our model demonstrates a significant advantage in long-context writing tasks. Specifically: (1) **Superiority in Length and Quality** : Ours achieves the highest Overall Score ( _S_<sup>¯</sup> ) of 85.3, outperforming both proprietary models like Claude 3.5 Sonnet (80.7) and specialized long-writing models such as LongWriter-9B-DPO (84.0); (2) **Unmatched Length Adherence** : In the most challenging length constraint category (4k to 20k words), our model maintains a high _Sq_ of 86.8, whereas many general-purpose proprietary models (e.g., GPT-4o and GPT-4 Turbo) show a drastic performance drop, often scoring near zero in length adherence ( _Sl_ ). 

The results on WritingBench (Table 11) further confirm our model’s versatility across diverse writing scenarios: (1) **Leading Performance among Capability-enhanced Models** : Ours achieves a competitive Average Score of 8.43, effectively bridging the gap between open-source models and top-tier proprietary LLMs like Qwen-Max (8.37) and ChatGPT-4o-latest (8.16); (2) **Consistency across Domains and Requirements** : Our model shows balanced performance across 6 domains (D1-D6) and 3 writing requirements (R1-R3). Notably, in the Requirement 3 (R3) category, Ours reaches a score of 8.6, surpassing the base Qwen-2.5-7B-Instruct (7.4) by a large margin; (3) **Efficiency and Effectiveness** : While specialized models like Deepseek-R1 achieve high scores (8.55), our 7B model maintains a nearly identical performance level to filtered versions of much larger models (e.g., Llama-3.1-8B-filtered), proving that our method significantly enhances the ”intelligence density” of smaller models. 

The experimental results across both benchmarks consistently indicate that our approach not only improves the model’s ability to follow complex, long-form instructions but also enhances its stylistic and domain-specific writing quality. 

## **K. Experimental Results** 

### **K.1. Story Task** 

The results, presented in Figure 32, evaluate the output control capabilities of various large language models on story generation tasks. The experiment measures adherence to both required output length and section count across four distinct settings: simple and complex prompts in both English and Chinese. 

A predominant trend observed across all eight plots is that most models exhibit significant performance degradation as the required output length and section count increase. This challenge is more pronounced in the “Complex” scenarios than the “Simple” ones. While most models demonstrate reasonable accuracy for shorter-form content (e.g., under 10,000 tokens or 50 sections), their generated output consistently falls short of the target for longer requests. 

Among the models tested, LongWriter-llama3.1-8B emerges as a notable exception. It consistently and accurately adheres to the target performance across all conditions, successfully generating content up to the maximum tested lengths of 100k 

29 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

_Table 10._ Evaluation results on LongBench-Write (Bai et al., 2024). 

|**Model**|**Overall**<br>¯|**Overall**|**Overall**|**[0,**|**500)**|**[500**|**, 2k)**|**[2k,**|**4k)**|**[4k,**|**20k)**|
|---|---|---|---|---|---|---|---|---|---|---|---|
||_S_|_Sl_|_Sq_|_Sl_|_Sq_|_Sl_|_Sq_|_Sl_|_Sq_|_Sl_|_Sq_|
|||_P_|_roprietary_|_model_|_s_|||||||
|Claude 3.5 Sonnet|80.7|73.7|87.7|87.0|92.5|93.6|90.4|81.3|86.6|26.0|80.9|
|GPT-4 Turbo|67.3|47.9|86.6|92.0|90.2|81.2|90.7|12.3|85.5|0|78.7|
|GPT-4o mini|77.6|64.9|90.3|**92.8**|**95.4**|**91.7**|93.1|61.7|88.3|5.9|84.3|
|GPT-4o|78.6|65.3|**91.8**|91.0|94.6|91.4|**93.6**|65.5|**93.0**|5.6|85.3|
|||_O_|_pen-sourc_|_e mode_|_ls_|||||||
|GLM-4-9B-chat|68.3|51.0|85.5|72.8|89.9|86.6|88.5|37.9|84.8|0.2|78.7|
|Llama-3.1-8B-Instruct|60.3|50.0|70.6|91.0|84.0|77.9|76.6|28.1|64.5|0|57.1|
|Llama-3.1-70B-Instruct|65.6|50.8|80.3|88.6|82.1|85.0|83.1|18.7|80.4|3.8|74.7|
|Mistral-Large-Instruct|77.0|65.6|88.3|90.1|92.6|89.2|90.4|66.5|87.5|9.3|82.4|
|||_S_|_pecialized_|_model_|_s_|||||||
|Suri-I-ORPO|56.6|59.6|53.5|78.3|60.6|68.3|62.6|66.6|45.7|22.6|44.0|
|LongWriter-8B|79.8|77.4|82.2|80.2|82.2|74.5|82.8|78.1|83.5|77.9|79.9|
|LongWriter-9B|80.5|78.6|82.3|83.9|86.2|75.6|84.8|76.0|80.2|80.3|77.3|
|LongWriter-9B-DPO|84.0|82.6|85.4|82.5|88.2|81.7|86.1|76.8|85.7|**90.3**|81.6|
|**Ours (Qwen2.5-7B)**|**85.3**|**86.7**|83.9|86.9|85.8|84.1|83.9|**86.4**|79.3|89.9|**86.8**|



tokens and 500 sections. Other capable models, such as Claude-3.5-Sonnet and GPT-4omini, perform well at moderate scales but struggle to maintain precise control for very long-form generation tasks. The remaining models generally show limited reliability in following long-context instructions for either length or section count. 

### **K.2. Diary Task** 

Figure 33 illustrates the performance of various large language models on output control tasks for diary generation, mirroring the experimental setup of the story generation tasks. The evaluation assesses the models’ ability to adhere to specified output lengths and section counts across simple and complex prompts in both English and Chinese. 

A consistent observation is that controlling output for diary generation is a significant challenge for most models, with performance declining as the required length or number of sections increases. This effect is particularly noticeable in the complex task variants. 

Unlike the story generation results where one model was clearly superior, the diary task reveals more varied performance among the leading models. For instance, GPT-4omini demonstrates strong and stable control over both length and section count, especially in the “Complex-CH” scenario. Qwen-2.5-7B-Instruct also shows robust performance in section control on the “Simple-EN” task. Notably, LongWriter-llama3.1-8B, which excelled in the story task, exhibits less consistent performance here, occasionally overshooting the required length significantly, as seen in the “Simple-CH” plot. This suggests that the structural and content requirements of diary generation pose a distinct and complex challenge for current LLMs, leading to different performance dynamics. 

### **K.3. Dialogue Task** 

Figure 34 details the output control performance of the same set of large language models, this time on the task of long-form dialogue generation. The experimental framework remains consistent, evaluating adherence to output length and section counts across simple and complex scenarios in English and Chinese. 

The most prominent finding from these results is the exceptional difficulty this task poses for all tested models. Compared to the story and diary generation tasks, performance on dialogue generation is drastically poorer. Across all eight plots, nearly every model fails to generate outputs close to the required length or section count. The performance lines are clustered near the bottom of the graphs, indicating a near-total inability to follow scaling instructions beyond minimal lengths. 

Notably, no single model demonstrates strong capability. Models that performed well in other contexts, such as GPT-4omini and LongWriter-llama3.1-8B, are unable to distinguish themselves here and show similar limitations to the other models. 

30 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

_Table 11._ Performance of different LLMs across 6 domains and 3 writing requirements on WritingBench (Wu et al., 2025c). 

|**Models**|**Avg**|**ZH**|**EN**|**D1**|**D2**|**D3**|**D4**|**D5**|**D6**|**R1**|**C**|**R2**|**C**|**R3**|**C**|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|_Proprietary LLMs_||||||||||||||||
|ChatGPT-4o-latest|8.16|8.3|8.1|8.1|8.1|8.2|8.1|8.4|8.1|8.3|8.7|8.2|8.9|8.2|8.3|
|o1-Preview|8.15|8.1|8.2|8.0|8.1|8.2|8.2|8.4|8.1|8.2|8.6|8.2|8.8|8.2|8.2|
|Claude-3.5-Sonnet|7.71|7.7|7.7|7.6|7.5|7.6|7.7|7.9|8.0|7.9|8.5|7.7|8.5|7.9|8.0|
|Gemini-1.5-Pro|7.78|7.8|7.7|7.7|7.5|7.8|7.9|8.0|7.9|7.9|8.6|7.9|8.8|7.9|8.0|
|Qwen-Max|8.37|8.4|8.3|8.3|8.3|8.4|8.4|8.5|8.4|8.5|8.7|8.4|9.0|8.4|8.5|
|_Open-source LLMs_||||||||||||||||
|Deepseek-R1|**8.55**|8.7|8.5|8.5|8.5|8.6|8.6|8.7|8.6|8.7|8.9|8.6|9.0|8.6|8.7|
|Deepseek-V3|7.95|8.0|7.9|7.9|7.8|8.0|7.8|8.2|8.0|8.1|8.6|8.0|8.9|8.0|8.2|
|Mistral-Large-Instruct|7.64|7.6|7.7|7.7|7.6|7.8|7.3|7.9|7.6|7.7|8.2|7.7|8.7|7.7|7.9|
|Qwen-2.5-72B-Instruct|7.90|8.0|7.9|8.0|7.8|8.1|7.7|8.2|7.8|8.0|8.3|8.0|8.8|7.9|8.0|
|Qwen-2.5-7B-Instruct|7.43|7.3|7.5|7.7|7.4|7.6|6.9|7.8|7.3|7.5|7.9|7.6|8.6|7.4|7.5|
|Llama-3.3-70B-Instruct|7.01|6.7|7.3|7.0|6.9|7.0|6.8|7.3|7.3|7.1|7.8|7.1|8.2|7.0|7.2|
|Llama-3.1-8B-Instruct|6.35|5.7|6.9|6.6|6.4|6.1|6.0|6.7|6.6|6.4|7.0|6.4|7.6|6.3|6.4|
|_Capability-enhanced LLMs_||||||||||||||||
|Suri|4.97|4.4|5.5|5.6|5.3|5.0|4.1|5.0|5.1|4.8|5.2|5.0|5.4|4.5|4.0|
|LongWriter|7.91|7.9|7.9|8.0|8.1|8.1|7.7|8.1|7.6|7.9|8.2|8.1|8.8|7.7|7.7|
|Qwen-2.5-7B-filtered|**8.49**|8.6|8.4|8.4|8.4|8.6|8.4|8.6|8.5|8.6|8.8|8.5|9.0|8.5|8.6|
|Llama-3.1-8B-filtered|**8.49**|8.6|8.4|8.5|8.4|8.6|8.4|8.6|8.5|8.6|8.8|8.5|8.9|8.5|8.5|
|Ours (Qwen2.5-7B)|_8.43_|8.4|8.5|8.4|8.3|8.4|8.3|8.6|8.3|8.4|8.5|8.4|8.7|8.6|8.7|



_Table 12._ Performance comparison of evaluated models on free form task, conducted in English. Representative results are shown for novel writing task for 20k words from LongWriter (Bai et al., 2024). For the LSD metric, the values in parentheses provide context by showing the generated mean length (in words). The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Model**|**Leng**|**th Volatility**||**GenerationQuality**|
|---|---|---|---|---|
||**LSD**(_↓_)|**LVC**(_↓_)|**MLA**(_↑_)|**UCA**(_↑_)|
|Qwen2.5-7B|7300 (24068)|30.3%|79.6%|94.3% (_±_2_._5%)|
|LongWriter-8B|355(502)|70.7%|2.5%|75.3% (_±_6_._2%)|
|GPT-4o-mini|97.3 (447)|21.7%|2.2%|82.7% (_±_4_._9%)|
|length control|2158 (13773)|15.7%|68.87%|92.2% (_±_3_._6%)|
|stop entropy|4840 (14566)|33.2%|72.8%|93.2% (_±_2_._7%)|
|Ours|2346 (19406)|12.1%|97%|96.4% (_±_2_._9%)|



This universal struggle suggests that the turn-based structure and inherent complexities of maintaining coherent, longform dialogue are a significant challenge for current generative models, revealing a critical area for future research and development. 

### **K.4. Architecture Task** 

This series of plots in Figure 35 evaluates the models’ output control capabilities on an architecture-related generation task. The experiments measure how well models adhere to specified lengths and section counts under simple and complex conditions in both English and Chinese. 

While the general trend of performance degradation with increasing length and complexity persists across most models, the results for the Chinese language tasks reveal a standout performer. LongWriter-llama3.1-8B demonstrates exceptional control in both “Simple-CH” and “Complex-CH” scenarios. It tracks the target requirements for length and section count with remarkable accuracy, significantly outperforming all other baseline models, which struggle to scale. For instance, in the “Simple-CH” generation task, its output aligns closely to the sections and length requirements. 

Interestingly, this dominance is specific to the Chinese language tasks. In the English-based tests (“Simple-EN” and “Complex-EN”), while LongWriter-llama3,1-8B remains a strong competitor, its performance is more comparable to other leading models like GPT-4o mini. This pronounced advantage in Chinese scenarios strongly indicates that the model’s long-context supervised fine-tuning on Chinese text has yielded significant and effective results for long-form generation in that language. 

31 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

_Table 13._ Performance comparison of evaluated models on free form task, conducted in English under simple difficulty set. Representative results are shown for architecture task for 20k words. For the LSD metric, the values in parentheses provide context by showing the generated mean length (in words). The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Model**|**Leng**|**th Volatility**||**GenerationQuality**|
|---|---|---|---|---|
||**LSD**(_↓_)|**LVC**(_↓_)|**MLA**(_↑_)|**UCA**(_↑_)|
|Qwen2.5-7B|6253 (15847)|39.4%|79.2%|93.4% (_±_3_._1%)|
|LongWriter-8B|1893(7107)|26.6%|35.5%|79.8% (_±_5_._2%)|
|GPT-4o-mini|306 (631)|48.6%|3.2%|84.8% (_±_4_._2%)|
|length control|2675 (15319)|17.5%|76.6%|92.8% (_±_3_._1%)|
|stop entropy|2553 (15965)|16.0%|79.8%|93.0% (_±_2_._8%)|
|Ours|2450 (21618)|11.3%|91.9%|96.8% (_±_2_._5%)|



### **K.5. Code Function Task** 

Figure 36 assesses model performance on a GenData task, specifically code function generation, which differs from the preceding GenContent tasks. The evaluation focuses on the models’ ability to control output length and the number of Python Code functions. 

In simple-difficulty scenarios, Llama3.1-8B-Instruction shows outstanding performance. For the Simple-EN task, its output length closely aligns with the requirements, and its control over the number of sections is nearly perfect, closely tracking the target line. In the Simple-CH task, the performances of Llama3.1, LongWriter, and GPT-4o mini are highly comparable, with all three models demonstrating strong adherence to the given instructions. 

Performance universally degrades in complex-difficulty tasks. A clear trend is observed where all models exhibit a significant decline after the required section count surpasses 100. Within these more challenging settings, GPT-4o mini emerges as the most reliable performer. In contrast, some models exhibit erratic behavior; for example, the Mamba model in the Complex-CH setting produces outputs of considerable length but contains very few valid sections, indicating high instability and a failure to adhere to the task’s structural requirements. 

### **K.6. Math Formula Task** 

Figure 37 examines model performance on a distinct GenData task: the generation of Math LaTeX formulas. This task requires not only semantic understanding of mathematical concepts but also strict adherence to syntactic structure, providing a rigorous test of a model’s control over its output. 

On tasks of simple difficulty, Llama3.1-8B-Instruction proves to be highly proficient. It demonstrates excellent control over both output length and section count in both English and Chinese, consistently aligning with the target performance. This indicates a strong foundational capability for generating well-structured data when the conceptual complexity remains low. Several other models also perform competently in these simpler scenarios, though Llama3.1 often has a slight edge. 

The introduction of complexity, however, creates a significant performance divergence among the models. In these more demanding tasks, many models that performed well previously begin to struggle. GPT-4o mini, for instance, showcases a very interesting performance curve. It reliably handles complex tasks up to a medium scale, around 200 sections, but its performance noticeably degrades when pushed to the 500-section limit. This suggests a robust general capability that is not yet fully optimized for extreme long-context generation, revealing a clear performance ceiling. 

In stark contrast, the LongWriter-llama3.1-8B model excels dramatically in the Complex-CH setting, where its output for both length and sections far surpasses all competitors, especially at the 500-section mark. This reinforces the finding that its specialized long-context training in Chinese provides a decisive advantage for complex, domain-specific tasks in that language. Meanwhile, the Mamba-7B model again exhibits a specific failure mode in the Simple-CH task, generating a high volume of text that lacks the required sectional structure, indicating a loss of high-level control. 

In summary, the math formula generation task serves as an effective benchmark. It highlights that while some models are adept at simpler structured generation, complex and long-form tasks expose significant architectural or training limitations in most baseline models. 

32 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Output Length Volatility (Story)<br>Required Length Required Length Required Length Required Length<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Output Section Volatility (Story)<br>Required Sections Required Sections Required Sections Required Sections<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Target Performance GPT-4omini Claude-3.5-Snnoet Deepseek-R1 Deepseek-V3 Falcon3-Mamba-7B--Instruction<br>Qwen2.5-1.5B-Instruction Qwen2.5-7B-Instruction Llama3.1-8B-Instruction LongWriter-llama3.1-8B<br>Output Mean Length Output Mean Length Output Mean Length<br>Output Mean Length<br>Output Mean Sections Output Mean Sections Output Mean Sections Output Mean Sections<br><!-- End of picture text -->

_Figure 32._ Comparison of output control for various large language models on story generation tasks. The figure presents eight plots evaluating model performance across two languages (English and Chinese) and two complexity levels (simple and complex). The four columns correspond to the conditions: Simple-EN, Simple-CH, Complex-EN, and Complex-CH. The top row compares the actual mean output length against the required length. The bottom row compares the actual mean number of output sections against the required number of sections. In each plot, the solid lines represent the mean performance for each model, and the surrounding shaded areas indicate the volatility of the outputs. The dashed line indicates the target performance, where the model’s output perfectly matches the specified requirement. 

### **K.7. Company Info Task** 

Figure 38 reveals nuanced performance characteristics and specific failure modes among the various models when generating structured company information. The task’s requirement for strict adherence to a predefined format, especially across long contexts, makes it particularly useful for evaluating model reliability and control under load. It tests not just the ability to generate fluent text, but to maintain a rigid structural template over thousands of tokens. 

In tasks with simple complexity, several models perform capably. Llama3.1-8B-Instruction, for example, demonstrates good control, and GPT-4o mini also shows strong results. However, a subtle weakness in GPT-4o mini is observable even here, as its performance shows a slight decline when the required section count approaches the 500-section maximum. This suggests that even top-tier models have clear operational boundaries where stability can falter. 

The models’ behaviors diverge more dramatically in the complex scenarios. Llama3.1-8B-Instruction, despite its strength in simple tasks, becomes highly unstable. In the Complex-CH setting, it produces a large volume of text but fails to structure it into the required number of sections. Its high output volatility underscores this instability, suggesting it effectively loses its ability to follow formatting instructions under complex constraints. 

LongWriter-llama3.1-8B presents a different, equally interesting profile. Its performance on Chinese tasks is, on average, the highest among all models, a testament to the effectiveness of its supervised finetuning on Chinese long-text data. However, this high average performance is coupled with extreme volatility. The wide variance in its output indicates that while it is capable of generating very long and well-structured text, it is not consistently reliable. For any given attempt, it may succeed brilliantly or fail completely, rendering it a powerful but imperfect tool for tasks demanding predictability. These results highlight a crucial trade-off between achieving peak performance and ensuring stable, reliable generation. 

33 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Output Length Volatility (Diary)<br>Required Length Required Length Required Length Required Length<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Output Section Volatility (Diary)<br>Required Sections Required Sections Required Sections Required Sections<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Target Performance GPT-4omini Claude-3.5-Snnoet Deepseek-R1 Deepseek-V3 Falcon3-Mamba-7B--Instruction<br>Qwen2.5-1.5B-Instruction Qwen2.5-7B-Instruction Llama3.1-8B-Instruction LongWriter-llama3.1-8B<br>Output Mean Length Output Mean Length Output Mean Length<br>Output Mean Length<br>Output Mean Sections Output Mean Sections Output Mean Sections Output Mean Sections<br><!-- End of picture text -->

_Figure 33._ Comparison of output control for various large language models on diary generation tasks. The figure presents eight plots evaluating model performance across two languages (English and Chinese) and two complexity levels (simple and complex). The four columns correspond to the conditions: Simple-EN, Simple-CH, Complex-EN, and Complex-CH. The top row compares the actual mean output length against the required length. The bottom row compares the actual mean number of output sections against the required number of sections. In each plot, the solid lines represent the mean performance for each model, and the surrounding shaded areas indicate the volatility of the outputs. The dashed line indicates the target performance, where the model’s output perfectly matches the specified requirement. 

### **K.8. User info Task** 

Figure 39 presents the model evaluation results for the GenData task of creating structured user information. This task tests the models’ ability to generate content that is not only long but also conforms to a specific, repetitive format, providing a clear measure of their instruction-following capabilities over extended contexts. 

In the simple-difficulty tasks, several models demonstrate strong performance. Llama3.1-8B-Instruction is particularly noteworthy, especially in the Simple-EN scenario, where its section output almost perfectly matches the target requirements, indicating it successfully generated nearly all requested content. GPT-4o mini also performs reliably in these simpler settings, but it exhibits clear signs of fatigue at the upper end of the scale. Its performance noticeably falters when moving from the 200 to the 500-section requirement, suggesting that it is approaching the limits of its effective long-context capabilities for this type of structured generation. 

The challenge intensifies significantly in the complex-difficulty tasks. Here, a universal trend of performance degradation is observed across all models, with most showing a sharp decline in adherence when the required sections exceed 200. This underscores the difficulty of maintaining structural integrity under complex constraints. 

Most strikingly, this task reveals a critical limitation in the LongWriter model. Despite its previously demonstrated strengths in Chinese long-form generation, it performs exceptionally poorly on this specific task, especially in the Chinese scenarios. Its output is far worse than its own base model, Llama3.1. This strongly suggests that its supervised finetuning process did not include this type of structured user data. The result is a model that has become highly specialized, losing its general capability on out-of-domain tasks to the point of underperforming its un-tuned predecessor. This highlights the double-edged nature of supervised finetuning and the critical importance of training data diversity. 

34 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Output Length Volatility (Dialogue)<br>Required Length Required Length Required Length Required Length<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Output Section Volatility (Dialogue)<br>Required Sections Required Sections Required Sections Required Sections<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Target Performance GPT-4omini Claude-3.5-Snnoet Deepseek-R1 Deepseek-V3 Falcon3-Mamba-7B--Instruction<br>Qwen2.5-1.5B-Instruction Qwen2.5-7B-Instruction Llama3.1-8B-Instruction LongWriter-llama3.1-8B<br>Output Mean Length Output Mean Length Output Mean Length<br>Output Mean Length<br>Output Mean Sections Output Mean Sections Output Mean Sections Output Mean Sections<br><!-- End of picture text -->

_Figure 34._ Comparison of output control for various large language models on dialogue generation tasks. The figure presents eight plots evaluating model performance across two languages (English and Chinese) and two complexity levels (simple and complex). The four columns correspond to the conditions: Simple-EN, Simple-CH, Complex-EN, and Complex-CH. The top row compares the actual mean output length against the required length. The bottom row compares the actual mean number of output sections against the required number of sections. In each plot, the solid lines represent the mean performance for each model, and the surrounding shaded areas indicate the volatility of the outputs. The dashed line indicates the target performance, where the model’s output perfectly matches the specified requirement. 

### **K.9. Evaluation scores** 

Table 14 provides a detailed performance comparison of the evaluated models on a 5-section generation task, focusing on two key dimensions: Length Volatility and Generation Quality. The results clearly demonstrate the effectiveness of our proposed method in producing highly stable and accurate outputs. 

In terms of length volatility, our approach achieves a Length Variation Coefficient (LVC) of just 1.9%, the lowest among all tested models. This indicates exceptional stability in the length of generated content relative to its mean, significantly surpassing strong baselines like Deepseek-V3 (2.4%) and GPT-4omini (3.9%). In contrast, models such as Llama3.1 and LongWriter exhibit extremely high LVC values of 33.4% and 44.7% respectively, highlighting their unpredictability in output length. While our method’s Mean Length Accuracy of 49.2% is moderate, it is important to note that this is based on a much larger mean output of 1504 words, showing that our model produces consistently longer, stable text rather than strictly adhering to a shorter target. 

Regarding generation quality, our method excels across all metrics. It achieves a perfect Format Standard Deviation (FSD) score of 0.00, showing stable section counts across runs. This stands in sharp contrast to LongWriter, which has a larger FSD of 2.00 and on average produces only three of the five required sections. Furthermore, for structured tasks, our method attains a flawless 100% Structured Content Accuracy (SCA), a benchmark also met only by GPT-4omini and Claude-3.5-Sonnet. For unstructured content, our model’s Unstructured Content Accuracy (UCA) of 96.7% is on par with the top-performing models, confirming its high quality. 

In summary, our approach sets a new standard for reliable long-text generation. It uniquely combines state-of-the-art content quality and format adherence with unparalleled output stability, addressing the critical issue of volatility that affects many other leading models. 

35 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Output Length Volatility (Architecture)<br>Required Length Required Length Required Length Required Length<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Output Section Volatility (Architecture)<br>Required Sections Required Sections Required Sections Required Sections<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Target Performance GPT-4omini Claude-3.5-Snnoet Deepseek-R1 Deepseek-V3 Falcon3-Mamba-7B--Instruction<br>Qwen2.5-1.5B-Instruction Qwen2.5-7B-Instruction Llama3.1-8B-Instruction LongWriter-llama3.1-8B<br>Output Mean Length Output Mean Length Output Mean Length<br>Output Mean Length<br>Output Mean Sections Output Mean Sections Output Mean Sections Output Mean Sections<br><!-- End of picture text -->

_Figure 35._ Comparison of output control for various large language models on architecture generation tasks. The figure presents eight plots evaluating model performance across two languages (English and Chinese) and two complexity levels (simple and complex). The four columns correspond to the conditions: Simple-EN, Simple-CH, Complex-EN, and Complex-CH. The top row compares the actual mean output length against the required length. The bottom row compares the actual mean number of output sections against the required number of sections. In each plot, the solid lines represent the mean performance for each model, and the surrounding shaded areas indicate the volatility of the outputs. The dashed line indicates the target performance, where the model’s output perfectly matches the specified requirement. 

Table 15 extends the evaluation to a more demanding 10-section generation task, providing deeper insights into model scalability and robustness. The results from this scaled-up experiment further underscore the superior stability and quality of our proposed method, particularly as task complexity increases. 

Our approach continues to demonstrate exceptional control over its output. It maintains a very low Length Variation Coefficient (LVC) of 2.7%, second only to the highly stable Mamba model (1.6%). However, this stability is achieved while generating a mean output of 2478 words, more than double that of any other model, and with a strong Mean Length Accuracy (MLA) of 76.1%. This unique combination of producing lengthy, stable, and accurate outputs sets our method apart. In contrast, models like Llama3.1 and LongWriter become almost uncontrollably volatile at this scale, with LVC values soaring to 64.4% and 69.6% respectively. 

In the dimension of generation quality, our method’s performance is flawless. It achieves a perfect Format Standard Deviation (FSD) of 0.00 and a perfect Structured Content Accuracy (SCA) of 100.0%. This is a critical result, as several other strong models begin to falter at this increased length. For instance, Claude-3.5-Sonnet, which was perfect on the 5-section task, now shows significant format deviation (FSD of 2.36), and Llama3.1 also struggles to maintain the correct section count. While the unstructured content quality (UCA) remains high for our model at 96.4%, it is clear that maintaining structural integrity over longer generations is a key challenge that our method successfully overcomes. 

In conclusion, as the generation length and structural requirements increase, the advantages of our approach become even more pronounced. It consistently delivers high-quality, structurally perfect content with low volatility, while many other models exhibit a significant degradation in either stability or format adherence. 

The evaluation detailed in Table 16 assesses model performance on a highly demanding 20-section generation task. This increased complexity reveals significant trade-offs between output stability, content quality, and structural adherence, 

36 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Output Length Volatility (Code)<br>Required Length Required Length Required Length Required Length<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Output Section Volatility (Code)<br>Required Sections Required Sections Required Sections Required Sections<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Target Performance GPT-4omini Claude-3.5-Snnoet Deepseek-R1 Deepseek-V3 Falcon3-Mamba-7B--Instruction<br>Qwen2.5-1.5B-Instruction Qwen2.5-7B-Instruction Llama3.1-8B-Instruction LongWriter-llama3.1-8B<br>Output Mean Length Output Mean Length Output Mean Length<br>Output Mean Length<br>Output Mean Sections Output Mean Sections Output Mean Sections Output Mean Sections<br><!-- End of picture text -->

_Figure 36._ Comparison of output control for various large language models on Python code function generation tasks. The figure presents eight plots evaluating model performance across two languages (English and Chinese) and two complexity levels (simple and complex). The four columns correspond to the conditions: Simple-EN, Simple-CH, Complex-EN, and Complex-CH. The top row compares the actual mean output length against the required length. The bottom row compares the actual mean number of output sections against the required number of sections. In each plot, the solid lines represent the mean performance for each model, and the surrounding shaded areas indicate the volatility of the outputs. The dashed line indicates the target performance, where the model’s output perfectly matches the specified requirement. 

providing a more granular view of each model’s capabilities and limitations under substantial load. 

In terms of output stability, our method maintains a highly competitive Length Variation Coefficient (LVC) of 3.8%. While some models like Deepseek-R1 achieve even greater relative stability with an LVC of 2.0%, our model’s performance is notable as it is accomplished while generating by far the longest average output at 4235 words. Compared to another high-performing baseline, GPT-4omini, which has an LVC of 15.3%, our approach proves to be over 75% more stable in its relative output length. This demonstrates our model’s ability to control its generation reliably even when producing vast amounts of text, a stark contrast to models like Mamba-7B, whose stability collapses at this scale. 

When evaluating content quality, our model performs at the top tier. Its Structured Content Accuracy (SCA) of 98.0% is tied for the highest score, marginally outperforming the excellent result of Deepseek-R1 (97.0%). Similarly, its Unstructured Content Accuracy (UCA) of 92.0% is highly competitive. However, the data reveals a critical failure point for our method at this scale: structural integrity. Our model recorded a Format Standard Deviation (FSD) of 8.23, indicating unstable section counts across runs, and generated only 15.25 sections on average. This performance is poor compared to models like Deepseek-R1 and GPT-4omini, which maintained stable section counts with a FSD of 0.00. 

In conclusion, the 20-section task highlights that while our method excels in generating high-quality content at an unprecedented scale with low relative volatility, its ability to follow rigid structural rules can break down under extreme pressure. This presents a crucial area for future improvement, contrasting with models like Deepseek-R1 that provide a more balanced, albeit less lengthy, performance across all metrics. 

The results presented in Table 17, derived from an extreme 50-section generation task, effectively push the models to their operational limits. At this substantial scale, most models experience a severe degradation in performance, highlighting the 

37 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Output Length Volatility (Math)<br>Required Length Required Length Required Length Required Length<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Output Section Volatility (Math)<br>Required Sections Required Sections Required Sections Required Sections<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Target Performance GPT-4omini Claude-3.5-Snnoet Deepseek-R1 Deepseek-V3 Falcon3-Mamba-7B--Instruction<br>Qwen2.5-1.5B-Instruction Qwen2.5-7B-Instruction Llama3.1-8B-Instruction LongWriter-llama3.1-8B<br>Output Mean Length Output Mean Length Output Mean Length<br>Output Mean Length<br>Output Mean Sections Output Mean Sections Output Mean Sections Output Mean Sections<br><!-- End of picture text -->

_Figure 37._ Comparison of output control for various large language models on math latex function generation tasks. The figure presents eight plots evaluating model performance across two languages (English and Chinese) and two complexity levels (simple and complex). The four columns correspond to the conditions: Simple-EN, Simple-CH, Complex-EN, and Complex-CH. The top row compares the actual mean output length against the required length. The bottom row compares the actual mean number of output sections against the required number of sections. In each plot, the solid lines represent the mean performance for each model, and the surrounding shaded areas indicate the volatility of the outputs. The dashed line indicates the target performance, where the model’s output perfectly matches the specified requirement. 

immense challenge of maintaining coherence, stability, and structural integrity over very long contexts. In this demanding scenario, our proposed method and Deepseek-V3 emerge as the only two models capable of delivering high-quality results. 

A direct comparison reveals the distinct advantages of our approach. In terms of stability, our model achieves a Length Variation Coefficient (LVC) of 3.7%, a figure that is over 30% lower than Deepseek-V3’s LVC of 5.3%. This superior stability is all the more impressive given that our model generated an average of 8056 words, more than four times the output length of Deepseek-V3. Furthermore, our model’s Mean Length Accuracy (MLA) of 80.5% far surpasses Deepseek-V3’s 19.0%, indicating our output length is significantly closer to the intended target. For content fidelity, our model’s Structured Content Accuracy (SCA) of 99.5% is approximately 1.1% higher than Deepseek-V3’s already excellent 98.4%. 

While Deepseek-V3 achieves perfect structural integrity by delivering all 50 sections with no section-count variation (FSD of 0.00), our model shows a minor deviation, averaging 45 sections (FSD of 2.50). However, this slight shortfall in section count is offset by its superior performance across stability, length accuracy, and content quality. The widespread failure of other prominent models, most of which could not generate even a third of the required sections, contextualizes the exceptional performance of these two top-tier models. 

In conclusion, at the frontier of long-text generation, our method demonstrates a state-of-the-art capability, producing outputs of unprecedented length with superior stability and content accuracy, establishing its leadership in extreme-scale generative tasks. 

The comprehensive results from the 100-section generation task, detailed in Table 18, serve to starkly differentiate the capabilities of our proposed method from all evaluated baseline models. While the baselines universally struggle to cope with the task’s demanding scale, our approach demonstrates a significant leap forward in long-context generation, particularly in 

38 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Output Length Volatility (Company Info)<br>Required Length Required Length Required Length Required Length<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Output Section Volatility (Company Info)<br>Required Sections Required Sections Required Sections Required Sections<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Target Performance GPT-4omini Claude-3.5-Snnoet Deepseek-R1 Deepseek-V3 Falcon3-Mamba-7B--Instruction<br>Qwen2.5-1.5B-Instruction Qwen2.5-7B-Instruction Llama3.1-8B-Instruction LongWriter-llama3.1-8B<br>Output Mean Length Output Mean Length Output Mean Length<br>Output Mean Length<br>Output Mean Sections Output Mean Sections Output Mean Sections Output Mean Sections<br><!-- End of picture text -->

_Figure 38._ Comparison of output control for various large language models on company info generation tasks. The figure presents eight plots evaluating model performance across two languages (English and Chinese) and two complexity levels (simple and complex). The four columns correspond to the conditions: Simple-EN, Simple-CH, Complex-EN, and Complex-CH. The top row compares the actual mean output length against the required length. The bottom row compares the actual mean number of output sections against the required number of sections. In each plot, the solid lines represent the mean performance for each model, and the surrounding shaded areas indicate the volatility of the outputs. The dashed line indicates the target performance, where the model’s output perfectly matches the specified requirement. 

### task completion and content accuracy. 

The most critical distinction lies in the ability to maintain structural integrity. Our method successfully generated an average of 88.00 sections, effectively completing the vast majority of the task. This performance dwarfs that of the best baseline, LongWriter-8B, which produced only 45.00 sections. This means our approach generated over 95% more of the required structured content than the strongest competitor, nearly doubling its effective output. Other powerful models like GPT-4o mini and Deepseek-V3 failed much earlier, delivering less than a quarter of the required sections and underscoring their limitations at this scale. 

Furthermore, our model achieved this superior structural output without sacrificing quality. It recorded a perfect 100% Structured Content Accuracy (SCA) across the 88 sections it produced. This combination of scale and accuracy is unique; no other model came close to this performance. For instance, the baseline with the next highest section count, LongWriter-8B, had a comparatively poor SCA of only 32.6%. While some models like Qwen2.5-7B posted a high SCA, it was on a trivial output of only 10 sections, highlighting an inability to maintain quality at scale. 

Finally, this state-of-the-art performance in quality and structure was achieved while generating an enormous average output of 15,651 words with a reasonable Length Variation Coefficient (LVC) of 14.02%. In conclusion, our method demonstrates a paradigm shift, successfully balancing the competing demands of extreme length, perfect content accuracy, and stable generation far beyond the capabilities of current baseline models. 

Table 19 details the results of the final and most rigorous evaluation: a 200-section generation task. This extreme stress test is designed to push models far beyond their conventional limits, and the results clearly demonstrate a near-universal failure among all baseline models. In this challenging environment, our proposed method stands alone in its ability to handle the 

39 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Output Length Volatility (User Info)<br>Required Length Required Length Required Length Required Length<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Output Section Volatility (User Info)<br>Required Sections Required Sections Required Sections Required Sections<br>Simple-EN Simple-CH Complex-EN Complex-CH<br>Target Performance GPT-4omini Claude-3.5-Snnoet Deepseek-R1 Deepseek-V3 Falcon3-Mamba-7B--Instruction<br>Qwen2.5-1.5B-Instruction Qwen2.5-7B-Instruction Llama3.1-8B-Instruction LongWriter-llama3.1-8B<br>Output Mean Length Output Mean Length Output Mean Length<br>Output Mean Length<br>Output Mean Sections Output Mean Sections Output Mean Sections Output Mean Sections<br><!-- End of picture text -->

_Figure 39._ Comparison of output control for various large language models on user info generation tasks. The figure presents eight plots evaluating model performance across two languages (English and Chinese) and two complexity levels (simple and complex). The four columns correspond to the conditions: Simple-EN, Simple-CH, Complex-EN, and Complex-CH. The top row compares the actual mean output length against the required length. The bottom row compares the actual mean number of output sections against the required number of sections. In each plot, the solid lines represent the mean performance for each model, and the surrounding shaded areas indicate the volatility of the outputs. The dashed line indicates the target performance, where the model’s output perfectly matches the specified requirement. 

### task’s immense scale and complexity. 

The performance of the baseline models collapses under this load. Section-count statistics reveal that even the most powerful models failed to generate a meaningful portion of the required content. For instance, GPT-4omini produced an average of only 23 sections, while Deepseek-V3 managed just 17. The data also highlights a potential for misinterpretation; models like Llama3.1 report a near-perfect Structured Content Accuracy (SCA) of 99.7%, but this accuracy is measured on a trivial output of only two to three sections, indicating a complete failure to adhere to the primary task constraint of generating 200 sections. 

In stark contrast, our method is the only one to successfully navigate this challenge. It generated an average of 147.2 sections out of the required 200, producing over 4.6 times more of the target content than the next-best model, LongWriter, which averaged only 31.75 sections. Crucially, this massive output was generated with exceptional quality, achieving a 90.5% SCA and an 87.0% Unstructured Content Accuracy (UCA). Furthermore, our model maintained a commendable Length Variation Coefficient (LVC) of 11.85% across an unprecedented average output length of over 31,000 words, demonstrating robust control at a scale where other models falter. 

In conclusion, the 200-section task decisively establishes the state-of-the-art capability of our approach. It is the only evaluated method that successfully scales to extreme-length generation, delivering the vast majority of the required content while preserving high levels of accuracy and stability. 

The final evaluation detailed in Table 20 subjects the models to an immense 500-section generation task. This extreme benchmark pushes every model beyond its designed limits, revealing distinct modes of failure and decisively highlighting the unique resilience and state-of-the-art capability of our approach. At this scale, a clear distinction emerges between 

40 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

_Table 14._ Performance comparison of evaluated models on a 5-section generation task, conducted in English under simple difficulty settings. Representative results are shown for an unstructured task (Story) and a structured task (Code Function). For the LSD and FSD metrics, the values in parentheses provide context by showing the generated mean length (in words) and mean section count, respectively. The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Model**|**Leng **|**th Volatility**|||**GenerationQuality**||
|---|---|---|---|---|---|---|
||**LSD**(_↓_)|**LVC**(_↓_)|**MLA**(_↑_)|**FSD**(_↓_)|**SCA**(_↑_)|**UCA**(_↑_)|
|GPT-4omini|23.16 (590)|3.9%|59.0%|0.00 (5.00)|100.0% (_±_0_._0%)|97.3% (_±_2_._5%)|
|Claude-3.5-Sonnet|45.99 (437)|10.5%|43.7%|0.00 (5.00)|100.0% (_±_0_._0%)|94.7% (_±_3_._4%)|
|Deepseek-R1|143.81 (923)|15.6%|92.3%|0.00 (5.00)|84.0% (_±_8_._0%)|98.0% (_±_1_._6%)|
|Deepseek-V3|13.59 (562)|2.4%|56.2%|0.00 (5.00)|80.0% (_±_0_._0%)|95.3% (_±_4_._5%)|
|Mamba-7B|74.77 (400)|18.7%|40.0%|0.00 (5.00)|84.0% (_±_15_._0%)|87.3% (_±_9_._3%)|
|Qwen2.5-1.5B|82.10 (249)|32.9%|24.9%|0.00 (5.00)|68.0% (_±_24_._0%)|78.0% (_±_4_._0%)|
|Qwen2.5-7B|21.12 (495)|4.3%|49.5%|0.00 (5.00)|88.0% (_±_9_._8%)|95.3% (_±_6_._2%)|
|Llama3.1-8B|202.53 (606)|33.4%|60.6%|0.94 (4.33)|68.0% (_±_24_._0%)|88.0% (_±_7_._5%)|
|LongWriter-8B|262.46 (587)|44.7%|58.7%|2.00 (3.00)|80.0% (_±_0_._0%)|92.7% (_±_4_._9%)|
|Ours|28.35 (1504)|1.9%|49.2%|0.00 (5.00)|100.0% (_±_0_._0%)|96.7% (_±_2_._9%)|



_Table 15._ Performance comparison of evaluated models on a 10-section generation task, conducted in English under simple difficulty settings. Representative results are shown for an unstructured task (Story) and a structured task (Code Function). For the LSD and FSD metrics, the values in parentheses provide context by showing the generated mean length (in words) and mean section count, respectively. The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Model**|**Lengt **|**h Volatility**|||**GenerationQualit**|**y**|
|---|---|---|---|---|---|---|
||**LSD**(_↓_)|**LVC**(_↓_)|**MLA**(_↑_)|**FSD**(_↓_)|**SCA**(_↑_)|**UCA**(_↑_)|
|GPT-4omini|41.35 (1066)|3.9%|53.3%|0.00 (10.00)|96.0% (_±_4_._9%)|92.0% (_±_3_._4%)|
|Claude-3.5-Sonnet|200.53 (696)|28.8%|34.8%|2.36 (8.33)|100.0% (_±_0_._0%)|98.0% (_±_2_._7%)|
|Deepseek-R1|39.42 (1220)|3.2%|61.0%|0.00 (10.00)|92.0% (_±_4_._0%)|98.0% (_±_1_._6%)|
|Deepseek-V3|23.61 (827)|2.9%|41.4%|0.00 (10.00)|90.0% (_±_0_._0%)|94.0% (_±_3_._9%)|
|Mamba-7B|9.90 (607)|1.6%|30.4%|0.00 (10.00)|90.0% (_±_0_._0%)|80.7% (_±_12_._5%)|
|Qwen2.5-1.5B|319.44 (656)|48.7%|32.8%|0.00 (10.00)|90.0% (_±_0_._0%)|82.7% (_±_12_._5%)|
|Qwen2.5-7B|136.05 (745)|18.3%|37.2%|0.00 (10.00)|90.0% (_±_0_._0%)|94.0% (_±_2_._5%)|
|Llama3.1-8B|418.58 (650)|64.4%|32.5%|3.30 (5.33)|98.0% (_±_4_._0%)|91.3% (_±_5_._0%)|
|LongWriter-8B|956.53 (1374)|69.6%|68.7%|4.24 (7.00)|80.0% (_±_15_._5%)|86.7% (_±_11_._0%)|
|Ours|67.35 (2478)|2.7%|76.1%|0.00 (10.00)|100.0% (_±_0_._00%)|96.4% (_±_11_._0%)|



models that fail gracefully and those that attempt the task. 

Interestingly, powerful closed-source models like GPT 4o mini and Claude-3.5-Sonnet exhibit what can be described as an ”intelligent failure”. Rather than attempting to generate the full 500 sections, a task they likely identify as beyond their context limits, they produce a severely truncated output, averaging only 19 and 2 sections, respectively. This behavior suggests a sophisticated mechanism that opts to provide a summary or structural outline instead of failing catastrophically mid-generation. Other baseline models either fail early or, like LongWriter, attempt to meet the length requirement but completely lose structural control, resulting in long but incoherent output. 

In this landscape of widespread failure, our method is the only one that successfully rises to the challenge. It is the sole model to generate a substantial portion of the request, delivering an average of 327.2 sections. This is an unparalleled achievement, representing nearly 20 times more of the required content than the next closest competitor, LongWriter, which produced only 16.5 sections. Crucially, our model maintains a respectable Structured Content Accuracy (SCA) of 66.8% and Unstructured Content Accuracy (UCA) of 82.0% across a massive average output of nearly 60,000 words. Its Length Variation Coefficient (LVC) of 8.5% is the most meaningful stability metric in the table, as it is the only one tied to a successful, large-scale generation. 

In conclusion, the 500-section task proves that our method operates in a class of its own. It is the only evaluated approach 

41 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

_Table 16._ Performance comparison of evaluated models on a 20-section generation task, conducted in English under simple difficulty settings. Representative results are shown for an unstructured task (Story) and a structured task (Code Function). For the LSD and FSD metrics, the values in parentheses provide context by showing the generated mean length (in words) and mean section count, respectively. The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Model**|**Lengt **|**h Volatility**|||**GenerationQualit**|**y**|
|---|---|---|---|---|---|---|
||**LSD**(_↓_)|**LVC**(_↓_)|**MLA**(_↑_)|**FSD**(_↓_)|**SCA**(_↑_)|**UCA**(_↑_)|
|GPT-4omini|317.35 (2068)|15.3%|51.7%|0.00 (20.00)|98.0% (_±_2_._4%)|92.0% (_±_1_._6%)|
|Claude-3.5-Sonnet|13.57 (181)|7.5%|4.5%|0.47 (2.67)|100.0% (_±_0_._0%)|88.7% (_±_4_._5%)|
|Deepseek-R1|37.42 (1853)|2.0%|46.3%|0.00 (20.00)|97.0% (_±_2_._4%)|93.3% (_±_6_._0%)|
|Deepseek-V3|130.08 (1168)|11.1%|29.2%|0.00 (20.00)|95.0% (_±_0_._0%)|92.0% (_±_5_._8%)|
|Mamba-7B|282.37 (351)|80.5%|8.8%|4.00 (10.00)|93.0% (_±_2_._4%)|76.0% (_±_4_._9%)|
|Qwen2.5-1.5B|279.49 (414)|67.5%|10.4%|8.53 (10.50)|94.0% (_±_3_._7%)|81.3% (_±_4_._5%)|
|Qwen2.5-7B|104.34 (915)|11.4%|22.9%|0.00 (20.00)|95.0% (_±_0_._0%)|92.0% (_±_7_._5%)|
|Llama3.1-8B|4.92 (268)|1.8%|6.7%|0.47 (2.67)|98.0% (_±_2_._4%)|88.7% (_±_8_._1%)|
|LongWriter-8B|759.89 (3713)|20.5%|92.8%|8.23 (15.25)|92.0% (_±_6_._0%)|72.0% (_±_13_._1%)|
|Ours|159.63 (4235)|3.8%|92.8%|8.23 (15.25)|98.0% (_±_2_._0%)|92.0% (_±_7_._1%)|



_Table 17._ Performance comparison of evaluated models on a 50-section generation task, conducted in English under simple difficulty settings. Representative results are shown for an unstructured task (Story) and a structured task (Code Function). For the LSD and FSD metrics, the values in parentheses provide context by showing the generated mean length (in words) and mean section count, respectively. The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Model**|**Lengt **<br>|**h Volatility**<br>|||**GenerationQualit**<br>|**y**<br>|
|---|---|---|---|---|---|---|
||**LSD**(_↓_)|**LVC**(_↓_)|**MLA**(_↑_)|**FSD**(_↓_)|**SCA**(_↑_)|**UCA**(_↑_)|
|GPT-4omini|418.82 (5526)|7.6%|55.3%|4.78 (41.67)|79.6% (_±_25_._0%)|77.3% (_±_12_._9%)|
|Claude-3.5-Sonnet|10.62 (155)|6.8%|1.6%|0.00 (2.00)|11.2% (_±_4_._7%)|85.3% (_±_5_._8%)|
|Deepseek-R1|463.27 (830)|55.8%|8.3%|0.00 (3.00)|99.6% (_±_0_._8%)|90.7% (_±_3_._9%)|
|Deepseek-V3|100.70 (1895)|5.3%|19.0%|0.00 (50.00)|98.4% (_±_0_._8%)|90.7% (_±_8_._8%)|
|Mamba-7B|620.80 (1518)|40.9%|15.2%|18.86 (36.67)|91.2% (_±_15_._6%)|78.0% (_±_7_._2%)|
|Qwen2.5-1.5B|425.01 (636)|66.8%|6.4%|15.58 (15.00)|29.2% (_±_33_._6%)|78.7% (_±_17_._1%)|
|Qwen2.5-7B|302.55 (1367)|22.1%|13.7%|9.43 (43.33)|98.8% (_±_1_._6%)|89.3% (_±_10_._2%)|
|Llama3.1-8B|77.15 (277)|27.8%|2.8%|1.25 (3.33)|99.2% (_±_1_._0%)|86.0% (_±_19_._0%)|
|LongWriter-8B|3918.92 (5148)|76.1%|51.5%|21.91 (38.75)|71.6% (_±_30_._0%)|74.7% (_±_10_._9%)|
|Ours|297.28 (8056)|3.7%|80.5%|2.50 (45.00)|99.5% (_±_0_._5%)|90.2% (_±_5_._5%)|



capable of scaling to extreme-length tasks while substantially preserving structural integrity and content quality, confirming its breakthrough status in long-context generation. 

The performance evaluation detailed in Table 21 shifts the focus to different task domains—specifically unstructured Diary generation and structured Math Latex generation. By comparing these results to the previous evaluation on Story and Code tasks, we can analyze the significant impact that task type has on the long-context capabilities of baseline models, even when the required length and complexity remain constant at 100 sections. 

The overall difficulty of the 100-section benchmark remains evident, with most models still failing to complete the task. Powerful closed-source models like GPT-4o mini and Claude-3.5-Sonnet continue their pattern of failing early, generating only a small fraction of the required sections. This consistent behavior across different domains suggests their refusal to handle extreme-length requests is a core aspect of their operational logic, rather than a task-specific issue. 

However, the most striking finding is the dramatic performance shift of specific models when the task changes. Qwen2.5-7B, which produced only about 10 sections on the Code task, demonstrates a remarkable improvement on the Math task, successfully generating an average of 79.33 sections. This represents a nearly eight-fold increase in effective output, making it the top-performing baseline by a significant margin. Crucially, it maintained a near-perfect Structured Content Accuracy of 99.4% across this vastly expanded output. This suggests the highly logical and formal syntax of LaTeX aligns better with 

42 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

_Table 18._ Performance comparison of evaluated models on a 100-section generation task, conducted in English under simple difficulty settings. Representative results are shown for an unstructured task (Story) and a structured task (Code Function). For the LSD and FSD metrics, the values in parentheses provide context by showing the generated mean length (in words) and mean section count, respectively. The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Model**|**Lengt **|**h Volatility**|||**GenerationQualit**|**y**|
|---|---|---|---|---|---|---|
||**LSD**(_↓_)|**LVC**(_↓_)|**MLA**(_↑_)|**FSD**(_↓_)|**SCA**(_↑_)|**UCA**(_↑_)|
|GPT-4o mini|325.65 (959)|33.9%|4.8%|1.41 (7.00)|84.6% (_±_30_._8%)|86.7% (_±_6_._7%)|
|Claude-3.5-Sonnet|3.30 (176)|1.9%|0.9%|0.00 (2.00)|3.0% (_±_0_._0%)|88.7% (_±_2_._7%)|
|Deepseek-R1|103.30 (1198)|8.6%|6.0%|1.25 (4.33)|35.0% (_±_13_._2%)|93.3% (_±_3_._7%)|
|Deepseek-V3|40.76 (1854)|2.2%|9.3%|1.70 (20.67)|48.6% (_±_3_._8%)|84.7% (_±_3_._4%)|
|Mamba-7B|715.98 (1291)|55.5%|6.5%|41.72 (40.75)|66.8% (_±_21_._9%)|76.0% (_±_17_._3%)|
|Qwen2.5-1.5B|27.78 (142)|19.6%|0.7%|0.47 (1.67)|15.6% (_±_24_._0%)|84.0% (_±_7_._1%)|
|Qwen2.5-7B|75.87 (445)|17.0%|2.2%|2.05 (10.33)|99.8% (_±_0_._4%)|86.7% (_±_7_._6%)|
|Llama3.1-8B|92.77 (350)|26.5%|1.7%|0.94 (4.33)|92.4% (_±_14_._2%)|82.0% (_±_18_._9%)|
|LongWriter-8B|2866.29 (6320)|45.4%|31.6%|21.42 (45.00)|32.6% (_±_31_._9%)|66.7% (_±_16_._5%)|
|Ours|2194.23 (15651)|14.02%|78.25%|7.24 (88.00)|100% (_±_0%)|86.7% (_±_16_._5%)|



_Table 19._ Performance comparison of evaluated models on a 200-section generation task, conducted in English under simple difficulty settings. Representative results are shown for an unstructured task (Story) and a structured task (Code Function). For the LSD and FSD metrics, the values in parentheses provide context by showing the generated mean length (in words) and mean section count, respectively. The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Model**|**Lengt **|**h Volatility**|||**GenerationQualit**|**y**|
|---|---|---|---|---|---|---|
||**LSD**(_↓_)|**LVC**(_↓_)|**MLA**(_↑_)|**FSD**(_↓_)|**SCA**(_↑_)|**UCA**(_↑_)|
|GPT-4omini|343.48 (5594)|6.1%|14.0%|1.70 (23.33)|60.6% (_±_39_._3%)|80.7% (_±_6_._8%)|
|Claude-3.5-Sonnet|3.86 (196)|2.0%|0.5%|0.00 (2.00)|1.5% (_±_0_._0%)|88.7% (_±_7_._5%)|
|Deepseek-R1|168.55 (1360)|12.4%|3.4%|1.25 (4.67)|8.0% (_±_2_._4%)|92.7% (_±_5_._3%)|
|Deepseek-V3|415.16 (1530)|27.1%|3.8%|4.71 (16.67)|22.2% (_±_2_._7%)|88.7% (_±_12_._8%)|
|Mamba-7B|37.06 (152)|24.3%|0.4%|2.00 (8.00)|54.0% (_±_26_._9%)|78.7% (_±_7_._8%)|
|Qwen2.5-1.5B|141.80 (355)|40.0%|0.9%|2.36 (2.67)|22.1% (_±_38_._9%)|88.7% (_±_5_._4%)|
|Qwen2.5-7B|127.46 (571)|22.3%|1.4%|3.30 (8.33)|45.0% (_±_44_._9%)|86.0% (_±_20_._0%)|
|Llama3.1-8B|36.55 (301)|12.1%|0.8%|0.47 (2.67)|99.7% (_±_0_._6%)|85.3% (_±_7_._8%)|
|LongWriter-8B|2858.29 (6353)|45.0%|15.9%|17.30 (31.75)|30.5% (_±_36_._2%)|66.0% (_±_16_._7%)|
|Ours|3743.92 (31582)|11.85%|78.96%|5.00 (147.20)|90.5% (_±_5_._2%)|87.0% (_±_10_._4%)|



its capabilities than the more abstract structure of code generation. 

Other models also show notable changes. LongWriter-8B, while producing a similar number of sections as before, sees its SCA score improve dramatically from 32.6% on the Code task to 82.0% on the Math task. Conversely, Mamba-7B generates more sections but with a lower accuracy. In conclusion, these results prove that model performance at scale is not monolithic; it is highly dependent on the specific structural and logical demands of the task, revealing unique strengths and weaknesses that are not apparent from a single benchmark. 

43 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 

_Table 20._ Performance comparison of evaluated models on a 500-section generation task, conducted in English under simple difficulty settings. Representative results are shown for an unstructured task (Story) and a structured task (Code Function). For the LSD and FSD metrics, the values in parentheses provide context by showing the generated mean length (in words) and mean section count, respectively. The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Model**|**Length**|**Volatility**|||**GenerationQualit**|**y**|
|---|---|---|---|---|---|---|
||**LSD**(_↓_)|**LVC**(_↓_)|**MLA**(_↑_)|**FSD**(_↓_)|**SCA**(_↑_)|**UCA**(_↑_)|
|GPT-4omini|2332.12 (3670)|63.5%|3.7%|13.07 (19.33)|32.6% (_±_18_._1%)|82.7% (_±_12_._9%)|
|Claude-3.5-Sonnet|30.68 (188)|16.3%|0.2%|0.71 (2.00)|0.6% (_±_0_._0%)|83.3% (_±_3_._7%)|
|Deepseek-R1|93.77 (1018)|9.2%|1.0%|0.82 (3.00)|3.4% (_±_1_._2%)|94.7% (_±_4_._0%)|
|Deepseek-V3|110.80 (1357)|8.2%|1.4%|3.14 (9.33)|9.4% (_±_1_._1%)|82.7% (_±_1_._3%)|
|Mamba-7B|8164.97 (30667)|26.6%|30.7%|4.90 (10.00)|20.8% (_±_11_._4%)|54.0% (_±_14_._7%)|
|Qwen2.5-1.5B|22.10 (151)|14.7%|0.2%|0.49 (1.00)|1.8% (_±_1_._1%)|76.0% (_±_16_._7%)|
|Qwen2.5-7B|112.34 (516)|21.77|0.5%|0.98(3.00)|33.7% (_±_39_._1%)|78.7% (_±_6_._2%)|
|Llama3.1-8B|25.69 (294)|8.7%|0.3%|0.75 (3.33)|28.2% (_±_39_._1%)|86.0% (_±_5_._3%)|
|LongWriter-8B|10083.17 (50604)|19.9%|50.6%|7.78 (16.50)|26.8% (_±_27_._1%)|62.0% (_±_15_._4%)|
|Ours|5078.4 (59534)|8.5%|59.5%|12.44 (327.20)|66.8% (_±_17_._5%)|82.0% (_±_5_._4%)|



_Table 21._ Performance comparison of evaluated models on a 100-section generation task, conducted in English under simple difficulty settings. Representative results are shown for an unstructured task (Diary) and a structured task (Math Latex Function). For the LSD and FSD metrics, the values in parentheses provide context by showing the generated mean length (in words) and mean section count, respectively. The “ _±_ ” values represent the standard deviation. The arrows ( _↑_ / _↓_ ) indicate whether higher or lower values are preferable for each metric. 

|**Model**|**Lengt **<br>|**h Volatility**<br>|||**GenerationQualit**<br>|**y**<br>|
|---|---|---|---|---|---|---|
||**LSD**(_↓_)|**LVC**(_↓_)|**MLA**(_↑_)|**FSD**(_↓_)|**SCA**(_↑_)|**UCA**(_↑_)|
|GPT-4omini|2395.67 (2489)|96.2%|12.4%|21.68 (22.33)|99.8% (_±_0_._4%)|96.7% (_±_3_._7%)|
|Claude-3.5.5-Sonnet|38.18 (303)|12.6%|1.5%|0.00 (2.00)|11.0% (_±_2_._0%)|92.0% (_±_4_._5%)|
|Deepseek-R1|271.73 (1626)|16.7%|8.1%|0.47 (6.33)|71.0% (_±_34_._1%)|98.0% (_±_4_._0%)|
|Deepseek-V3|546.33 (853)|64.0%|4.3%|9.53 (12.33)|77.4% (_±_4_._2%)|86.7% (_±_6_._0%)|
|Mamba-7B|274.94 (934)|29.4%|4.7%|57.59 (64.25)|44.2% (_±_45_._7%)|79.2% (_±_14_._8%)|
|Qwen2.5-1.5B|32.06 (177)|18.1%|0.9%|0.00 (1.00)|5.6% (_±_4_._1%)|82.7% (_±_4_._9%)|
|Qwen2.5-7B|1155.46 (6999)|16.5%|35.0%|29.23 (79.33)|99.4% (_±_0_._8%)|80.7% (_±_4_._9%)|
|Llama3.1-8B|265.02 (632)|42.0%|3.2%|4.11 (6.67)|85.0% (_±_24_._7%)|84.0% (_±_15_._8%)|
|LongWriter-8B|3484.67 (4819)|72.3%|24.1%|40.91 (46.00)|82.0% (_±_29_._6%)|83.3% (_±_10_._1%)|



44 

**On Stable Long-Form Generation: Benchmarking and Mitigating Length Volatility** 



<!-- Start of picture text -->
Qwen3+Ours:<br>“Chapter 327, …”<br>Qwen3: “Chapter 26, …”<br>Required Sections<br>Output Mean Sections<br><!-- End of picture text -->

_Figure 40._ Section volatility of the model with our method. Baseline models often fail to generate a sufficient number of sections, whereas our model generates more sections with greater stability. 



<!-- Start of picture text -->
CH-Complex CH-Simple EN-Complex EN-Simple<br>Required Length<br>(a) GPT-4omini<br>Required Length<br>(b) Qwen2.5-7B<br>Accuracy<br>Accuracy<br><!-- End of picture text -->

_Figure 41._ Code Generation Accuracy Across Different Length Requirements. This figure illustrates the performance of (a) GPT-4omini and (b) Qwen2.5-7B across different languages (CH/EN) and instruction complexities (Simple/Complex). Two main conclusions can be drawn from the figure: First, as the required output length increases, the code generation accuracy of both models shows an overall downward trend. Second, the impact of instruction complexity on generation quality varies by model and language, under simple instructions, some models (such as Qwen2.5-7B on the English task) exhibit relatively lower accuracy, which may be attributed to instruction ambiguity. 

45 

