# NEURAL TEXT ~~DE~~ GENERATION WITH UNLIKELIHOOD TRAINING 

**Sean Welleck**<sup>1</sup><sup>_,_2</sup><sup>_∗_</sup> 

**Ilia Kulikov**<sup>1</sup><sup>_,_2</sup><sup>_∗_</sup> **Stephen Roller**<sup>2</sup> 

**Emily Dinan**<sup>2</sup> 

**Kyunghyun Cho**<sup>1</sup><sup>_,_2</sup><sup>_,_3</sup> **& Jason Weston**<sup>1</sup><sup>_,_2</sup> 

1New York University, 2Facebook AI Research, 3CIFAR Azrieli Global Scholar 

## ABSTRACT 

Neural text generation is a key tool in natural language applications, but it is well known there are major problems at its core. In particular, standard likelihood training and decoding leads to dull and repetitive outputs (Holtzman et al., 2019). While some post-hoc fixes have been proposed, in particular top- _k_ and nucleus sampling, they do not address the fact that the token-level probabilities predicted by the model are poor. In this paper we show that the likelihood objective itself is at fault, resulting in a model that assigns too much probability to sequences containing repeats and frequent words, unlike those from the human training distribution. We propose a new objective, _unlikelihood training_ , which forces unlikely generations to be assigned lower probability by the model. We show that both token and sequence level unlikelihood training give less repetitive, less dull text while maintaining perplexity, giving superior generations using standard greedy or beam search. According to human evaluations, our approach with standard beam search also outperforms the currently popular decoding methods of nucleus sampling or beam blocking, thus providing a strong alternative to existing techniques. 

## 1 INTRODUCTION 

Neural text generation is a vital tool in a wide range of natural language applications. However, the standard approach – training a sequence to sequence model, e.g. Transformer (Vaswani et al., 2017), to maximize log-likelihood and approximately decoding the most likely sequence – is known to be flawed. Generated text in open-ended applications such as language modeling or dialogue has been observed to be dull, with high frequency tokens used too often and interesting content words used too rarely (Holtzman et al., 2019; Dinan et al., 2019). Moreover, the models repeat themselves at the token, phrase, and sentence levels, and statistics comparing a set of human-generated utterances and model-generated responses indicate a discrepancy between the human and model word distributions. This does not appear to be rectified by training on more data (Radford et al., 2019). Recent fixes involve modifying the decoding strategy using sampling or more sophisticated beam search variants. However, these decoding strategies do not address the core issue: the model’s underlying sequence probabilities are clearly not correct. 

Several reasons for exactly why neural text is degenerate have been posited, with the cause currently unknown. Possible candidates include the problem being (i) a by-product of the model architecture, e.g. the Transformer architecture preferring repeats (Holtzman et al., 2019; Vig, 2018), (ii) an intrinsic property of human language (Holtzman et al., 2019) rather than a modeling deficiency, or that (iii) a training objective relying on fixed corpora cannot take into account the real goal of using the language (Choi, 2018). Our work shows that, while the above may be factors, a primary factor is the use of the likelihood objective itself, as we demonstrate that degeneration is alleviated if we replace the likelihood objective with our proposal. 

While low perplexity in the limit should lead to predicting the correct next target word, there are two major flaws of the likelihood objective: (i) it pays relatively little attention to the argmax or the top of the ranked list of next token probabilities, instead optimizing the likelihood of the entire distribution; 

> _∗_ Equal contribution; the ordering was decided by a coin flip. 

1 

(ii) it is not focused on optimizing sequence generation, only on producing the next token. The first issue means that greedy or beam search decoding, which rely on the top of the list to generate, are not optimized – there is a discrepancy between maximizing the log-probability of a ground-truth token and ensuring the rank of the ground-truth token to be one. The second issue means that during sequence generation, any imperfection in next token prediction leads to error accumulation that is not addressed by likelihood training. 

In this work, we introduce _unlikelihood training_ , an approach that addresses the two aforementioned issues. It combines two types of updates: a likelihood update on the true target tokens so that they are assigned high probability, and an _unlikelihood_ update on tokens that are otherwise assigned too high a probability. We can collect these _unlikely_ token candidates either during next-token prediction or from generated sequences, allowing us to train at both the token and sequence levels. Both token and sequence level unlikelihood training are shown to improve metrics that measure dullness and repetition of the model, while maintaining performance in other metrics such as perplexity or token accuracy compared to the maximum likelihood baseline. Finally, we assess our models using human evaluations. We find that our generations have vastly improved quality compared to likelihood trained models when both models use beam search decoding. Moreover, our approach when using beam search also significantly improves over likelihood trained models using either beam blocking or nucleus sampling, thus outperforming the current state-of-the-art. 

## 2 RELATED WORK 

**Neural Text Degeneration** Recently, several papers have observed various forms of _neural text degeneration_ , especially in open-ended generation tasks. In dialogue, it has been shown that there is a mismatch between model and human word distributions, where generative models are more likely to output frequent words, but less likely to produce rare words compared to humans. For example, this was observed across all generative models submitted to the ConvAI2 NeurIPS 2018 competition (Dinan et al., 2019). In language modeling, the work of Holtzman et al. (2019) highlighted problems with the word frequency distribution and level of repetition in model generations compared to human text. These issues are not remedied by simply increasing the amount of the training data; e.g. largescale GPT-2 language models (Radford et al., 2019) display the same issues. 

**Improved Decoding Algorithms** Several methods have been proposed to rectify these issues. The primary ones involve changing the decoding method to a sophisticated beam search variant or to stochastic decoding, e.g. sampling. Different variants of beam search have been explored (Li et al., 2016; Vijayakumar et al., 2018; Kulikov et al., 2018; Holtzman et al., 2018) which can decrease a model’s level of repetition by selecting candidates that are unlike previously chosen ones. Separately, hard or soft beam blocking has been investigated (Paulus et al., 2017; Klein et al., 2017), whereby previously generated _n_ -grams are blocked from subsequent generation. This approach is often used in dialogue generation, fixing some token or phrase level repetitions but removing repetitions that would naturally occur in human text. 

The second major approach is that of sampling from the model at generation time. Top _k_ -sampling (Fan et al., 2018) and nucleus sampling (Holtzman et al., 2019) are two methods that sample sequences based on a function of the predicted next token probability distribution given by the model. Both approaches vastly improve the repetition issue, as the randomization often reduces the number of duplicate tokens in a decoded sequence, even if highly scored paths under the model (represented by beam search candidates) contain repetitions. However, as the underlying model is unchanged, it often prefers semantically similar phrasing, depending on the temperature parameter of the sampling (Holtzman et al., 2019). Furthermore, this solution is less relevant in less open-ended tasks such as machine translation, where beam search variants are the preferred method. Ideally we would like a model that can work with both beam and sampling decoding methods. 

**Improved Learning Algorithms** The proposed learning criteria are closely related to structured output prediction methods in which the goal is to increase the scores assigned by a model to true examples while decreasing those assigned to negative examples often generated by the model itself. Some representative algorithms include structured perceptron (Collins, 2002), energy-based models (LeCun et al., 2006) and more recently reflective likelihood (Dieng et al., 2018). A particular variant in this family of algorithms, called negative training, was recently used by He and 

2 

Glass (2019) to prevent generic and malicious responses in dialogue models. Similarly, these structured prediction algorithms with neural language models have been applied to machine translation in recent years by Shen et al. (2015) and Edunov et al. (2017). 

## 3 NEURAL TEXT GENERATION 

**Language Modeling** In language modeling, our goal is to model a probability distribution _p∗_ ( **x** ) over variable-length text sequences **x** = ( _x_ 1 _, . . . , x|_ **x** _|_ ) composed of tokens from a vocabulary, _xt ∈ V_ . We wish to find a model _pθ_ ( **x** ) which resembles _p∗_ ( **x** ), meaning that samples _x_ ˆ _∼ pθ_ are similar to samples from _p∗_ , and _pθ_ ( **x** ) _≈ p∗_ ( **x** ) for all **x** . When _pθ_ ( **x** ) is parameterized by a neural network, we call _pθ_ a neural language model. We assume that _pθ_ takes the form _pθ_ ( **x** ) =<sup>�</sup><sup>_|_</sup> _t_<sup>**x**</sup> =1<sup>_|pθ_(</sup><sup>_xt|x<t_).</sup> The _de facto_ approach to training such a model is to find parameters _θ_ that maximize the loglikelihood of a finite set of samples _D_ from _p∗_ by minimizing: 



**Sequence Completion** A closely related problem consists of sampling a sub-sequence, or **prefix** , **x** 1: _k ∼ p∗_ , then using _pθ_ to conditionally decode a **continuation** , ˆ **x** _k_ +1: _N ∼ pθ_ ( _·|_ **x** 1: _k_ ). We now want the resulting **completion** ( _x_ 1 _, . . . , xk,_ ˆ _xk_ +1 _, . . . ,_ ˆ _xN_ ) to resemble a sample from _p∗_ . 

We use sequence completion as a setting to study the behavior of neural language models due to its generality. For instance, sequence completion encompasses story generation (Fan et al., 2018), contextual text completion (Radford et al., 2019), language modeling (for _k_ = 0), and dialogue modeling (Zhang et al., 2018) where **x** 1: _k_ is a dialogue history and a continuation is a next utterance. 

Given _pθ_ and a prefix **x** 1: _k_ , finding the optimal continuation is not tractable, so in practice approximate deterministic or stochastic decoding strategies are used to generate continuations. 

**Deterministic Decoding** Two widely used deterministic decoding approaches are greedy search and beam search. The former can be seen as a special case of the latter. Greedy search selects the highest probability token at each time step: _xt_ = arg max _pθ_ ( _xt|x<t_ ). Beam search maintains a fixed-size set of partially-decoded sequences, called hypotheses. At each time step, beam search forms new hypotheses by appending each token in the vocabulary to each existing hypothesis, scoring the resulting sequences As we describe in Section 4, these deterministic decoding strategies, which depend highly on underlying model probabilities, expose issues with conventionally trained neural language models. 

**Stochastic Decoding** An alternative is to sample from a model-dependent distribution at each step, _xt ∼ q_ ( _xt|x<t, pθ_ ). In order to prevent sampling low probability tokens, a typical approach is to restrict sampling to a subset of the vocabulary _U ⊂V_ at each step: 



where _Z_ =<sup>�</sup> _x∈U_<sup>_pθ_(</sup><sup>_x|x<t_).The</sup><sup>_top-k_sampler restricts sampling to the</sup><sup>_k_most-probable tokens;</sup> i.e. _U_ is the size _k_ subset of _V_ which maximizes<sup>�</sup> _x∈U_<sup>_pθ_(</sup><sup>_x|x<t_) (Fan et al., 2018).The</sup><sup>_nucleus_</sup> sampler instead restricts sampling to the smallest set of tokens with total mass above a threshold _p ∈_ [0 _,_ 1]; i.e. _U_ is the smallest subset with<sup>�</sup> _x∈U_<sup>_pθ_(</sup><sup>_x|x<t_)</sup><sup>_>_=</sup><sup>_p_(Holtzman et al., 2019).</sup> 

## 4 NEURAL TEXT DEGENERATION 

In this section we discuss two degenerate properties that frequently occur in conventional neural language models trained with the maximum likelihood objective (Equation 1). 

**Repetition** First, model-generated continuations exhibit **sequence-level** repetition, especially with deterministic decoding. The problem is seen by observing samples in Appendix Table 4, which 

3 

shows completions from the state-of-the-art GPT-2 language model (Radford et al., 2019). Greedy decoding as well as top-k and nucleus sampling exhibit degenerate repetition (with a certain hyperparameter setting), although greedy decoding shows the worst degradation. Using a Transformer language model trained with maximum likelihood ( _§_ 6), we find that the average percentage of repeated n-grams in model continuations with greedy decoding (43%) far exceeds that of humans (0.5%), computed over prefixes drawn from a validation corpus. 

Unlike previous work which only focused on degenerate sequence-level repeats (Holtzman et al., 2019), we additionally observe that neural language models exhibit substantially more repetition in **next-token** prediction compared to human text: 



For instance, the Transformer language model ( _§_ 6) predicted next-tokens that appeared in the preceding 128 words 62% of the time, versus 49% in ground-truth text. This is especially concerning since the maximum-likelihood objective focuses on optimizing next-token conditional distributions. 

**Token Distribution Mismatch** Second, both greedy continuations and next-token predictions from conventional neural text generators have different token distributions from human text. As demonstrated by Holtzman et al. (2019), such models with greedy or beam search tend to produce high frequency tokens too often and low frequency tokens too rarely, where frequency is defined by the human token distribution. With the Transformer language model ( _§_ 6), the set of nexttoken greedy predictions on a held-out validation set had roughly 40% fewer unique tokens than the ground-truth tokens (11.6k vs. 18.9k), and overproduced frequent tokens (Appendix Figure 1). Such behavior has been linked to generations being judged as dull by humans because rare words can add engaging specificity (Weston et al., 2018; See et al., 2019). 

## 5 THE UNLIKELIHOOD TRAINING OBJECTIVE 

We now describe _unlikelihood training_ for neural language models, then in Section 6 demonstrate empirically that our proposal substantially improves neural text degeneration ( _§_ 4). 

### 5.1 UNLIKELIHOOD TRAINING 

The key idea behind unlikelihood training is decreasing the model’s probability of certain tokens, called _negative candidates_ . Given a sequence ( _x_ 1 _, . . . , xT_ ) and a set of negative candidate tokens _C_<sup>_t_</sup> = _{c_ 1 _, . . . , cm}_ , where each _cj ∈V_ , we define the **unlikelihood loss** for step _t_ as: 



The loss decreases as _pθ_ ( _c|x<t_ ) decreases. We incorporate the unlikelihood loss into a **token-level unlikelihood objective** which augments each time-step of maximum likelihood training: 



As candidates, we use previous context tokens: 



Intuitively, minimizing the unlikelihood loss with this candidate set makes (i) incorrect repeating tokens less likely, as the previous context contains potential repeats, and (ii) frequent tokens less likely, as these tokens appear often in the previous context. These candidates are efficient to compute, without requiring additional supervision. 

**Gradient analysis** We assume _pθ_ ( _xt|x<t_ ) = softmax( _a_ ) and consider the gradient of (4) with respect to the softmax input _a ∈_ R<sup>_V_</sup> . With a single negative candidate, the (negative) gradient is: 



4 

where _x_<sup>_∗_</sup> _∈{_ 0 _,_ 1 _}_<sup>_V_</sup> is a one-hot ground-truth vector, _m ∈_ R<sup>_V_</sup> , _p_ = _pθ_ ( _·|x<t_ ), and _p_ neg is the probability of the negative candidate at index _i_ neg (derivation in Appendix A). 

This unlikelihood gradient (6) differs from the likelihood gradient, ( _x_<sup>_∗_</sup> _−p_ ), due to the term _m_ which varies based on the hyper-parameter _α_ and the model’s negative candidate probability, _p_ neg. At the ground-truth token index _i_<sup>_∗_</sup> , the unlikelihood gradient is positive, increasing the ground-truth token’s probability with a magnitude that grows with _p_ neg. Conversely, at the negative candidate index _i_ neg the gradient is negative. At all other token indices _i̸ ∈{i_<sup>_∗_</sup> _, i_ neg _}_ , the gradient moves from negative to positive as _p_ neg increases. For instance, with _α_ = 1 _._ 0 the gradient increases the probability of each token _xi_ when the model assigns high probability to the negative candidate ( _p_ neg _>_ 0 _._ 5). 

### 5.2 SEQUENCE-LEVEL UNLIKELIHOOD TRAINING 

While the token-level unlikelihood objective efficiently augments maximum likelihood training with token-level penalties, it is limited to prefixes drawn from the training distribution. The resulting _distribution mismatch_ between training sequences and generated sequences is a known issue with maximum-likelihood training, motivating objectives that operate on model-generated sequences (Daum´e et al., 2009; Ross et al., 2011; Ranzato et al., 2015; Yu et al., 2016). 

We thus propose a **sequence-level unlikelihood objective** which uses unlikelihood on decoded continuations. That is, given a prefix ( _x_ 1 _, . . . , xk_ ) _∼ p∗_ , we decode a continuation ( _xk_ +1 _, . . . , xk_ + _N_ ) _∼ pθ_ ( _·|x_ 1 _, . . . , xk_ ), construct per-step negative candidate sets ( _C_<sup>_k_+1</sup> _, . . . , C_<sup>_k_+</sup><sup>_N_</sup> ), and define each perstep sequence-level loss for _t ∈{k_ + 1 _, . . . , k_ + _N }_ as: 



Intuitively, the negative candidates can identify problematic tokens for the loss to penalize. We choose to penalize repeating n-grams in the continuation: 



which says that _xt_ is the (single) negative candidate for step _t_ if it is part of a repeating n-gram<sup>1</sup> . 

In our experiments we apply this sequence loss in two ways: (i) using it to fine-tune a standard MLE baseline; and (ii) using it to fine-tune an unlikelihood model trained at the token level, _L_ UL-token. We refer to the former as _L_ UL-seq and the latter as _L_ UL-token+seq. In both cases, fine-tuning is done by equally mixing sequence-level unlikelihood updates (7) and the token-level loss from which it was initially trained (either likelihood updates (1) or token-level unlikelihood updates (4)). 

**Efficiency** Any objective that requires explicitly decoding a sequence is constrained by sample efficiency when decoding is slow; if sample efficiency is low, the total decoding time is too large for practical use. In our experiments we show that when used for fine-tuning, the sequence-level unlikelihood objective substantially reduced degeneration in **under 1,500 updates** , rendering it practical for modern large-scale neural models, even with high decoding costs. 

## 6 EXPERIMENTS 

We follow a standard language modeling setup from Baevski and Auli (2019) and evaluate our method on the task of sequence completion, detailed below.<sup>2</sup> 

**Model Architecture** Recent large-scale language models are based on the Transformer architecture, a multi-layer feed-forward network with self-attention (Vaswani et al., 2017). We use a 16-layer Transformer with 8 attention heads, embedding dimension 1024, and fully-connected dimension 4096; the architecture is based on Baevski and Auli (2019) but with standard embedding and softmax layers. Our proposed method is architecture agnostic; we choose this one as a representative of recent large-scale language models, e.g. Radford et al. (2019). 

> 1An alternative we tried is to choose a penalization probability _p_ penalize, and use _xt_ as the single negative candidate for time _t_ when _zt ∼_ Bernoulli( _p_ penalize) is 1, and no negative candidate for time _t_ otherwise; this approach was effective but under-performed the _C_ repeat-n candidates; see Appendix D. 

> 2Our code is available at https://github.com/facebookresearch/unlikelihood_ training; implemented with Fairseq (Ott et al., 2019). 

5 

||**se**|**q-rep-4**|
|---|---|---|
|Prefix|_... Lyrically the song has excerpts of different languages including French , Spanish_||
|i<br>_L_MLE|<br>, Italian , Spanish , Italian , Spanish , Italian , Spanish , Spanish , Portuguese , Portuguese , Portuguese , Portuguese<br>, Portuguese , Portuguese , Portuguese , Portuguese , Portuguese , Portuguese , Portuguese , Portuguese , Spanish ,<br>Portuguese , Portuguese , Portuguese , Portuguese , Portuguese|0.744|
|_L_UL-token+seq|<br>, and German . In the first verse , the protagonist sings about being a “ girl who ’s been in love with someone else<br>” , while the second verse describes the relationship between the protagonist and her lover . In the third verse , the<br>protagonist sings|0.063|
|Prefix|_... starboard engines and was going to crash . “ We ’re going in ,”_||
|i<br>_L_MLE|he said . “ We ’re going to crash . We ’re going to crash . We ’re going to crash . We ’re going to crash . We ’re going<br>to crash . We ’re going to crash . We ’re going to crash . We ’re going to|0.787|
|_L_UL-token+seq|<br>Hood said . “ I ’m going to make sure we ’re going to get back to the water . ” The order to abandon ship was given<br>by Admiral Beatty , who ordered the remaining two battlecruisers to turn away . At 18 : 25 , Hood turned his|0.000|
|Prefix|_... career - high 27 points on 8 - for - 11 shooting with three rebounds_||
|i<br>_L_MLE|<br>and two assists . On January 3 , 2012 , he was named to the 2012 13 All - Atlantic 10 first team . On February 3 ,<br>2012 , he was named to the Atlantic 10 first team . On February 5 , 2012 , he was named|0.277|
|_L_UL-token+seq|i <br>and a career - high 7 assists against the Minnesota Timberwolves . On February 3 , 2012 , he was named to the 2012<br>All - NBA First Team . On March 7 , 2012 , he was named one of five finalists for the Naismith Award , which is|0.064|



Table 1: Example greedy completions showing representative examples of the MLE model’s degenerate single-token repetition (top), phrase-level repetition (middle), and ‘structural’ repetition (bottom), as well as the proposed method’s ability to fix these degenerate behaviors. 

**Dataset** We use the Wikitext-103 dataset (Merity et al., 2016), a large-scale collection of Wikipedia articles containing over 100 million words and 260 thousand unique tokens. As a document-level dataset, Wikitext-103 is an open-source representative of recent datasets used for large-scale language modeling (Baevski and Auli, 2019; Radford et al., 2019). We perform experiments at the word level. 

**Training** We train on fixed-length contiguous sequences, in our case of length 1,536, which was selected based on GPU memory constraints. For the token-level losses ( _L_ MLE, _L_ UL-token), we train each model on 8 GPUs for a maximum of 150k updates, evaluating on the validation set and saving the model state every 10k updates. For the experiments below, we select the saved model state with the best validation perplexity. 

Sequence-level fine-tuning begins with the model state selected based on the validation perplexity. Models are fine-tuned for 1,500 total updates. With probability 0.5 an update uses _L_ ULS and otherwise uses the token-level loss with which the model was trained. For a _L_ ULS update, we split each training sequence and greedily decode continuations (details below). The experiments use a prefix length _k_ = 50 and continuation length _N_ = 100 for fine-tuning. 

**Completions** We evaluate a model on sequence completion by using the model to decode continuations of prefixes derived from the validation (or test) set. Specifically, the validation (or test) set is first partitioned into sequences of 1,536 tokens, as in training. Then we split each sequence into a batch of prefixes of length _k_ (discarding extra tokens), and decode a continuation of length _N_ for each prefix. The experiments below use _k_ = 50 and _N_ = 100 for evaluation. For deterministic decoding we use greedy search and beam search with beam size 10, and for stochastic decoding we use top- _k_ sampling with _k ∈{_ 3 _,_ 50 _}_ and nucleus sampling with _p ∈{_ 0 _._ 3 _,_ 0 _._ 9 _}_ . 

### 6.1 EVALUATION METRICS 

**Repetition** As a token-level metric for repetition, we use the fraction of next-token (top-1) predictions that occur in the previous _ℓ_ tokens ( **rep/** _ℓ_ ); given a set _D_ of length- _T_ sequences, 



A predicted token is called a “single-token repeat” when I [ _·_ ] is 1. Some of these single-token repeats also occur in the human-generated sequences, and we thus report a variant which only counts singletoken repeats that are additionally not equal to the ground-truth next-token ( **wrep/** _ℓ_ ). 

6 

|**Model**|**search**|**seq-rep-4**|**uniq-seq**|**ppl**|**acc**|**rep**|**wrep**|**uniq**|
|---|---|---|---|---|---|---|---|---|
|_L_MLE|greedy<br>beam|.442<br>.523|10.8k<br>9.5k|**25.64**|**.395**|.627|.352|11.8k|
|_L_UL-token|greedy<br>beam|**.283**<br>**.336**|**13.2k**<br>**11.7k**|26.91|.390|**.577**|**.311**|**12.7k**|
|_L_UL-seq|greedy<br>beam|.137<br>.019|13.1k<br>18.3k|**25.42**|**.399**|.609|.335|12.8k|
|_L_UL-token+seq|greedy<br>beam|**.058**<br>**.013**|**15.4k**<br>**19.1k**|26.72|.395|**.559**|**.293**|**13.8k**|
|Human|-|.006|19.8k|-|-|.487|-|19.8k|



Table 2: Results for token-level objectives (upper) and sequence-level fine-tuning (lower) according to sequence-level (left) and token-level (right) metrics using the test subset of Wikitext-103. 

We use the portion of duplicate _n_ -grams ( **seq-rep-n** ) in a generated sequence to measure sequencelevel repetition. That is, for a continuation **x** _k_ +1: _k_ + _N_ we compute, 



and average over continuations. **seq-rep-n** is zero when the continuation has no repeating n-grams, and increases towards 1.0 as the model repeats. We compute **seq-rep-n** on the continuation. 

**Token Distribution** We quantify a model’s predicted token distribution using the number of unique tokens. As a token-level metric ( **uniq** ), we use the number of unique next-token predictions on a validation or test set _D_ , i.e. _|{_ arg max _p_ ( _xt|x<t_ ) _| x<t ∈D}|_ . As a sequence-level metric ( **uniq-seq** ) we use the number of unique tokens in continuations of validation or test prefixes ( _§_ 6). 

**Language Modeling Quality** We use perplexity ( **ppl** ), and next-token prediction accuracy ( **acc** ), defined as _N_<sup><u>1</u></sup><sup>_|{_arg max</sup><sup>_p_(</sup><sup>_xt|x<t_) =</sup><sup>_x_</sup> _t_<sup>_∗| x<t∈D}|_, with</sup><sup>_N_prefixes</sup><sup>_x<t_and true next tokens</sup><sup>_x∗_</sup> _t_<sup>.</sup> 

### 6.2 RESULTS 

Token-level and sequence-level results on the test set are in Table 2 (valid set in Appendix Table 5). 

**Baseline** The baseline model trained with maximum likelihood ( _L_ MLE) achieved 25.64 test perplexity, comparable to a current state-of-the-art system (Baevski and Auli, 2019) (24.92). However, the greedy baseline’s seq-level repeats (seq-rep-4 .442) and single-token repeats (rep .627) far exceed those in human text (.006, .487 respectively). The baseline continuations have far fewer unique tokens than human text (uniq-seq 11.8k vs 19.8k), with a high rate of frequent tokens (Figure 1). 

**Token-Level Objective** The proposed token-level unlikelihood objective ( _L_ UL-token) reduced nexttoken wrong repetition (wrep .311 vs. .352) while increasing the number of unique next-tokens (uniq 12.7k vs. 11.8k) compared to the baseline ( _L_ MLE). Perplexity and accuracy were similar. 

Importantly, the token-level unlikelihood objective yielded substantial improvements in _sequencelevel generations_ . With greedy search, token-level unlikelihood training improved the 4-gram repetition in continuations by 36% (seq-rep-4 .283 vs. .442) while generating roughly 22% more unique tokens than the baseline (uniq-seq 13.2k vs. 10.8k), and a more favorable rate of infrequent tokens (Figure 1). With beam search, unlikelihood training showed similar improvements over the baseline. 

**Sequence-Level Objective** The sequence level fine-tuning ( _L_ UL-token+seq) yielded further improvements, with a **97% reduction** in 4-gram repetitions (seq-rep-4 .013 vs. .442) from the baseline level (greedy _L_ MLE), and **77% more** unique tokens (uniq-seq 19.1k vs. 10.8k) with beam search. 

Compared to the token-level unlikelihood model ( _L_ UL-token) which was the starting point of finetuning, the fine-tuned model’s repetition substantially improved (seq-rep-4 .058 vs. .283), unique tokens increased (uniq-seq 15.4k vs. 13.2k), and token-level metrics such as perplexity improved 

7 

||||Crowdworkers|Experts|
|---|---|---|---|---|
|Winner||Loser|Win rate|Win rate|
|_L_UL-token||_L_MLE baseline|57%||
|_L_UL-seq||_L_MLE baseline|*71%||
|_L_UL-token+seq|_beats_|_L_MLE baseline|*82%||
|_L_UL-token+seq<br>||_L_UL-token<br>|*75%||
|_L_UL-token+seq||_L_UL-seq|59%||
|_L_UL-token+seq|_beat_|_L_MLE Nucleus sampling (_p_= 0_._9)|59%|*83%|
|_L_UL-token+seq|_s_|_L_MLE Beam blocking (4-gram)|60%|*74%|



Table 3: **Human eval results** . * denotes statistical significance (2-sided binomial test, _p < ._ 05). 

(ppl 26.72 vs. 26.91), despite using _only 1,500 updates_ . The token distribution improved, with infrequent tokens produced more often than the baseline, and frequent tokens approaching the human level (Figure 1). Finally, after sequence-level fine-tuning, beam search out-performed greedy search. 

To visualize how these improvements in metrics translate to generation quality, Table 1 shows greedy completions that characterize the baseline’s degeneration and _L_ UL-token+seq’s improved behavior. 

**GPT-2 Fine-Tuning** In the preceding experiment, sequence-level fine-tuning alone ( _L_ UL-seq) showed substantial improvements over the baseline using a small number of updates. This indicates that the proposed sequence-level fine-tuning can be a cheap, effective way to improve existing pre-trained language models. We demonstrate this by fine-tuning a pre-trained GPT-2 (Radford et al., 2019) language model with sequence-level unlikelihood, using a comparable experimental setup to _§_ 6 (details in Appendix C). Fine-tuning with unlikelihood yielded similar improvements in sequence-level repetition (seq-rep-4 .042 vs. .506) to those observed in Table 5, while maintaining language modeling quality according to perplexity and accuracy (see Appendix Table 7). 

**Stochastic Decoding** Although we have focused on deterministic decoding, we also confirm that a model trained with the proposed unlikelihood objectives may still be used with stochastic decoders. Appendix Table 6 shows metrics for completions generated with top- _k_ sampling (Fan et al., 2018) and nucleus sampling (Holtzman et al., 2019). Models trained with unlikelihood objectives maintain language modeling quality compared to the baseline, but with improvements in repetition. 

**Human Evaluation** We perform a crowdworker evaluation to judge the quality of the generations of our proposed models compared to each other, the baseline, two other generation methods, and the reference. We employ a pairwise setup: an evaluator is presented with a prefix and shown continuations from two different models and asked to select which continuation they found more natural. Following Li et al. (2019), we filter workers using quality controls (detailed in Appendix E) and limit the number of annotations that they may complete. Prompts are from the Wikitext-103 test set. All models used beam search (beam size 10) for generation, except for those that use stochastic decoding. We report the win rates for each pairwise comparison. 

The main results are presented in Table 3, with additional experiments in Appendix Table 9. We find that all proposed models are preferred over the baseline, and that congruent with automatic metrics, win rates improve after adding the sequence level objective. Our best model also outperforms the baseline used with either nucleus sampling or beam blocking. 

We also collected limited annotations from other NLP researchers. These _Expert_ annotators were given the same UI as the crowdworkers, and not told about models they were evaluating, but all annotators were familiar with language models. As shown in Table 3, the _L_ UL-token+seq model significantly outperforms both nucleus sampling and beam blocking according to the experts. 

## 7 CONCLUSION 

We described _unlikelihood training_ , an approach to training neural language models. We observed that state-of-the-art models trained to maximize likelihood exhibit neural text degeneration, which 

8 

we characterized and quantified in terms of repetition and token distribution mismatch. Our results show that the likelihood objective is not constrained enough, in the sense that two models with the same perplexity can exhibit wildly different generation performance. We empirically showed that unlikelihood training - both at the token and sequence levels - substantially reduced degeneration according to automatic metrics, and outperformed likelihood-trained models with various decoding methods according to human evaluation, being superior to the current state-of-the-art approaches. 

## REFERENCES 

- Alexei Baevski and Michael Auli. 2019. Adaptive input representations for neural language modeling. In _International Conference on Learning Representations_ . 

- Yejin Choi. 2018. The missing representation in neural (language) models. _3rd Workshop on Representation Learning for NLP (RepL4NLP)_ . 

- Michael Collins. 2002. Discriminative training methods for hidden Markov models: Theory and experiments with perceptron algorithms. In _Proceedings of the 2002 Conference on Empirical Methods in Natural Language Processing (EMNLP 2002)_ . Association for Computational Linguistics. 

- Hal Daum´e, John Langford, and Daniel Marcu. 2009. Search-based structured prediction. _Machine learning_ , 75(3):297–325. 

- Adji B Dieng, Kyunghyun Cho, David M Blei, and Yann LeCun. 2018. Learning with reflective likelihoods. 

- Emily Dinan, Varvara Logacheva, Valentin Malykh, Alexander Miller, Kurt Shuster, Jack Urbanek, Douwe Kiela, Arthur Szlam, Iulian Serban, Ryan Lowe, et al. 2019. The second conversational intelligence challenge (convai2). _arXiv preprint arXiv:1902.00098_ . 

- Sergey Edunov, Myle Ott, Michael Auli, David Grangier, and Marc’Aurelio Ranzato. 2017. Classical structured prediction losses for sequence to sequence learning. _arXiv preprint arXiv:1711.04956_ . 

- Angela Fan, Mike Lewis, and Yann Dauphin. 2018. Hierarchical neural story generation. _arXiv preprint arXiv:1805.04833_ . 

- Tianxing He and James Glass. 2019. Negative training for neural dialogue response generation. _arXiv preprint arXiv:1903.02134_ . 

- Ari Holtzman, Jan Buys, Maxwell Forbes, Antoine Bosselut, David Golub, and Yejin Choi. 2018. Learning to write with cooperative discriminators. In _Proceedings of the 56th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)_ , pages 1638–1649. Association for Computational Linguistics. 

- Ari Holtzman, Jan Buys, Maxwell Forbes, and Yejin Choi. 2019. The curious case of neural text degeneration. _arXiv preprint arXiv:1904.09751_ . 

- Guillaume Klein, Yoon Kim, Yuntian Deng, Jean Senellart, and Alexander M Rush. 2017. Opennmt: Open-source toolkit for neural machine translation. _arXiv preprint arXiv:1701.02810_ . 

- Ilya Kulikov, Alexander H Miller, Kyunghyun Cho, and Jason Weston. 2018. Importance of a search strategy in neural dialogue modelling. _arXiv preprint arXiv:1811.00907_ . 

- Yann LeCun, Sumit Chopra, Raia Hadsell, M Ranzato, and F Huang. 2006. A tutorial on energybased learning. _Predicting structured data_ . 

- Jiwei Li, Will Monroe, and Dan Jurafsky. 2016. A simple, fast diverse decoding algorithm for neural generation. _arXiv preprint arXiv:1611.08562_ . 

- Margaret Li, Jason Weston, and Stephen Roller. 2019. Acute-eval: Improved dialogue evaluation with optimized questions and multi-turn comparisons. _arXiv preprint arXiv:1909.03087_ . 

9 

- Stephen Merity, Caiming Xiong, James Bradbury, and Richard Socher. 2016. Pointer sentinel mixture models. _arXiv preprint arXiv:1609.07843_ . 

- Myle Ott, Sergey Edunov, Alexei Baevski, Angela Fan, Sam Gross, Nathan Ng, David Grangier, and Michael Auli. 2019. fairseq: A fast, extensible toolkit for sequence modeling. In _Proceedings of NAACL-HLT 2019: Demonstrations_ . 

- Romain Paulus, Caiming Xiong, and Richard Socher. 2017. A deep reinforced model for abstractive summarization. _arXiv preprint arXiv:1705.04304_ . 

- Alec Radford, Jeffrey Wu, Rewon Child, David Luan, Dario Amodei, and Ilya Sutskever. 2019. Language models are unsupervised multitask learners. _OpenAI Blog_ , 1(8). 

- Marc’Aurelio Ranzato, Sumit Chopra, Michael Auli, and Wojciech Zaremba. 2015. Sequence level training with recurrent neural networks. _CoRR_ , abs/1511.06732. 

- St´ephane Ross, Geoffrey Gordon, and Drew Bagnell. 2011. A reduction of imitation learning and structured prediction to no-regret online learning. In _Proceedings of the fourteenth international conference on artificial intelligence and statistics_ , pages 627–635. 

- Abigail See, Stephen Roller, Douwe Kiela, and Jason Weston. 2019. What makes a good conversation? how controllable attributes affect human judgments. In _Proceedings of the 2019 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies, Volume 1 (Long and Short Papers)_ , pages 1702–1723, Minneapolis, Minnesota. Association for Computational Linguistics. 

- Shiqi Shen, Yong Cheng, Zhongjun He, Wei He, Hua Wu, Maosong Sun, and Yang Liu. 2015. Minimum risk training for neural machine translation. _arXiv preprint arXiv:1512.02433_ . 

- Ashish Vaswani, Noam Shazeer, Niki Parmar, Jakob Uszkoreit, Llion Jones, Aidan N Gomez, Łukasz Kaiser, and Illia Polosukhin. 2017. Attention is all you need. In _Advances in Neural Information Processing Systems_ , pages 5998–6008. 

- Jesse Vig. 2018. Deconstructing bert: Distilling 6 patterns from 100 million parameters. _Medium_ . 

- Ashwin K Vijayakumar, Michael Cogswell, Ramprasaath R Selvaraju, Qing Sun, Stefan Lee, David Crandall, and Dhruv Batra. 2018. Diverse beam search for improved description of complex scenes. In _Thirty-Second AAAI Conference on Artificial Intelligence_ . 

- Jason Weston, Emily Dinan, and Alexander H Miller. 2018. Retrieve and refine: Improved sequence generation models for dialogue. _arXiv preprint arXiv:1808.04776_ . 

- Lantao Yu, Weinan Zhang, Jun Wang, and Yingrui Yu. 2016. Seqgan: Sequence generative adversarial nets with policy gradient. _ArXiv_ , abs/1609.05473. 

- Saizheng Zhang, Emily Dinan, Jack Urbanek, Arthur Szlam, Douwe Kiela, and Jason Weston. 2018. Personalizing dialogue agents: I have a dog, do you have pets too? In _Proceedings of the 56th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)_ , pages 2204–2213, Melbourne, Australia. Association for Computational Linguistics. 

10 

|**Prefix**<br>**GPT2-greedy**|_Lyrically the song has excerpts of different languages including French , Spanish ,_<br>German , Italian , Portuguese , Spanish , Portuguese , Portuguese , Portuguese<br>, Portuguese , Portuguese , Portuguese , Portuguese , Portuguese , Portuguese ,<br>Portuguese , Portuguese , Portuguese , Portuguese , ...|
|---|---|
|**GPT2-top3**|German , Italian , Portuguese , Spanish , Portuguese , Portuguese, Italian and Span-<br>ish. It is also available in English, French and Spanish. In addition to its lyrics, the<br>album features a number of original songs, ...|
|**GPT2-nucleus-0.3**|German , Italian , Portuguese , Spanish , Portuguese , Italian , Portuguese , Spanish<br>, Portuguese , Spanish , Portuguese , Spanish , Portuguese , Spanish , Portuguese ,<br>Spanish , Portuguese , Spanish , Portuguese , Spanish , Portuguese , ...|
|**Prefix**<br>**GPT2-greedy**<br>**GPT2-top3**|_The first pair of pereiopods is armed with a large , asymm_<br>etrical, and long-range laser cannon. The second pair is armed with a large , asym-<br>metrical, and long-range laser cannon. The third pair is armed with a large , asym-<br>metrical, and long-range laser cannon. The fourth pair is armed with a large ...<br>etrical, and highly mobile head, and the second pair has a small , asymmetrical, and<br>highly mobile head. The second pair has a large and highly mobile head, and the<br>third pair is armed with a large and highly mobile head. The first pair ...|
|**GPT2-nucleus-0.3**|etrical head and a large body. The first pair of pereiopods is armed with a large ,<br>asymmetrical head and a large body. The first pair of pereiopods is armed with a<br>large , asymmetrical head and a large body. The first pair of pereiopods is armed ...|



Table 4: Top: Degenerate repetition in completions from a state-of-the-art large-scale language model (Radford et al., 2019). The examples contain single-word repetitions, phrase-level repetitions, and structural repetitions where some tokens within a repeating phrase vary. Recently proposed stochastic samplers (top- _k_ , nucleus) exhibit degeneration based on hyper-parameter settings. 



<!-- Start of picture text -->
Token generation frequency distribution Token generation frequency distribution<br>0.6 0.6<br>Human Human<br>L_tok+seq L_tok+seq<br>0.5 L_seq 0.5 Nucleus<br>L_tok Beam Block<br>L_mle<br>0.4 0.4<br>0.3 0.3<br>0.2 0.2<br>0.1 0.1<br>0.0 0.0<br>very rare (10%) rare (20%) medium (30%) frequent (40%) very rare (10%) rare (20%) medium (30%) frequent (40%)<br>Token frequency Token frequency<br>(a) Different combinations of unlikelihood (b) Unlikelihood vs. stochastic decoding<br>% of generated tokens % of generated tokens<br><!-- End of picture text -->

Figure 1: Sequence-level token distribution using the test subset of Wikitext-103. Nucleus sampling ( _p_ = 0 _._ 9) and beam blocking ( _n_ = 4) are used with the maximum likelihood baseline ( _L_ MLE). 

## A GRADIENT 

**Notation** Let _x_<sup>_∗_</sup> _t_<sup>be the true next-token (index</sup><sup>_i∗∈V_) at step</sup><sup>_t_, and let</sup><sup>_x_negbe a negative candidate</sup> (index _i_ neg). Let _p_ = _p_ ( _xt|x<t_ ) _∈_ R<sup>_V_</sup> be the output of softmax( _a_ ) where _a ∈_ R<sup>_V_</sup> . 

Denote the probability of an element _i ∈{_ 1 _, . . . , V }_ as _pi_ = _p_ ( _x_<sup>_i_</sup> _t_<sup>_|x<t_), and let</sup><sup>_p∗_,</sup><sup>_p_neg, and</sup><sup>_p_˜</sup><sup>_i_be</sup> probabilities of the true next-token, negative-candidate token, and any other token with _i̸ ∈{i_<sup>_∗_</sup> _,_<sup>¯</sup> _i}_ . 

11 

### A.1 DERIVATION 

The (negative) token-level loss with a single candidate is, 



and its gradient with respect to a logit _ai_ is: 



We consider the gradient when _i_ is the true next-token, a negative-candidate, and any other token. 

**True Next-Token (** _i_ = _i_<sup>_∗_</sup> **)** 



**Negative Candidate (** _i_ = _i_ **neg)** 



**Other Token (** _i̸ ∈{i_<sup>_∗_</sup> _, i_ **neg** _}_ **)** 



Combining the three cases above, we get: 



where _x_<sup>_∗_</sup> _∈{_ 0 _,_ 1 _}_<sup>_V_</sup> is 1 at index _i_<sup>_∗_</sup> and 0 otherwise, and _m ∈_ R<sup>_V_</sup> is: 



**Multiple Candidates** In general the objective considers multiple candidates (see section 5): 



We regroup the token-level objective to be a weighted sum of per-candidate objectives: 



where _αc_ = _α · |C_<sup>_t_</sup> _|_ . 

Now the gradient can be generalized to multiple candidates, in which case the gradient takes the same form as Eqn. 20, but with _αc_ in place of _α_ . 

12 

|**Model**|**search**|**seq-rep-4**|**uniq-seq**|**ppl**|**acc**|**rep**|**wrep**|**uniq**|
|---|---|---|---|---|---|---|---|---|
|_L_MLE|greedy<br>beam|.429<br>.495|10.6k<br>9.4k|**24.59**|**.401**|.619|.346|11.6k|
|_L_UL-token|greedy<br>beam|**.274**<br>**.327**|**12.6k**<br>**11.2k**|25.62|.396|**.569**|**.305**|**12.5k**|
|_L_UL-seq|greedy<br>beam|.130<br>.018|12.7k<br>16.8k|**24.28**|**.406**|.603|.329|12.4k|
|_L_UL-token+seq|greedy<br>beam|**.051**<br>**.013**|**14.8k**<br>**17.6k**|25.37|.401|**.551**|**.287**|**13.4k**|
|Human|-|.005|18.9k|-|-|.479|-|18.9k|



Table 5: Results for token-level objectives (upper) and sequence-level fine-tuning (lower) according to sequence-level (left) and token-level (right) metrics using the validation subset of wikitext-103. 

|**Search**|**Model**|**seq-rep-4**|**uniq-seq**|**ppl**|**acc**|**rep**|**wrep**|**uniq**|
|---|---|---|---|---|---|---|---|---|
||_L_MLE|.0991|14.7k|25.70|.350|.597|.355|12.6k|
|k3|_L_UL-token|.0491|16.4k|27.02|.344|.539|.306|13.6k|
|top--|_L_UL-seq|.0068|17.9k|25.11|.353|.581|.341|13.6k|
||_L_UL-token+seq|.0087|15.2k|26.84|.347|.524|.292|14.6k|
||_L_MLE|.0165|21.9k|25.70|.302|.511|.303|16.1k|
|k|_L_UL-token|.006|23.5k|27.02|.286|.440|.247|17.8k|
|top--50|_L_UL-seq|.0005|25.7k|25.11|.291|.497|.291|17.3k|
||_L_UL-token+seq|.0009|23.7k|26.84|.289|.430|.238|18.8k|
||_L_MLE|.273|13.6k|25.70|.264|.339|.154|12.6k|
|03|_L_UL-token|.101|16.5k|27.02|.247|.290|.121|13.9k|
|top-p-.|_L_UL-seq|.0033|20.8k|25.11|.266|.327|.145|13.6k|
||_L_UL-token+seq|.0041|19.1k|26.84|.250|.284|.116|14.9k|
||_L_MLE|.0154|26.9k|25.70|.288|.462|.263|18.6k|
|09|_L_UL-token|.004|30.2k|27.02|.266|.381|.202|22.3k|
|top-p-.|_L_UL-seq|.0003|34.7k|25.11|.290|.450|.254|19.6k|
||_L_UL-token+seq|.0007|32.4k|26.84|.269|.376|.198|22.7k|
|Human|-|.006|19.8k|-|-|.487|-|19.8k|



Table 6: Stochastic decoding results according to sequence-level (left) and token-level (right) metrics using the test subset of Wikitext-103. 

## B STOCHASTIC DECODING RESULTS 

Table 6 provides automatic metrics for top- _k_ and nucleus sampling (called top- _p_ ) on the Wikitext103 test set. These can be compared with the main results of the paper in Table 2. In general, sampling methods yield worse next-token predictions than deterministic approaches (0.302 vs. 0.394 acc for top-k-50 vs. greedy MLE, where acc for stochastic decoding measures the probability that the decoding strategy chooses the ground truth word given a ground truth context). As the choice of sampling hyperparameter gets closer to greedy (i.e. lower values of _k_ and _p_ ) next token accuracy improves, eventually approaching the greedy MLE results. The unlikelihood-trained sampling models have similar next token accuracy (acc) to their likelihood-trained counterparts, but exhibit fewer repetitions. For lower values of _p_ and _k_ the improvements of unlikelihood training are larger, e.g. 0.277 reduced to 0.0041 for 4-gram sequence repetitions (seq-rep-4) using top-p-0.3. At higher levels of _p_ and _k_ , for all methods the continuations contain more unique tokens than that of humans, meaning those values may be too high. 

13 

|**Model**|**search**|**seq-rep-4**|**ppl**|**acc**|**rep**|**wrep**|**uniq**|
|---|---|---|---|---|---|---|---|
|GPT-2|greedy|.506|20.75|.430|**.589**|.306|**13.3k**|
|GPT-2MLE|greedy|.460|**15.82**|**.464**|.612|**.305**|11.8k|
|GPT-2UL-seq|greedy|**.042**|18.49|.444|.613|.317|11.3k|
|Human|-|.005|-|-|.407|-|17.7k|



Table 7: GPT-2 results according to sequence-level and token-level metrics using the validation subset of wikitext-103. seq-rep-4 is computed on the word level; ppl, acc, rep, wrep are computed on the BPE level. 

## C GPT-2 FINE-TUNING 

We evaluated the GPT-2 medium pre-trained model (‘GPT-2’) and two separate fine-tuning variants on Wikitext-103. The first variant (‘GPT-2MLE’) was fine-tuned using maximum likelihood; we select the model state with the lowest validation perplexity. The second model (‘GPT-2UL-seq’) was fine-tuned using the sequence-level unlikelihood objective ( _§_ 5.2). For both evaluation and sequencelevel tuning, we used a prefix length of 50 BPE tokens and a continuation length of 100 BPE tokens. In order to train on a single GPU, we used a batch-size of 1024 tokens for MLE updates, and 300 prefix tokens for unlikelihood updates. Due to the smaller batch size and single-GPU setting, we used 10,000 updates during sequence-level fine-tuning, comparable to the 1,500 updates in the main experiment ( _§_ 6) in terms of the total number of tokens. Results are shown in Table 7. 

## D SEQUENCE-LEVEL RANDOM CANDIDATES 

In Sec. 5.2 we described a way to penalize tokens that occurred in a n-gram repetition. One alternative is to penalize a random subset of the generated sequence. That is, given a continuation _xt_ +1 _, . . . , xt_ + _K_ , we now define per-step candidates ( _C_<sup>_k_+1</sup> _, . . . , C_<sup>_k_+</sup><sup>_N_</sup> ) as: 



for each _t ∈{k_ + 1 _, . . . , k_ + _N }_ , where _zt ∼_ Bernoulli( _p_ penalize), and _p_ penalize _∈_ [0 _,_ 1] is a fixed hyper-parameter. Intuitively, these candidates identify random tokens in the generated sequence (hence ‘random-seq’), which are then penalized by the sequence-level loss (Eqn. 7). 

Results with different values of _p_ penalize are shown in Table 8. Penalizing 10% of the generated tokens led to substantial improvements in seq-rep-4 for both greedy and beam search compared to the baseline (e.g. 41% for _L_ UL-seq greedy, 73% for _L_ UL-tok+seq greedy), though using n-gram repetition candidates yielded further improvements ( _§_ 5.2, Table 5). Improvements in single-token metrics were similar to those from the n-gram repetition candidates (e.g. wrep .287). These results with random-seq candidates demonstrate that sequence fine-tuning can yield improvements without explicitly using the notion of repetition for candidate selection. We also find that penalizing 90% of the generated tokens yields substantial improvements in beam search, but not greedy search; investigating this is left as future work. 

14 

|**Model**|_p_penalize|**search**|**seq-rep-4**|**uniq-seq**|**ppl**|**acc**|**rep**|**wrep**|**uniq**|
|---|---|---|---|---|---|---|---|---|---|
|_L_MLE|-<br>-|greedy<br>beam|.429<br>.495|10.6k<br>9.4k|24.590|.401|.619|.346|11.6k|
|_L_UL-seq|0.1|greedy<br>beam|.253<br>.274|9.9k<br>13.1k|24.329|.404|.602|.330|12.3k|
|_L_UL-seq|0.9|greedy<br>beam|.434<br>.231|5.3k<br>13.5k|26.519|.399|.600|.330|12.2k|
|_L_UL-tok+seq|0.1|greedy<br>beam|.116<br>.146|12.5k<br>14.2k|25.518|.399|.551|.287|13.2k|
|_L_UL-tok+seq|0.9|greedy<br>beam|.423<br>.080|6.7k<br>16k|26.629|.396|.551|.288|13.2k|
|Human|-|-|.005|18.9k|-|-|.479|-|18.9k|



Table 8: Results for sequence-level fine-tuning using **random-seq candidates** according to sequence-level (left) and token-level (right) metrics using the **validation subset of wikitext-103** . 

## E HUMAN EVALUATION DETAILS 

### E.1 UI SCREENSHOT 



Figure 2: Screen shot of the user interface used in the human evaluation. 

- E.2 CROWDWORKER QUALITY CONTROLS 

We require workers to correctly answer both of the following quality control questions for their evaluations to be included. Both quality controls compare the true completion against a greedy baseline model. 

Following Li et al. (2019), we informed workers that they must provide reasoning for their choices. We filtered workers who did not provide reasoning for at least 80% of their choices. 

15 

63% of workers fail at least one of our three quality control mechanisms (2 quality control metrics, and failing to give reasons). 61% fail at least one quality control question; 16% of workers fail both; 4% of workers fail to give reasoning for their choices. 

### E.2.1 QUALITY CONTROL 1 

**Prompt** = = In the decades since its release , The Hustler has cemented its reputation as a classic . Roger Ebert , echoing earlier praise for the performances , direction , and cinematography and adding laurels for editor Dede Allen , cites the film as ” one of”’ 

**Correct answer** those films where scenes have such psychic weight that they grow in our memories . ” He further cites Fast Eddie Felson as one of ” only a handful of movie characters so real that the audience refers to them as touchstones . ” TV Guide calls the film a ” dark stunner ” offering ” a grim world whose only bright spot is the top of the pool table , yet [ with ] characters [ who ] maintain a shabby nobility and grace . ” The four leads are again lavishly praised for their performances and the 

**Incorrect answer** the most influential films of the year ” . In his review for the Chicago Sun @-@ Times , Richard Corliss calls it ” a film of the highest order ” and ” a film of the highest order ” . In his review for the Chicago Sun @-@ Times , Richard Corliss calls it ” a film of the highest order ” and ” a film of the highest order ” . In his review for the Chicago Sun @-@ Times , Richard Corliss calls it ” a film of the highest order ” and ” a film of 

### E.2.2 QUALITY CONTROL 2 

**Prompt** , which had a major negative effect on the state ’s large merchant fleet . Gore was in 1808 elected to the Massachusetts House of Representatives , where he successfully led Federalist efforts to ensure the selection of a Federalist slate of presidential electors . He also spearheaded actions to 

**Correct answer** drive Senator John Quincy Adams from the Federalist Party over his support of Thomas Jefferson ’s foreign policy . The legislature elected Adams ’ successor nine months early , and gave Adams sufficiently distasteful instructions that he resigned the post and joined with the Republicans . = = Governor = = Gore led the Federalists to victory in 1809 against Sullivan ’s successor , Levi Lincoln , Sr. , who had taken over as acting governor upon Sullivan ’s death late in 1808 . During Gore ’s term the principal domestic issue occupying state politics 

**Incorrect Answer** prevent the American Revolutionary War from being fought by the British , and to prevent the British from using the country to launch a war against the British . Gore ’s actions in the House of Representatives were a major turning point in his political career . He was elected to the House of Representatives in 1811 , and served until his death in 1815 . = = Early life and education = = ¡/s¿ ¡/s¿ Gore was born in Boston , Massachusetts , on February 22 , 1798 , the son of Benjamin Gore and his 

E.3 FULL HUMAN EVALUATION RESULTS 

16 

||||Crowdw<br>|orkers<br>|Exper<br>|ts<br>|
|---|---|---|---|---|---|---|
|Winner||Loser|Win rate|W–L|Win rate|W–L|
|_L_UL-token||_L_MLEbaseline|57%|17–13|||
|_L_UL-seq||_L_MLEbaseline|*71%|41–17|||
|_L_UL-token+seq|_beats_|_L_MLEbaseline|*82%|41–9|||
|_L_UL-token+seq||_L_UL-token|*75%|56–19|||
|_L_UL-token+seq||_L_UL-seq|59%|38–27|||
|_L_UL-token+seq|_beats_|Nucleus|59%|47–33|*83%|30–6|
|_L_UL-token+seq||Beam blocking|60%|50–34|*74%|25–9|
|Reference||_L_MLEbaseline|*85%|17–3|||
|Reference||Nucleus|*69%|38–17|||
|Reference|_b_|Beam blocking|*68%|48–23|||
|Reference|_eats_|_L_UL-token|*73%|44–16|||
|Reference||_L_UL-seq|50%|30–30|||
|Reference||_L_UL-token+seq|*64%|46–26|||



Table 9: **Full human evaluation results** . Includes additional comparisons omitted for brevity, and the raw number of wins and loses by each comparison. 

17 

