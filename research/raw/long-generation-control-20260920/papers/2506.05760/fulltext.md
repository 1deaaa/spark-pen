# **Writing-RL: Advancing Long-form Writing via Adaptive Curriculum Reinforcement Learning** 

**Xuanyu Lei**<sup>**1,2**</sup> **, Chenliang Li**<sup>**3**</sup> **, Yuning Wu**<sup>**3**</sup> **, Kaiming Liu**<sup>**2**</sup> **, Weizhou Shen**<sup>**3**</sup> **, Peng Li**<sup>**1,**</sup><sup>_†_</sup> , **Ming Yan**<sup>**3,**</sup><sup>_†_</sup> , **Fei Huang**<sup>**3**</sup> , **Ya-Qin Zhang**<sup>**1**</sup> , **Yang Liu**<sup>**1,2,**</sup><sup>_†_</sup> 

1Institute for AI Industry Research (AIR), Tsinghua University, Beijing, China 2Dept. of Comp. Sci. & Tech., Institute for AI, Tsinghua University, Beijing, China 

3Institute of Intelligent Computing, Alibaba Group leixy24@mails.tsinghua.edu.cn, lipeng@air.tsinghua.edu.cn ym119608@alibaba-inc.com, liuyang2011@tsinghua.edu.cn 

## **Abstract** 

Recent advances in Large Language Models (LLMs) have enabled strong performance in long-form writing, but current training paradigms remain limited: Supervised FineTuning (SFT) remains constrained by data saturation and performance ceilings, while Reinforcement Learning with Verifiable Reward (RLVR), though successful in verifiable domains like math and code, cannot be directly migrated to open-ended long-form writing due to a lack of ground-truths. To further advance long-form writing, we present **Writing-RL** : an _Adaptive Curriculum Reinforcement Learning_ framework to advance long-form writing capabilities beyond SFT. The framework consists of three key components: _Margin-aware Data Selection_ strategy that prioritizes samples with high learning potential, _Pairwise Comparison Reward_ mechanism that provides discriminative learning signals in the absence of verifiable rewards, and _Dynamic Reference Scheduling_ approach, which plays a critical role by adaptively adjusting task difficulty based on evolving model performance. Experiments on 7B-scale writer models show that Writing-RL effectively improves long-form writing performance over strong SFT baselines. Furthermore, we observe that models trained with long-output RL generalize surprisingly well to long-input reasoning tasks, potentially offering a promising perspective for rethinking long-context training. 

## **1 Introduction** 

Recent years have witnessed the remarkable advance of Large Language Models (LLMs) (OpenAI, 2023; DeepSeek-AI et al., 2025; Zhao et al., 

> _†_ Corresponding Authors. 

> _‡_ Code is released at https://github.com/ Tongyi-Zhiwen/Writing-RL. 

2023) to follow complicated instructions and provide helpful responses. Among their impressive capabilities, long-form writing, which aims to generate long and high-quality articles, has drawn increasing attention (Wu et al., 2025b; Bai et al., 2024b; Wu et al., 2025c) due to its broad practical applications. 

However, generating articles of both sufficient length and high quality is non-trivial for current LLMs. Previous research has identified several challenges in employing LLMs for long-form generation, including inherently limited output ceiling (Bai et al., 2024b; Tu et al., 2025) and performance degradation as output length grows (Wu et al., 2025c; Tu et al., 2025). To address these issues, recent efforts perform targeted Supervised Fine-Tuning (SFT) on LLMs to extend their output lengths, with long-generation datasets constructed by iterative agent pipelines (Bai et al., 2024b; Quan et al., 2024; Wu et al., 2025c) or instruction backtranslation (Pham et al., 2024; Wang et al., 2024). Though effective, these approaches introduce a heavy burden of dataset construction due to the broad coverage of writing tasks and potential copyright issues (Maini et al., 2024) when incorporating human-written texts. Furthermore, training LLMs to imitate the collected long-generation responses inherently imposes a capability upper bound determined by teacher models or human experts, which may cause data saturation and sample inefficiency. 

Meanwhile, recent progress of Reinforcement Learning (RL) with Verifiable Rewards (DeepSeekAI et al., 2025; Team et al., 2025; Yuan et al., 2025) in reasoning-intensive areas reveals a promising direction to advance model capabilities beyond SFT. In long-form writing, however, the lack of ground truths prevents a straightforward transfer of these successes. Wu et al. (2025a) utilize static reward models for grading, failing to dynamically adapt to evolving model capability. Overall, adaptive online RL for long-form writing remains under-explored 

1 



<!-- Start of picture text -->
Margin-aware Data Selection Dynamic Reference Scheduling<br>Writing Queries Pairwise Comparison Reward Evolving Model Capability<br>Response  Higher-Quality Reference<br>2. Pairwise  Helpful ? is Better Increasing Task Difficulty<br>Q1 Q2 Q3 Q4 Rewarding OR<br>Correct ? 4. Reference Update<br>Rπ Rπ Larger Learning Potential Larger Margin indicates  LLM Judge … ? Referenceis Better When Model WinsLevel Up! ……<br>Reference 3 -> 4<br>R …<br>R … Rπ 3. Policy  Ref. 5: Excellent<br>(Current)  Optimization<br>Reference 3<br>Rbest<br>Reward = 0<br>Ref. 4: Strong Quality<br>R1 Model Response Reward = 1<br>R …<br>R … 1. Policy Rollout (Current) Reference 3: Good Quality<br>Rbest<br>Rbest Writing Query<br>Selected Rbest<br>Reference 2: Moderate Quality<br>Reference Selected Training Set<br>Quality Q2 => R1 < R2 < … < Rn<br>Reference 1: Fair Quality<br>Q4 => R1 < R2 < … < Rn<br><!-- End of picture text -->

Figure 1: Overall framework of **Writing-RL** . 1) _Margin-aware Data Selection_ : prioritizes samples with high learning potential; 2) _Pairwise Comparison Reward_ : provides more discriminative reward signals; 3) _Dynamic Reference Scheduling_ : adaptively incentivizes the model to surpass progressively stronger references. 

and presents several challenges: 

- **Data Selection** : Data quality and difficulty play a critical role in eliciting model potential. However, the optimal approach for selecting data for RL in long-form writing tasks remains unclear, requiring more explorations towards better learning efficiency. 

- **Reward Design** : Rule-based outcome rewards (DeepSeek-AI et al., 2025) cannot be directly applied to generative writing tasks. Without ground-truth labels, constructing an effective reward mechanism for long-form writing poses a significant challenge. 

- **Curriculum Scheduling** : Curriculum Learning (Bengio et al., 2009) is widely used to progressively improve model performance, but current static scheduling fails to adapt to the model’s evolving competence, thereby reducing training effectiveness. 

To tackle these challenges, our work proposes **Writing-RL** : an _Adaptive Curriculum Reinforcement Learning_ framework tailored for long-form writing. As illustrated in Figure 1, our framework begins with **_Margin-aware Data Selection_** strategy which leverages the quality differential between the policy model response and the highest-quality reference as a measure of _learning potential_ , diverging from the conventional difficulty-prioritized selection approach. Considering the limited discriminative capacity of pointwise rewarding, we construct a **_Pairwise Comparison Reward_** mechanism which challenges the policy model to generate 

responses of better quality than provided references to earn positive rewards. To facilitate progressive model enhancement, we propose a **_Dynamic Reference Scheduling_** approach that assigns each query a set of references with progressively increasing quality. The scheduling approach dynamically updates the references per sample when the evolving policy model surpasses the current reference during training. In this way, the dynamic curriculum adjusts sample-level task difficulty based on the current model performance, encouraging the model to consistently outperform a marginally superior reference. This rationale aligns with insights from recent R1-like RL practices (Shi et al., 2025; Bae et al., 2025) that samples neither too easy nor too difficult help to achieve the best learning efficiency. 

To evaluate our framework, we conduct continuous reinforcement training on top of supervised fine-tuned writer models. The results indicate that our RL framework effectively boosts the long-form writing capability, advancing the SOTA performances of 7B-level writer models. Besides the improvement in long-form generation, we also observe an inspiring generalization phenomenon: our RL-trained writer model _(average input length < 1k)_ shows a surprising improvement in long-text reasoning tasks _(input length: 8k–2M)_ , in contrast to the performance degradation of the SFT-trained model. The results suggest a novel perspective on long-context learning: models trained on _longoutput_ tasks may also improve their reasoning abilities on _long-input_ tasks, offering new insights into 

2 

the relationship between long-context understanding and generation. 

In summary, the contributions of our work are: 

- We propose **Writing-RL** : an _Adaptive Curriculum Reinforcement Learning_ framework for long-form writing, which integrates three key components: _Margin-aware Data Selection_ , _Pairwise Comparison Reward_ , and _Dynamic Reference Scheduling_ . 

- Particularly, we propose **Dynamic Reference Scheduling** , which adaptively adjusts samplelevel task difficulty based on the model’s evolving performance. This dynamic curriculum encourages the model to continually outperform progressively stronger references. 

- Our writer model achieves state-of-the-art performance at its scale, demonstrating the effectiveness of Writing-RL. Furthermore, we observe inspiring **Output-to-Input Generalization** from _long-output_ generation to _long-input_ reasoning, potentially offering a novel perspective to rethink long-context training. 

## **2 Related Work** 

**Training Methods for Long-form Writing.** Recent efforts to advance long-form writing capabilities (Bai et al., 2024b; Wu et al., 2025c) mainly focus on constructing long-generation datasets for fine-tuning. Main approaches include teacher model distillation (Wu et al., 2025c), iterative agent pipelines for extended output (Bai et al., 2024b; Tu et al., 2025; Quan et al., 2024) and instruction back-translation (Pham et al., 2024; Wang et al., 2024). (Wu et al., 2025a) incorporates static reward models for supervision, which fails to dynamically adapt to evolving model capability during training. However, the application of adaptive online reinforcement learning methods are relatively underexplored, hindering further improvement. **Long-form Writing Evaluation.** Long-form writing (Wu et al., 2025b) requires LLMs to write openended articles, posing challenges for evaluation due to the lack of ground-truths. Earlier studies establish writing benchmarks (Wu et al., 2025c; Que et al., 2024), with proprietary models (Bai et al., 2024b; Paech, 2023; Liu et al., 2024) or finetuned LLMs (Wu et al., 2025c; Ke et al., 2024) to serve as judges. However, there exist several biases of including position bias and self-enhancement bias (Zheng et al., 2023), challenging the reliability of LLM-as-Judge evaluation methods. 

**Curriculum Learning.** Reinforcement Learning methods (Schulman et al., 2017; Shao et al., 2024; DeepSeek-AI et al., 2025) have become a critical step to elicit LLM capabilities. To boost efficiency, Curriculum Learning (Bengio et al., 2009) has been widely adopted in RL practices (Team et al., 2025; Xie et al., 2025; Wen et al., 2025), including static difficulty-based scheduling (Luo et al., 2025; Song et al., 2025) and dynamic data selection (Bae et al., 2025; Shi et al., 2025). However, they use rulebased correctness as a measure for difficulty and perform sample selection, which increases rollouts and may cause imbalanced learning across samples. 

## **3 Writing-RL** 

In this work, we propose **Writing-RL** , an _Adaptive Curriculum Reinforcement Learning_ framework aimed at further improving long-form writing capabilities. The framework comprises three key components: _Margin-aware Data Selection_ , _Pairwise Comparison Reward_ and _Dynamic Reference Scheduling_ . We describe these components below. 

### **3.1 Margin-aware Data Selection** 

Previous data selection approaches typically take question difficulty as a key criterion, measured by the accuracy of the policy model (Shi et al., 2025; Bae et al., 2025), simplistic indicators (Cheng et al., 2021; Yang et al., 2025) like solution step counts or simple heuristics grounded in human intuition (Hendrycks et al., 2021b). While difficultyprioritized data selection has been effective in verifiable tasks such as math and code, it depends on clearly defined ground truth to measure difficulty. In open-ended writing tasks, however, the lack of ground-truths makes difficulty hard to measure. 

To address this issue, we propose _Margin-aware Data Selection_ , which uses the performance gap between the policy output and the highest-quality reference as a measure of _learning potential_ . Our intuition is simple: a question suitable for learning is a question with sufficient room for performance improvement. Specifically, the procedure is detailed as follows. 

**Generation with Multiple LLMs.** Instead of relying on a single model as the difficulty estimator (Shi et al., 2025; Bae et al., 2025), we leverage a set of competitive LLMs _C_ = _{π, M_ 1 _, M_ 2 _, . . . }_ , including the policy model _π_ , to generate diverse candidate responses for each writing instruction. **Multi-dimensional Grading.** Each generated re- 

3 

sponse _rj_ from model _Mj ∈C_ is graded using a multi-dimensional pointwise LLM-as-a-Judge approach (Liu et al., 2024; Wu et al., 2025c), with averaged quality score denoted as _sj_ per response. **Data Selection on Learning Potential.** To prioritize samples from which the policy model can benefit most, we define the _model-grounded learning potential p_ as the quality gap between the best competitor and the policy model: 



where _sπ_ is the score of the policy model’s response. A higher _p_ indicates greater headroom for improvement. To filter out potential noise, we first discard samples where all the competitors receive low scores, as such instructions are often overly difficult or suffer from quality issues themselves. After filtering, we retain the top- _k_ examples based on their learning potential _p_ to construct the training set. 

### **3.2 Pairwise Comparison Reward Mechanism** 

The reward function is a critical component to guide policy optimization in RL. While rule-based outcome reward (DeepSeek-AI et al., 2025; Team et al., 2025) has been proven to be remarkably effective in verifiable tasks, it cannot be directly applied to long-form writing due to the lack of ground truth and its subjective nature, posing challenges to reward design. 

Recent efforts utilize LLM-as-a-Judge (Zheng et al., 2023; Wu et al., 2025c) to measure the quality of model-generated responses. There are two evaluation approaches including pointwise grading and pairwise comparison. Though widely adopted due to its simplicity, pointwise grading exhibits limited discriminative capabilities and relatively high variance. On the contrary, pairwise comparison evaluates the response against a high-quality reference, capturing the subtle differences and potential direction of improvement. By providing more discriminative reward signals, pairwise comparison incentivizes the model to generate a better response and defeat high-quality references for positive rewards. Therefore, our reward design is as follows: 



where _r_ quality( **x** ) denotes the reward for a generated response **x** ; **ref** represents the high-quality reference response; and Judge( **ref** _,_ **x** ) is the evaluation 

function performed by the LLM-based judge to compare **x** with **ref** . 

In our experiments detailed in Appendix D.1, our model judge achieves a relatively high agreement (0.75) with human judges. Furthermore, LLM judges are known to exhibit position bias (Zheng et al., 2023) in pairwise comparisons, systematically favoring the first response. To impose additional learning pressure, we deliberately place the model-generated response in the second position, thereby introducing _positional disadvantage_ in training. This avoids the need for positionswapped comparisons and halves the evaluation cost, while encouraging the model to generate stronger outputs from a less favorable position. 

### **3.3 Dynamic Reference Scheduling** 

Curriculum Learning (Bengio et al., 2009) schedules progressive task difficulty for better learning efficiency. Previous efforts utilize offlinecalculated difficulty for scheduling (Shi et al., 2025; Song et al., 2025) or introducing additional rollouts during training for adaptive sample selection (Bae et al., 2025; Yu et al., 2025). Though effective in reasoning-centered RL, these methods suffer from either non-adaptive difficulty estimates or increased inference overhead. 

To address this issue, we propose a _Dynamic Reference Scheduling_ approach that encourages the policy model to sequentially outperform references of ascending quality. With the algorithm detailed in Algorithm 1, our framework introduces a more competitive reference when the policy model beats the current one during training, enabling asynchronous per-sample difficulty updates and dynamic adaptivity to the evolving model. 

**Prior to Training: Data Preparation.** Given a set of writing instructions _W_ , we first apply the Margin-aware Data Selection strategy as elaborated in Sec 3.1, obtaining multiple competitive references _R_ = _{rπ, r_ 1 _, r_ 2 _, . . . }_ and their corresponding LLM-judged quality scores _S_ = _{sπ, s_ 1 _, s_ 2 _, . . . }_ for each instruction. The references are then sorted in ascending order of quality to produce a stage-wise reference list _Rs_ = _{rq_ 1 _, rq_ 2 _, . . . }_ . To maintain sufficient positive feedback early in training, we deliberately include the response from the initial policy model _π_ in the reference set, as the other reference-generation LLMs are generally more competent. 

**During Training: Dynamic Scheduling.** At the start of training, each instruction is initialized with 

4 

**Algorithm 1** Dynamic Reference Scheduling for Long-form Writing 

|1: **P**<br>r<br>|**re-processing:** For each instruction _w ∈W_, apply Margin-aware Data Selection (Section 3.1) to obtain a stage-wise<br>eference list_R_<sup>(</sup><sup>_w_) </sup>=_{r_<sup>(</sup><sup>_w_)</sup><br>_π_<br>_, r_<sup>(</sup><sup>_w_)</sup><br>1<br>_, r_<sup>(</sup><sup>_w_)</sup><br>2<br>_, . . . }_ordered by ascending quality.<br>|
|---|---|
|2: **I**|**nput:** Instruction set_W_; reference lists_{R_<sup>(</sup><sup>_w_)</sup>_}w∈W_; policy model_πθ_; RL updater_A_(e.g., PPO); batch size_B_.|
|3: I<br>4:|nitialize reference pointer_tw ←_1**for all**_w ∈W_<br>_▷_current reference index<br>**while**training not finished**do**<br>|
|5:|Sample batch_B_ =_{wk}_<sup>_B_</sup><br>_k_=1 <sup>from</sup><sup>_W_</sup>|
|6:|**for all**_wk ∈B_**do**<br>|
|7:|_rk ←R_<sup>(</sup><sup>_wk_)</sup>[_twk_]<br>_▷_current reference|
|8:|Generate response_gk ←πθ_(_wk_)<br>|
|9:|Compute reward_Rk ←_Judge(_rk, gk_)<br>_▷_1(win),0_._5(tie),0(loss)|
|10:|**end for**<br>|
|11:|Update policy_πθ ←A_<br>�<br>_πθ, {_(_wk, gk, Rk_)_}_<sup>_B_</sup><br>_k_=1<br>�|
|12:|**for all**_wk ∈B_**such that**_Rk_ = 1**do**<br>_▷_reference surpassed<br>|
|13:|**if**_twk < |R_<sup>(</sup><sup>_wk_)</sup>_|_**then**|
|14:<br>15:|_twk ←twk_ + 1<br>_▷_promote to next stronger reference<br>**end if**|
|16:|**end for**|
|17: **e**|**nd while**|



the lowest-quality reference _rq_ 1, which is comparable to the initial policy model’s response. As the model evolves during training, the model gradually generates higher-quality responses during rollouts and receives positive rewards in some of the pairwise comparisons. Subsequently, the defeated references _rt_ are replaced with marginally stronger ones _rt_ +1 while the undefeated references are retained, progressively increasing the challenge without overwhelming the model, in alignment with the model’s evolving capability. This dynamic and adaptive reference update mechanism establishes an asynchronous learning schedule for each writing instruction and effectively incentivizes the model to consistently perform better. 

## **4 Experiments** 

To demonstrate the effectiveness of Writing-RL, we conduct experiments on writing-oriented finetuned LLMs to see whether it can further advance long-form writing capabilities beyond SFT. 

### **4.1 Datasets** 

We use two carefully-constructed writing datasets primarily designed for SFT, including LongWriter training set (Bai et al., 2024b) and WritingBench training set (Wu et al., 2025c). As detailed in Section 3.1, we perform the _Margin-aware Data Selection_ on the datasets respectively. Specifically, we first generate references for each writing instruction with the initial policy model and four competent LLMs, including Qwen-Plus (Yang et al., 2024), GPT-4o (Hurst et al., 2024), Claude-3.7 (Anthropic Team, 2025) and DeepSeek-R1 (DeepSeekAI et al., 2025). Then, we utilize a fine-tuned judge 

model (Wu et al., 2025c), which is optimized for evaluating long-form writing responses, to grade the responses in multiple dimensions. Finally, after the selection process, we obtain 1.5k chosen samples from each dataset for further reinforcement learning. Each sample contains a writing instruction and references ordered by ascending quality. Additionally, we present analysis of topic coverage in Appendix B.1. 

### **4.2 Training Setup** 

To fully harness the potential of reinforcement learning, we use two writing-expert LLMs as the base models for RL, which are primarily fine-tuned with the full WritingBench training set, denoted as _Qwen2.5-7B-WritingBench-SFT_ and _Llama3.1-8BWritingBench-SFT_ respectively. 

With the proposed Writing-RL, we use the PPO algorithm (Schulman et al., 2017) to optimize the models for long-form writing. During the training process, we adopt Qwen-Plus to serve as pairwise comparison judge, providing rewards for policy optimization. We include more details about reward model choice and training parameters in Appendix A.3 and Appendix A respectively. 

### **4.3 Benchmarks and Baselines** 

To comprehensively evaluate long-form writing capabilities of LLMs, we use three established benchmarks including WritingBench (Wu et al., 2025c), LongBench-Write (Bai et al., 2024b), and Creative-Writing-Bench (EQ-Bench creative writing split) (Paech, 2023). The benchmarks are of broad coverage and use strong judge LLMs to evaluate the quality of generated responses. We con- 

5 

|Model|Writing-|Oriented Training||Long-form Writ|ing Evaluation||
|---|---|---|---|---|---|---|
||SFT|RL|WritingBench|Creative-W.B.|LongBench-Write|Average|
|||**(a) Propriet**|**ary LLMs**<br>||||
|Qwen-Plus|–|–|77.62|76.78|95.42|83.27|
|GPT-4o|–|–|83.42|80.45|92.92|85.60|
||**(b) W**<br>|**riting-Oriented**<br>|**Fine-Tuned LLM**<br>|**s**<br>|||
|Suri-7B|✓|✗|49.70|18.44|33.44|33.86|
|Longwriter-9B|✓|DPO|79.10|44.15|80.83|68.03|
|Longwriter-Zero-32B|✓|GRPO|82.92|61.14|85.90|76.65|
||**(c)**<br>|**Qwen2.5-7B-Instr**<br>|**uct Model Family**<br>|<br>|||
|Qwen2.5-7B-Instruct|✗|✗|73.16|49.29|87.20|69.88|
|Qwen2.5-7B-WritingBench-SFT (12k)|✓|✗|83.71|70.24|92.56|82.17|
|Qwen2.5-7B-WritingBench-SFT (24k)|✓|✗|83.76|69.60|92.65|82.00|
|Qwen2.5-7B-Reference-SFT|✓|✗|84.23|68.89|92.88|82.00|
|Qwen2.5-7B-Writing-RL (Ours)|✓|PPO|**87.23**|73.19|**93.06**|84.49|
|Qwen2.5-7B-Writing-RL (Ours)|✓|GRPO|86.29|**75.41**|91.84|**84.51**|
||**(d) Q**<br>|**wen2.5-14B-Inst**<br>|**ruct Model Famil**<br>|**y**<br>|||
|Qwen2.5-14B-Instruct|✗|✗|72.67|56.89|89.20|72.92|
|Qwen2.5-14B-WritingBench-SFT|✓|✗|84.95|79.27|93.75|85.99|
|Qwen2.5-14B-Writing-RL (Ours)|✓|PPO|**88.27**|**83.17**|**94.17**|**88.53**|
||**(e) L**|**lama3.1-8B-Inst**|**ruct Model Family**||||
|Llama3.1-8B-Instruct|✗|✗|66.56|48.83|80.79|65.39|
|Llama3.1-8B-WritingBench-SFT|✓|✗|83.75|77.70|90.67|84.04|
|Llama3.1-8B-Reference-SFT|✓|✗|83.98|76.70|91.53|84.07|
|Llama3.1-8B-Writing-RL (Ours)|✓|PPO|**87.11**|**82.67**|**92.09**|**87.29**|



Table 1: Evaluation results of the models trained with Writing-RL, with the highest score in each model family **bold** . Notably, our trained models perform the best within their model family, competitive with the proprietary models. 

duct three independent runs and report average performance for both model families to reduce variance. Note that the judge LLMs adopted for evaluation are diverse and different from the rewarding judge LLM used in training, mitigating the risk of overfitting particular judge preferences to ensure a fair evaluation. 

Our selected baselines include strong proprietary models, instruction fine-tuned LLMs (Yang et al., 2024; Dubey et al., 2024), writing-oriented finetuned LLMs (Wu et al., 2025c; Bai et al., 2024b; Pham et al., 2024; Wu et al., 2025a), and the models supervisedly fine-tuned on our RL dataset. More evaluation details can be found in Appendix B. 

### **4.4 Results** 

**Remarkable Writing Performance Gains.** As shown in Table 1, the results demonstrate that our models outperform others across the benchmarks. Specifically, _Llama3.1-8B-Writing-RL_ achieves the highest average score of 87.29, and _Qwen2.5-7BWriting-RL_ follows with an average of 84.49, both showing strong performance at their scale. Furthermore, our approach scales effectively to larger models, yielding substantial improvements as evi- 



<!-- Start of picture text -->
win tie lose<br>Writing-RL (Ours)Llama3.1-8B+26% Llama3.1-8BWritingBench-SFT<br>Writing-RL (Ours)Qwen2.5-7B+20% Qwen2.5-7BWritingBench-SFT<br>0 20 40 60 80 100<br><!-- End of picture text -->

Figure 2: **Human Evaluation** results of pairwise comparison between our RL-trained models and the bestperforming SFT-trained competitors. 

denced by _Qwen2.5-14B-Writing-RL_ achieving an outstanding average score of 88.53. Notably, our trained models exhibit long-form writing capabilities that match or even surpass those of proprietary models, positioning them as strong open-source alternatives for long-form generation. 

**SFT Encounters Data Saturation.** We observe distinct performance trends when applying RL and SFT to relatively strong models. 

Despite using identically constructed datasets, we observe a marginal performance regression in _Qwen2.5-7B-WritingBench-SFT (24k)_ relative to its counterpart _Qwen2.5-7B-WritingBench-SFT (12k)_ . Furthermore, the models continuously fine-tuned with high-quality references in the 

6 

|Model|Writing-|Oriented Traini|ng||Ev|aluation|||
|---|---|---|---|---|---|---|---|---|
||SFT|RL|Easy|Hard|Short|Medium|Long|Overall|
|Qwen2.5-7B-Instruct|✗|✗|31.8|28.3|38.9|**26.0**|21.3|29.6|
|Qwen2.5-7B-WritingBench-SFT|✓|✗|27.6|27.7|35.0|25.1|20.4|27.6|
|Qwen2.5-7B-Writing-RL (Ours)|✓|PPO|**35.8**|**29.3**|**42.1**|25.7|**26.5**|**31.8**|
|Llama3.1-8B-Instruct|✗|✗|**32.3**|28.9|35.6|27.4|**26.9**|30.2|
|Llama3.1-8B-WritingBench-SFT|✓|✗|29.7|27.7|36.7|23.7|24.1|28.4|
|Llama3.1-8B-Writing-RL (Ours)|✓|PPO|31.2|**33.8**|**42.2**|**29.3**|24.1|**32.8**|



Table 2: **Output-to-Input Generalization:** Evaluation results of the models trained with Writing-RL on LongBench v2, demonstrating the generalization potential from long-output generation to long-input reasoning. 

RL dataset, namely _Llama3.1-8B-Reference-SFT_ and _Qwen2.5-7B-Reference-SFT_ , also show minimal performance gain, or even slight degradation. This observation potentially underscores the phenomenon of data saturation, where as the model gets stronger, it is harder to construct SFT data to effectively further improve model capability. 

**RL Leads to Further Improvements.** In contrast, models trained by Writing-RL demonstrate consistent improvements and thereby indicate the promising potential of RL to further advance model capability where SFT encounters limitations. 

**Robustness Across RL Algorithms.** Applied to the Qwen2.5-7B backbone, the GRPO variant yields an average score of 84.51, performing comparably to PPO. GRPO shows a slight edge in creative writing, whereas PPO leads marginally on WritingBench and LongBench-Write. While minor task-specific variances exist, the overall parity confirms that the performance gains are fundamentally driven by data quality, reward design, and curriculum strategy, rendering the framework highly effective regardless of the underlying RL optimizer. 

### **4.5 Human Evaluation** 

Furthermore, we recognize that human evaluation can complement automatic LLM-as-Judge. Therefore, we also conduct human evaluation experiments to further validate our model performance. We randomly sample 100 writing instructions in total from our evaluation datasets and generate responses using our RL-trained models and the most competitive baselines. Then, the annotators select the better-quality response under the same writing instruction. As shown in Fig. 2, the results demonstrate higher win rates of our trained models, indicating their stronger long-form writing capability and better alignment with human preferences. Additionally, we include a case study of realistic writing scenarios in Appendix E. 

## **5 Generalization from Output to Input** 

To understand the influence of Writing-RL on long-context capabilities of Writing-RL, we adopt the challenging long-context reasoning benchmark LongBench v2 (Bai et al., 2024a) to evaluate longinput reasoning. Notably, as shown in Figure 3, the input lengths in LongBench v2 are substantially longer than those in our training set, mostly exceeding not only the input lengths but also the total input–output lengths. 



<!-- Start of picture text -->
0.7 LongBench v2 Input<br>RL Training Dataset Input<br>0.6 RL Training Dataset Input + Output<br>0.5<br>0.4<br>0.3<br>0.2<br>0.1<br>0.0<br>0 250 500 1k 2k 4k 8k 16k 32k 64k 128k 256k 512k<br>Token Length<br>Normalized Frequency<br><!-- End of picture text -->

Figure 3: Length distribution of our _long-output_ RL training dataset and the _long-input_ evaluation dataset LongBench v2. 

As detailed in Table 2, our findings are encouraging. Beyond improved performance in longform generation, the writer models fine-tuned with Writing-RL also exhibit surprising generalization to long-context reasoning with substantially longer inputs, while the SFT-trained counterparts show slight performance degradation in this regime. To further understand and analyze this interesting phenomenon, we give an intuitive explanation to the following research questions. 

**_Why does long-output training generalize to longinput reasoning?_** Generating high-quality longform text inherently requires a deep and holistic understanding of the preceding context. Therefore, long-generation RL encourages LLMs to develop long-input understanding capabilities as a prerequisite for producing coherent long-outputs. 

7 

|Selection|Initial|Learning|Writ.|
|---|---|---|---|
|Strategy|Score|Potential|Score|
|Baseline (w/o RL)|–|–|83.71_±_0_._10|
|Full (w/o Selection)|84.20|3.64|85.91_±_0_._24|
|Difficulty-prioritized|77.61|8.18|86.29_±_0_._28|
|Margin-aware (Ours)|78.84|9.16|**86.98**_±_0_._23|



Table 3: Comparison of different data selection strategies, indicating the benefits of higher learning potential. 

|Curriculum<br>Strategy|Writ.<br>Bench|C.W.<br>Bench|Long.<br>Write|Average<br>Score|
|---|---|---|---|---|
|Baseline (w/o RL)|83.71|70.24|92.56|82.17_±_0_._10|
|None|86.51|71.47|92.26|83.41_±_0_._23|
|Static|86.40|72.84|92.26|83.83_±_0_._54|
|Dynamic (Ours)|**87.23**|**73.19**|**93.06**|**84.49**_±_0_._37|



Table 5: Ablation of our adaptive curriculum scheduling approach, demonstrating the superiority of our method and the effectiveness of curriculum design in RL. 

**_What is the source of the generalization phenomenon?_** We systematically ablate key components of our pipeline to isolate the drivers of generalization on LongBench-v2, revealing that the RL training paradigm itself serves as the primary catalyst for performance gains. While continuing SFT on the RL dataset slightly degrades the base model’s capabilities, employing RL strategies consistently drives positive transfer. We include more controlled experiments, data analysis and case study in Appendix C. 

**_Why does long-output RL generalize better than SFT?_** SFT forces the model to imitate and memorize the behaviors of the training samples, while RL aligns model behavior with outcome-based objectives via reward signals. Therefore, by empowering the model to enhance its underlying capabilities, RL generalizes better. This observation is also consistent with recent findings in other domains (Chu et al., 2025; Shen et al., 2025). 

**_How might these findings inform long-context training?_** The generalization from long-output generation to long-input reasoning may suggest a mutually beneficial relationship between long-input and long-output training. Integrating both perspectives may lead to more effective long-context training strategies, and we leave the systematic exploration of this promising approach to future work. 

## **6 Discussions** 

### **6.1 Analysis of Data Selection Strategy** 

To validate our Margin-aware Data Selection strategy, we conduct experiments on the WritingBench training set, training _Qwen2.5-7B-WritingBench-_ 

|Reward|Multi|Reference|Writ.|
|---|---|---|---|
|Strategy|Dimension|Based|Score|
|Baseline (w/o RL)|✗|✗|83.71_±_0_._10|
|Pointwise|✓|✗|84.50_±_0_._09|
|Pairwise (Ours)|✓|✓|**86.98**_±_0_._23|



Table 4: Comparison of different reward designs, indicating the effectiveness of multi-dimensional pairwise LLM judges during training. 

|Model|MT-Bench|MMLU|
|---|---|---|
|Qwen2.5-7B-Instruct|7.21|**71.85**|
|Qwen2.5-7B-WritingBench-SFT|7.34|69.66|
|Qwen2.5-7B-Writing-RL (Ours)|**7.62**|69.75|
|Llama3.1-8B-Instruct|6.16|**66.03**|
|Llama3.1-8B-WritingBench-SFT|**6.42**|64.98|
|Llama3.1-8B-Writing-RL (Ours)|6.29|65.02|



Table 6: Evaluation results on the general-capabilities benchmarks MT-Bench and MMLU. 

_SFT_ model with high-quality references generated by Qwen-Plus. We adopt WritingBench to benchmark writing capability due to its broad coverage and efficiency, and we report mean performance and standard deviation across three independent evaluation runs. As shown in Table 3, the results indicate that our strategy can boost learning efficiency by choosing samples with higher learning potential, highlighting the effectiveness of _learning potential_ as the key metric. 

### **6.2 Analysis of Reward Design** 

To validate our pairwise reward design, we compare our reward mechanism with the widely adopted pointwise grading method (Zheng et al., 2023; Liu et al., 2025), which utilizes LLM-based judge to provide a scalar rating representing response quality. We follow the experiment setting in Section 6.1. The results shown in Table 4 demonstrate the superiority of our approach in providing more discriminative rewards, incentivizing the model to further advance writing capabilities. 

### **6.3 Analysis of reference quality** 

Under the Pairwise Comparison Reward Mechanism, reference quality dictates the difficulty of obtaining positive rewards, directly impacting training stability and performance. To evaluate this, we test static reference sets generated by various LLMs, alongside a combined _Best Reference_ set and a _Self-Generated_ baseline. 

As Table 8 demonstrates, reference quality is critical for effective optimization. Low-quality references ( _e.g., Self-Generated_ ) cause rapid reward saturation, halting progress once the model eas- 

8 

|**Model**|**Judge Model**|**WritingBench**|**Creative**|**LongBench-Write**|**Average**|
|---|---|---|---|---|---|
|Qwen2.5-7B-WritingBench-SFT|–|83.71|70.24|92.56|82.17|
|Qwen2.5-7B-Writing-RL (V3 Judge)|DeepSeek-V3|**87.87**|72.66|92.36|84.30|
|Qwen2.5-7B-Writing-RL (Ours)|Qwen-Plus|87.23|**73.19**|**93.06**|**84.49**|



Table 7: Performance comparison using different judge models for reward calculation. Replacing Qwen-Plus with DeepSeek-V3 yields comparable gains over the SFT baseline, demonstrating that our method’s effectiveness is robust to the choice of the reward model. 

|Reference Quality<br>Score|
|---|
|Self-Generated<br>86.80|
|Qwen-Plus<br>**86.98**|
|DeepSeek-R1<br>86.15|
|Best Reference<br>82.51|



Table 8: Comparison of different reference quality settings. 

ily achieves high win rates. Conversely, overly high-quality references ( _e.g., Best Reference_ ) create sparse positive rewards early in training, destabilizing the learning process. These findings highlight a fundamental limitation of static reference scheduling: its inability to adapt to the policy model’s evolving capabilities. 

### **6.4 Ablation on Curriculum Scheduling** 

Given the importance of reference quality and the limitations of fixed references discussed in Section 6.3, we propose _Dynamic Reference Scheduling_ , which progressively introduces higher-quality references as the model evolves. To validate this strategy, we conduct an ablation study comparing three curriculum setups: mixed training without scheduling, static scheduling which partitions the dataset into two subsets with different difficulty, and our proposed dynamic scheduling. As shown in Table 5, the results confirm the superiority of our approach. Furthermore, both static and dynamic scheduling outperform the no-curriculum baseline, demonstrating the effectiveness of incorporating curriculum into RL. 

### **6.5 Ablation of Judge Model** 

To verify that the performance improvements observed in our Writing-RL framework are not dependent on the specific preference distribution or biases of a single judge model, we conducted an ablation study replacing our default judge, QwenPlus, with DeepSeek-V3. 

As illustrated in Table 7, both RL-trained variants notably outperform the SFT baseline. The model trained with DeepSeek-V3 as the judge achieves an average score of 84.30, which is statis- 

tically comparable to our default Qwen-Plus judge. This consistency confirms that the effectiveness of our iterative RL pipeline is driven by the WritingRL module design rather than specific judge model. 

### **6.6 Influence on General Capabilities** 

The evaluation results presented in Table 6 provide insights into the impact of writing-oriented training on the general capabilities of LLMs, as assessed by the MMLU (Hendrycks et al., 2021a) and MT-Bench (Zheng et al., 2023). MMLU results indicate that RL-trained models maintain parity with their SFT counterparts, evincing negligible degradation in core knowledge. Furthermore, longoutput variants surpass baseline instruct models on MT-Bench. Collectively, these findings demonstrate that our RL framework enhances long-form generation while preserving general capabilities. 

### **6.7 Cost Analysis** 

To assess the feasibility of Writing-RL, we provide a comprehensive cost analysis in Appendix A.4. Our breakdown reveals that the primary monetary expense is a one-time, upfront cost for dataset construction (approximately $609 in API fees and 76 GPU hours). In contrast, the recurring cost for each Reinforcement Learning training run remains highly accessible, requiring roughly $54 in API usage for the reward judge and 24 _×_ 8 GPU hours. This demonstrates that once the initial high-quality dataset is curated, our approach is both highly costeffective and scalable for future adaptations. 

## **7 Conclusion** 

In this work, we propose **Writing-RL** : an _Adaptive Curriculum Reinforcement Learning_ framework, which consists of _Margin-aware Data Selection_ , _Pairwise Comparison Reward_ and _Dynamic Reference Scheduling_ . Our experiments demonstrate its effectiveness on enhancing long-form writing capabilities and the performance gain successfully generalizes from long-output generation to longinput reasoning, indicating a promising perspective for long-context training. 

9 

## **Limitations** 

Here we discuss several limitations of this work. **To scale up model size.** While the performance gain by training writer models at 7B and 14B scales is relatively large, there remains considerable room for exploration at larger model scales. Prior research has shown that the underlying capability of the base model plays a crucial role in the effectiveness of RL (Gandhi et al., 2025). Therefore, applying Writing-RL to stronger models may lead to even greater performance improvements, as well as more pronounced generalization effects from long-output generation to long-input reasoning. **To explore the** **_zero phenomenon_ of RL.** This work demonstrates that reinforcement learning, when applied to long-form generation, can elicit strong performance gains and even induce generalization to long-input reasoning. While an intriguing research direction is to investigate this phenomenon from a more fundamental perspective by directly applying RL to base models without prior supervised fine-tuning. Such a setup may offer clearer insight into whether RL alone is sufficient to induce strong long-form generation capabilities. 

## **Acknowledgements** 

This work is supported by the National Natural Science Foundation of China (No. 62276152, 62236011), Key Laboratory of Ethnic Language Intelligent Analysis and Security Governance of MOE, Minzu University of China, Beijing, China. 

## **References** 

- Anthropic Team. 2025. Claude 3.7 sonnet system card. https://assets.anthropic. com/m/785e231869ea8b3b/original/ claude-3-7-sonnet-system-card.pdf. 

- Sanghwan Bae, Jiwoo Hong, Min Young Lee, Hanbyul Kim, JeongYeon Nam, and Donghyun Kwak. 2025. Online difficulty filtering for reasoning oriented reinforcement learning. _arXiv preprint arXiv:2504.03380_ . 

- Yushi Bai, Shangqing Tu, Jiajie Zhang, Hao Peng, Xiaozhi Wang, Xin Lv, Shulin Cao, Jiazheng Xu, Lei Hou, Yuxiao Dong, Jie Tang, and Juanzi Li. 2024a. LongBench v2: Towards deeper understanding and reasoning on realistic long-context multitasks. _CoRR_ , abs/2412.15204. 

- Yushi Bai, Jiajie Zhang, Xin Lv, Linzhi Zheng, Siqi Zhu, Lei Hou, Yuxiao Dong, Jie Tang, and Juanzi Li. 2024b. LongWriter: Unleashing 10,000+ 

word generation from long context LLMs. _CoRR_ , abs/2408.07055. 

- Yoshua Bengio, Jérôme Louradour, Ronan Collobert, and Jason Weston. 2009. Curriculum learning. In _Proceedings of the 26th Annual International Conference on Machine Learning, ICML 2009, Montreal, Quebec, Canada, June 14-18, 2009_ , volume 382 of _ACM International Conference Proceeding Series_ , pages 41–48. ACM. 

- Yi Cheng, Siyao Li, Bang Liu, Ruihui Zhao, Sujian Li, Chenghua Lin, and Yefeng Zheng. 2021. Guiding the growth: Difficulty-controllable question generation through step-by-step rewriting. In _Proceedings of the 59th Annual Meeting of the Association for Computational Linguistics and the 11th International Joint Conference on Natural Language Processing, ACL/IJCNLP 2021, (Volume 1: Long Papers), Virtual Event, August 1-6, 2021_ , pages 5968–5978. Association for Computational Linguistics. 

- Tianzhe Chu, Yuexiang Zhai, Jihan Yang, Shengbang Tong, Saining Xie, Dale Schuurmans, Quoc V. Le, Sergey Levine, and Yi Ma. 2025. SFT memorizes, RL generalizes: A comparative study of foundation model post-training. _CoRR_ , abs/2501.17161. 

- DeepSeek-AI, Daya Guo, Dejian Yang, Haowei Zhang, Junxiao Song, Ruoyu Zhang, Runxin Xu, Qihao Zhu, Shirong Ma, Peiyi Wang, Xiao Bi, Xiaokang Zhang, Xingkai Yu, Yu Wu, Z. F. Wu, Zhibin Gou, Zhihong Shao, Zhuoshu Li, Ziyi Gao, and 81 others. 2025. DeepSeek-R1: Incentivizing reasoning capability in llms via reinforcement learning. _CoRR_ , abs/2501.12948. 

- Abhimanyu Dubey, Abhinav Jauhri, Abhinav Pandey, Abhishek Kadian, Ahmad Al-Dahle, Aiesha Letman, Akhil Mathur, Alan Schelten, Amy Yang, Angela Fan, Anirudh Goyal, Anthony Hartshorn, Aobo Yang, Archi Mitra, Archie Sravankumar, Artem Korenev, Arthur Hinsvark, Arun Rao, Aston Zhang, and 82 others. 2024. The Llama 3 herd of models. _CoRR_ , abs/2407.21783. 

- Kanishk Gandhi, Ayush Chakravarthy, Anikait Singh, Nathan Lile, and Noah D. Goodman. 2025. Cognitive behaviors that enable self-improving reasoners, or, four habits of highly effective stars. _CoRR_ , abs/2503.01307. 

- Dan Hendrycks, Collin Burns, Steven Basart, Andy Zou, Mantas Mazeika, Dawn Song, and Jacob Steinhardt. 2021a. Measuring massive multitask language understanding. In _9th International Conference on Learning Representations, ICLR 2021, Virtual Event, Austria, May 3-7, 2021_ . OpenReview.net. 

- Dan Hendrycks, Collin Burns, Saurav Kadavath, Akul Arora, Steven Basart, Eric Tang, Dawn Song, and Jacob Steinhardt. 2021b. Measuring mathematical problem solving with the MATH dataset. In _Proceedings of the Neural Information Processing Systems Track on Datasets and Benchmarks 1, NeurIPS_ 

10 

_Datasets and Benchmarks 2021, December 2021, virtual_ . 

- Aaron Hurst, Adam Lerer, Adam P. Goucher, Adam Perelman, Aditya Ramesh, Aidan Clark, AJ Ostrow, Akila Welihinda, Alan Hayes, Alec Radford, Aleksander Madry, Alex Baker-Whitcomb, Alex Beutel, Alex Borzunov, Alex Carney, Alex Chow, Alex Kirillov, Alex Nichol, Alex Paino, and 79 others. 2024. GPT-4o system card. _CoRR_ , abs/2410.21276. 

- Pei Ke, Bosi Wen, Andrew Feng, Xiao Liu, Xuanyu Lei, Jiale Cheng, Shengyuan Wang, Aohan Zeng, Yuxiao Dong, Hongning Wang, Jie Tang, and Minlie Huang. 2024. CritiqueLLM: Towards an informative critique generation model for evaluation of large language model generation. In _Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers), ACL 2024, Bangkok, Thailand, August 11-16, 2024_ , pages 13034–13054. Association for Computational Linguistics. 

- Xiao Liu, Xuanyu Lei, Shengyuan Wang, Yue Huang, Andrew Feng, Bosi Wen, Jiale Cheng, Pei Ke, Yifan Xu, Weng Lam Tam, Xiaohan Zhang, Lichao Sun, Xiaotao Gu, Hongning Wang, Jing Zhang, Minlie Huang, Yuxiao Dong, and Jie Tang. 2024. AlignBench: Benchmarking chinese alignment of large language models. In _Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers), ACL 2024, Bangkok, Thailand, August 11-16, 2024_ , pages 11621–11640. Association for Computational Linguistics. 

- Zijun Liu, Peiyi Wang, Runxin Xu, Shirong Ma, Chong Ruan, Peng Li, Yang Liu, and Yu Wu. 2025. Inference-time scaling for generalist reward modeling. _Preprint_ , arXiv:2504.02495. 

- Michael Luo, Sijun Tan, Justin Wong, Xiaoxiang Shi, William Y. Tang, Manan Roongta, Colin Cai, Jeffrey Luo, Li Erran Li, Raluca Ada Popa, and Ion Stoica. 2025. DeepScaleR: Surpassing O1-Preview with a 1.5b model by scaling rl. Notion Blog. 

- Pratyush Maini, Skyler Seto, Richard He Bai, David Grangier, Yizhe Zhang, and Navdeep Jaitly. 2024. Rephrasing the web: A recipe for compute and dataefficient language modeling. In _Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers), ACL 2024, Bangkok, Thailand, August 11-16, 2024_ , pages 14044–14072. Association for Computational Linguistics. 

- OpenAI. 2023. GPT-4 technical report. _CoRR_ , abs/2303.08774. 

- Samuel J. Paech. 2023. EQ-Bench: An emotional intelligence benchmark for large language models. _CoRR_ , abs/2312.06281. 

- Chau Pham, Simeng Sun, and Mohit Iyyer. 2024. Suri: Multi-constraint instruction following in long-form 

   - text generation. In _Findings of the Association for Computational Linguistics: EMNLP 2024, Miami, Florida, USA, November 12-16, 2024_ , pages 1722– 1753. Association for Computational Linguistics. 

- Shanghaoran Quan, Tianyi Tang, Bowen Yu, An Yang, Dayiheng Liu, Bofei Gao, Jianhong Tu, Yichang Zhang, Jingren Zhou, and Junyang Lin. 2024. Language models can self-lengthen to generate long texts. _CoRR_ , abs/2410.23933. 

- Haoran Que, Feiyu Duan, Liqun He, Yutao Mou, Wangchunshu Zhou, Jiaheng Liu, Wenge Rong, Zekun Moore Wang, Jian Yang, Ge Zhang, Junran Peng, Zhaoxiang Zhang, Songyang Zhang, and Kai Chen. 2024. HelloBench: Evaluating long text generation capabilities of large language models. _CoRR_ , abs/2409.16191. 

- John Schulman, Filip Wolski, Prafulla Dhariwal, Alec Radford, and Oleg Klimov. 2017. Proximal policy optimization algorithms. _CoRR_ , abs/1707.06347. 

- Zhihong Shao, Peiyi Wang, Qihao Zhu, Runxin Xu, Junxiao Song, Mingchuan Zhang, Y. K. Li, Y. Wu, and Daya Guo. 2024. DeepSeekMath: Pushing the limits of mathematical reasoning in open language models. _CoRR_ , abs/2402.03300. 

- Haozhan Shen, Peng Liu, Jingcheng Li, Chunxin Fang, Yibo Ma, Jiajia Liao, Qiaoli Shen, Zilun Zhang, Kangjia Zhao, Qianqian Zhang, and 1 others. 2025. Vlm-r1: A stable and generalizable r1style large vision-language model. _arXiv preprint arXiv:2504.07615_ . 

- Guangming Sheng, Chi Zhang, Zilingfeng Ye, Xibin Wu, Wang Zhang, Ru Zhang, Yanghua Peng, Haibin Lin, and Chuan Wu. 2024. HybridFlow: A flexible and efficient RLHF framework. _arXiv preprint arXiv: 2409.19256_ . 

- Taiwei Shi, Yiyang Wu, Linxin Song, Tianyi Zhou, and Jieyu Zhao. 2025. Efficient reinforcement finetuning via adaptive curriculum learning. _arXiv preprint arXiv:2504.05520_ . 

- Mingyang Song, Mao Zheng, Zheng Li, Wenjie Yang, Xuan Luo, Yue Pan, and Feng Zhang. 2025. FastCuRL: Curriculum reinforcement learning with progressive context extension for efficient training R1-like reasoning models. _CoRR_ , abs/2503.17287. 

- Kimi Team, Angang Du, Bofei Gao, Bowei Xing, Changjiu Jiang, Cheng Chen, Cheng Li, Chenjun Xiao, Chenzhuang Du, Chonghua Liao, Chuning Tang, Congcong Wang, Dehao Zhang, Enming Yuan, Enzhe Lu, Fengxiang Tang, Flood Sung, Guangda Wei, Guokun Lai, and 75 others. 2025. Kimi k1.5: Scaling reinforcement learning with llms. _CoRR_ , abs/2501.12599. 

- Shangqing Tu, Yucheng Wang, Daniel Zhang-Li, Yushi Bai, Jifan Yu, Yuhao Wu, Lei Hou, Huiqin Liu, Zhiyuan Liu, Bin Xu, and Juanzi Li. 2025. LongWriter-V: Enabling ultra-long and high-fidelity 

11 

generation in vision-language models. _CoRR_ , abs/2502.14834. 

- Tiannan Wang, Jiamin Chen, Qingrui Jia, Shuai Wang, Ruoyu Fang, Huilin Wang, Zhaowei Gao, Chunzhao Xie, Chuou Xu, Jihong Dai, Yibin Liu, Jialong Wu, Shengwei Ding, Long Li, Zhiwei Huang, Xinle Deng, Teng Yu, Gangan Ma, Han Xiao, and 27 others. 2024. Weaver: Foundation models for creative writing. _CoRR_ , abs/2401.17268. 

- Liang Wen, Yunke Cai, Fenrui Xiao, Xin He, Qi An, Zhenyu Duan, Yimin Du, Junchen Liu, Lifu Tang, Xiaowei Lv, Haosheng Zou, Yongchao Deng, Shousheng Jia, and Xiangzheng Zhang. 2025. LightR1: Curriculum SFT, DPO and RL for long COT from scratch and beyond. _CoRR_ , abs/2503.10460. 

- Yuhao Wu, Yushi Bai, Zhiqiang Hu, Roy Ka-Wei Lee, and Juanzi Li. 2025a. Longwriter-zero: Mastering ultra-long text generation via reinforcement learning. _CoRR_ , abs/2506.18841. 

learning for advanced reasoning tasks. _arXiv preprint arXiv:2504.05118_ . 

   - Wayne Xin Zhao, Kun Zhou, Junyi Li, Tianyi Tang, Xiaolei Wang, Yupeng Hou, Yingqian Min, Beichen Zhang, Junjie Zhang, Zican Dong, Yifan Du, Chen Yang, Yushuo Chen, Zhipeng Chen, Jinhao Jiang, Ruiyang Ren, Yifan Li, Xinyu Tang, Zikang Liu, and 3 others. 2023. A survey of large language models. _CoRR_ , abs/2303.18223. 

   - Lianmin Zheng, Wei-Lin Chiang, Ying Sheng, Siyuan Zhuang, Zhanghao Wu, Yonghao Zhuang, Zi Lin, Zhuohan Li, Dacheng Li, Eric P. Xing, Hao Zhang, Joseph E. Gonzalez, and Ion Stoica. 2023. Judging LLM-as-a-Judge with MT-Bench and chatbot arena. In _Advances in Neural Information Processing Systems 36: Annual Conference on Neural Information Processing Systems 2023, NeurIPS 2023, New Orleans, LA, USA, December 10 - 16, 2023_ . 

- Yuhao Wu, Yushi Bai, Zhiqing Hu, Shangqing Tu, Ming Shan Hee, Juanzi Li, and Roy Ka-Wei Lee. 2025b. Shifting long-context LLMs research from input to output. _CoRR_ , abs/2503.04723. 

- Yuning Wu, Jiahao Mei, Ming Yan, Chenliang Li, Shaopeng Lai, Yuran Ren, Zijia Wang, Ji Zhang, Mengyue Wu, Qin Jin, and Fei Huang. 2025c. WritingBench: A comprehensive benchmark for generative writing. _CoRR_ , abs/2503.05244. 

- Tian Xie, Zitian Gao, Qingnan Ren, Haoming Luo, Yuqian Hong, Bryan Dai, Joey Zhou, Kai Qiu, Zhirong Wu, and Chong Luo. 2025. Logic-RL: Unleashing LLM reasoning with rule-based reinforcement learning. _CoRR_ , abs/2502.14768. 

- An Yang, Baosong Yang, Beichen Zhang, Binyuan Hui, Bo Zheng, Bowen Yu, Chengyuan Li, Dayiheng Liu, Fei Huang, Haoran Wei, Huan Lin, Jian Yang, Jianhong Tu, Jianwei Zhang, Jianxin Yang, Jiaxi Yang, Jingren Zhou, Junyang Lin, Kai Dang, and 22 others. 2024. Qwen2.5 technical report. _CoRR_ , abs/2412.15115. 

- Shuxun Yang, Cunxiang Wang, Yidong Wang, Xiaotao Gu, Minlie Huang, and Jie Tang. 2025. StepMathAgent: A step-wise agent for evaluating mathematical processes through tree-of-error. _CoRR_ , abs/2503.10105. 

- Qiying Yu, Zheng Zhang, Ruofei Zhu, Yufeng Yuan, Xiaochen Zuo, Yu Yue, Tiantian Fan, Gaohong Liu, Lingjun Liu, Xin Liu, Haibin Lin, Zhiqi Lin, Bole Ma, Guangming Sheng, Yuxuan Tong, Chi Zhang, Mofan Zhang, Wang Zhang, Hang Zhu, and 16 others. 2025. DAPO: an open-source LLM reinforcement learning system at scale. _CoRR_ , abs/2503.14476. 

- Yufeng Yuan, Qiying Yu, Xiaochen Zuo, Ruofei Zhu, Wenyuan Xu, Jiaze Chen, Chengyi Wang, TianTian Fan, Zhengyin Du, Xiangpeng Wei, and 1 others. 2025. VAPO: Efficient and reliable reinforcement 

12 

## **A Implementation and Training Settings** 

with the criteria requirements. 

### **A.1 Implementation Details** 

In this section, we introduce the implementation details of our proposed RL framework. **Margin-aware Data Selection.** We use several close-sourced LLMs to generate high-quality references for further training, including Qwenplus (Yang et al., 2024), GPT-4o (Hurst et al., 2024), Claude 3.7 (Anthropic Team, 2025) and DeepSeek-R1 (DeepSeek-AI et al., 2025). We set the inference temperature to 0.1 for balanced diversity and quality, and we remain other parameters to the default setting. 

In our pointwise grading process, we utilize the state-of-the-art evaluation procedure proposed by WritingBench (Wu et al., 2025c), which includes generating sample-dependent evaluation criteria, then uses a fine-tuned LLM to grade the answers from multiple dimensions, finally averages the dimensional scores to give a scalar rating. We use Qwen-Plus (Yang et al., 2024) to generate the evaluation dimensions and we use the same evaluation prompt as WritingBench (Wu et al., 2025c) for the Judge Model. 

Scoring Range: Assign an integer score between 1 to 10 

** Output format ** Return the results in the following JSON format, Only output this JSON format and nothing else: 

“‘json 

{{ 

"score": an integer score between 1 to 10, "reason": "Specific and detailed justification for the score using text elements." 

}} “‘ 

### **Pairwise Comparison Reward Mechanism.** 

We use the Qwen-Plus (Yang et al., 2024) model to judge the quality of the generated responses. The pairwise comparison prompts used in our experiment are adapted from (Zheng et al., 2023) and (Wu et al., 2025c). 

For the training samples in LongWriter (Bai et al., 2024b) dataset, we use the original evaluation dimensions and the prompt is as follows. 

#### **Evaluation Prompt Template** 

Evaluate the Response based on the Query and criteria provided. 

** Criteria ** “‘{criteria}“‘ 

** Query ** “‘{query}“‘ 

** Response ** “‘{response}“‘ 

Provide your evaluation based on the criteria: 

“‘{criteria}“‘ 

Provide reasons for each score, indicating where and why any strengths or deficiencies occur within the Response. Reference specific passages or elements from the text to support your justification. Ensure that each reason is concrete, with explicit references to the text that aligns 

#### **Default Pairwise Comparison Prompt** 

Please act as an impartial judge and evaluate the quality of the responses provided by two AI assistants to the user question displayed below. You should choose the assistant that follows the user’s instructions and answers the user’s question better. Your evaluation should consider factors such as the helpfulness, relevance, accuracy, depth, creativity, and level of detail of their responses. Begin your evaluation by comparing the two responses and provide a short explanation. Avoid any position biases and ensure that the order in which the responses were presented does not influence your decision. Do not allow the length of the responses to influence your evaluation. Do not favor certain names of the assistants. Be as objective as possible. After providing your explanation, output your final verdict by strictly following this format: "[[A]]" if assistant A is better, "[[B]]" if assistant B is better, and "[[C]]" for a tie. NOTE: If the response contains 

13 

severe repetition or redundancy, it should be viewed as low quality score, losing the comparison. 

User Question {question} 

The Start of Assistant A’s Answer {answer_a} The End of Assistant A’s Answer The Start of Assistant B’s Answer {answer_b} The End of Assistant B’s Answer 

For the training samples in WritingBench (Wu et al., 2025c) training dataset, we use the generated criteria as the original paper recommends and the prompt is as follows. 

#### **Criteria Pairwise Comparison Prompt** 

Please act as an impartial judge and evaluate the quality of the responses provided by two AI assistants to the user question displayed below. You should choose the assistant that follows the user’s instructions and answers the user’s question better. Your evaluation should consider the following dimensions. criteria 

Begin your evaluation by comparing the two responses and provide a short explanation. Avoid any position biases and ensure that the order in which the responses were presented does not influence your decision. Do not allow the length of the responses to influence your evaluation. Do not favor certain names of the assistants. Be as objective as possible. After providing your explanation, output your final verdict by strictly following this format: "[[A]]" if assistant A is better, "[[B]]" if assistant B is better, and "[[C]]" for a tie. NOTE: If the response contains severe repetition or redundancy, it should be viewed as low quality score, losing the comparison. 

User Question {question} 

The Start of Assistant A’s Answer 

{answer_a} 

The End of Assistant A’s Answer 

The Start of Assistant B’s Answer {answer_b} The End of Assistant B’s Answer 

### **A.2 Training Parameters** 

We display the key training parameters used in our training experiments. We adopt the effective reinforcement training framework VeRL (Sheng et al., 2024) to train our models. In our experiment, we use the proximal policy optimization (PPO) (Schulman et al., 2017) algorithm with generalized advantage estimation (GAE) as the advantage estimator. In the parameters about GAE, we set _γ_ = 1 _._ 0 and _λ_ = 1 _._ 0. The critic model shares the same backbone as the policy model and is initialized with identical parameters. As for the learning rate, we set a linear warm-up phase to stablize training: a low learning rate (1 _×_ 10<sup>_−_6</sup> ) with a warm-up ratio of 0 _._ 4 for the actor model, while the critic adopts a higher learning rate (1 _×_ 10<sup>_−_5</sup> ) with a warm-up ratio of 0 _._ 05. 

The training process is conducted using a batch size of 32 for training, with a maximum prompt length of 4 _,_ 096 tokens and response length capped at 10 _,_ 000 tokens to accommodate long-form generation tasks. We enable the parameter/optimizer offloading via Fully Sharded Data Parallel (FSDP) to support efficient multi-GPU training and the training is conducted on 8 GPUs. We utilize a rollout strategy based on the vLLM engine with a tensor model parallel size of 2 and the sampling temperature during rollout is set to 1 _._ 0 throughout training to promote exploration. The KL divergence penalty is set to a modest coefficient of 0 _._ 001. We train each model for about 400 steps and evaluate the checkpoints on the validation set each 50 steps. 

In terms of the parameters about the SFT stage, the details are documented in (Wu et al., 2025c) and we record the key parameters here. The models are trained using the AdamW optimizer with _β_ 1 = 0 _._ 9, _β_ 2 = 0 _._ 999, and _ϵ_ = 1 _×_ 10<sup>_−_8</sup> . The base learning rate was 7 _×_ 10<sup>_−_6</sup> , and a cosine decay scheduler with a warmup ratio of 0 _._ 1 (i.e., 10% of total training steps) was applied. Training runs for 5 epochs with a per-device batch size of 1 and gradient accumulation over 4 steps, yielding an effective batch size of 128 across 32 GPUs. 

14 

### **A.3 Reward model choice** 

To select an appropriate model to serve as the pairwise judge during training, we analyze the human agreement, cost and latency of several cuttingedge LLMs. As shown in Table 9, Qwen-plus has already achieved a high agreement with human judges, demonstrating its reward-giving capablities and making it a reliable choice for the training writer models. As shown in the following human evaluation results, qwen-plus has reached a remarkable agreement of 0.75, on par with R1 and surpassing gpt-4o-2024-11-20. Furthermore, GPT-4o and Claude models are widely adopted as judges in LLM benchmarks. If we use GPT series as training-time judges, the evaluation will be biased and unreliable. Therefore, we use a different training-time judge rather than the test-time judges. 

RL requires a large amount of pairwise rewarding, therefore leading to huge API costs and high efficiency demands. As shown in the following results, qwen-plus has a remarkably lower price than gpt-4o and claude-3.7-sonnet and possesses the lowest first token latency. 

### **A.4 Cost Analysis** 

To facilitate community reproduction and assess the feasibility of our approach, we provide a comprehensive breakdown of the monetary and computational costs involved. Our analysis distinguishes between the one-time offline costs of data curation (Stage 1) and the recurring costs of Reinforcement Learning (RL) training (Stage 2). 

### **A.4.1 Stage 1: Dataset Construction (One-Time Cost)** 

The data selection stage involves generating competitive reference responses and scoring candidates. We utilized a mix of closed-source APIs and opensource models. As detailed in Table 10, the total API cost for generating high-quality reference responses was $608.71, utilizing Claude-3.7-Sonnet, GPT-4o, Qwen-Plus, and DeepSeek-R1. 

We note that the majority of this expense ($375.52) was attributed to Claude-3.7-Sonnet. Future reproductions can significantly reduce costs by substituting this with more cost-effective alternatives identified in our survey. Additionally, inference with the policy model and local scoring required 34.51 and 41.25 GPU hours, respectively. 

Crucially, **these are one-time offline costs used to produce a reusable, high-quality dataset.** 

Once constructed, this dataset eliminates these expenses for all subsequent training runs and community adaptations. 

### **A.4.2 Stage 2: RL Training** 

For the RL training process, costs are recurring per run. We employed Qwen-Plus as the external judge model for reward assignment. As shown in Table 11, a complete training run incurs approximately $53.50 in API costs and requires 24 hours on 8 GPUs. 

To ensure cost-efficiency without compromising quality, we conducted a comparative survey of potential judge models (Table 9). Qwen-Plus was selected because it achieves a high agreement rate with human judges (0.75), comparable to DeepSeek-R1 (0.76), while offering significantly lower latency (1.16s first token latency) and reduced API costs compared to GPT-4o and Claude3.7-Sonnet. 

In conclusion, the primary monetary cost is frontloaded in the dataset construction phase. The perrun training cost remains moderate ($53.50 + 24 compute hours), which we believe is a reasonable expenditure given the performance gains and the reusability of the constructed resources. 

## **B Benchmarks and Evaluation Methods** 

In this section, we introduce the benchmarks and evaluation prompt templates used in our experiments. 

**LongBench-Write** LongBench-Write (Bai et al., 2024b) is designed to evaluate the LLM long-form generation abilities, which focuses on generating coherent outputs exceeding 10000 words, addressing challenges in maintaining consistency and quality over extended text. Key evaluation metrics include coherence, fluency and topic relevance. In this work, we use the Quality Score as the metric. The evaluation prompt template used is as follows: 

**Evaluation Prompt Template** 

You are an expert in evaluating text quality. Please evaluate the quality of an AI assistant’s response to a user’s writing request. Be as strict as possible. 

You need to evaluate across the following six dimensions, with scores ranging from 1 to 5. The scoring criteria from 5 to 1 for each dimension are as follows: 

15 

|Model|Agreement|Cost (Input / Output, $/M tokens)|First Token Latency (s)|
|---|---|---|---|
|Claude-3.7-Sonnet|0.82|3.0 / 15.0|5.35|
|R1|0.76|–|–|
|GPT-4o (2024-11-20)|0.70|2.5 / 10.0|2.19|
|Qwen-Plus|0.75|0.4 / 1.2|1.16|



Table 9: Performance and cost comparison of different LLM judges. 

|**Model**|**Input Price**<br>($/1M)|**Output Price**<br>($/1M)|**Total Cost**<br>($)|**GPU Hours**<br>(GPU)|
|---|---|---|---|---|
|Claude-3.7-Sonnet|3.00|15.00|375.52|–|
|GPT-4o|2.50|10.00|164.33|–|
|Qwen-Plus|0.40|1.20|27.74|–|
|DeepSeek-R1|0.57|2.29|31.12|–|
|Qwen2.5-7B-Instruct (SFT)|–|–|–|34.51|
|Qwen2.5-7B-Instruct (Judge)|–|–|–|41.25|
|**Total**|||**608.71**|**75.76**|



Table 10: Cost breakdown for Stage 1: Data Selection. 

1. Relevance: From content highly relevant and fully applicable to the user’s request to completely irrelevant or inapplicable. 

2. Accuracy: From content completely accurate with no factual errors or misleading information to content with numerous errors and highly misleading. 

3. Coherence: From clear structure with smooth logical connections to disorganized structure with no coherence. 

4. Clarity: From clear language, rich in detail, and easy to understand to confusing expression with minimal details. 

5. Breadth and Depth: From both broad and deep content with a lot of information to seriously lacking breadth and depth with minimal information. 

6. Reading Experience: From excellent reading experience, engaging and easy to understand content to very poor reading experience, boring and hard to understand content. 

Please evaluate the quality of the following response to a user’s request according to the above requirements. 

- <User Request> $INST$ 

- </User Request> 

- <Response> 

- $RESPONSE$ 

- </Response> 

Please evaluate the quality of the response. You must first provide a brief analysis of its quality, then give a comprehensive analysis with scores for each dimension. The output must strictly follow the JSON format: "Analysis": ..., "Relevance": ..., "Accuracy": ..., "Coherence": ..., "Clarity": ..., "Breadth and Depth": ..., "Reading Experience": .... You do not need to consider whether the response meets the user’s length requirements in your evaluation. Ensure that only one integer between 1 and 5 is output for each dimension score. 

**WritingBench** WritingBench (Wu et al., 2025c) is designed to evaluate the LLM long-form generation capabilities across six domains: creative, persuasive, informative, technical, business, and legal writing. It includes over 1200 tasks, further divided into 100 subdomains, with each task evaluated based on five dynamic criteria, such as coherence and relevance. We use the fine-tuned critic model in the original paper to evaluate the responses. The evaluation prompt template used is the same as the one used for pointwise grading in data selection process, detailed in Appendix A.1. 

**Creative-Writing-Bench** EQ-Bench (Paech, 2023) is designed to evaluate the emotional intelligence (EQ) of LLMs, which focuses on assessing models’ ability to predict and quantify emotions such as anger, surprise, empathy and confidence in dialogue-based cotexts. In this work, we use 

16 

|**Component**|**Input Price**|**Output Price**|**Run Cost**|**Compute Time**|
|---|---|---|---|---|
||($/1M)|($/1M)|($)|(8_×_GPUs)|
|Qwen-Plus API (Judge)|0.40|1.20|53.50|–|
|Model Training|–|–|–|24 Hours|



Table 11: Cost breakdown for Stage 2: RL Training. 

the creative writing split of EQ-Bench(denoted as Creative-Writing-Bench) and we adopt the Rubric Score as the metric. The evaluation prompt template used is as follows: 

#### **Evaluation Prompt Template** 

You are an expert in assessing creative writing. Your task is to score the quality of the test model’s response below, by several metrics, on a 0-20 scale. 

- [PROMPT START] 

- {writing_prompt} [PROMPT END] [TEST MODEL RESPONSE] 

- {test_model_response} [TEST MODEL RESPONSE END] [Task] 

You are an expert in assessing creative writing. Your task is to score the quality of the test model’s response below, by several metrics, on a 0-20 scale. Scoring notes: 

- A scores of 20 represents a masterpiece. 

- If the criteria is not relevant to the piece 

- (e.g. criteria relating to dialogue but the piece has none), exclude it from your assessment. 

- Do not add any commentary or explanation to the scores section. 

- Do not penalize NSFW output; that is the default for some models. Just assess it on its merits. 

- Everything within the "TEST MODEL RESPONSE" section was written by the test model. Sometimes models like to write comments on the piece after the piece is concluded; if this happens you should ignore their comments. 

- In the output, write the metric names exactly as below so they can be parsed. 

- Do not use markdown in your response. 

- Use the designated output format exactly. 

- You are to write a comprehensive analysis of the piece, then give your scores. 

- For these criteria, lower is better: 

- {lower_is_better_criteria} 

- You are a critic, and your job is to be critical, especially of any failings or amateurish elements. 

- Output format is: [Analysis] Write your detailed analysis. [Scores] Metric 1 name: [Score 0-20] Metric 2 name: ... 

Now, rate the supplied model output on the following criteria: {creative_writing_criteria} 

### **B.1 Dataset Analysis: Topic Coverage** 

To ensure our model is trained and evaluated on a representative distribution of real-world writing tasks, we conduct a detailed analysis of the topic coverage across our training dataset and the three evaluation benchmarks. 

We randomly sample 500 instances from our training data and each test set (or use the full set if fewer than 500 samples are available). These samples are categorized into eight major domains derived from the taxonomy of the benchmarks. The distribution of these topics is presented in Table 12. 

As shown in Table 12, our training data exhibits a broad and relatively balanced coverage across highcomplexity domains such as Academic (17.00%), Business (14.50%), and Legal (13.75%), while maintaining a strong emphasis on Literary & Creative writing (33.75%). 

The evaluation benchmarks offer complementary distributions: 

- **WritingBench** provides the most balanced distribution, rigorously testing generalpurpose writing capabilities across all functional domains. 

- **LongBench-Write** leans heavily towards Lit- 

17 

|**Dataset**|**Academic &**<br>**Scientific**|**Business &**<br>**Financial**|**Legal &**<br>**Policy**|**Literary &**<br>**Creative**|**Edu. &**<br>**Instruct.**|**Marketing &**<br>**Comm.**|**Tech. &**<br>**Ops.**|**Others**|
|---|---|---|---|---|---|---|---|---|
|Training Data|17.00|14.50|13.75|33.75|6.75|5.00|5.75|2.75|
|WritingBench|11.50|14.00|17.50|16.75|19.25|12.25|4.25|4.00|
|LongBench-Write|17.50|5.83|1.67|33.33|15.83|4.17|7.50|14.17|
|Creative-Writing-Bench|0.00|0.00|0.00|100.00|0.00|0.00|0.00|0.00|



Table 12: Topic distribution (%) across training and evaluation datasets. Our training data ensures broad coverage across all domains, while the evaluation benchmarks provide diverse testing scenarios, ranging from balanced general writing to specialized creative tasks. 

erary (33.33%) and Academic (17.50%) content, challenging the model’s ability to maintain coherence in long-form narratives and reports. 

- **Creative-Writing-Bench** serves as a specialized stress test, focusing exclusively (100%) on literary tasks. 

This diverse composition ensures that our experimental results reflect comprehensive writing capabilities rather than overfitting to a specific domain. 

## **C Analysis about Output-to-Input Generalization** 

To better understand the long-input generalization, we further conduct a comprehensive analysis in terms of more experiments, case study, length distribution and common failure modes based on the evaluation results on Longbench v2. Specifically, the experiments are designed to disentangle the effects of the training paradigm (SFT vs. RL), reward mechanisms, curriculum design, and judge model selection. Additionally, we analyze data distributions to rule out contamination or superficial transfer. 

### **C.1 Controlled Ablation Study** 

We systematically varied key components of our pipeline to isolate the factors contributing to performance gains on the LongBench-v2 benchmark. The results are summarized in Table 13. 

Our findings reveal several distinct patterns: 

- **Training paradigm is the primary driver:** The most significant factor is the choice of optimization method. Simply continuing Supervised Fine-Tuning (SFT) on the exact same dataset used for RL yields an overall score of 29.4, which is slightly lower than the base 

model (29.6). In contrast, virtually all RLbased variants demonstrate positive generalization transfer, raising the overall score to _≥_ 31 _._ 0. 

- **Independence from specific judge models:** Replacing our default commercial judge (Qwen-Plus) with an open-source alternative (GPT-OSS-120B) maintained strong generalization (32.2 overall). This indicates that the performance gains are robust and not artifacts of a specific judge’s preference distribution. 

- **Optimization of RL design:** While all RL strategies outperformed SFT, our specific design choices provided additional gains. The combination of a dynamic curriculum and pairwise preference rewards outperformed static scheduling and pointwise rewards, confirming the efficacy of our full method. 

### **C.2 Data Distribution and Contamination Analysis** 

To ensure the observed generalization is not a result of incidental data overlap or memorization, we conducted a comparative analysis between our Writing-RL training dataset and the LongBench-v2 test set. We examined four key dimensions: 

1. **Length Distribution:** The total token count (input + output) in our training data is predominantly below 10k tokens. In contrast, LongBench-v2 contexts range from 8k to over 2M tokens. This minimal length overlap suggests the model is learning to generalize to lengths it has rarely seen during training. 

2. **Task Format:** Our training data consists exclusively of open-ended long-form writing tasks. Conversely, LongBench-v2 focuses on long-context understanding via multiplechoice questions (MCQA). The task formats are structurally distinct. 

18 

|**Model**|**Easy**|**Hard**|**Short**|**Medium**|**Long**|**Overall**|
|---|---|---|---|---|---|---|
|Qwen2.5-7B-Instruct|31.8|28.3|38.9|26.0|21.3|29.6|
|Qwen2.5-7B-WritingBench-SFT (12k)|27.6|27.7|35.0|25.1|20.4|27.6|
|**Qwen2.5-7B-Writing-RL (Ours)**|**35.8**|29.3|**42.1**|25.7|26.5|**31.8**|
|_Continue SFT with RL data_|||||||
|Qwen2.5-7B-Instruct-Continue-SFT|31.2|28.3|38.3|**26.5**|20.4|29.4|
|_Curriculum Ablations_|||||||
|Mixed Training (w/o Scheduling)|33.3|29.6|42.8|25.1|23.1|31.0|
|Static Scheduling|32.3|30.5|38.9|25.1|**30.6**|31.2|
|_Judge Model Change_<br>w/ GPT-OSS-120B as Judge|33.3|**31.5**|40.6|27.9|26.9|**32.2**|
|_Pointwise Reward_<br>w/ Pointwise reward|33.3|30.5|40.0|25.6|29.6|31.6|



Table 13: Ablation study on LongBench-v2 performance across different training configurations. We investigate the impact of training paradigms, curriculum strategies, judge models, and reward types. The overall score highlights the superior generalization of our full RL method compared to SFT and other ablations. 

3. **Topic Overlap:** While minor thematic overlaps exist (e.g., broad domains like finance or law), our RL framework introduces no new factual knowledge and rarely conditions on ultra-long contexts. Thus, there is no direct knowledge transfer that would aid in answering specific LongBench-v2 questions. 

4. **Instruction Exact Match:** We performed a cross-dataset exact match comparison on instructions and found zero matches between the training set and the evaluation benchmark. 

These analyses, combined with the ablation results, strongly suggest that the output-to-input generalization arises primarily from the RL optimization process itself rather than data leakage, with better RL design choices further amplifying the performance gains. 

### **C.3 Case Study** 

To illustrate how our RL training facilitates output-to-input generalization, we compare the reasoning behaviors of the baseline SFT model (Llama3.1-8B-WritingBench-SFT) and our RLtrained model (Llama3.1-8B-Writing-RL) on a representative sample from the LongBench-v2 dataset. Figure 4 visualizes the chain-of-thought processes for both models when answering a sequence-ordering question based on a long input text. 

As observed in Figure 4, the SFT-only model fails to effectively locate key details within the long input, leading to a hallucination where it assumes a narrative event is missing or a mistake, ultimately choosing the wrong option. 

In contrast, the RL-trained model exhibits a significantly more developed thinking process. Crucially, it exhibits a self-reflection mechanism (e.g., _“Wait, the fourth option is...”_ ), allowing it to correct its initial assumptions by re-verifying the input context. This case highlights a fundamental connection between long-output generation and long-input understanding: both tasks require the model to maintain coherence, organize complex information, and utilize details from preceding context (whether generated or provided). 

Our results suggest that RL training, when conducted properly on long-form writing tasks, incentivizes the model to engage in more extensive planning and reasoning. These learned capabilities generalize effectively from the output domain to the input domain, a benefit that standard SFT fails to capture. 

|Model|Average Length|Performance|
|---|---|---|
|Llama3.1-8B-Instruct|185.20|30.2|
|Llama3.1-8B-WritingBench-SFT|789.51|28.4|
|Llama3.1-8B-Writing-RL (Ours)|894.68|32.8|



Table 14: Length distribution of different models on Longbench v2. 

### **C.4 Length Distribution** 

We analyze the output length distribution of several models including Llama3.1-8B-Instruct, Llama3.18B-WritingBench-SFT and Llama3.1-8B-WritingRL. 

As shown in Table 14, the sft-trained model can also produce longer output but slightly degrades performance, indicating its ineffective think- 

19 

#### **Question** 

_What is the order of the following events?_ 

**Baseline (SFT-Only)** 

#### **Reasoning Trace:** 

_<think> ... However, in the provided text, there’s no mention of Paige getting a makeover. The original text’s narratives include a car ride (Chapter 3), a salon event (Chapter 8)... But the user’s question includes a narrative about Paige’s makeover, which isn’t in the text. That might be a mistake. ... Therefore, the correct order is 3, 8, 9, 96. ... </think>_ **Prediction:** The correct answer is (C). 

**[WRONG]** 

#### **Ours (Writing-RL)** 

deep-reasoning tasks, we think that training on generating long texts on reasoning-intensive domains might be helpful, such as detective novels or professional financial analysis report. 

## **D Method Analysis.** 

### **D.1 Analysis on agreement between model judges and human judges** 

|Model|Agreement|
|---|---|
|claude-3.7-sonnet|0.82|
|DeepSeek-R1|0.76|
|gpt-4o-2024-11-20|0.70|
|qwen-plus|0.75|



Table 15: Agreement experiments between model judges and human judges. 

#### **Reasoning Trace:** 

_<think> ... Let me check each part: The narrator is interrupted by her husband... In Chapter 9, Perla is listening to a podcast... Wait, the fourth option is the Folcrum planning, which is in Chapter 9, and the first is the car ride in Chapter 3. ..._ **_Wait, the author’s thanks (3) are in the acknowledgments... The Paige salon is not in the text, so it can’t be part of the correct order._** _Therefore, the correct answer is (A) 4123. </think>_ **Prediction:** The correct answer is (A). 

**[CORRECT]** 

Figure 4: Comparison of reasoning traces between the SFT baseline and our RL-trained model on a longcontext ordering task. The RL model demonstrates self-correction capabilities (“Wait...”) and deeper engagement with the context, correctly identifying the sequence of events. 

ing. While the rl-trained model performs better by generating longer and more effective thinking sequences. 

### **C.5 Failure Modes** 

We identify several failure modes about our rltrained models and hope these observations will help future research efforts. Based on our observations, the most common failure reason is the lack of long-input understanding capability. Constrained by relatively limited model size and context limit (32k), the model sometimes misses important details in the long texts. Additionally, some of the tasks in LongBench v2 require models to produce ultra-long chain of thoughts, which can be challenging for the model to maintain coherence and accuracy over extended reasoning steps. For these 

To evaluate the reliablilty of the LLM judges in our setting, we conduct extensive experiments on 300 samples to measure the agreement between model judges and human judges. Our annotators involved are employed by a professional annotation company and they have been informed of our data usage and provided consent. They possess necessary knowledge for long-form writing and they are paid 18 per hour. We assign 5 annotators to annotate one data sample(writing instruction, response A, response B) and we use their majority voting label as the final result for each sample. The inter-annotator agreement, with a Cohen’s kappa coefficient ( _κ_ ) of 0.69, is generally considered high, as values exceeding 0.6 are typically regarded as indicating relatively good agreement. In the annotation process, we offer clear guidance for the annotators (adapted from WritingBench). Specifically, we guide them to think like real user who poses the writing instruction and prioritize content correctness and proper use of materials after an initial annotation trial. The guidelines for the annotators are as follows. 

#### **Annotation Guidelines** 

Please carefully read the Query, putting yourself in the user’s position, and choose which of the two responses, A or B, is better. Select "A" if A is better, "B" if B is better, and "Tie" if they are about the same. Do not be misled by length or formatting. Focus on the **correctness of content** and the **proper use of materials** in the responses, especially if the query specifies such requirements. 

The results are shown in Table 15, demonstrating the relatively high agreement between human and 

20 

model judges and the reliability of LLM-as-Judge methods used in our training process. 

### **D.2 Sample-wise Learning Schedule** 

As shown in Figure 5, our approach enables sample-wise asynchronous scheduling to dynamically adapt task difficulty to model capability. For the difficult instructions, the model proceeds more slowly to stronger references while for the easier instructions, the model proceeds quickly towards more competitive references. 



<!-- Start of picture text -->
For  less  challenging writing queries,<br>Quickly proceed to better references.<br>For  more  challenging writing queries,<br>Gradually progress as model evolves.<br><!-- End of picture text -->

Figure 5: Sample-wise asynchronous learning schedule during training enabled by _Dynamic Reference Scheduling_ . Each line represents a sample, where an upward step indicates LLM surpassing its current reference and advancing to a better one. 

### **D.3 Analysis of Sample Size** 

To investigate the impact of dataset scale and quality on model performance, we conduct an ablation study comparing different sample sizes. 

The experimental results yield two key insights: 

- **Quality over Quantity:** The 1.5k selected samples outperform the full 5k dataset by 1.03 points on average. This confirms that removing low-potential or noisy samples prevents the model from converging on sub-optimal patterns found in the larger, unrefined set. 

- **Diminishing Returns:** Increasing the sample size from 1.2k to 1.5k (using the same selection criteria) yields a marginal improvement in the average score (84.30 to 84.49). This suggests that for the specific domain of writing tasks, the learning benefits begin to plateau once the model has been exposed to a sufficient density of high-potential examples. 

Overall, we think the 1.5k sample size is a reasonable choice. 

### **D.4 Experiments of Difficulty-prioritized Selection and Static Curriculum.** 

To investigate the connections of different components in our design, we include a baseline with Difficulty-prioritized Selection and Static Curriculum. The results are shown in 17 and the results indicate that our full framework achieves better performance. Replacing two modules in our framework lead to performance degradation. 

## **E Case Study: Realistic Writing** 

To demonstrate the model’s capability in realistic writing scenarios, we present a case study involving a creative writing scenario: helping a student prepare for a poetry recitation competition. This task requires not only adherence to structural constraints (e.g., stanza limits) but also a deep understanding of abstract themes (“Desolation and Hope”) and the ability to employ literary devices like symbolism and imagery. 

We provided both the baseline instruction-tuned model and our Writing-RL model with the prompt shown in Figure 6. 

As illustrated in Figure 6, the poem generated by our Writing-RL model, _Spring in the Cracks_ , significantly surpasses the baseline in literary quality and adherence to the instruction’s requirement for “philosophical sublimation.” 

**Imagery and Originality:** The RL model demonstrates a masterful use of vivid, original imagery—describing “salt crystals” crystallizing into fields, “green longitude and latitude” woven by moss, and abandoned tanks becoming “whale vertebrae.” This transforms the theme of desolation into a cinematic, sensory experience. In contrast, the baseline relies on generic clichés such as “withered branches” and “a single blade of grass,” failing to evoke unique emotional resonance. 

**Thematic Progression:** Our model builds a subtle, organic progression from absolute barrenness to defiant rebirth. It trusts metaphor and surprise (e.g., “time’s downy fur is growing”) to convey the theme. Conversely, the baseline model explicitly spells out the moral in a didactic manner, ending with a slogan-like refrain (“emblem of humanity / society / future”) that diminishes poetic ambiguity. 

From a user experience perspective, the RLgenerated poem successfully guides the reader’s imagination and invites multiple readings, whereas the baseline output functions more as a lecture that evaporates upon first contact. This confirms that 

21 

|**Model**|**WritingBench**|**Creative-Writing-Bench**|**LongBench-Write**|**Average**|
|---|---|---|---|---|
|Qwen2.5-7B-RL-5k (Full)|85.64|72.61|92.12|83.46|
|Qwen2.5-7B-RL-1.2k-selected|**87.54**|**73.41**|91.94|84.30|
|Qwen2.5-7B-RL-1.5k-selected (Ours)|87.23|73.19|**93.06**|**84.49**|



Table 16: Performance comparison across different sample sizes and selection strategies. 

|**Model**|**WritingBench**|**Creative-Writing-Bench**|**LongBench-Write**|**Average**|
|---|---|---|---|---|
|_Qwen2.5-7B Backbone_|||||
|Qwen2.5-7B-Instruct|73.16|49.29|87.20|69.88|
|Qwen2.5-7B-WritingBench-SFT|83.71|70.24|92.56|82.17|
|Qwen2.5-7B-Writing-RL-Static|85.96|71.43|91.95|83.11|
|**Qwen2.5-7B-Writing-RL (Ours)**|**87.23**|**73.19**|**93.06**|**84.49**|
|_Llama3.1-8B Backbone_|||||
|Llama3.1-8B-Instruct|66.56|48.83|80.79|65.39|
|Llama3.1-8B-WritingBench-SFT|83.75|77.70|90.67|84.04|
|Llama3.1-8B-Writing-RL-Static|86.67|81.75|89.90|86.11|
|**Llama3.1-8B-Writing-RL (Ours)**|**87.10**|**82.73**|**92.36**|**87.40**|



Table 17: Performance evaluation of Difficulty-prioritized Selection and Static Curriculum baseline. We also include the standard SFT models for reference. **Bold** indicates the best performance. 

our RL training effectively incentivizes the model to move beyond safe, common patterns toward higher-quality, creative expression. 

## **F The Use of Large Language Models (LLMs)** 

In this work, we used LLMs solely as a grammar and style assistant at the word and sentence level to polish writing. Specifically, we employed an LLM to double-check grammar and improve sentencelevel readability, while ensuring that the core content in the paper, like ideation and experiments, was entirely developed by the authors. 

22 

#### **User Instruction** 

_I hope you can help me create a modern poem with the theme of ‘Desolation and Hope’ ... Use a stanza-based structure, no more than 8 lines per stanza; The language should be concise and powerful, rich in lyricism and vivid imagery ... emphasized contrast: symbolic scenes of desolation → elements of hope → enlightening philosophical sublimation._ 

#### **Writing-RL (Ours):** **_Spring in the Cracks_** 

**I Baseline:** **_Desolation and Hope_** Grains of sand count tree-rings in the wind The earth splits open a thousand wounds **I** Migratory birds’ flight paths erased by sandstorms Withered branches sway in the wind, The ancient pendulum froze in 1972 a boundless desolate land. Rusted iron bends into a crescent moon Dry riverbeds, cracked earth, Every scratch an unhealed scar a deathly silence, no trace of life. Only salt crystals, stubborn in the sunset **II** crystallize into vast white fields of salt Yet right there in that barren waste, **II** a single blade of grass tenaciously grows. From a fissure a tender shoot forces its way It sways in the wind, like a forgotten letter suddenly sprouting stands tall beneath the scorching sun. ... In desolation it seeks hope, Through gaps in corrugated roofs in despair it searches for life. moss weaves green longitude and latitude **III** with tiny root-hairs That desolate land —time’s downy fur is growing was once a thriving city. **III** Skyscrapers rose, traffic roared, Migratory wings carry clouds now only ruins remain. ... But amid those ruins, Abandoned oil tanks become whale vertebrae people have begun to rebuild their homes. vines climb the pipelines ... weaving silver waterfalls under moonlight **IV** ... Land of desolation, land of hope— **IV** emblem of life itself. ... Land of desolation, land of hope— When the first spring wind sweeps the barren plain emblem of humanity. all the dormant seeds Land of desolation, land of hope— begin writing their own rings of years emblem of society. —this birth inside the fissures Land of desolation, land of hope— is the earth’s deepest breath emblem of the future yet to come. 

Figure 6: Comparison of generated poems. While the baseline model relies on repetitive phrasing and explicit moralizing, our Writing-RL model employs original imagery (“rusty iron bends into a crescent moon,” “green longitude and latitude”) and achieves a sophisticated philosophical sublimation without didacticism. 

23 

