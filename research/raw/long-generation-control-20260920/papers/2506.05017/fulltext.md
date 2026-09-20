# **Controlling Summarization Length Through EOS Token Weighting** 

**Emmanouil Stergiadis**<sup>a,1</sup> **, Zeno Belligoli**<sup>a,*,1</sup> **, Eran Fainman**<sup>a</sup> **and Ilya Gusev**<sup>a</sup> 

aBooking.com 

**Abstract.** Controlling the length of generated text can be crucial in various text-generation tasks, including summarization. Existing methods often require complex model alterations, limiting compatibility with pre-trained models. We address these limitations by developing a simple approach for controlling the length of automatic text summaries by increasing the importance of correctly predicting the _EOS_ token in the cross-entropy loss computation. The proposed methodology is agnostic to architecture and decoding algorithms and orthogonal to other inference-time techniques to control the generation length. We tested it with encoder-decoder and modern GPT-style LLMs, and show that this method can control generation length, often without affecting the quality of the summary. 

## **1 Introduction** 

Text summarization is the task of condensing essential information from a long text into a shorter one. Extractive text summarization methods create summaries by taking the most representative sentences from the original text, whereas abstractive text summarization focuses on generating completely new text [27]. This task finds applications in various domains, such as news [9], scientific papers [17], conversations [5], and review [10] summarization. 

Summarization tasks tend to be accompanied by various constraints, often dictated by the requirements of an application or product. Examples of these constraints are capping the maximum length of the generated text, using specific keywords in the summary, following a specific format or style [4]. 

Furthermore, despite the rise of large language models like ChatGPT or GPT-4 [21], we speculate (and confirm in Section 5) that simpler models can offer comparable summarization quality at a lower cost, making research in this field still relevant. 

In this work, we focus on controlling length in abstractive text summarization. This problem is motivated by the need to meet interface requirements, such as element sizes in mobile applications. In this context, summaries need to be of a desired character length to fit into the page to optimize user experience. 

To address this problem, we introduce a simple method of controlling summary length which involves weighting the end-of-sentence ( _EOS_ ) token more than other tokens at training time. Intuitively, this allows the model to focus on correctly predicting when to stop the generation, thus inducing it to respect the summary length distribution in its training data. We conduct experiments on two model families 

> _∗_ Corresponding Author. Email: zeno.belligoli@booking.com 

> 1 Equal contribution. 

and multiple decoding strategies to show the portability of the proposed approach across architectures and its complementarity to other inference-time length controlling techniques. 

## **2 Previous work** 

Methods for controlling the length of generated text can be categorized into two groups: learning-based and decoding-based approaches. Although learning-based methods involve alterations to the training architecture or loss function, decoding-based methods operate during the inference phase. 

Decoding-based techniques often involve preventing the model from producing the _EOS_ token by assigning it a probability of negative infinity and truncating the text once the desired token count is achieved [23], or by incorporating a length penalty into the beamsearch decoding algorithm [20]. 

On the other hand, learning-based methods adapt the attention mechanism to be more sensitive to length [28, 15] or train specialized embeddings that factor in the desired length of the generated text [12, 3, 14, 25]. In addition, Makino et al. [18] designed a modification of the objective function that increases the effectiveness of embedding-based methods, thus showing that the modifications of the training architecture and of the objective function are complementary to each other. Many of these techniques, however, entail intricate implementation steps and necessitate training new models from scratch, making them less feasible for integration with pretrained models. 

Notable exceptions to this constraint are the work of Miculicich et al. [19], who fine-tuned a pre-trained model with reversed positional encodings and showed competitive results both in terms of summary quality and length, and that of Chan et al. [1] and Jie et al. [11] who used a Markov decision process and reinforcement learning, respectively, to control the generation length. 

In line with this research trajectory, our method can be applied to train a new model from scratch as well as to fine-tune pretrained models. We refrain from altering the underlying architecture, and instead adopt a straightforward modification of the objective function which enhances our ability to govern generation length. 

## **3 Methodology** 

The intuition behind our method lies in the special importance of the _EOS_ token during training. We note that the cross-entropy loss calculated on that particular token is the only loss component directly teaching the model to respect the summary length distribution in its 

training data<sup>2</sup> . During the computation of the loss, the signal from that particular token gets diluted by the averaging operation among all other generated tokens, which depending on the dataset can range in number from a few dozens to a few hundreds. 

We therefore hypothesize that simply boosting the weight of that loss component will help the model follow the training length distribution more closely, without significantly affecting overall performance. To be precise, our work aims at enforcing an upper bound for the generation length, which is why we are only interested in penalising false negatives when predicting _EOS_ token (the loss component when the ground truth **is** _EOS_ ). The exact weight to be applied is a hyper-parameter on which we run an ablation study. 

In formal terms, we start from the original form of the cross entropy loss calculated over the sequence: 



where _V_ is the vocabulary, _N_ is the sequence length, _yn_ the ground truth token at time-step _n ∈_ (1 _, N_ ) and _xn_<sup>_v_isthelogitfortoken</sup> _v ∈ V_ at time-step _n_ . We then add a weighting term to derive: 



where 



Because this weighting marginally impacts the norm of the loss and therefore its gradient, we apply a re-scaling factor 



to make sure the norm of weight updates are not impacted in expectation. This effectively changes the mean pooling of loss components 1 _/N_ in the original loss to 1 _/_ ( _N_ + _W −_ 1) which represents a loss computed over _N_ + _W −_ 1 components: the _N −_ 1 non _EOS_ ones and the _EOS_ one counted _W_ times. 

The weight of the _EOS_ token _W_ is a hyper-parameter that controls the balance between semantics and length: when _W_ = 1, _L_ 2 goes back to treating _EOS_ just as another token ( _L_ 1 = _L_ 2); as _W →∞_ the loss assigns higher importance to not missing the _EOS_ token, thus making its predicted sequences increasingly short (potentially at the expense of quality). 

## **4 Experiments** 

We devised two variants of the proposed methodology based on the availability of datasets with different characteristics. For this, we create subsets of **CNN/Daily Mail** [8, 24] and **XL-sum** [6] with the desired characteristics. We consider only the English part of XL-sum and remove all summaries consisting of just one sentence (see Section 3 for the explanation). 

## _4.1 Fixed-Length Approach_ 

This variant requires datasets with summaries that respect the desired length constraint. Hence, we randomly select samples with a summary length of 250 and 175 characters or less for CNN/Dailymail and XL-sum, respectively. The training, validation, and test sets of both datasets consist of 10k, 500, and 500 samples. 

## _4.2 Dynamic-Length Approach_ 

This variant circumvents the need for manually curating datasets with a specific summary length by pre-pending the instruction ’Summarize with up to {K} characters the following text:’ to each sample in the dataset, where K is the number of characters in the reference summary. This would induce the model to "learn to count" the number of characters at inference time, thus being able to generate summaries of any desired length. For CNN/Dailymail we gather 100k, 500, and 500 samples for the train, validation and test set. For XLsum we gather 20k, 500, and 500 samples for the train, validation and test set. For every sample, we prepend the prompt above and, for simplicity, round K up to the closest number in the range between 50 and 800 with a stride of 50 for CNN/Dailymail, and in the range between 25 and 400 with a stride of 25 for XL-sum. 

## _4.3 Base Models and Hyperparameters_ 

For both variants, we fine-tune the pre-trained T5-base [22] and Llama2 7B [26] models with values of the _EOS_ token weight of 1 (baseline) and 10. We compare two decoding strategies: greedy decoding, and beam search with 5 beams and length penalty values of -1, 0 and 1. 

We use the Hugging face<sup>3</sup> framework to fine-tune our models. We use the AdamW optimizer [16] with a learning rate of 5e-5 and weight decay of 0.01. We reduce the learning rate using a cosine scheduler for Llama-2 7B and a linear one for T5-base. We train using an effective batch size of 2 on all models for a maximum of 10,000 steps and pick the best checkpoint in terms of validation loss. We use a maximum source length of 4096 tokens and target max length of 512 tokens. For Llama-2 7B, instead of fine-tuning the full network, we use qLoRA adapters [2] for every linear layer with a _r_ of 16, an _α_ of 16, and dropout of 0.05. 

As baselines, we use gpt-3.5-turbo and gpt-4o by OpenAI<sup>4</sup> with default generation parameters and the following prompt template prepended and appended to the input text: "Summarize with up to {K} characters:".<sup>5</sup> 

## _4.4 Metrics_ 

As metrics, we report (a) **ROUGE-N** [13]: a relevance score for text generation tasks which relies on the intersection of N-grams between the reference and prediction. Since we observed a strong correlation between ROUGE metrics, we report only ROUGE-2 in the main paper and the full suite in Appendix A; (b) **BERTScore** [29]: a semantic similarity score calculated using contextual embeddings from a pre-trained BERT model, in our case the 40th layer of Debertaxlarge-mnli [7] as it correlated the best with human judgement in the WMT-16 benchmark; (c) **Percent of too long summaries** : the percent of generated summaries that exceed the number of character limitation. This is our primary metric. 

> 3 https://huggingface.co/ 

> 2 This is not the case when the summary consists of a single sentence terminated by a period. In that case, the period token acts as an extra, albeit somewhat weaker, _EOS_ token. 

> 4 https://openai.com/ 

> 5 We tested different positions for the prompt and found that both prepending and appending it to the input text yields the best results. 



## **5 Results** 

Table 1 shows how metrics differ across several _W_ settings. As expected, higher values result in better length control by shifting the distribution of generated length to the left as shown in Figure 1. However we note there are diminishing returns after a certain value of _W_ which in our setting lies somewhere between 10 and 100. This is also why we fixed _W_ = 10 for all subsequent experiments. 

|_w_|Rouge-2|BertScore|% of long|
|---|---|---|---|
||**T**<br>|**5-base**<br>||
|1|14.7|26.1|9.8|
|10|14.5|26.0|5.4|
|100|14.3|25.6|8.6|
|1000|143|261|22|
||.<br>**Lla**<br>|.<br>**ma-2-7B**<br>|.<br>|
|1|17.3|34.6|7.6|
|10|17.0|33.2|1.8|
|100|15.4|30.0|0.4|
|1000|12.2|26.5|0.0|





<!-- Start of picture text -->
(a) T5-base<br><!-- End of picture text -->



**Table 1** : Results for CNN/Daily Mail, Fixed Length approach (250 characters), different EOS weights and greedy decoding. 

The results for the Fixed-length approach are shown in Tables 3 and 4. We observe that the proposed method always controls length better than the baseline, across architectures and decoding strategies. For T5-base, our method does not show significant degradation of summary quality across all settings, both in terms of Rouge-2 and BertScore. For Llama-2-7B, on the other hand, there seems to be often a trade off between summary quality and length control. 

We want to ensure that the length decreasing mechanism learned using our method is not trivial, i.e. similar to a simple truncation baseline. We include that baseline (truncate the text at exactly 250 characters for the CNN/Daily Mail dataset) and measure the percentage of generated summaries that do not end with a punctuation mark. This is a proxy for unnaturally truncated text, an undesirable effect. Table 2 shows that, unlike the naive baseline, our method does not unnaturally cut-off sentences. 

(b) Llama-2 7B 

|method|% cut-off|**Figure 1**: Length|distribu|tions of p|redicted|test sum|maries|with diff|
|---|---|---|---|---|---|---|---|---|
|**T5-b**|**ase**|ent EOS weights|for CN|N/Daily|mail.||||
|_w_ = 1|7.0||||||||
|_w_ = 10<br>|8.4<br>||Rou|ge-2|Bert|Score|% of t|oo long|
|truncation|16.2||_w_=1|_w_=10|_w_=1|_w_=10|<br>_w_=1|<br>_w_=10|
|**Ll**|**27B**||||||||
|**am**<br>|**--**<br>|||**T5-**|**base**||||
|_w_ = 1<br>|4.6<br>|Greedy|**14.7**|14.5|**26.1**|26.0|9.8|**5.4**|
|_w_ = 10<br>|4.6<br>|Beam_−_1|**15.7**|15.2|**27.4**|26.9|7.0|**2.8**|
|truncation|11.6|Beam0|15.6|**15.7**|**27.4**|26.9|10.2|**4.2**|
|||Beam+1|15.4|**15.7**|25.5|**26.1**|57.4|**37.0**|
|ation and E|OS weighting on cut-off sentences|||**Llam**|**a-2-7B**||||
|/Daily Mai|l dataset. Greedy decoding.|Greedy|**17.3**|17.0|**34.6**|33.2|7.6|**1.8**|
|||Beam_−_1|**16.4**|15.6|**30.6**|28.6|1.4|**0.0**|
|wthatthep|ositiveeffectsofourmethodare|Beam0|**16.7**|15.3|**30.8**|28.3|1.0|**0.0**|
|<br>ding strate|<br>ies and in particular are present|Beam+1|**16.7**|15.5<br>|**30.8**<br>|28.6|2.0|**0.0**|
|<br>|,  ,<br> <sup>6</sup>|||Op|enAI||||
|with lengt<br>|penalty is used, proving that our<br>|gpt-3.5-turbo|1|2.3|2|8.1|3|6.2|
|o inference-<br>i|ime length control techniques. We<br>i|gpt-4o|1|2.9|2|9.1|7|6.8|



**Figure 1** : Length distributions of predicted test summaries with different EOS weights for CNN/Dailymail. 

**Table 2** : Effect of truncation and EOS weighting on cut-off sentences and length on the CNN/Daily Mail dataset. Greedy decoding. 

Tables 3 and 4 show that the positive effects of our method are consistent across decoding strategies and, in particular, are present even when beam search with length penalty<sup>6</sup> is used, proving that our method is orthogonal to inference-time length control techniques. We also note that gpt-3.5-turbo and gpt-4o failed to adhere to the specified length constraints provided via prompts. Both models show inferior performance compared to our fine-tuned Llama-2 7B and T5-base across all metrics. 

**Table 3** : Results for modified CNN/Daily Mail, Fixed Length approach (250 characters). The subscripts in Beam denote the value of the length penalty parameter. 

> 6 The _lp_ parameter is actually a length reward as implemented in HuggingFace, i.e. positive values penalise short, rather than long generations 

||Ro<br>_w_=1|uge-2<br>_w_=10|Bert<br>_w_=1|Score<br>_w_=10|% of t<br>_w_=1|oo long<br>_w_=10||Rou<br>_w_=1|ge-2<br>_w_=10|Bert<br>_w_=1|Score<br>_w_=10|% of t<br>_w_=1|oo long<br>_w_=10|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|||**T5-**|**base**||||||**T5-**|**base**||||
|Greedy|11.9|**12.0**|33.2|**33.9**|2.0|**0.6**|Greedy|10.9|**11.2**|32.4|**32.6**|**10.4**|11.4|
|Beam_−_1|12.7|**12.8**|36.2|36.2|0.0|0.0|Beam_−_1|**12.5**|12.2|**34.4**|34.1|**7.2**|7.6|
|Beam0|**13.0**|12.9|**36.3**|36.2|0.0|0.0|Beam0|**12.7**|12.3|**34.4**|34.2|**7.2**|8.0|
|Beam+1|12.9|**13.0**|33.1|**34.4**|8.2|**4.8**|Beam+1|**12.6**|12.3|31.6|**31.7**|24.4|**23.8**|
|||**Llam**|**a-2-7B**||||||**Llam**|**a-2-7B**||||
|Greedy|**17.5**|16.9|**43.9**|43.6|1.0|**0.8**|Greedy|**16.5**|15.7|41.6|41.6|**7.2**|9.2|
|Beam_−_1|**18.3**|18.2|44.0|44.0|0.0|0.0|Beam_−_1|17.1|**17.5**|42.0|**42.2**|**3.4**|3.6|
|Beam0|18.2|18.2|**44.0**|43.9|0.0|0.0|Beam0|17.1|**17.5**|41.8|**42.2**|**3.4**|3.8|
|Beam+1|18.3|18.3|**44.0**|43.9|**0.0**|0.2|Beam+1|17.0|**17.5**|41.8|**42.2**|**3.6**|4.0|
|||Op|enAI||||||Op|enAI||||
|gpt-3.5-turbo|4|.6|2|4.5|1|1.4|gpt-3.5-turbo|3|.8|2|2.5|2|9.0|
|gpt-4o|4|.3|2|4.6|2|7.4|gpt-4o|3|.3|2|2.5|3|3.0|



**Table 4** : Results for XLsum-multi-sentence, Fixed Length approach (175 characters). 

**Table 6** : Results for XLsum-multi-sentence, Dynamic Length approach with K in range(start=25, stop=400, step=25). 

Tables 5 and 6 show the results for the Dynamic Length variant. For CNN/Dailymail, we observe the proposed method significantly improves length control over the baseline. In addition, it also improves summary quality for T5-base but not for Llama2 7B. On XL-sum, our approach achieves comparable summary quality to the baseline for T5-base, and consistently better summary quality for Llama-2 7B. However, it fails to improve on length control with respect to the baseline. This is unexpected. We speculate this may be due to the summary length distribution of XL-sum being heavily right-skewed with a bimodal distribution as shown in Figure 2 (shown for the Fixed length dataset). The presence of a consistent number of summaries far below the length threshold nudges the model towards producing short text. This is in contrast to the distribution of CNN/Dailymail, for which most of the mass is concentrated close to the threshold. 

||Rou<br>_w_=1|ge-2<br>_w_=10|Bert<br>_w_=1|Score<br>_w_=10|% of t<br>_w_=1|oo long<br>_w_=10|
|---|---|---|---|---|---|---|
|||**T5-**|**base**||||
|Greedy|15.6|**16.3**|25.5|**26.8**|37.2|**18.6**|
|Beam_−_1|16.6|16.6|27.8|**27.9**|34.0|**13.4**|
|Beam0|16.6|**16.8**|27.8|**27.9**|36.4|**20.0**|
|Beam+1|15.9|**16.9**|24.6|**27.4**|83.4|**61.2**|
|||**Llam**|**a-2-7B**||||
|Greedy|**18.8**|18.7|**35.9**|35.5|21.0|**12.4**|
|Beam_−_1|**18.6**|18.1|**34.1**|32.8|14.8|**8.4**|
|Beam0|**18.7**|18.1|**34.1**|32.9|17.0|**9.6**|
|Beam+1|**18.7**|18.1|**34.2**|32.8|19.6|**11.0**|
|||Ope|nAI||||
|gpt-3.5-turbo|1|2.1|2|8.8|1|8.0|
|gpt-4o|1|3.4|3|0.9|5|3.0|



**Table 5** : Results for CNN/Daily Mail, Dynamic Length approach with K in range(start=50, stop=800, step=50). 

## **6 Conclusions** 

This paper introduced a simple and effective method for controlling text summarization length: increasing the weight of the EOS token in the training loss function. Our experiments across diverse models (T5-base, Llama-2 7B) and decoding strategies demonstrated that this technique significantly improves adherence to length constraints, often without a substantial loss in summary quality as measured by ROUGE-2 and BERTScore. 





<!-- Start of picture text -->
(a) CNN/Dailymail training set distribution.<br><!-- End of picture text -->





<!-- Start of picture text -->
(b) XLsum-multi-sentence training set distribution.<br><!-- End of picture text -->

**Figure 2** : Length distributions of summaries in training sets. 

The proposed EOS weighting is architecture-agnostic, easy to implement, and complementary to inference-time length control methods. It provides a practical means to fine-tune pre-trained models to 

generate summaries that meet specific length requirements, a crucial consideration for many real-world applications. This work thus offers a valuable contribution to the field of controllable text generation by providing an accessible tool for more precise management of output length. 

## **7 Limitations** 

In general, the proposed method seems to effectively control generation length without compromising the quality of the generated text. However, it seems the effectiveness of the method depends on the characteristics of the underlying dataset. This is exemplified by the results on the XL-sum, whereby the heavily right-skewed distribution of summary length seems to reduce the efficacy of our method. 

Secondly, the fine-tune process required for pre-trained language models incurs significant computational costs, potentially limiting the scalability and accessibility of our method compared to approaches that solely rely on inference-time operations. 

## **References** 

- [1] H. P. Chan, L. Wang, and I. King. Controllable summarization with constrained Markov decision process. _Transactions of the Association for Computational Linguistics_ , 9:1213–1232, 2021. doi: 10.1162/tacl_ a_00423. URL https://aclanthology.org/2021.tacl-1.72. 

- [2] T. Dettmers, A. Pagnoni, A. Holtzman, and L. Zettlemoyer. Qlora: Efficient finetuning of quantized llms. _Advances in Neural Information Processing Systems_ , 36, 2024. 

- [3] A. Fan, D. Grangier, and M. Auli. Controllable abstractive summarization. _arXiv preprint arXiv:1711.05217_ , 2017. 

- [4] A. Fan, D. Grangier, and M. Auli. Controllable abstractive summarization. In A. Birch, A. Finch, T. Luong, G. Neubig, and Y. Oda, editors, _Proceedings of the 2nd Workshop on Neural Machine Translation and Generation_ , pages 45–54, Melbourne, Australia, July 2018. Association for Computational Linguistics. doi: 10.18653/v1/W18-2706. URL https://aclanthology.org/W18-2706. 

- [5] B. Gliwa, I. Mochol, M. Biesek, and A. Wawer. SAMSum corpus: A human-annotated dialogue dataset for abstractive summarization. In L. Wang, J. C. K. Cheung, G. Carenini, and F. Liu, editors, _Proceedings of the 2nd Workshop on New Frontiers in Summarization_ , pages 70–79, Hong Kong, China, Nov. 2019. Association for Computational Linguistics. doi: 10.18653/v1/D19-5409. URL https://aclanthology.org/D19-5409. 

- [6] T. Hasan, A. Bhattacharjee, M. S. Islam, K. Samin, Y.-F. Li, Y.-B. Kang, M. S. Rahman, and R. Shahriyar. Xl-sum: Large-scale multilingual abstractive summarization for 44 languages. _arXiv preprint arXiv:2106.13822_ , 2021. 

- [7] P. He, X. Liu, J. Gao, and W. Chen. Deberta: Decoding-enhanced bert with disentangled attention. _CoRR_ , 2020. URL http://dblp.uni-trier.de/ db/journals/corr/corr2006.html#abs-2006-03654. 

- [8] K. M. Hermann, T. Kocisky, E. Grefenstette, L. Espeholt, W. Kay, M. Suleyman, and P. Blunsom. Teaching machines to read and comprehend. _Advances in neural information processing systems_ , 28, 2015. 

- [9] K. M. Hermann, T. Koˇciský, E. Grefenstette, L. Espeholt, W. Kay, M. Suleyman, and P. Blunsom. Teaching machines to read and comprehend. In _Proceedings of the 28th International Conference on Neural Information Processing Systems - Volume 1_ , NIPS’15, page 1693–1701, Cambridge, MA, USA, 2015. MIT Press. 

- [14] Y. Liu, Z. Luo, and K. Zhu. Controlling length in abstractive summarization using a convolutional neural network. In _Proceedings of the 2018 Conference on Empirical Methods in Natural Language Processing_ , pages 4110–4119, 2018. 

- [15] Y. Liu, Q. Jia, and K. Zhu. Length control in abstractive summarization by pretraining information selection. In _Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)_ , pages 6885–6895, 2022. 

- [16] I. Loshchilov and F. Hutter. Decoupled weight decay regularization. _arXiv preprint arXiv:1711.05101_ , 2017. 

- [17] H. P. Luhn. The automatic creation of literature abstracts, 1958. 

- [18] T. Makino, T. Iwakura, H. Takamura, and M. Okumura. Global optimization under length constraint for neural text summarization. In _Proceedings of the 57th Annual Meeting of the Association for Computational Linguistics_ , pages 1039–1048, 2019. 

- [19] L. Miculicich, Y. Xie, S. Wang, and P. He. Summarization with precise length control. _arXiv preprint arXiv:2305.05171_ , 2023. 

- [20] K. Murray and D. Chiang. Correcting length bias in neural machine translation. _arXiv preprint arXiv:1808.10006_ , 2018. 

- [21] OpenAI. Gpt-4 technical report, 2023. [22] C. Raffel, N. Shazeer, A. Roberts, K. Lee, S. Narang, M. Matena, Y. Zhou, W. Li, and P. J. Liu. Exploring the limits of transfer learning with a unified text-to-text transformer. _Journal of Machine Learning Research_ , 21(140):1–67, 2020. URL http://jmlr.org/papers/v21/20-074.html. 

- [23] A. M. Rush, S. Chopra, and J. Weston. A neural attention model for abstractive sentence summarization. _arXiv preprint arXiv:1509.00685_ , 2015. 

- [24] A. See, P. J. Liu, and C. D. Manning. Get to the point: Summarization with pointer-generator networks. In _Proceedings of the 55th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)_ , pages 1073–1083, Vancouver, Canada, July 2017. Association for Computational Linguistics. doi: 10.18653/v1/P17-1099. URL https://www.aclweb.org/anthology/P17-1099. 

- [25] S. Takase and N. Okazaki. Positional encoding to control output sequence length. _arXiv preprint arXiv:1904.07418_ , 2019. 

- [26] H. Touvron, L. Martin, K. Stone, P. Albert, A. Almahairi, Y. Babaei, N. Bashlykov, S. Batra, P. Bhargava, S. Bhosale, et al. Llama 2: Open foundation and fine-tuned chat models. _arXiv preprint arXiv:2307.09288_ , 2023. 

- [27] M. J. Witbrock and V. O. Mittal. Ultra-summarization (poster abstract): a statistical approach to generating highly condensed non-extractive summaries. In _Proceedings of the 22nd Annual International ACM SIGIR Conference on Research and Development in Information Retrieval_ , SIGIR ’99, page 315–316, New York, NY, USA, 1999. Association for Computing Machinery. ISBN 1581130961. doi: 10.1145/312624.312748. URL https://doi.org/10.1145/312624.312748. 

- [28] Z. Yu, Z. Wu, H. Zheng, Z. XuanYuan, J. Fong, and W. Su. Lenatten: An effective length controlling unit for text summarization. _arXiv preprint arXiv:2106.00316_ , 2021. 

- [29] T. Zhang, V. Kishore, F. Wu, K. Q. Weinberger, and Y. Artzi. Bertscore: Evaluating text generation with bert. _arXiv preprint arXiv:1904.09675_ , 2019. 

## **A Complete results** 

We report the complete results for the Fixed Length approach in Table 7 and Table 9. The complete results for the Dynamic Length approach are available in Table 8 and Table 10 instead. 

- [10] M. Hu and B. Liu. Mining and summarizing customer reviews. In _Proceedings of the Tenth ACM SIGKDD International Conference on Knowledge Discovery and Data Mining_ , KDD ’04, page 168–177, New York, NY, USA, 2004. Association for Computing Machinery. ISBN 1581138881. doi: 10.1145/1014052.1014073. URL https://doi.org/10. 1145/1014052.1014073. 

- [11] R. Jie, X. Meng, L. Shang, X. Jiang, and Q. Liu. Prompt-based length controlled generation with reinforcement learning. _arXiv preprint arXiv:2308.12030_ , 2023. 

- [12] Y. Kikuchi, G. Neubig, R. Sasano, H. Takamura, and M. Okumura. Controlling output length in neural encoder-decoders. _arXiv preprint arXiv:1609.09552_ , 2016. 

- [13] C.-Y. Lin. Rouge: A package for automatic evaluation of summaries. In _Text summarization branches out_ , pages 74–81, 2004. 

||Rou|ge-1|Rou|ge-2|Rou|ge-L|Rouge|-Lsum|Bert|Score|% of t|oo long|avg. e|xtra char|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
||_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|
|||||||**T**|**5-base**||||||||
|Greedy|**34.2**|33.2|**14.7**|14.5|**26.0**|25.7|**30.3**|29.6|**26.1**|26.0|9.80|**5.4**|2.8|**1.2**|
|Beam_−_1|**34.5**|32.4|**15.7**|15.2|**26.5**|25.9|**30.8**|29.5|**27.4**|26.9|7.0|**2.8**|2.2|**0.7**|
|Beam0|**34.4**|33.0|15.6|**15.7**|26.5|**26.3**|30.7|**30.0**|27.4|**26.9**|10.2|**4.2**|3.5|**1.2**|
|Beam+1|**35.2**|35.0|15.4|**15.7**|25.9|**26.5**|30.5|**30.9**|25.5|**26.1**|57.4|**37.0**|43.0|**20.4**|
|||||||**Lla**|**ma-2-7**|**B**|||||||
|Greedy|**38.4**|36.5|**17.3**|17.0|**28.3**|27.9|**36.1**|34.3|**34.6**|33.2|7.6|**1.8**|1.7|**0.5**|
|Beam_−_1|**33.9**|30.8|**16.4**|15.6|**26.4**|24.9|**31.4**|28.6|**30.6**|28.6|1.4|**0.0**|0.4|**0.0**|
|Beam0|**34.2**|30.6|**16.7**|15.3|**26.5**|24.6|**31.6**|28.4|**30.8**|28.3|1.0|**0.0**|0.4|**0.0**|
|Beam+1|**34.3**|30.9|**16.7**|15.5|**26.5**|24.8|**31.7**|28.7|**30.8**|28.6|2.0|**0.0**|1.1|**0.0**|



**Table 7** : Results for CNN/Dailymail, Fixed Length approach (250 characters). 

||Rou|ge-1|Rou|ge-2|Rou|ge-L|Rouge|-Lsum|Bert|Score|% of t|oo long|avg. ex|tra char|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
||_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|
|||||||**T**|**5-base**||||||||
|Greedy|37.0|**38.1**|15.6|**16.3**|26.5|**27.3**|32.1|**33.2**|25.5|**26.8**|37.2|**18.6**|42.5|**7.7**|
|Beam_−_1|37.6|**37.8**|16.6|16.6|27.3|27.3|32.8|**33.1**|27.8|**27.9**|34.0|**13.4**|29.4|**4.0**|
|Beam0|37.8|**38.2**|16.6|**16.8**|27.2|**27.3**|32.9|**33.4**|27.8|**27.9**|36.4|**20.0**|34.4|**8.0**|
|Beam+1|36.3|**39.0**|15.9|**16.9**|25.2|**27.1**|30.9|**33.6**|24.6|**27.4**|83.4|**61.2**|217.2|**48.7**|
|||||||**Lla**|**ma-2-7**|**B**|||||||
|Greedy|**41.9**|41.7|**18.8**|18.7|**29.4**|29.0|**39.4**|39.1|**35.9**|35.5|21.0|**12.4**|10.2|**4.2**|
|Beam_−_1|**40.7**|39.7|**18.6**|18.1|**28.7**|28.0|**37.8**|36.8|**34.1**|32.8|14.8|**8.4**|6.7|**2.4**|
|Beam0|**40.8**|39.8|**18.7**|18.1|**28.7**|28.1|**37.9**|36.8|**34.1**|32.9|17.0|**9.6**|8.6|**3.0**|
|Beam+1|**40.9**|39.8|**18.7**|18.10|**28.8**|28.0|**38.0**|36.9|**34.2**|32.80|19.6|**11.0**|9.6|**3.5**|



**Table 8** : Results for CNN/Dailymail, Dynamic Length approach. 

||Rou|ge-1|Rou|ge-2|Rou|ge-L|Rouge|-Lsum|Bert|Score|% of t|oo long|avg. e|xtra char|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
||_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|
|||||||**T**|**5-base**||||||||
|Greedy|31.2|**31.3**|11.9|**12.0**|**25.4**|25.2|**25.4**|25.2|33.2|**33.9**|2.0|**0.6**|5.9|**1.6**|
|Beam_−_1|31.7|**32.1**|12.7|**12.8**|25.7|**25.9**|25.7|**25.8**|36.2|36.2|0.0|0.0|0.0|0.0|
|Beam0|31.9|**32.1**|**13.0**|12.9|25.9|25.9|25.8|**25.9**|**36.3**|36.2|0.0|0.0|0.0|0.0|
|Beam+1|32.0|**32.4**|12.9|**13.0**|25.7|**25.9**|25.7|**25.9**|33.1|**34.4**|8.2|**4.8**|26.0|**10.6**|
|||||||**Lla**|**ma-2-7**|**B**|||||||
|Greedy|**37.9**|37.5|**17.5**|16.9|**30.6**|30.0|**30.6**|30.0|**43.9**|43.6|1.0|**0.8**|0.8|**0.7**|
|Beam_−_1|**37.9**|37.2|**18.3**|18.2|**31.0**|30.7|**31.0**|30.7|44.0|44.0|0.0|0.0|0.0|0.0|
|Beam0|**37.9**|37.2|18.2|18.2|**31.0**|30.7|**31.0**|30.7|**44.0**|43.9|0.0|0.0|0.0|0.0|
|Beam+1|**38.0**|37.2|18.3|18.3|**31.0**|30.8|**31.0**|30.7|**44.0**|43.9|**0.0**|0.2|0.0|0.0|



**Table 9** : Results for XLsum-multi-sentence, Fixed Length approach (175 characters). 

||Rou|ge-1|Rou|ge-2|Rou|ge-L|Rouge|-Lsum|Bert|Score|% of t|oo long|avg. e|xtra char|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
||_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|_w_=1|_w_=10|
|||||||**T**|**5-base**||||||||
|Greedy|31.0|**31.3**|10.9|**11.2**|24.6|**24.8**|24.5|**24.8**|32.4|**32.6**|**10.4**|11.4|13.2|**11.1**|
|Beam_−_1|**31.2**|31.1|**12.5**|12.2|**25.2**|25.0|**25.1**|24.9|**34.4**|34.1|**7.2**|7.6|**1.5**|2.3|
|Beam0|**31.5**|31.3|**12.7**|12.3|**25.4**|25.1|**25.3**|25.0|**34.4**|34.2|**7.2**|8.0|**1.5**|2.4|
|Beam+1|**31.8**|31.5|**12.6**|12.3|**25.2**|24.9|**25.1**|24.8|31.6|**31.7**|24.4|**23.8**|41.4|**27.8**|
|||||||**Lla**|**ma-2-7**|**B**|||||||
|Greedy|**37.3**|36.7|**16.5**|15.7|**29.5**|28.8|**29.4**|28.7|41.6|41.6|**7.2**|9.2|0.7|0.7|
|Beam_−_1|37.4|**37.7**|17.1|**17.5**|29.9|**30.0**|29.8|**29.9**|42.0|**42.2**|**3.4**|3.6|**0.2**|0.3|
|Beam0|37.4|**37.6**|17.1|**17.5**|29.9|**30.0**|29.8|**29.9**|41.8|**42.2**|**3.4**|3.8|**0.2**|0.3|
|Beam+1|37.4|**37.6**|17.0|**17.5**|29.8|**30.0**|29.8|**29.9**|41.8|**42.2**|**3.6**|4.0|**0.2**|0.3|



**Table 10** : Results for XLsum-multi-sentence, Dynamic Length approach. 

