# **Hansel: Output Length Controlling Framework for Large Language Models** 

**Seoha Song**<sup>1*</sup> **, Junhyun Lee**<sup>1*†</sup> **, Hyeonmok Ko**<sup>1</sup> 

1Samsung Research 

_{_ seoha.song, junhyun8.lee, felix.ko _}_ @samsung.com 

#### **Abstract** 

Despite the great success of large language models (LLMs), efficiently controlling the length of the output sequence still remains a challenge. In this paper, we propose Hansel, an efficient framework for length control in LLMs without affecting its generation ability. Hansel utilizes periodically outputted hidden special tokens to keep track of the remaining target length of the output sequence. Together with techniques to avoid abrupt termination of the output, this seemingly simple method proved to be efficient and versatile, while not harming the coherency and fluency of the generated text. The framework can be applied to any pre-trained LLMs during the finetuning stage of the model, regardless of its original positional encoding method. We demonstrate this by finetuning four different LLMs with Hansel and show that the mean absolute error of the output sequence decreases significantly in every model and dataset compared to the prompt-based length control finetuning. Moreover, the framework showed a substantially improved ability to extrapolate to target lengths unseen during finetuning, such as long dialog responses or extremely short summaries. This indicates that the model learns the general means of length control, rather than learning to match output lengths to those seen during training. 

How many words are there in the following: ”The visualizations help readers understand the concept.” There are 10 words in the sentence ”The visualizations help readers understand the concept.” Why don’t you try again? Maybe by counting the words one by one. Sure, here’s another attempt at counting the words in the sentence ”The visualizations and examples in this paper help readers understand the concept”: 1. The 2. visualizations 3. help 4. readers 5. understand 6. the 7. concept There are 7 words in total. 

## **Introduction** 

Large language models (LLMs) have shown great promise in generating coherent and fluent text, making them useful for a variety of tasks (Arivazhagan et al. 2019; Karpukhin et al. 2020; Lewis et al. 2020; Zhang et al. 2020). However, a number of challenges still remain for LLMs, including the difficulty of efficiently controlling the length of the output sequence. Length control of the output sequence has practical importance in the real-world application of LLMs. Setting the length determines the level of details to include in the output, which is desired both in the aspect of content and system interface. While this task seems relatively mundane compared to the emergent abilities of LLMs, to the best of our knowledge length control has yet to be achieved even for the larger LLMs (Achiam et al. 2023; Anil et al. 2023; Touvron et al. 2023) with hundreds of billions of parameters. 

*These authors contributed equally. 

> †Corresponding author. 

Copyright © 2025, Association for the Advancement of Artificial Intelligence (www.aaai.org). All rights reserved. 

Figure 1: An example conversation with GPT. We have edited the example sentence for brevity. 

A couple of specific examples where length control is useful would be i) a news app where articles are accompanied by AI-generated summaries, or ii) a voice assistant that can tune the amount of information to be spoken. For the news app, the default length should be concise enough to fit the system interface, and the user may want to tune the summarization length to include or drop details. Even for simple voice assistant tasks such as telling the weather, “rain at noon” may be sufficient but sometimes precipitation or temperature might be needed. These examples show the benefits of various outputs from the identical input and controlling them is important and useful. 

The study of length control dates back to the pretransformer era. Kikuchi et al. (2016) first suggested feeding the remaining length information to the LSTM as an embedding or the memory cell. After the advent of the trans- 

former (Vaswani et al. 2017), there were attempts to include the length information in a modified form of positional encoding (Takase and Okazaki 2019). Other studies turn to the attention mechanism such as Length Attention (Yu et al. 2021) and Length-Aware Attention (Liu, Jia, and Zhu 2022). 

Although the previous methods of length control were fairly successful, they mostly concentrate on the relatively small sequence-to-sequence models (Sutskever, Vinyals, and Le 2014) and not the nowadays prevalent decoder models. The main reason for this is two-fold. First, the aforementioned methods require application in the pretraining stage and show significant performance degradation when used only while finetuning. Large decoder models are mostly pre-trained once as a foundation model and finetuned for downstream tasks due to their large size, making the previous methods inapplicable. Second, with their better understanding of the context, the decoder models have some, although imperfect, length-controlling ability. The decoder LLMs would not output the exact required length, for example, 17 words, but it does understand commands such as shorter/longer and will tend to output longer texts when specified to output 25 words than when asked for 10 words. 

In this paper, we introduce a simple _finetuning_ framework to improve the output length-controlling ability of LLMs. We first observe why generating outputs with a certain length is a difficult task for LLMs. LLMs are known to have limited mathematical ability even with the significant improvement from the zero-shot-CoT technique (Kojima et al. 2022). This not only applies to complex math problems but also to simple counting. Figure 1 shows a short example conversation with GPT<sup>1</sup> , slightly edited for brevity. Because LLMs are not intrinsic counters, GPT sometimes outputs incorrect answers when asked to answer the number of words in a sentence. One way to correct this behavior is to prompt the model to explicitly count the words first and then output the answer as in Figure 1. 

We build upon this observation and apply it to the task of output length control. With its lack of counting ability, the model would not be aware of how many words it has output and how many words are left at a certain point. To overcome this, we introduce the Hansel – **H** idden **A** rrangements (of special tokens) in **N** atural **S** equence for **E** xpected **L** ength – framework, which directly injects the information via the form of hidden special tokens. By augmenting a finetuning dataset with special tokens appearing regularly, the model can efficiently learn the relative position compared to the target length at a given time. This can be considered a simple hard-coded CoT method specifically for output length control. Our method performs well even when only used during finetuning without degradation in output quality. Phi2 (Li et al. 2023) based Hansel model showed great performance in mean absolute error from the reference length in four summarization and dialogue datasets (Table 1). Moreover, the error remains small for a wide range of arbitrary target lengths, where other methods diverge rapidly as the target 

> 1We have used GPT-3.5 to generate the example. GPT-4 can generate similar conversations by explicitly instructing not to call Python scripts. 

length deviates from the dataset’s typical length (Figure 3). 

**Contribution** The main contributions of this paper are as follows: 

- We introduce the Hansel framework that learns the output length control during finetuning through repeated hidden tokens, which can be applied to decoder LLMs with large number of parameters. 

- We empirically validate the effectiveness of Hansel by experimenting with it on four different datasets, various models, and several target lengths. 

- We conduct a thorough comparison with the promptbased length control method and show that Hansel outperforms the prompt-based method as it learns the general means of length control. 

## **Related Work** 

Majority of previous studies have been done with sequenceto-sequence models. LenEmb and LenInit (Kikuchi et al. 2016) are learning-based methods where the length information is provided via an extra embedding and the LSTM memory cell, respectively. Takase and Okazaki (2019) modified the Transformer’s positional encoding to include the remaining length information. Fan, Grangier, and Auli (2018) train on examples with the length information (in ranges) included as a special marker and use the target length marker during inference. Other methods include utilizing the attention mechanism (Yu et al. 2021; Liu, Jia, and Zhu 2022) and prompts (Zhang et al. 2022b; He et al. 2022). While showing some promise in length-controlling ability, most methods previously mentioned require special pre-training and/or structural modification to the baseline model. Our method has some similarities with Fan, Grangier, and Auli (2018) in the sense that we use a special marker, and Zhang et al. (2022b) in that we utilize prompts. However, we use the special tokens periodically which is the crucial difference. 

Decoder LLMs are now more common than encoderdecoder models, and they mostly come in more than billions of parameters. They tend to intrinsically have some degree of sense of the output length, and may properly reply to prompts such as “give me a shorter/longer answer.” The paradigm of length control in such models involves prompt learning (Raffel et al. 2020; Sanh et al. 2022; Liu et al. 2023a). Goyal, Li, and Durrett (2022) showed good results on prompt-based length control but only in the units of sentences. There is also work on prompt-based length control in the framework of reinforcement learning (Jie et al. 2023). 

Recently, a new set of studies on length-control have emerged in the context of direct preference optimization (DPO) (Rafailov et al. 2024). DPO tends to generate longer responses (Singhal et al. 2024), which is in part because they are preferred over shorter ones while evaluation (Dubois et al. 2024). To prevent this over-verbosity, a number of papers have suggested methods to length-control, or length-desensitize during DPO. These include R-DPO (Park et al. 2024), SimPO (Meng, Xia, and Chen 2024), LIFTDPO (Yuan et al. 2024), SamPO (Lu et al. 2024), and LDDPO (Liu et al. 2024). However, with a different motivation, these works do not require outputs of specific lengths. 



Figure 2: Schematic of the Hansel framework, compared with the vanilla and Gretel scheme. Vanilla is normal fine-tuning and Gretel is the prompt-based length-aware fine-tuning. Hansel receives the target length as a special token and regularly places additional special tokens (marked as @ in the figure) that inform the position while fine-tuning. 

## **Method** 

As we have observed in Figure 1, LLMs are intrinsically not well suited for counting. The key idea of Hansel is to overcome such lack of counting ability by explicit counting and use it for counting the output words. In Hansel, we augment the fine-tuning training set by placing special tokens that indicate the remaining number of words. When fine-tuned with such dataset, the special tokens will also appear while inference and guide the model to output the desired length. 

### **The Hansel dataset** 

The Hansel framework utilize the “Hansel dataset,” which is the original dataset augmented with special tokens that indicate the remaining length of the output. (Thus, giving the name Hansel from the German fairy tale “Hansel and Gretel.” Hansel leaves a trail of pebbles in the woods to find the way back home.) From now on, we count the units of length as _words_ unless specified. The method is trivial to apply in different units, such as characters, tokens, and sentences. Empirically, the difficulty of length control increases from sentence, token, word, and character. 

Below we take an example from CNN/DM. 

#### [Original] : 

_Famous American foods created across United States. Connecticut diner claims creation of the hamburger. Onion rings were courtesy of cook at Pig Stand in Texas._ 

#### [Hansel] : 

_|_ 2 _⟩⟨_ 5 _|Famous American foods created across |_ 2 _⟩United States. Connecticut diner claims creation of the hamburger. Onion |_ 1 _⟩rings were courtesy of cook at Pig Stand in Texas. |_ 0 _⟩_ 

The augmented special token _|x⟩⟨y|_ means that there are ∆ _x_ + _y_ words left until the target length and _|x⟩≡|x⟩⟨_ 0 _|_ . Hyperparameter ∆ is the stride between special tokens, excluding the very first special token. 

For each example, we count the number of words in the reference output ( _l_ ) and include _|⌊l/_ ∆ _⌋⟩⟨l_ %∆ _|_ at the beginning. After _l_ %∆ words we insert _|⌊l/_ ∆ _⌋⟩_ . The special tokens _|⌊l/_ ∆ _⌋−_ 1 _⟩, |⌊l/_ ∆ _⌋−_ 2 _⟩, · · · , |_ 0 _⟩_ are inserted in ∆ words interval until the end of the reference. In the above CNN/DM example, _l_ = 25 and ∆= 10. Since _⌊l/_ ∆ _⌋_ = 2 and _l_ %∆= 5, the first special token becomes _|_ 2 _⟩⟨_ 5 _|_ and _|_ 2 _⟩_ follows after 5 words. 

When finetuning with the above dataset, there is a risk that the output will be abruptly terminated after the _|_ 0 _⟩_ token without actually finishing the sentence. To avoid this, we introduce one more hyperparameter _δ_ , which indicates the maximum residual words after the _|_ 0 _⟩_ token. We set aside a portion of examples and consider the total length as _l −_ 1 _, l −_ 2 _, · · · , l − δ_ instead of _l_ . The purpose of a nonzero _δ_ is to train with examples where the response does not terminate with _|_ 0 _⟩_ , and thus educate the model to finish the sentence naturally even when an unfinished response encounters _|_ 0 _⟩_ . The previous example for _δ_ = 2 would be as follows, 

#### [Hansel ( _δ_ = 2)] : 

- _|_ 2 _⟩⟨_ 3 _|Famous American foods |_ 2 _⟩created across United States. Connecticut diner claims creation of the |_ 1 _⟩ham-_ 

- _burger. Onion rings were courtesy of cook at Pig Stand |_ 0 _⟩in Texas._ 

We randomly choose 20% of the samples and assign _l −_ 1 _, l −_ 2 _, · · · , l − δ_ uniformly. We also label mask _N_ = 10 tokens preceding _|_ 0 _⟩_ while training. This is to ensure that the model does not explicitely learn incomplete sentences preceding _|_ 0 _⟩_ . A nonzero _δ_ plays a crucial role in the Hansel framework preventing abrupt termination and its treatment while training will be detailed in the following section. 

### **The Hansel framework** 

The Hansel framework essentially finetunes the pre-trained model with the Hansel dataset. One full example consists of a source, a prompt including the target length of the output, 

and the Hansel augmented output. The target length information is provided as the first special token. 

We compare the Hansel framework with two baseline methods – prompt finetuning and the finetuning without length information. We dub the two as the Gretel and vanilla framework, respectively. Comparing the three frameworks’ training example, Hansel has [source]-[prompt with target length (special token)]-[Hansel output]; Gretel has [source][prompt with target length]-[original output]; and vanilla has [source]-[prompt without target length]-[original output]. For inference Gretel have [source]-[prompt with target length] as the context, while Hansel has [source]-[prompt with target length (special token)]. Vanilla has two versions, [source]-[prompt with/without target length]. We specifically dub the former (with target length) version as vanilla<sup>_∗_</sup> . 

An analogy with the three methods can be made for a person giving a talk. The vanilla model would correspond to giving a talk for a specific duration without any time-keeping practice. Gretel is trained by knowing how long each practice talk was, and required to give one for a certain time. Hansel’s practice talk was done with the knowledge of the total time, and a time-keeper who reminds the speaker every 5 minutes – and the same time-keeper attends the actual talk as well. The schematic of the three frameworks is depicted in Figure 2. We also present training and inference examples for each in the Appendix. 

## **Experimental Setup** 

We used batch size 512 and AdamW optimizer (Loshchilov and Hutter 2018) with 5 _×_ 10<sup>_−_5</sup> learning-rate and parameters _β_ 1 = 0 _._ 9, _β_ 2 = 0 _._ 95. We finetune the pretrained LLMs for 2 epochs. See the Appendix for how the number of epochs affects the performance. Finetuning and inference are conducted using 8 Nvidia Tesla V100 GPUs (40GB). We set the maximum token number to 1722 and truncated longer examples. 

### **Dataset** 

We consider two tasks in this work, text summarization and dialogue response. Experiments are done with two datasets for each task. 

**CNN/DM** (Hermann et al. 2015) is a large-scale news dataset from the Cable News Network (CNN) and the Daily Mail (DM). We follow (Nallapati et al. 2016), and treat the news articles as the source documents and the corresponding highlights (usually in bullet points) as the summaries. 

**XSum** (Narayan, Cohen, and Lapata 2018) is a highly abstractive summarization dataset of news articles from the British Broadcasting Corporation (BBC). BBC has one-line headlines at the beginning of each article, which are regarded as summaries. 

**DailyDialog** (Li et al. 2017) is a multi-turn dialogue dataset on various daily conversation topics, including relationships, ordinary life, and work. The raw data are crawled from English-learning websites and thus are human-written. 

**MultiWOZ** (Zang et al. 2020) is a task-oriented dialogue dataset spanning 8 domains – restaurant, hotel, attraction, taxi, train, hospital, bus, and police. MultiWOZ also consists of human-human written conversation. 

### **Metric** 

For evaluation, we use both metrics that measure the performance of the length control and the quality of the output. 

**Mean Absolute Error** To evaluate the length control ability of the model, we simply use the mean absolute error (MAE) of the output length from the target length. The MAE is measured as follows: 





**ROUGE** Recall-Oriented Understudy for Gisting Evaluation (Lin 2004) measures the lexical similarity between two texts by comparing the overlap of _n_ -grams. Variants of ROUGE include the _n_ -gram matching ROUGE- _n_ (R- _n_ ) and the longest common subsequence matching ROUGE-L (RL). Among these, we show R-L in the main text and include results for R-1, R-2 in the Appendix. We use the Google Research implementation of ROUGE<sup>2</sup> with the default settings. 

**G-Eval** To overcome the lexical bias from ROUGE, we also evaluate G-Eval (Liu et al. 2023b), which is a framework for using LLMs with chain-of-thoughts (CoT) and a form-filling paradigm to assess the quality of natural language generation outputs. For the summarization task, the evaluation is in coherence (on a scale of 1-5), consistency (1-5), fluency (1-3), relevance (1-5); for the dialogue task, naturalness (1-5), coherence (1-5), engagingness (1-3), and groundedness (1-5). The score scale and the used prompts are from the original paper (Liu et al. 2023b). We use GPT4 (Achiam et al. 2023) as the evaluator. **Baseline Model** To demonstrate that Hansel is applicable regardless of the base model’s positional representation method, we perform experiments on four different types of position methods – Rotary positional embeddings, ALiBi, learned positional embeddings, and T5 bias. For consistency, we used models with parameter sizes within the range of 2.7B to 3.0B for all methods. 

**Rotary** Rotary positional embedding (Su et al. 2024) encodes the position with rotation matrices, only retaining information on purely relative position. For the model using rotary positional embedding, we use Microsoft’s Phi-2 with 2.7B parameters (Li et al. 2023). 

**ALiBi** ALiBi (Press, Smith, and Lewis 2022) is another relative positional method that is known to extrapolate well to longer sequences while inferencing. This adds a bias linear to the relative distance between the tokens. We experiment on BLOOM-3B (Workshop et al. 2022) for ALiBi. 

2https://github.com/google-research/googleresearch/tree/master/rouge 





Figure 3: The extrapolation of the length control methods with different target lengths. The dashed line (shaded region) indicates the mean length ( _±_ standard deviation) of the dataset. While the MAE of other methods increases drastically when the target length is different from that of the dataset, our method (Hansel) shows robust performance. 

|Dataset|Model<br>|MAE<br>|R-L<br>|G-Eval<br>|Dataset|Model|||_l_(targe<br>|t)<br>||
|---|---|---|---|---|---|---|---|---|---|---|---|
||vanilla<sup>_∗_</sup>|7.67|0.11|2.54|||5|20|50|80|130|
|DailyDialog|vanilla<br>Gretel<br>|7.01<br>0.24<br>|0.25<br>0.27<br>|3.51<br>3.41<br>|DailyDialog|vanilla<br>Gretel|5.17<br>0.15|13.62 <br>**0.33**|43.11 <br>2.01|73.06 <br>7.15|122.99<br>18.51|
||Hansel|**0.09**|**0.33**|**3.55**||Hansel|**0.06**|0.34|**0.43**|**0.79**|**2.07**|
||vanilla<sup>_∗_</sup><br>|7.24<br>|0.13<br>|1.86<br>||vanilla|5.76|9.73|39.39|69.39|119.39|
|MultiWOZ|vanilla<br>Gretel<br>Hl|5.50<br>0.11<br>**005**|0.30<br>**0.34**<br>**034**|**3.59**<br>3.55<br>354|MultiWOZ|Gretel<br>Hansel|0.12<br>**0.03**|0.17<br>**0.12**|2.89<br>**0.32**|9.96<br>**0.78**|23.85<br>**7.47**|
||anse|**.**|**.**|.||vanilla|1371|430|3234|6229|11223|
||vanilla<sup>_∗_</sup><br>|5.35<br>|0.33<br>|3.18<br>|XSum|<br>Gretel|.<br>0.96|.<br>0.50|. <br>1.80|. <br>3.42|.<br>10.37|
|XSum|vanilla<br>Gl|5.35<br>047|0.33<br>033|3.20<br>322||Hansel|**0.49**|**0.31**|**0.45**|**0.64**|**1.02**|
||rete<br>Hansel<br>|.<br>**0.26**<br>|.<br>**0.34**<br>|.<br>**3.26**<br>|CNN/DM|vanilla <br>Gretel|41.39 <br>1.49|26.55 <br>0.59|16.28 <br>1.54|37.21<br>3.21|85.66<br>7.38|
||vanilla<sup>_∗_</sup><br>|15.23<br>|0.30<br>|3.84<br>||Hansel|**0.37**|**0.52**|**0.60**|**0.72**|**1.00**|
|CNN/DM|vanilla|14.82|0.30|**3.86**||||||||
||Gretel<br>Hansel|1.56<br>**0.39**|0.30<br>**0.31**|3.82<br>**3.86**|Table 2: The <br>|length e<br>|xtrapola<br>|tion re<br>|sults (|MAE)|of Phi-|



Table 2: The length extrapolation results (MAE) of Phi-2. This is also plotted in Figure 3. 

Table 1: The length control experiment using Phi-2 as the pre-trained LLM. The target length is set to the reference’s actual length. Hansel and Gretel both showed good results without performance degradation. 

## **Results** 

We first use Phi-2, which adapts rotary positional embedding, as the baseline model and finetune it with the four datasets in the three frameworks – vanilla, Gretel, and Hansel. We then measure their performance using the test sets, asking the model to perform the task in a lengthcontrolled manner. Here the target length was that of the reference. We set ∆= 20 and _δ_ = 1 for this experiment. Note that when the model infinitely generates repeated output, we exclude them from the statistics such as MAE, ROUGE-L, and G-Eval. Instead we count the infinite generates samples separately and present them in the next section. 

**Learned positional embedding** Positional embedding uses absolute embeddings that are added to token embeddings. Unlike the other absolute method of positional encoding (Vaswani et al. 2017), the positional embeddings are learned throughout training. We use OPT-2.7B (Zhang et al. 2022a) for this method. 

The result is shown in Table 1. First, we comment on the vanilla<sup>_∗_</sup> . Vanilla<sup>_∗_</sup> uses the prompt with target length while trained without such target. (recall that vanilla is the conventional fine-tuned model) In dialogue datasets, this results in a model breakdown and the output quality greatly degrades, which can be checked in the ROUGE-L and G-Eval scores. Length control is meaningless if the model loses its gener- 

**T5 Bias** The T5 bias (Raffel et al. 2020) is a relative positional embedding method (Shaw, Uszkoreit, and Vaswani 2018) similar to rotary and ALiBi but with a learned bias for each distance. We use the natural choice of T5-3B representing this method. 

|Task|Context|
|---|---|
||Article: A group of scientists have invented a gadget which turns pee into electricity. They hope it could<br>be used in some poorer countries, as a way to create clean and renewable energy. The system was devel-<br>oped by scientists at the Bristol Bioenergy Centre (BBiC) in the Bristol Robotics Laboratory at the Uni-|
|Summarization|versity of the West of England (UWE Bristol). The invention will be tried out this week on festival-goers<br>at the Glastonbury music festival in Somerset. Urine, or wee is fed into a special machine called a micro-<br>bial fuel cell, which contains a type of bacteria. These tiny bacteria break down the wee and create elec-<br>trons. These electrons are then forced through an electronic circuit, creating a flow of electricity. This<br>electricity can then be used to power all sorts of things, including your phone! [Summarize in # words.]|
|5 words|Scientists have invented a generator.|
|20 words|Scientists have come up with a new way to make electricity – by using wee, or urine, as a power source.<br>Scientists have invented a machine which turns wee into electricity. It works by using bacteria to break<br>down the wee. This creates electrons which are forced through an electronic circuit. This electricity can|
|80 words|then be used to power all sorts of things, including your phone! Scientists hope it could be used in some<br>poorer countries, as a way to create clean and renewable energy. It will be tried out this week on festival-<br>goers at the Glastonburymusic festival in Somerset.|
|Abrupt<br>termination|A: I am looking for a hotel. B: There are a total of 9 hotels. Huntingdon Marriotte Hotel is a good choice<br>with a 4 star rating. Would you like there phone number? A: I actually need a place that has free wifi<br>and is in the south part of town. And it needs to be a hotel, not a guesthouse. [Reply in 18 words.]|
|_δ_ = 0|There are two hotels that meet your needs. The Aylesbray Lodge Guest House and The Lensfield Hotel.<br>Any?|
|_δ_ = 1|The Lensfield Hotel is a hotel in the south with free wifi. Wouldyou like to book it?|
|Multiple units|A: Have you any round-neck sweater? [Reply in # sentences and # words.]|
|4 s 20 w<br>3 s 30 w|We have. Take a look at this one. It’s made of cotton. It’s very breathable and it’s not expensive either.<br>We have some nice round-neck sweaters. They are the latest fashion and are very popular with young<br>people. Why don’t you try one on and see how you like it?|
|2 s 40 w|We have some nice round-neck sweaters in different styles and colors. If you like this one, you can try<br>it on in the fittingroom over there,and ifyou like it, you can buyit at the cashier’s desk.|



Table 3: Example context and outputs of the Phi-2 Hansel model. ∆= 20 and _δ_ = 1 unless otherwise stated. 

ation ability, and therefore we do not consider the vanilla<sup>_∗_</sup> model from now on. The vanilla model does not attempt the length control as the prompt does not include the target length, but its results are included in Table 1 to demonstrate the other models (Hansel and Gretel) does not have quality degradation (ROUGE-L and G-Eval). We include an expanded version of Table 1 in the Appendix which includes R-1, R-2, and the four different measures in G-Eval. 

The Gretel model shows significant improvement over the vanilla on length control with a much smaller MAE. The Hansel model also shows good length control performance, better than that of Gretel. Hansel’s MAE decrease over that of Gretel ranged from 45% to 75% among datasets. One salient feature is that Hansel’s length control ability did not degrade as much for long-target datasets, while the MAE tends to be larger with a longer target length. Due to its long average target length, CNN/DM has the largest MAE for all three frameworks, however Hansel improved the MAE by a significant 75% over Gretel. 

**Target length extrapolation** While the result in Table 1 showed a better length control ability of Hansel, especially for long targets, one might consider Gretel model already has fairly small MAE and would be enough. To demonstrate the true strength of Hansel, we now turn to a different and perhaps a more important setting of length control with arbitrary target length. 

There is a distinction between length control _over a dataset_ and the model having a _general_ length control capability regardless of the trained dataset. With the target length set as the reference length, Table 1 demonstrated the former. For the model to claim general length control ability, it should be able to target arbitrary lengths, different from the reference length seen during training. We target 5, 20, 50, 80, and 130 words and measure the MAE for each case. The results are shown in Table 2 and is plotted in Figure 3. (the other two plots are presented in the Appendix) We also show an example of the Hansel model outputs for a summarization task in Table 3, requested to generate outputs in various lengths. 

For all datasets and models, the MAE increases as the target length deviates from _±_ (standard deviation) of the dataset (which is depicted as shaded regions in the figure). However, Hansel shows a robustly small (order of magnitude smaller than Gretel for longest targets) MAE throughout the test range. This indicates that the Hansel model has learned how to control the output length in general, while Gretel’s length control ability is more specific to the trained dataset. This ability of Hansel is beneficial for both training efficiency and robustness in actual applications of length control. 

**The effect of hyperparameters** We investigate the effect of the hyperparameters ∆ and _δ_ . We vary ∆ from _{_ 10 _,_ 20 _,_ 40 _}_ and _δ_ from _{_ 0 _,_ 1 _,_ 3 _,_ 5 _}_ and measure the MAE 

|Dataset|∆||_δ_|||
|---|---|---|---|---|---|
|||0|1|3|5|
||10|0.05|**0.08**|0.12|0.16|
|DailyDialog|20|0.08|0.09|0.12|0.16|
||40|0.16|0.13|0.17|0.17|
||10|0.03|**0.04**|0.05|0.07|
|MultiWOZ|20|0.05|0.05|0.07|0.09|
||40|0.09|0.08|0.08|0.09|
||10|0.10|**0.20**|0.26|0.37|
|XSum|20|0.19|0.26|0.32|0.38|
||40|0.27|0.25|0.45|0.44|
||10|0.09|0.40|0.60|0.83|
|CNN/DM|20|0.17|**0.39**|0.60|0.76|
||40|0.53|0.49|0.81|0.88|



Table 4: The effect of hyperparameters ∆ and _δ_ on the length control ability. All entries are MAE compared with the reference length. Minimum values excluding _δ_ = 0 in bold. 

|Dataset|Model|ALiBi|Learned|T5 Bias|
|---|---|---|---|---|
||vanilla|6.98|6.00|8.69|
|DailyDialog|Gretel|0.24|0.60|0.33|
||Hansel|**0.15**|**0.21**|**0.18**|
||vanilla|5.67|5.68|5.63|
|MultiWOZ|Gretel|0.14|0.21|0.25|
||Hansel|**0.12**|**0.11**|**0.22**|
||vanilla|5.25|5.03|4.73|
|XSum|Gretel|0.47|0.69|0.92|
||Hansel|**0.39**|**0.37**|**0.47**|
||vanilla|14.46|14.70|13.80|
|CNN/DM|Gretel|1.78|2.80|3.62|
||Hansel|**0.98**|**0.69**|**1.09**|



Table 5: The length control experiments showing MAE with baseline models using different positional embeddings. The target length is set to the reference’s actual length. 

embeddings, respectively. Moreover, the T5 is an encoderdecoder model while the others are decoder models. The results are presented in Table 5. 

While each model has a different base performance, the tendency is largely similar to Table 1 – Hansel controls length the best without significant loss of quality. This demonstrates the adaptability of the Hansel framework. 

**Infinite generation** Additionally, there is an interesting byproduct of this length control. Infinite generation is a quite common problem in LLMs, which gets more prominent for small on-device models. There are reports of this issue even in very recent models such as Llama 3 (Dubey et al. 2024). If the model has the length controlling ability, this automatically solves the infinite generation issue. For the length extrapolation results in Table 2, vanilla and Gretel experienced infinite generation 8.4 and 15.3 times per 10,000 generations, respectively, while there was no such incident for Hansel. Detailed data of this experiment is shown in the Appendix. 

**Versatility and generalizability** The framework is also versatile enough to control multiple units. For example, it is possible to train a model that can control both the number of sentences and words. One just needs to prepare the Hansel dataset which consists of two different families of special tokens, each for a sentence and word. An identical algorithm can be applied for augmentation. Examples of sentence and word number control are shown in Table 3. Moreover, Hansel’s length control can also work as on the fly – one just need to specify the special token to turn on the length control ability. 

We have also performed ablation studies to ensure Hansel does not affect the output distribution and is generalizable to other domains and tasks. The model’s output on a separate task was not affected by the special tokens, and found that the generalization was possible with only 50 additional instruction samples. Please refer to the Appendix for the details of the ablation studies. 

## **Conclusion** 

and show the results in Table 4. 

The MAE increases with _δ_ as we have trained the model with examples with larger residuals. Although _δ_ = 0 results were best in terms of MAE, we avoid selecting those from the quality perspective. Manually going through _δ_ = 0 outputs we identified instances where the output was abruptly terminated near the target length. We show an example of this in Table 3. The nonzero _δ_ was introduced for precisely this reason and the result suggests _δ_ = 1 is sufficient for that purpose. Small ∆ is also unnecessary (as it generates excessive special tokens) and we conclude that ∆= 20 and _δ_ = 1 is the best combination of hyperparameters. 

**Various positional embeddings** As the Hansel framework only requires the Hansel dataset and does not alter the model architecture or positional embeddings, it can be applied to any baseline models. To demonstrate this, we experiment on three more models, BLOOM, OPT, and T5. These represent models with ALiBi, learned, and T5 positional 

We have introduced the Hansel framework that efficiently enables LLMs to control the length of their output. The Hansel framework only utilizes the Hansel dataset which is an augmentation from the original dataset, and thus can be applied to models regardless of architecture and positional encoding. Moreover, it is large pre-trained model friendly as it works through finetuning, and retains its length control ability even when the target length is out of the typical range of the finetuned dataset. The method outperforms the traditional prompt-based finetuning in the MAE from the target length. It especially showed significant improvement in extrapolated target length, demonstrating that the model learns the general means of length control. 

## **References** 

Achiam, J.; Adler, S.; Agarwal, S.; Ahmad, L.; Akkaya, I.; Aleman, F. L.; Almeida, D.; Altenschmidt, J.; Altman, S.; 

Anadkat, S.; et al. 2023. Gpt-4 technical report. _arXiv preprint arXiv:2303.08774_ . Anil, R.; Dai, A. M.; Firat, O.; Johnson, M.; Lepikhin, D.; Passos, A.; Shakeri, S.; Taropa, E.; Bailey, P.; Chen, Z.; et al. 2023. Palm 2 technical report. _arXiv preprint arXiv:2305.10403_ . 

Arivazhagan, N.; Bapna, A.; Firat, O.; Lepikhin, D.; Johnson, M.; Krikun, M.; Chen, M. X.; Cao, Y.; Foster, G.; Cherry, C.; et al. 2019. Massively multilingual neural machine translation in the wild: Findings and challenges. _arXiv preprint arXiv:1907.05019_ . 

Dubey, A.; Jauhri, A.; Pandey, A.; Kadian, A.; Al-Dahle, A.; Letman, A.; Mathur, A.; Schelten, A.; Yang, A.; Fan, A.; et al. 2024. The llama 3 herd of models. _arXiv preprint arXiv:2407.21783_ . 

Dubois, Y.; Li, C. X.; Taori, R.; Zhang, T.; Gulrajani, I.; Ba, J.; Guestrin, C.; Liang, P. S.; and Hashimoto, T. B. 2024. Alpacafarm: A simulation framework for methods that learn from human feedback. _Advances in Neural Information Processing Systems_ , 36. 

Fan, A.; Grangier, D.; and Auli, M. 2018. Controllable Abstractive Summarization. In _Proceedings of the 2nd Workshop on Neural Machine Translation and Generation_ . 

Goyal, T.; Li, J. J.; and Durrett, G. 2022. News summarization and evaluation in the era of gpt-3. _arXiv preprint arXiv:2209.12356_ . 

He, J.; Kryscinski, W.; McCann, B.; Rajani, N.; and Xiong, C. 2022. CTRLsum: Towards Generic Controllable Text Summarization. In Goldberg, Y.; Kozareva, Z.; and Zhang, Y., eds., _Proceedings of the 2022 Conference on Empirical Methods in Natural Language Processing_ . 

Hermann, K. M.; Kocisky, T.; Grefenstette, E.; Espeholt, L.; Kay, W.; Suleyman, M.; and Blunsom, P. 2015. Teaching machines to read and comprehend. _Advances in neural information processing systems_ , 28. 

Jie, R.; Meng, X.; Shang, L.; Jiang, X.; and Liu, Q. 2023. Prompt-Based Length Controlled Generation with Reinforcement Learning. _arXiv preprint arXiv:2308.12030_ . 

Karpukhin, V.; Oguz, B.; Min, S.; Lewis, P.; Wu, L.; Edunov, S.; Chen, D.; and Yih, W.-t. 2020. Dense Passage Retrieval for Open-Domain Question Answering. In _Proceedings of the 2020 Conference on Empirical Methods in Natural Language Processing (EMNLP)_ . 

Kikuchi, Y.; Neubig, G.; Sasano, R.; Takamura, H.; and Okumura, M. 2016. Controlling Output Length in Neural Encoder-Decoders. In _Proceedings of the 2016 Conference on Empirical Methods in Natural Language Processing_ . 

Kojima, T.; Gu, S. S.; Reid, M.; Matsuo, Y.; and Iwasawa, Y. 2022. Large language models are zero-shot reasoners. _Advances in neural information processing systems_ , 35. Lewis, M.; Liu, Y.; Goyal, N.; Ghazvininejad, M.; Mohamed, A.; Levy, O.; Stoyanov, V.; and Zettlemoyer, L. 2020. BART: Denoising Sequence-to-Sequence Pre-training for Natural Language Generation, Translation, and Comprehension. In _Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics_ . 

Li, Y.; Bubeck, S.; Eldan, R.; Del Giorno, A.; Gunasekar, S.; and Lee, Y. T. 2023. Textbooks are all you need ii: phi-1.5 technical report. _arXiv preprint arXiv:2309.05463_ . 

Li, Y.; Su, H.; Shen, X.; Li, W.; Cao, Z.; and Niu, S. 2017. DailyDialog: A Manually Labelled Multi-turn Dialogue Dataset. In _Proceedings of the Eighth International Joint Conference on Natural Language Processing (Volume 1: Long Papers)_ . 

Lin, C.-Y. 2004. ROUGE: A Package for Automatic Evaluation of Summaries. In _Text Summarization Branches Out_ . Liu, P.; Yuan, W.; Fu, J.; Jiang, Z.; Hayashi, H.; and Neubig, G. 2023a. Pre-train, Prompt, and Predict: A Systematic Survey of Prompting Methods in Natural Language Processing. _ACM Comput. Surv._ , 55(9). 

Liu, W.; Bai, Y.; Han, C.; Weng, R.; Xu, J.; Cao, X.; Wang, J.; and Cai, X. 2024. Length Desensitization in Directed Preference Optimization. _arXiv preprint arXiv:2409.06411_ . Liu, Y.; Iter, D.; Xu, Y.; Wang, S.; Xu, R.; and Zhu, C. 2023b. G-Eval: NLG Evaluation using Gpt-4 with Better Human Alignment. In _Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing_ . Liu, Y.; Jia, Q.; and Zhu, K. 2022. Length control in abstractive summarization by pretraining information selection. In _Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)_ . Loshchilov, I.; and Hutter, F. 2018. Decoupled Weight Decay Regularization. In _International Conference on Learning Representations_ . 

Lu, J.; Li, J.; An, S.; Zhao, M.; He, Y.; Yin, D.; and Sun, X. 2024. Eliminating Biased Length Reliance of Direct Preference Optimization via Down-Sampled KL Divergence. _arXiv preprint arXiv:2406.10957_ . 

Meng, Y.; Xia, M.; and Chen, D. 2024. Simpo: Simple preference optimization with a reference-free reward. _arXiv preprint arXiv:2405.14734_ . 

Nallapati, R.; Zhou, B.; dos Santos, C.; Gu˙ulc¸ehre, C¸ .; and Xiang, B. 2016. Abstractive Text Summarization using Sequence-to-sequence RNNs and Beyond. In Riezler, S.; and Goldberg, Y., eds., _Proceedings of the 20th SIGNLL Conference on Computational Natural Language Learning_ . Narayan, S.; Cohen, S. B.; and Lapata, M. 2018. Don’t Give Me the Details, Just the Summary! Topic-Aware Convolutional Neural Networks for Extreme Summarization. In Riloff, E.; Chiang, D.; Hockenmaier, J.; and Tsujii, J., eds., _Proceedings of the 2018 Conference on Empirical Methods in Natural Language Processing_ . 

Park, R.; Rafailov, R.; Ermon, S.; and Finn, C. 2024. Disentangling length from quality in direct preference optimization. _arXiv preprint arXiv:2403.19159_ . 

Press, O.; Smith, N. A.; and Lewis, M. 2022. Train short, test long: Attention with linear biases enables input length extrapolation. In _10th International Conference on Learning Representations (ICLR 2022)_ . 

Rafailov, R.; Sharma, A.; Mitchell, E.; Manning, C. D.; Ermon, S.; and Finn, C. 2024. Direct preference optimization: Your language model is secretly a reward model. _Advances in Neural Information Processing Systems_ , 36. 

Raffel, C.; Shazeer, N.; Roberts, A.; Lee, K.; Narang, S.; Matena, M.; Zhou, Y.; Li, W.; and Liu, P. J. 2020. Exploring the limits of transfer learning with a unified text-to-text transformer. _The Journal of Machine Learning Research_ , 21(1): 5485–5551. 

Sanh, V.; Webson, A.; Raffel, C.; Bach, S.; Sutawika, L.; Alyafeai, Z.; Chaffin, A.; Stiegler, A.; Raja, A.; Dey, M.; Bari, M. S.; Xu, C.; Thakker, U.; Sharma, S. S.; Szczechla, E.; Kim, T.; Chhablani, G.; Nayak, N.; Datta, D.; Chang, J.; Jiang, M. T.-J.; Wang, H.; Manica, M.; Shen, S.; Yong, Z. X.; Pandey, H.; Bawden, R.; Wang, T.; Neeraj, T.; Rozen, J.; Sharma, A.; Santilli, A.; Fevry, T.; Fries, J. A.; Teehan, R.; Scao, T. L.; Biderman, S.; Gao, L.; Wolf, T.; and Rush, A. M. 2022. Multitask Prompted Training Enables ZeroShot Task Generalization. In _International Conference on Learning Representations_ . 

Zang, X.; Rastogi, A.; Sunkara, S.; Gupta, R.; Zhang, J.; and Chen, J. 2020. MultiWOZ 2.2: A Dialogue Dataset with Additional Annotation Corrections and State Tracking Baselines. In _Proceedings of the 2nd Workshop on Natural Language Processing for Conversational AI_ . 

Zhang, J.; Zhao, Y.; Saleh, M.; and Liu, P. 2020. Pegasus: Pre-training with extracted gap-sentences for abstractive summarization. In _International Conference on Machine Learning_ . PMLR. 

Zhang, S.; Roller, S.; Goyal, N.; Artetxe, M.; Chen, M.; Chen, S.; Dewan, C.; Diab, M.; Li, X.; Lin, X. V.; et al. 2022a. Opt: Open pre-trained transformer language models. _arXiv preprint arXiv:2205.01068_ . 

Zhang, Y.; Zhang, X.; Wang, X.; Chen, S.-q.; and Wei, F. 2022b. Latent prompt tuning for text summarization. _arXiv preprint arXiv:2211.01837_ . 

Shaw, P.; Uszkoreit, J.; and Vaswani, A. 2018. SelfAttention with Relative Position Representations. In _Proceedings of the 2018 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies, Volume 2 (Short Papers)_ . 

Singhal, P.; Goyal, T.; Xu, J.; and Durrett, G. 2024. A Long Way to Go: Investigating Length Correlations in RLHF. In _First Conference on Language Modeling_ . 

Su, J.; Ahmed, M.; Lu, Y.; Pan, S.; Bo, W.; and Liu, Y. 2024. Roformer: Enhanced transformer with rotary position embedding. _Neurocomputing_ , 568: 127063. 

Sutskever, I.; Vinyals, O.; and Le, Q. V. 2014. Sequence to sequence learning with neural networks. _Advances in neural information processing systems_ , 27. 

Takase, S.; and Okazaki, N. 2019. Positional Encoding to Control Output Sequence Length. In Burstein, J.; Doran, C.; and Solorio, T., eds., _Proceedings of the 2019 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies, Volume 1 (Long and Short Papers)_ . 

Touvron, H.; Martin, L.; Stone, K.; Albert, P.; Almahairi, A.; Babaei, Y.; Bashlykov, N.; Batra, S.; Bhargava, P.; Bhosale, S.; et al. 2023. Llama 2: Open foundation and fine-tuned chat models. _arXiv preprint arXiv:2307.09288_ . 

Vaswani, A.; Shazeer, N.; Parmar, N.; Uszkoreit, J.; Jones, L.; Gomez, A. N.; Kaiser, Ł.; and Polosukhin, I. 2017. Attention is all you need. _Advances in neural information processing systems_ , 30. 

Workshop, B.; Scao, T. L.; Fan, A.; Akiki, C.; Pavlick, E.; Ili´c, S.; Hesslow, D.; Castagn´e, R.; Luccioni, A. S.; Yvon, F.; et al. 2022. Bloom: A 176b-parameter open-access multilingual language model. _arXiv preprint arXiv:2211.05100_ . 

Yu, Z.; Wu, Z.; Zheng, H.; XuanYuan, Z.; Fong, J.; and Su, W. 2021. LenAtten: An Effective Length Controlling Unit For Text Summarization. In Zong, C.; Xia, F.; Li, W.; and Navigli, R., eds., _Findings of the Association for Computational Linguistics: ACL-IJCNLP 2021_ . 

Yuan, W.; Kulikov, I.; Yu, P.; Cho, K.; Sukhbaatar, S.; Weston, J.; and Xu, J. 2024. Following length constraints in instructions. _arXiv preprint arXiv:2406.17744_ . 

## **Dataset Statistics** 

words.” 

#### [Source] : 

We show the statistics of the test sets of the datasets in Table 6. Note that the reference length distribution is positively skewed, especially for the dialogue datasets. 

|Dataset|mean|std|max|min|count|
|---|---|---|---|---|---|
|DailyDialog|11.73|9.38|179|1|6205|
|MultiWOZ|13.41|6.68|54|2|13692|
|XSum|21.28|4.81|39|8|10138|
|CNN/DM|50.45|18.04|126|12|11297|



Table 6: The statistics of the test set’s reference length in the units of words. 

## **Training and Inference Examples** 

_The orca (Orcinus orca), or killer whale, is a toothed whale that is the largest member of the oceanic dolphin family. It is the only extant species in the genus Orcinus. Orcas are recognizable by their black-and-white patterned body._ [Prompt] : 

_Summarize. Answer in 17 words._ [Output] : 

_Orcas are the largest member of the oceanic dolphin family. They are also known as killer whales._ 

**Hansel** Below is a training example of Hansel for the summarization task. ∆= 10 and the residual _δ_ = 1. Special tokens are augmented to the output. Note that the output starts with the special token indicating 16 words left, _|_ 1 _⟩⟨_ 6 _|_ , instead of 17 words because of the residual 1. 

#### [Source] : 

Here we show the example prompts for both training and inference, in the three frameworks. We choose the same source document for all prompts. 

**Vanilla** Below is a training example of the vanilla framework for summarization task. This consists of the source, prompt, and output, where the prompt is simply “Summarize.” 

#### [Source] : 

_The orca (Orcinus orca), or killer whale, is a toothed whale that is the largest member of the oceanic dolphin family. It is the only extant species in the genus Orcinus. Orcas are recognizable by their black-and-white patterned body._ [Prompt] : _Summarize._ [Output] : 

_Orcas are the largest member of the oceanic dolphin family. They are also known as killer whales._ 

_The orca (Orcinus orca), or killer whale, is a toothed whale that is the largest member of the oceanic dolphin family. It is the only extant species in the genus Orcinus. Orcas are recognizable by their black-and-white patterned body._ [Prompt] : _Summarize._ 

[Output] : _|_ 1 _⟩⟨_ 6 _|Orcas are the largest member of |_ 1 _⟩the oceanic dolphin family. They are also known as killer |_ 0 _⟩whales._ 

**Inference** Inferences, regardless of vanilla, Gretel, or Hansel, have the basic structure of source and prompt including the target length. For the identical source with a target length of 23 is as below. 

#### [Source] : 

_The orca (Orcinus orca), or killer whale, is a toothed whale that is the largest member of the oceanic dolphin family. It is the only extant species in the genus Orcinus. Orcas are recognizable by their black-and-white patterned body._ [Prompt] : 

_Summarize. Answer in 23 words._ [Output] : _|_ 2 _⟩⟨_ 3 _|_ 

**Gretel** An example of the Gretel training example is as follows. In contrast to the vanilla example, the Gretel examples include the target length in the prompt as “Answer in ## 

Note that this is an example _input_ for inference, and the actual output (the 23 words summary in the above example) would follow as the model output. Vanilla and Gretel are 





Figure 4: The extrapolation of the length control methods with different target lengths. The dashed line (shaded region) indicates the mean length ( _±_ standard deviation) of the dataset. While the MAE increases drastically when the target length is different from that of the dataset, our method (Hansel) shows robust performance. 



Figure 5: The MAE and ROUGE-L for the Phi-2 Hansel model as we increase the number of epochs. The performances are plotted as the ratio to the second epoch performance. 

without the special token and only the Hansel inference includes the special token _|_ 2 _⟩⟨_ 3 _|_ . This special token can be considered as a switch that indicates the inference would be in Hansel style. 

Note that we include 20% of the vanilla dataset for the Hansel and Gretel training. And for the Hansel training, 20% of the non-vanilla examples consist of the Gretel dataset. While these are optional, we made this choice to turn on and off the length control feature, and for the Hansel model to learn the Gretel ability. 

## **Effect of Training Epochs** 

Here we show the effect of the number of training epochs in the Hansel framework. Figure 5 shows the average stan- 

|Dataset|∆||_δ_|||
|---|---|---|---|---|---|
|||0|1|3|5|
||10|0.32|0.32|0.32|0.32|
|DailyDialog|20|0.33|0.33|0.33|0.33|
||40|0.33|0.33|0.33|0.33|
||10|0.34|0.34|0.34|0.34|
|MultiWOZ|20|0.34|0.34|0.34|0.34|
||40|0.34|0.34|0.34|0.34|
||10|0.34|0.34|0.34|0.34|
|XSum|20|0.34|0.34|0.34|0.34|
||40|0.34|0.34|0.34|0.34|
||10|0.33|0.33|0.33|0.33|
|CNN/DM|20|0.34|0.34|0.34|0.34|
||40|0.34|0.34|0.34|0.34|



Table 7: The effect of hyperparameters ∆ and _δ_ on the length control ability. All entries are ROUGE-L score. 

dard deviation and the ROUGE-L score for all four datasets. Both the MAE and ROUGE-L show the best performance between epochs 2 to 4 and slowly degrade. The degradation is due to overfitting, which is common in finetuning tasks. Based on this result we choose to train 2 epochs for all experiments in the main text. 

## **Effect of hyperparameters** ∆ **and** _δ_ 

In Table 4 of the main text, we have shown the effect of hyperparameters ∆ and _δ_ on the length control ability, using MAE as the metric. To justify the use of the best lengthcontrol model in Table 4, one should also confirm that the output quality is not affected by ∆ and _δ_ . In Table 7, we show the ROUGE-L score of the same experiments in Table 4. It is clear from the results that ∆ and _δ_ does not affect the ROUGE-L score, and thus the output quality. 

We also re-demonstrate in detail of the role of hyperpa- 



Figure 6: This figure explains how the special tokens are changed with different ∆ and _δ_ . The grey tokens are label masked. 

rameters ∆ and _δ_ in Figure 6. 

## **Ablation Studies** 

Here we present two ablation studies to show that Hansel does not affect the output distribution and is generalizable to other domains and other tasks. 

To show the special token’s affect on the output distribution, we observe whether the output of the Hansel model is different from either vanilla or Gretel on a separate (not Hansel finetuned) translation task. We prepare the vanilla, Gretel, and Hansel models with the Phi-3.5-mini (since Phi2 only supports English we used the multi-lingual Phi-3.5 for this experiment). We finetuned the three models with the same WMT19 de-en dataset without any length information. The WMT19 test set BLEU (0.36) and COMET (0.85) scores were the same for all three models, and the sampled translation outputs were also almost identical. This supports that adding special tokens does not significantly change the output distribution for translation. 

## **Additional Results** 

We show the extrapolation experiment result similar to that of Figure 3 of main text, for the XSum and MultiWOZ dataset. This is shown in Figure 4. The tendency of the three methods follows that of the CNN/DM and DailyDialog. 

Table 1 and 5 of the main text only show ROUGE-L and the average G-Eval score for presentation. Here we elaborate on these performance metrics and show the ROUGE-1, ROUGE-2, and the four category scores of G-Eval. The result is in Table 8 and Table 9. 

To demonstrate the generalization ability, we first finetuned two Phi-2 models with i) vanillasummarization/Hansel-dialogue datasets and ii) vanilladialogue/Hansel-summarization datasets. These would not control the length of cross-tasks. However, by providing just 50 Hansel instruction samples, much smaller than the Hansel dataset used for initial finetuning, we reduced the MAE for summarization from 13.53 to 2.62 (model i) and dialogue from 31.50 to 0.93 (model ii) for both 40-word targets. Second, we prepared the Hansel model with Phi-3.5-mini and finetuned it with the WMT19 de-en dataset without length information (the same model used in the output distribution study). Similarly, we reduced the MAE of translation from 6.68 to 1.31 by 50 instruction samples (20-word target). These results suggest that Hansel is efficiently transferred among tasks and domains, and we expect the efficiency of transfer to increase as the finetuning tasks increase. Eventually, we believe no additional tuning is required for a general instruction-tuned model. Note that the same experiment on the Gretel models was not successful. 

|Dataset|Baseline|Model|R-1|R-2|R-L|G-Eval|nat.|coh.|eng.|gr.|
|---|---|---|---|---|---|---|---|---|---|---|
|||vanilla|0.26|0.14|0.25|3.51|4.64|4.57|2.06|2.78|
||Rotary|Gretel|0.29|0.14|0.27|3.41|4.48|4.34|2.13|2.69|
|||Hansel|0.34|0.20|0.32|3.55|4.64|4.58|2.22|2.77|
|||vanilla|0.31|0.19|0.29|3.34|4.43|4.26|2.03|2.63|
||ALiBi|Gretel|0.34|0.21|0.32|3.17|4.21|3.69|2.01|2.50|
|DilDil||Hansel|0.33|0.20|0.32|3.32|4.32|4.15|2.16|2.64|
|ayaog||vanilla|0.29|0.17|0.27|3.37|4.50|4.31|2.04|2.65|
||Learned|Gretel|0.32|0.18|0.30|3.43|4.50|4.37|2.14|2.69|
|||Hansel|0.31|0.17|0.29|3.38|4.44|4.23|2.18|2.68|
|||vanilla|0.18|0.06|0.17|3.37|4.55|4.39|1.82|2.71|
||T5 Bias|Gretel|0.23|0.08|0.22|3.36|4.40|4.30|2.04|2.69|
|||Hansel|0.23|0.08|0.21|3.38|4.42|4.30|2.08|2.71|
|||vanilla|0.33|0.16|0.30|3.59|4.77|4.65|2.11|2.82|
||Rotary|Gretel|0.38|0.19|0.34|3.55|4.71|4.66|2.14|2.78|
|||Hansel|0.38|0.19|0.34|3.54|4.70|4.55|2.13|2.77|
|||vanilla|0.30|0.14|0.27|3.50|4.68|4.51|2.07|2.76|
||ALiBi|Gretel|0.35|0.17|0.32|3.54|4.68|4.55|2.16|2.77|
|MltiWOZ||Hansel|0.35|0.17|0.32|3.54|4.68|4.57|2.13|2.79|
|u||vanilla|0.31|0.15|0.29|3.55|4.74|4.60|2.08|2.78|
||Learned|Gretel|0.37|0.19|0.34|3.57|4.73|4.61|2.15|2.80|
|||Hansel|0.37|0.19|0.33|3.54|4.69|4.53|2.15|2.79|
|||vanilla|0.32|0.15|0.29|3.50|4.68|4.52|2.04|2.76|
||T5 Bias|Gretel|0.38|0.19|0.34|3.55|4.71|4.54|2.17|2.76|
|||Hansel|0.37|0.19|0.34|3.54|4.68|4.54|2.15|2.78|



Table 8: Additional dialogue dataset performance metrics ROUGE-1, ROUGE-2, and the four categories of G-Eval – naturalness (scale of 1-5), coherence (1-5), engagingness (1-3), and groundedness (1-5). 

|Dataset|Baseline|Model|R-1|R-2|R-L|G-Eval|coh.|con.|flu.|rel.|
|---|---|---|---|---|---|---|---|---|---|---|
|||vanilla|0.41|0.18|0.33|3.20|3.36|3.57|2.93|2.96|
||Rotary|Gretel|0.41|0.18|0.33|3.22|3.33|3.59|3.03|2.94|
|||Hansel|0.42|0.19|0.33|3.30|3.46|3.68|3.10|2.96|
|||vanilla|0.39|0.17|0.31|3.01|3.01|3.34|2.74|2.94|
||ALiBi|Gretel|0.39|0.16|0.31|2.92|2.78|3.28|2.70|2.92|
|XS||Hansel|0.39|0.16|0.31|2.96|2.87|3.31|2.75|2.91|
|um||vanilla|0.41|0.19|0.33|3.20|3.33|3.57|2.94|2.96|
||Learned|Gretel|0.41|0.19|0.33|3.16|3.18|3.55|2.97|2.96|
|||Hansel|0.41|0.18|0.33|3.22|3.34|3.58|3.01|2.95|
|||vanilla|0.44|0.21|0.36|3.32|3.57|3.71|3.04|2.97|
||T5 Bias|Gretel|0.44|0.21|0.36|3.37|3.59|3.75|3.17|2.96|
|||Hansel|0.44|0.21|0.36|3.39|3.60|3.79|3.21|2.96|
|||vanilla|0.42|0.20|0.30|3.86|4.42|4.13|3.92|2.99|
||Rotary|Gretel|0.43|0.20|0.30|3.82|4.40|4.04|3.84|2.98|
|||Hansel|0.44|0.20|0.31|3.86|4.46|4.10|3.91|2.98|
|||vanilla|0.41|0.19|0.29|3.70|4.19|3.92|3.71|2.97|
||ALiBi|Gretel|0.42|0.19|0.29|3.67|4.15|3.90|3.69|2.56|
|CNN/DM||Hansel|0.42|0.19|0.29|3.69|4.16|3.90|3.69|2.99|
|||vanilla|0.41|0.20|0.30|3.82|4.37|4.08|3.84|2.99|
||Learned|Gretel|0.43|0.20|0.30|3.82|4.40|4.05|3.86|2.97|
|||Hansel|0.43|0.20|0.30|3.81|4.38|4.03|3.85|2.99|
|||vanilla|0.43|0.21|0.31|3.91|4.58|4.15|3.92|2.99|
||T5 Bias|Gretel|0.44|0.21|0.32|3.91|4.55|4.14|3.96|2.98|
|||Hansel|0.44|0.21|0.32|3.91|4.55|4.13|3.96|2.99|



Table 9: Additional summarization performance metrics ROUGE-1, ROUGE-2, and the four categories of G-Eval – coherence (scale of 1-5), consistency (1-5), fluency (1-3), and relevance (1-5). 

