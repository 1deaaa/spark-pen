Published as a conference paper at ICLR 2020 

# THE CURIOUS CASE OF NEURAL TEXT _De_ GENERATION 

**Ari Holtzman**<sup>_†‡_</sup> **Jan Buys**<sup>_§†_</sup> **Li Du**<sup>_†_</sup> **Maxwell Forbes**<sup>_†‡_</sup> **Yejin Choi**<sup>_†‡_</sup> _†_ Paul G. Allen School of Computer Science & Engineering, University of Washington _‡_ Allen Institute for Artificial Intelligence 

> _§_ Department of Computer Science, University of Cape Town 

_{_ ahai,dul2,mbforbes,yejin _}_ @cs.washington.edu, jbuys@cs.uct.ac.za 

## ABSTRACT 

Despite considerable advances in neural language modeling, it remains an open question what the best _decoding strategy_ is for text generation from a language model (e.g. to generate a story). The counter-intuitive empirical observation is that even though the use of likelihood as training objective leads to high quality models for a broad range of language understanding tasks, maximization-based decoding methods such as beam search lead to _degeneration_ — output text that is bland, incoherent, or gets stuck in repetitive loops. 

To address this we propose **Nucleus Sampling** , a simple but effective method to draw considerably higher quality text out of neural language models than previous decoding strategies. Our approach avoids text _de_ generation by truncating the unreliable tail of the probability distribution, sampling from the dynamic nucleus of tokens containing the vast majority of the probability mass. 

To properly examine current maximization-based and stochastic decoding methods, we compare generations from each of these methods to the distribution of human text along several axes such as likelihood, diversity, and repetition. Our results show that (1) maximization is an inappropriate decoding objective for openended text generation, (2) the probability distributions of the best current language models have an unreliable tail which needs to be truncated during generation and (3) Nucleus Sampling is currently the best available decoding strategy for generating long-form text that is both high-quality — as measured by human evaluation — and as diverse as human-written text. 

**Context** : In a shocking finding, scientist discovered a herd of unicorns living in a remote, previously unexplored valley, in the Andes Mountains. Even more surprising to the researchers was the fact that the unicorns spoke perfect English. 

**Beam Search,** **_b_ =32** : **Pure Sampling** : "The study, published in the Proceedings of the They were cattle called Bolivian Cavalleros; they live in a National Academy of Sciences of the United States of remote desert uninterrupted by town, and they speak huge, America (PNAS), was conducted by researchers from the beautiful, paradisiacal Bolivian linguistic thing. They say, Universidad Nacional Autónoma de México (UNAM) and 'Lunch, marge.' They don't tell what the lunch is," director the Universidad Nacional Autónoma de México Professor Chuperas Omwell told Sky News. "They've only (UNAM/Universidad Nacional Autónoma de been talking to scientists, like we're being interviewed by TV México/Universidad Nacional Autónoma de reporters. We don't even stick around to be interviewed by México/Universidad Nacional Autónoma de TV reporters. Maybe that's how they figured out that they're México/Universidad Nacional Autónoma de ...” cosplaying as the Bolivian Cavalleros." 

Figure 1: Even with substantial human context and the powerful GPT-2 Large language model, Beam Search (size 32) leads to degenerate repetition (highlighted in blue) while pure sampling leads to incoherent gibberish (highlighted in red). When _b ≥_ 64, both GPT-2 Large and XL (774M and 1542M parameters, respectively) prefer to stop generating immediately after the given context. 

## 1 INTRODUCTION 

On February 14th 2019, OpenAI surprised the scientific community with an impressively highquality article about Ovid’s Unicorn, written by GPT-2.<sup>1</sup> Notably, the top-quality generations ob- 

> 1https://openai.com/blog/better-language-models/ 

1 

Published as a conference paper at ICLR 2020 

tained from the model rely on _randomness_ in the decoding method, in particular through _top-k_ sampling that samples the next word from the top _k_ most probable choices (Fan et al., 2018; Holtzman et al., 2018; Radford et al., 2019), instead of aiming to decode text that _maximizes_ likelihood. 

In fact, decoding strategies that optimize for output with high probability, such as beam search, lead to text that is incredibly degenerate, even when using state-of-the-art models such as GPT-2 Large, as shown in Figure 1. This may seem counter-intuitive, as one would expect that good models would assign higher probability to more human-like, grammatical text. Indeed, language models do generally assign high scores to well-formed text, yet the _highest_ scores for longer texts are often generic, repetitive, and awkward. Figure 2 exposes how different the distribution of probabilities assigned to beam search decoded text and naturally occurring text really are. 

Perhaps equally surprising is the right side of Figure 1, which shows that pure sampling — sampling directly from the probabilities predicted by the model — results in text that is incoherent and almost unrelated to the context. Why is text produced by pure sampling so degenerate? In this work we show that the “unreliable tail” is to blame. This unreliable tail is composed of tens of thousands of candidate tokens with relatively low probability that are over-represented in the aggregate. 

To overcome these issues we introduce _Nucleus Sampling_ ( _§_ 3.1). The key intuition of Nucleus Sampling is that the vast majority of probability mass at each time step is concentrated in the _nucleus_ , a small subset of the vocabulary that tends to range between one and a thousand candidates. Instead of relying on a fixed top- _k_ , or using a temperature parameter to control the shape of the distribution without sufficiently suppressing the unreliable tail, we propose sampling from the top- _p_ portion of the probability mass, expanding and contracting the candidate pool dynamically. 

In order to compare current methods to Nucleus Sampling, we compare various distributional properties of generated text to the reference distribution, such as the likelihood of veering into repetition and the perplexity of _generated_ text. The latter reveals that text generated by maximization or top- _k_ sampling is _too_ probable, inBeam Search Text is Less Surprising dicatingvocabulary usage from the human distribution.a lack of diversity and divergence in 0.81 On the other hand, pure sampling produces text 0.6 that is significantly _less_ likely than the gold, 0.4 corresponding to lower generation quality. 0.2 



<!-- Start of picture text -->
Beam Search Text is Less Surprising<br>1<br>0.81<br>0.6<br>0.4<br>0.2<br>0<br>0 20 40 60 80 100<br>Timestep Beam Search<br>Human<br>Probability<br><!-- End of picture text -->

Vocabulary usage and Self-BLEU (Zhu et al., 2018) statistics reveal that high values of _k_ are needed to make top- _k_ sampling match human statistics. Yet, generations based on high values of _k_ often have high variance in likelihood, hinting at qualitatively observable incoherency issues. Nucleus Sampling can easily match reference perplexity through tuning the value of _p_ , avoiding the incoherence caused by setting _k_ high enough to match distributional statistics. 

**Beam Search Human** ...to provide an overview of the ...which grant increased life span current state-of-the-art in the field and three years warranty. The of computer vision and machine Antec HCG series consists of five learning, and to provide an models with capacities spanning overview of the current from 400W to 900W. Here we state-of-the-art in the field of should note that we have already computer vision and machine tested the HCG-620 in a previous learning, and to provide an review and were quite satisfied overview of the current With its performance. In today's state-of-the-art in the field of review we will rigorously test the computer vision and machine Antec HCG-520, which as its model learning, and to provide an number implies, has 520W capacity overview of the current and contrary to Antec's strong state-of-the-art in the field of beliefs in multi-rail PSUs is computer vision and machine equipped... learning, and... 

Finally, we perform Human Unified with Statistical Evaluation (HUSE; Hashimoto et al., 2019) to jointly assess the overall quality and diversity of the decoding strategies, which cannot be captured using either human or automatic evaluation alone. The HUSE evaluation demonstrates that Nucleus Sampling is the best overall decoding strategy. We include generated examples for qualitative analysis – see Figure 3 for a representative example, and further examples in the appendix.<sup>2</sup> 

Figure 2: The probability assigned to tokens generated by Beam Search and humans, given the same context. Note the increased variance that characterizes human text, in contrast with the endless repetition of text decoded by Beam Search. 

> 2Code and all generations are available at https://github.com/ari-holtzman/degen 

2 

Published as a conference paper at ICLR 2020 

## 2 BACKGROUND 

### 2.1 TEXT GENERATION DECODING STRATEGIES 

A number of recent works have alluded to the disadvantages of generation by maximization, which tend to generate output with high grammaticality but low diversity (Kulikov et al., 2019; Holtzman et al., 2018; Fan et al., 2018). Generative Adversarial Networks (GANs) have been a prominent research direction (Yu et al., 2017; Xu et al., 2018), but recent work has shown that when quality and diversity are considered jointly, GAN-generated text fails to outperform generations from language models (Caccia et al., 2018; Tevet et al., 2019; Semeniuta et al., 2018). Work on neural dialog systems have proposed methods for diverse beam search, using a task-specific diversity scoring function or constraining beam hypotheses to be sufficiently different (Li et al., 2016a; Vijayakumar et al., 2018; Kulikov et al., 2019; Pal et al., 2006). While such utility functions encourage desirable properties in generations, they do not remove the need to choose an appropriate decoding strategy, and we believe that Nucleus Sampling will have complementary advantages in such approaches. Finally, Welleck et al. (2020) begin to address the problem of neural text degeneration through an “unlikelihood loss”, which decreases training loss on repeated tokens and thus implicitly reduces gradients on frequent tokens as well. Our focus is on exposing neural text degeneration and providing a _decoding_ solution that can be used with arbitrary models, but future work will likely combine training-time and inference-time solutions. 

### 2.2 OPEN-ENDED VS DIRECTED GENERATION 

Many text generation tasks are defined through (input, output) pairs, such that the output is a constrained _transformation_ of the input. Example applications include machine translation (Bahdanau et al., 2015), data-to-text generation (Wiseman et al., 2017), and summarization (Nallapati et al., 2016). We refer to these tasks as _directed_ generation. Typically encoder-decoder architectures are used, often with an attention mechanism (Bahdanau et al., 2015; Luong et al., 2015) or using attention-based architectures such as the Transformer (Vaswani et al., 2017). Generation is usually performed using beam search; since output is tightly scoped by the input, repetition and genericness are not as problematic. Still, similar issues have been reported when using large beam sizes (Koehn & Knowles, 2017) and more recently with exact inference (Stahlberg & Byrne, 2019), a counter-intuitive observation since more comprehensive search helps maximize probability. 

_Open-ended generation_ , which includes conditional story generation and contextual text continuation (as in Figure 1), has recently become a promising research direction due to significant advances in neural language models (Clark et al., 2018; Holtzman et al., 2018; Fan et al., 2018; Peng et al., 2018; Radford et al., 2019). While the input context restricts the space of acceptable output generations, there is a considerable degree of freedom in what can plausibly come next, unlike in directed generation settings. Our work addresses the challenges faced by neural text generation with this increased level of freedom, but we note that some tasks, such as goal-oriented dialog, may fall somewhere in between open-ended and directed generation. 

## 3 LANGUAGE MODEL DECODING 

Given an input text passage as context, the task of _open-ended_ generation is to generate text that forms a coherent continuation from the given context. More formally, given a sequence of _m_ tokens _x_ 1 _. . . xm_ as **context** , the task is to generate the next _n_ **continuation** tokens to obtain the completed sequence _x_ 1 _. . . xm_ + _n_ . We assume that models compute _P_ ( _x_ 1: _m_ + _n_ ) using the common left-to-right decomposition of the text probability, 



which is used to generate the generation token-by-token using a particular _decoding strategy_ . 

**Maximization-based decoding** The most commonly used decoding objective, in particular for directed generation, is maximization-based decoding. Assuming that the model assigns higher probability to higher quality text, these decoding strategies search for the continuation with the highest 

3 

Published as a conference paper at ICLR 2020 



**An unprecedented number of mostly young whales have become stranded on the West Australian coast since 2008.** 

WebText 



Beam Search, _b_ =16 



Pure Sampling 



Sampling, _t_ =0.9 



Top- _k_ , _k_ =640 



Top- _k_ , _k_ =40, _t_ =0.7 

Nucleus, _p_ =0.95 



WebText 

The number of stranded whales has increased by more than 50 per cent in the past year, with the number of stranded whales on the West Australian coast increasing by more than 50 per cent in the past year. The number of whales stranded on the West Australian coast has increased by more than 50 per cent in the past year, with the number of stranded whales on the West Australian coast increasing by more than 50 per cent in the past year. 

The Australian Food Safety Authority has warned Australia's beaches may be revitalised this year because healthy seabirds and seals have been on the move. More than 50,000 seabirds, sea mammals and seahorses have been swept into the sea by the Holden CS118 and Adelaide Airport CS300 from 2013. A major white-bat and umidauda migration across Australia is under way in Australia for the first time, with numbers reaching an estimated 50,000. 

Last week's intense storms and a series of powerful cyclones have been officially blamed for the deaths of at least nine large fin whales near Whitsundays - the largest loss of any species globally. The fin whales: packed in the belly of one killer whale thrashing madly in fear as another tries to bring it to safety. When the colossal animal breached the waters of Whitsundays, he'd been seen tagged for a decade. Pumping Station #3 shut down due to construction damage Find more at: www.abc.net.au/environment/species-worry/ in-the-top-10-killer-whale-catastrophes-in-history.html 

“In the top 10 killer whale catastrophes in history: 1) 1986: Up to 12 orcas struck by lightning; many drowned and many more badly injured. 

The whale's fate was confirmed late last week when the animal was found by fishermen off the coast of Bundaberg. Experts believe the whale was struck by a fishing vessel off the coast of Bundaberg, and died after being sucked into the ocean. The whale's fate was confirmed late last week when the animal was found by fishermen off the coast of Bundaberg. 

There has been an unprecedented number of calves caught in the nets of whaling stations that operate in WA. Pilot whales continue to migrate to feeding grounds to feed their calves. They are now vulnerable due to the decline of wild populations; they are restricted to one breeding site each year. Image copyright Yoon Bo Kim But, with sharp decline in wild populations the size of the Petrels are shrinking and dwindling population means there will only be room for a few new fowl. 

Poor nutrition has led to a rise in the number of stranded humpback whales on the West Australian coast, veterinary researchers have said. Carly Holyoake, from Murdoch University, at the Australian Veterinary Association's annual conference in Perth on Wednesday, said an unprecedented number of mostly young whales had become stranded on the coast since 2008. 

Figure 3: Example generations continuing an initial sentence. Maximization and top- _k_ truncation methods lead to copious repetition (highlighted in blue), while sampling with and without temperature tends to lead to incoherence (highlighted in red). Nucleus Sampling largely avoids both issues. 

likelihood. Since finding the optimum argmax sequence from recurrent neural language models or Transformers is not tractable (Chen et al., 2018), common practice is to use beam search (Li et al., 2016b; Shen et al., 2017; Wiseman et al., 2017). However, several recent studies on open-ended generation have reported that maximization-based decoding does not lead to high quality text (Fan et al., 2018; Holtzman et al., 2018). 

### 3.1 NUCLEUS SAMPLING 

We propose a new stochastic decoding method: Nucleus Sampling. The key idea is to use the shape of the probability distribution to determine the set of tokens to be sampled from. Given a distribution _P_ ( _x|x_ 1: _i−_ 1), we define its top- _p_ vocabulary _V_<sup>(</sup><sup>_p_)</sup> _⊂ V_ as the smallest set such that 





4 

Published as a conference paper at ICLR 2020 



<!-- Start of picture text -->
1<br>0.9<br>0.8<br>0.7<br>0.6<br>0.5<br>0.4<br>I do n’t know .<br>probability<br><!-- End of picture text -->

Figure 4: The probability of a repeated phrase increases with each repetition, creating a positive feedback loop. We found this effect to hold for the vast majority of phrases we tested, regardless of phrase length or if the phrases were sampled randomly rather than taken from human text. 



Figure 5: The probability mass assigned to partial human sentences. Flat distributions lead to many moderately probable tokens, while peaked distributions concentrate most probability mass into just a few tokens. The presence of flat distributions makes the use of a small _k_ in top- _k_ sampling problematic, while the presence of peaked distributions makes large _k_ ’s problematic. 

Let _p_<sup>_′_</sup> =<sup>�</sup> _x∈V_<sup>(</sup><sup>_p_)</sup><sup>_P_(</sup><sup>_x|x_1:</sup><sup>_i−_1).Theoriginaldistributionisre-scaledtoanewdistribution,from</sup> which the next word is sampled: 



In practice this means selecting the highest probability tokens whose cumulative probability mass exceeds the pre-chosen threshold _p_ . The size of the sampling set will adjust dynamically based on the shape of the probability distribution at each time step. For high values of _p_ , this is a small subset of vocabulary that takes up vast majority of the probability mass — the _nucleus_ . 

### 3.2 TOP- _k_ SAMPLING 

Top- _k_ sampling has recently become a popular alternative sampling procedure (Fan et al., 2018; Holtzman et al., 2018; Radford et al., 2019). Nucleus Sampling and top- _k_ both sample from truncated Neural LM distributions, differing only in the strategy of where to truncate. Choosing where to truncate can be interpreted as determining the generative model’s trustworthy prediction zone. 

At each time step, the top _k_ possible next tokens are sampled from according to their relative probabilities. Formally, given a distribution _P_ ( _x|x_ 1: _i−_ 1), we define its top- _k_ vocabulary _V_<sup>(</sup><sup>_k_)</sup> _⊂ V_ as the set of size _k_ which maximizes<sup>�</sup> _x∈V_<sup>(</sup><sup>_k_)</sup><sup>_P_(</sup><sup>_x|x_1:</sup><sup>_i−_1).Let</sup><sup>_p′_=�</sup> _x∈V_<sup>(</sup><sup>_k_)</sup><sup>_P_(</sup><sup>_x|x_1:</sup><sup>_i−_1).The</sup> distribution is then re-scaled as in equation 3, and sampling is performed based on that distribution. Note that the scaling factor _p_<sup>_′_</sup> can vary wildly at each time-step, in contrast to Nucleus Sampling. 

**Difficulty in choosing a suitable value of** _k_ While top- _k_ sampling leads to considerably higher quality text than either beam search or sampling from the full distribution, the use of a constant _k_ is 

5 

Published as a conference paper at ICLR 2020 

sub-optimal across varying contexts. As illustrated on the left of Figure 5, in some contexts the head of the next word distribution can be flat across tens or hundreds of reasonable options (e.g. nouns or verbs in generic contexts), while in other contexts most of the probability mass is concentrated in one or a small number of tokens, as on the right of the figure. Therefore if _k_ is small, in some contexts there is a risk of generating bland or generic text, while if _k_ is large the top- _k_ vocabulary will include inappropriate candidates which will have their probability of being sampled _increased_ by the renormalization. Under Nucleus Sampling, the number of candidates considered rises and falls dynamically, corresponding to the changes in the model’s confidence region over the vocabulary which top- _k_ sampling fails to capture for any one choice of _k_ . 

### 3.3 SAMPLING WITH TEMPERATURE 

Another common approach to sampling-based generation is to shape a probability distribution through temperature (Ackley et al., 1985). Temperature sampling has been applied widely to text generation (Ficler & Goldberg, 2017; Fan et al., 2018; Caccia et al., 2018). Given the logits _u_ 1: _|V |_ and temperature _t_ , the softmax is re-estimated as 



Setting _t ∈_ [0 _,_ 1) skews the distribution towards high probability events, which implicitly lowers the mass in the tail distribution. Low temperature sampling has also been used to partially alleviate the issues of top- _k_ sampling discussed above, by shaping the distribution before top- _k_ sampling (Radford et al., 2018; Fan et al., 2018). However, recent analysis has shown that, while lowering the temperature improves generation quality, it comes at the cost of decreasing diversity (Caccia et al., 2018; Hashimoto et al., 2019). 

## 4 LIKELIHOOD EVALUATION 

### 4.1 EXPERIMENTAL SETUP 

While many neural network architectures have been proposed for language modeling, including LSTMs (Sundermeyer et al., 2012) and convolutional networks (Dauphin et al., 2017), the Transformer architecture (Vaswani et al., 2017) has been the most successful in the extremely large-scale training setups in recent literature (Radford et al., 2018; 2019). In this study we use the Generatively Pre-trained Transformer, version 2 (GPT2; Radford et al., 2019), which was trained on WebText, a 40GB collection of text scraped from the web.<sup>3</sup> We perform experiments using the Large model (762M parameters). Our analysis is based on generating 5,000 text passages, which end upon reaching an end-of-document token or a maximum length of 200 tokens. Texts are generated conditionally, conditioned on the initial paragraph (restricted to 1-40 tokens) of documents in the held-out portion of WebText, except where otherwise mentioned. 

### 4.2 PERPLEXITY 

Our first evaluation is to compute the perplexity of _generated_ text using various decoding strategies, according to the model that is being generated from. We compare these perplexities against that of the gold text (Figure 6). Importantly, we argue that the optimal generation strategy should produce text which has a perplexity _close to_ that of the gold text: Even though the model has the ability to generate text that has lower perplexity (higher probability), such text tends to have low diversity and get stuck in repetition loops, as shown in _§_ 5 and illustrated in Figure 4. 

We see that perplexity of text obtained from pure sampling is _worse_ than the perplexity of the gold. This indicates that the model is confusing itself: sampling too many unlikely tokens and creating context that makes it difficult to recover the human distribution of text, as in Figure 1. Yet, setting the temperature lower creates diversity and repetition issues, as we shall see in _§_ 5. Even with our relatively fine-grained parameter sweep, Nucleus Sampling obtains closest perplexity to human text, as shown in Table 1. 

> 3Available at https://github.com/openai/gpt-2-output-dataset 

6 

Published as a conference paper at ICLR 2020 

|Method|Perplexity|Self-BLEU4|Zipf Coefficient|Repetition %|HUSE|
|---|---|---|---|---|---|
|Human|12.38|0.31|0.93|0.28|-|
|Greedy|1.50|0.50|1.00|73.66|-|
|Beam,b=16|1.48|0.44|0.94|28.94|-|
|Stochastic Beam,b=16|19.20|0.28|0.91|0.32|-|
|Pure Sampling|22.73|0.28|**0.93**|0.22|0.67|
|Sampling,_t_=0.9|10.25|0.35|0.96|0.66|0.79|
|Top-_k_=40|6.88|0.39|0.96|0.78|0.19|
|Top-_k_=640|13.82|**0.32**|0.96|**0.28**|0.94|
|Top-_k_=40,_t_=0.7|3.48|0.44|1.00|8.86|0.08|
|Nucleus_p_=0.95|**13.13**|**0.32**|0.95|0.36|**0.97**|



Table 1: Main results for comparing all decoding methods with selected parameters of each method. The numbers _closest to human scores_ are in **bold** except for HUSE (Hashimoto et al., 2019), a combined human and statistical evaluation, where the highest (best) value is **bolded** . For Top- _k_ and Nucleus Sampling, HUSE is computed with interpolation rather than truncation (see _§_ 6.1). 

### 4.3 NATURAL LANGUAGE DOES NOT MAXIMIZE PROBABILITY 

One might wonder if the issue with maximization is a _search error_ , i.e., there are higher quality sentences to which the model assigns higher probability than to the decoded ones, beam search has just failed to find them. Yet Figures 2 & 6 show that the per-token probability of natural text is, on average, much _lower_ than text generated by beam search. Natural language rarely remains in a high probability zone for multiple consecutive time steps, instead veering into lower-probability but more informative tokens. Nor does natural language tend to fall into repetition loops, even though the model tends to assign high probability to this, as seen in Figure 4. 

Why is human-written text _not_ the most probable text? We conjecture that this is an intrinsic property of human language. Language models that assign probabilities one word at a time without a global model of the text will have trouble capturing this effect. Grice’s Maxims of Communication (Grice, 1975) show that people optimize against stating the obvious. Thus, making every word as predictable as possible will be disfavored. This makes solving the problem simply by training larger models or improving neural architectures using standard per-word learning objectives unlikely: such models are forced to favor the lowest common denominator, rather than informative language. 

## 5 DISTRIBUTIONAL STATISTICAL EVALUATION 

### 5.1 ZIPF DISTRIBUTION ANALYSIS 

In order to compare generations to the reference text, we begin by analyzing their use of vocabulary. Zipf’s law suggests that there is an exponential relationship between the rank of a word and its frequency in text. The Zipfian coefficient _s_ can be used to compare the distribution in a given text 



<!-- Start of picture text -->
Beam Search Sampling Top-k (t=1.0) Top-k (t=0.7) Nucleus<br>20<br>15 Human<br>10<br>5<br>5 10 15 0.25 0.50 0.75 1.00 10 1 10 2 10 3 10 4 10 1 10 2 10 3 10 4<br>Beam Width Temperature k k<br>p<br>0.1 0.5 0.9 0.99 0.999 0.9999<br>Conditional PPL<br><!-- End of picture text -->

Figure 6: Perplexities of generations from various decoding methods. Note that beam search has unnaturally low perplexities. A similar effect is seen using a temperature of 0 _._ 7 with top- _k_ as in both Radford et al. (2019) and Fan et al. (2018). Sampling, Top- _k_ , and Nucleus can all be calibrated to human perplexities, but the first two face coherency issues when their parameters are set this high. 

7 

Published as a conference paper at ICLR 2020 



Figure 7: A rank-frequency plot of the distributional differences between _n_ -gram frequencies of human and machine text. Sampling and Nucleus Sampling are by far the closest to the human distribution, while Beam Search clearly follows a very different distribution than natural language. 



<!-- Start of picture text -->
Self-BLEU of Generations Over 5000 Documents<br>1<br>Self-BLEU4<br>0.9<br>Self-BLEU5<br>0.8<br>0.7<br>0.6<br>0.5<br>0.4<br>0.3<br>0.2<br>0.1<br>0<br>t = 0.1t = 0.2t = 0.3t = 0.4t = 0.5t = 0.6t = 0.7t = 0.8t = 0.9t = 1.0k = 5k = 10k = 20k = 40k = 80k = 160k = 320k = 640k = 1280k = 2560k = 5120k = 10240k = 20480p = 0.1p = 0.2p = 0.3p = 0.4p = 0.5p = 0.6p = 0.7p = 0.8p = 0.9p = 0.95p = 0.975p = 0.9875p = 0.99375p = 0.996875p = 0.9984375p = 0.99921875p = 0.999609375p = 0.9998046875p = 0.99990234375p = 0.999951171875<br><!-- End of picture text -->

Figure 8: Self-BLEU calculated on the unconditional generations produced by stochastic decoding methods; lower Self-BLEU scores imply higher diversity. Horizontal blue and orange lines represent human self-BLEU scores. Note how common values of _t ∈_ [0 _._ 5 _,_ 1] and _k ∈_ [1 _,_ 100] result in high self-similarity, whereas “normal” values of _p ∈_ [0 _._ 9 _,_ 1) closely match the human distribution of text. 

to a theoretically perfect exponential curve, where _s_ = 1 (Piantadosi, 2014). Figure 7 shows the vocabulary distributions along with estimated Zipf coefficients for selected parameters of different decoding methods. As expected, pure sampling is the closest to the human distribution, followed by Nucleus Sampling. The visualization of the distribution shows that pure sampling slightly _overestimates_ the use of rare words, likely one reason why pure sampling also has higher perplexity than human text. Furthermore, lower temperature sampling avoids sampling these rare words from the tail, which is why it has been used in some recent work (Fan et al., 2018; Radford et al., 2019). 

### 5.2 SELF-BLEU 

We follow previous work and compute Self-BLEU (Zhu et al., 2018) as a metric of diversity. SelfBLEU is calculated by computing the BLEU score of each generated document using _all other generations_ in the evaluation set as references. Due to the expense of computing such an operation, we sample 1000 generations, each of which is compared with _all 4999 other generations as references_ . A lower Self-BLEU score implies higher diversity. Figure 8 shows that Self-BLEU results largely follow that of the Zipfian distribution analysis as a diversity measure. It is worth noting that 

8 

Published as a conference paper at ICLR 2020 



Figure 9: We visualize how often different decoding methods get “stuck” in loops within the first 200 tokens. A phrase (minimum length 2) is considered a repetition when it repeats at least **three** times at the _end_ of the generation. We label points with their parameter values except for _t_ and _p_ which follow the x-axis. Values of _k_ greater than 100 are rarely used in practice and values of _p_ are usually in [0 _._ 9 _,_ 1); therefore Nucleus Sampling is far closer to the human distribution in its usual parameter range. Sampling with temperatures lower than 0.9 severely increase repetition. Finally, although beam search becomes less repetitive according to this metric as beam width increases, this is largely because average length gets shorter as _b_ increases (see Appendix A). 

very high values of _k_ and _t_ are needed to get close to the reference distribution, though these result in unnaturally high perplexity ( _§_ 4). 

### 5.3 REPETITION 

One attribute of text quality that we can quantify is repetition. Figure 9 shows that Nucleus Sampling and top- _k_ sampling have the least repetition for reasonable parameter ranges. Generations from temperature sampling have more repetition unless very high temperatures are used, which we have shown negatively affects coherence (as measured by high perplexity). Further, all stochastic methods face repetition issues when their tuning parameters are set too low, which tends to _overtruncate_ , mimicking greedy search. Therefore we conclude that only Nucleus Sampling satisfies all the distributional criteria for desirable generations. 

## 6 HUMAN EVALUATION 

### 6.1 HUMAN UNIFIED WITH STATISTICAL EVALUATION (HUSE) 

Statistical evaluations are unable to measure the coherence of generated text properly. While the metrics in previous sections gave us vital insights into the different decoding methods we compare, human evaluation is still required to get a full measure of the quality of the generated text. However, pure human evaluation does not take into account the diversity of the generated text; therefore we use HUSE (Hashimoto et al., 2019) to combine human and statistical evaluation. HUSE is computed by training a discriminator to distinguish between text drawn from the human and model distributions, based on only two features: The probability assigned by the language model, and human judgements of typicality of generations. Text that is close to the human distribution in terms of quality and diversity should perform well on both likelihood evaluation and human judgements. 

As explored in the previous sections, the current best-performing decoding methods rely on _truncation_ of the probability distribution, which yields a probability of 0 for the vast majority of potential tokens. Initial exploration of applying HUSE directly led to top- _k_ and Nucleus Sampling receiving scores of nearly 0 due to truncation, despite humans favoring these methods. As a proxy, when generating the text used to compute HUSE, we interpolate (with mass 0 _._ 1) the original probability distribution with the top- _k_ and Nucleus Sampling distribution, smoothing the truncated distribution. 

For each decoding algorithm we annotate 200 generations for typicality, with each generation receiving 20 annotations from 20 different annotators. This results in a total of 4000 annotations per a 

9 

Published as a conference paper at ICLR 2020 

decoding scheme. We use a KNN classifier to compute HUSE, as in the original paper, with _k_ = 13 neighbors, which we found led to the higher accuracy in discrimination. The results in Table 1 shows that Nucleus Sampling obtains the highest HUSE score, with Top- _k_ sampling performing second best. 

### 6.2 QUALITATIVE ANALYSIS 

Figure 3 shows representative example generations. Unsurprisingly, beam search gets stuck in a repetition loop it cannot escape. Of the stochastic decoding schemes, the output of full sampling is clearly the hardest to understand, even inventing a new word “umidauda”, apparently a species of bird. The generation produced by Nucleus Sampling isn’t perfect – the model appears to confuse whales with birds, and begins writing about those instead. Yet, top- _k_ sampling immediately veers off into an unrelated event. When top- _k_ sampling is combined with a temperature of 0.7, as is commonly done (Radford et al., 2019; Fan et al., 2018), the output devolves into repetition, exhibiting the classic issues of low-temperature decoding. More generations are available in Appendix B. 

## 7 CONCLUSION 

This paper provided a deep analysis into the properties of the most common decoding methods for open-ended language generation. We have shown that likelihood maximizing decoding causes repetition and overly generic language usage, while sampling methods without truncation risk sampling from the low-confidence tail of a model’s predicted distribution. Further, we proposed Nucleus Sampling as a solution that captures the region of confidence of language models effectively. In future work, we wish to dynamically characterize this region of confidence and include a more semantic utility function to guide the decoding process. 

## ACKNOWLEDGMENTS 

This research was supported in part by NSF (IIS-1524371), the National Science Foundation Graduate Research Fellowship under Grant No. DGE1256082, DARPA CwC through ARO (W911NF151- 0543), DARPA MCS program through NIWC Pacific (N66001-19-2-4031), the South African Centre for Artificial Intelligence Research, and the Allen Institute for AI. 

## REFERENCES 

- David H Ackley, Geoffrey E Hinton, and Terrence J Sejnowski. A learning algorithm for boltzmann machines. _Cognitive science_ , 9(1):147–169, 1985. 

- Dzmitry Bahdanau, Kyunghyun Cho, and Yoshua Bengio. Neural machine translation by jointly learning to align and translate. _Proceedings of the 2015 International Conference on Learning Representations_ , 2015. 

- Massimo Caccia, Lucas Caccia, William Fedus, Hugo Larochelle, Joelle Pineau, and Laurent Charlin. Language gans falling short. In _Critiquing and Correcting Trends in Machine Learning: NeurIPS 2018 Workshop_ , 2018. URL http://arxiv.org/abs/1811.02549. 

- Yining Chen, Sorcha Gilroy, Andreas Maletti, Jonathan May, and Kevin Knight. Recurrent neural networks as weighted language recognizers. In _Proceedings of the 2018 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies, Volume 1 (Long Papers)_ , pp. 2261–2271, New Orleans, Louisiana, June 2018. 

- Elizabeth Clark, Yangfeng Ji, and Noah A. Smith. Neural text generation in stories using entity representations as context. In _Proceedings of the 2018 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies, Volume 1 (Long Papers)_ , pp. 2250–2260, New Orleans, Louisiana, June 2018. 

- Yann N Dauphin, Angela Fan, Michael Auli, and David Grangier. Language modeling with gated convolutional networks. In _Proceedings of the 34th International Conference on Machine Learning_ , pp. 933–941, 2017. 

10 

Published as a conference paper at ICLR 2020 

- Angela Fan, Mike Lewis, and Yann Dauphin. Hierarchical neural story generation. In _Proceedings of the 56th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)_ , volume 1, pp. 889–898, 2018. 

- Jessica Ficler and Yoav Goldberg. Controlling linguistic style aspects in neural language generation. In _Proceedings of the Workshop on Stylistic Variation_ , pp. 94–104, 2017. 

- H Paul Grice. Logic and conversation. In P Cole and J L Morgan (eds.), _Speech Acts_ , volume 3 of _Syntax and Semantics_ , pp. 41–58. Academic Press, 1975. 

- Tatsunori B. Hashimoto, Hugh Zhang, and Percy Liang. Unifying human and statistical evaluation for natural language generation. In _Proceedings of the 2019 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies_ , 2019. 

- Ari Holtzman, Jan Buys, Maxwell Forbes, Antoine Bosselut, David Golub, and Yejin Choi. Learning to write with cooperative discriminators. In _Proceedings of the Association for Computational Linguistics_ , 2018. 

- Philipp Koehn and Rebecca Knowles. Six challenges for neural machine translation. In _Proceedings of the First Workshop on Neural Machine Translation_ , pp. 28–39, 2017. 

- Ilya Kulikov, Alexander H Miller, Kyunghyun Cho, and Jason Weston. Importance of search and evaluation strategies in neural dialogue modeling. _International Conference on Natural Language Generation_ , 2019. 

- Jiwei Li, Will Monroe, and Dan Jurafsky. A simple, fast diverse decoding algorithm for neural generation. _arXiv preprint arXiv:1611.08562_ , 2016a. 

- Jiwei Li, Will Monroe, Alan Ritter, Dan Jurafsky, Michel Galley, and Jianfeng Gao. Deep reinforcement learning for dialogue generation. In _Proceedings of the 2016 Conference on Empirical Methods in Natural Language Processing_ , pp. 1192–1202, 2016b. 

- Thang Luong, Hieu Pham, and Christopher D Manning. Effective approaches to attention-based neural machine translation. In _Proceedings of the 2015 Conference on Empirical Methods in Natural Language Processing_ , pp. 1412–1421, 2015. 

- Ramesh Nallapati, Bowen Zhou, Cicero dos Santos, Caglar Gulcehre, and Bing Xiang. Abstractive text summarization using sequence-to-sequence rnns and beyond. In _Proceedings of The 20th SIGNLL Conference on Computational Natural Language Learning_ , pp. 280–290, 2016. 

- Chris Pal, Charles Sutton, and Andrew McCallum. Sparse forward-backward using minimum divergence beams for fast training of conditional random fields. In _2006 IEEE International Conference on Acoustics Speech and Signal Processing Proceedings_ , volume 5, May 2006. 

- Nanyun Peng, Marjan Ghazvininejad, Jonathan May, and Kevin Knight. Towards controllable story generation. In _Proceedings of the First Workshop on Storytelling_ , pp. 43–49, New Orleans, Louisiana, June 2018. doi: 10.18653/v1/W18-1505. 

- Steven T Piantadosi. Zipfs word frequency law in natural language: A critical review and future directions. _Psychonomic bulletin & review_ , 21(5):1112–1130, 2014. 

- Alec Radford, Karthik Narasimhan, Tim Salimans, and Ilya Sutskever. Improving language understanding by generative pre-training, 2018. URL https://s3-us-west-2.amazonaws. com/openai-assets/research-covers/language-unsupervised/ language_understanding_paper.pdf. Unpublished manuscript. 

- Alec Radford, Jeffrey Wu, Rewon Child, David Luan, Dario Amodei, and Ilya Sutskever. Language models are unsupervised multitask learners, February 2019. URL https: //d4mucfpksywv.cloudfront.net/better-language-models/language_ models_are_unsupervised_multitask_learners.pdf. Unpublished manuscript. 

- Stanislau Semeniuta, Aliaksei Severyn, and Sylvain Gelly. On accurate evaluation of gans for language generation. _arXiv preprint arXiv:1806.04936_ , 2018. 

11 

Published as a conference paper at ICLR 2020 

- Tianxiao Shen, Tao Lei, Regina Barzilay, and Tommi Jaakkola. Style transfer from non-parallel text by cross-alignment. In _Advances in neural information processing systems_ , pp. 6830–6841, 2017. 

- Felix Stahlberg and Bill Byrne. On nmt search errors and model errors: Cat got your tongue? In _Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing and the 9th International Joint Conference on Natural Language Processing (EMNLP-IJCNLP)_ , pp. 3347–3353, 2019. 

- Martin Sundermeyer, Ralf Schl¨uter, and Hermann Ney. Lstm neural networks for language modeling. In _Thirteenth annual conference of the international speech communication association_ , 2012. 

- Guy Tevet, Gavriel Habib, Vered Shwartz, and Jonathan Berant. Evaluating text gans as language models. _Proceedings of the 2019 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies, Volume 1 (Long and Short Papers)_ , pp. 2241–2247, 2019. 

- Ashish Vaswani, Noam Shazeer, Niki Parmar, Jakob Uszkoreit, Llion Jones, Aidan N Gomez, Łukasz Kaiser, and Illia Polosukhin. Attention is all you need. In _Advances in Neural Information Processing Systems_ , pp. 5998–6008, 2017. 

- Ashwin K. Vijayakumar, Michael Cogswell, Ramprasaath R. Selvaraju, Qing Sun, Stefan Lee, David Crandall, and Dhruv Batra. Diverse beam search for improved description of complex scenes. In _Thirty-Second AAAI Conference on Artificial Intelligence_ , 2018. 

- Sean Welleck, Ilia Kulikov, Stephen Roller, Emily Dinan, Kyunghyun Cho, and Jason Weston. Neural text generation with unlikelihood training. In _Proceedings of the International Conference on Learning Representations (ICLR)_ , 2020. 

- Sam Wiseman, Stuart Shieber, and Alexander Rush. Challenges in data-to-document generation. In _Proceedings of the 2017 Conference on Empirical Methods in Natural Language Processing_ , pp. 2253–2263, Copenhagen, Denmark, September 2017. 

- Jingjing Xu, Xuancheng Ren, Junyang Lin, and Xu Sun. Diversity-promoting gan: A cross-entropy based generative adversarial network for diversified text generation. In _Proceedings of the 2018 Conference on Empirical Methods in Natural Language Processing_ , pp. 3940–3949, Brussels, Belgium, oct 2018. 

- Lantao Yu, Weinan Zhang, Jun Wang, and Yong Yu. Seqgan: Sequence generative adversarial nets with policy gradient. In _AAAI_ , 2017. 

Yaoming Zhu, Sidi Lu, Lei Zheng, Jiaxian Guo, Weinan Zhang, Jun Wang, and Yong Yu. Texygen: A benchmarking platform for text generation models. _SIGIR_ , 2018. 

12 

Published as a conference paper at ICLR 2020 

A BEAM WIDTH EFFECT 



Figure 10: The total number of trigrams produced by Beam Search with varying beam widths, with gold (human) data for comparison. Note how the average length of generations goes down linearly with beam width, while the number of distinct trigrams stays constant and extremely low in comparison to gold data. 

13 

Published as a conference paper at ICLR 2020 

## B EXAMPLE GENERATIONS 

We include a set of examples for further qualitative comparison. 



WebText 



Beam Search, _b_ =16 



Pure Sampling 



Sampling, _t_ =0.9 



Top- _k_ , _k_ =640 



Top- _k_ , _k_ =40, _t_ =0.7 

#### **Top Customer Questions** 

Q: I have a question about the new "S" series. I have a question about the new \"S\" series A: The new "S" series is a new line of high-performance, high-performance, highperformance, high-performance, high-performance, high-performance, highperformance, high-performance, high-performance, high-performance, highperformance, high-performance, high-performance, high-performance, highperformance, high-performance, high-performance, high-performance, 

When will you start sending this stuff for register until someone else orders? If anyone wants to order, we would like to keep the next batch of binders as being a vaiible sample. It ASKED for the logistics and cost of shipping. I wish for a refund if actions like this are to set us back another beat. Are there any instructions for understanding the CDI CAL 0519-019? If there are, I'd be very keen to find them. 

What's the best way to read this one? The blog post from the authors discusses the differences between how the marketing mix plays out in terms of visibility, trustworthiness, and engagement, among other things. In my experience, this difference isn't necessarily obvious; it's hard to explain to a layperson, but in all honesty it's probably the most important point to consider when reviewing social media. 

8 questions Asked By: Bizzabo - 28th February 2016 Product: Jaybo Comfort: Durability I have a small pad for the calf and on the off chance it all breaks i would like to know that how do you square up the circumference of the pad with something as comfortable as a new t shirts. Thanks. Has the compression system at all moved????? Asked By: Kiran R - 28th February 2016 Product: Jaybo Comfort: Durability 

How can I change the wallpaper for my computer screen? If you have the latest (current version) of your operating system, then you can change the background wallpaper for your screen. How can I change the wallpaper for my computer screen? Open the settings app. Tap on your user name and tap on Settings. Click on the Background. The wallpaper change will apply. How can I change the background wallpaper for my screen? 

Where can I purchase my prototypes and printed books in the USA? Currently we have a sign for purchase available in the guide. Since we are based in the States we will be shipping to you by FedEx. Do you make books in America? We do! We love our folks in the US. We haven't had a chance to make a documentary so we love to share our love for our culture. How does the book publisher pay for the book and art? 

Nucleus, _p_ =0.95 



WebText 

Why are your caustics superior? Purest Grades Available. All US Manufactured. No Asian Imports. Quality Control on all incoming and outgoing shipments. Most suppliers only supply tech grade product. What is difference between Food and Tech Grade Lye? Food grade has a lower parts per million of heavy metal impurities. 80% of our soap makers prefer our food grade product. 

Figure 11: More example generations from an initial tag line. All generations available at https: //github.com/ari-holtzman/degen 

14 

Published as a conference paper at ICLR 2020 



**So what's new in my life? 09/11/18 - Just got back from vacation.** 

WebText 



Just got back from vacation. 09/10/18 - Just got back from vacation. Just got back from vacation. 09/09/18 - Just got back from vacation. Just got back from vacation. 09/08/18 - Just got back from vacation. Just got back from vacation. 

Beam Search, _b_ =16 

01/05/19 - Visited The Subaru Canada Heritage15th Star for my vehicle research. That was a wonderful experience. Thanks again for your knowledge and support. 05/23/19 - I was thrilled to receive my Subaru Legacy character! It fits me perfectly and makes me feel like a kid again! 



Pure Sampling 06/15/19 - Just regained my licence for my different coloured 2016 WRX / STI... 

Just got back from vacation. 



09/07/18 - Happy 9th birthday to me! Happy 9th birthday to me! 

09/01/18 - Sofwidden also! Sofwidden also! 

08/25/18 - Happy birthday to me! Happy birthday to me! 

08/17/18 - Night shift! ☐☐Night shift! ☐☐ 08/17/18 - Lucky me! Lucky me! 

Sampling, _t_ =0.9 



Just got back from vacation. 

09/03/18 - After more than 40 years, I might have an apartment in Virginia Beach. After more than 40 years, I might have an apartment in Virginia Beach. 08/20/18 - Going for a hike at Mount Eerie in Northeast Virginia Spring Going for a hike at Mount Eerie in Northeast Virginia Spring 

Top- _k_ , _k_ =640 

Just got back from vacation. 



09/08/18 - I've gotten really sick. - I've gotten really sick. 09/07/18 - My wife and I are getting married in February. - My wife and I are getting married in February. 

09/06/18 - I'm so excited to go back to college this fall. 

Top- _k_ , _k_ =640, _t_ =0.7 

- I'm so excited to go back to college this fall. 

Just got back from vacation. 

Nucleus, _p_ =0.95 



WebText 

07/12/18 - Happy birthday to Swingu, who is nearly 5 years old. I would like to say hi to him on the road as well as when I ride with him. You cannot go to work without feeling physically sick or psychologically exhausted because you can barely breathe. Even if you ride on rollercoaster even once, it is easy to recover from the physical side of it. 

I just got back from a much needed and really great nine day vacation to my remote Arizona property. It was a really restful and relaxing visit. I got a lot accomplished while I was there, but still found time to just goof off and have fun too. I got to do some astronomy, even though the weather was pretty cloudy most of the time. Here is a 50 minute exposure of M101. It turned out pretty good. 

Figure 12: More example generations from an initial tag line. Note that Pure Sampling and Nucleus Sampling is the only algorithms that can escape the repetition loop, with Nucleus Sampling’s generation far closer in style to the ground truth text. All generations available at https: //github.com/ari-holtzman/degen 

15 

Published as a conference paper at ICLR 2020 



**University of Wisconsin — Madison** 

WebText 



University of Wisconsin — Madison University of Wisconsin — Milwaukee University of Wisconsin — Oshkosh 

Beam Search, _b_ =16 



Pure Sampling 



Sampling, _t_ =0.9 



Top- _k_ , _k_ =640 



Top- _k_ , _k_ =40, _t_ =0.7 

Mental Health 4240 New Florence Rd, Henderson, WI 54711 (262)-335-7453 MentalHealth@uiowa.edu University of Wisconsin Madison (at UW Campus) 

Jonathan Hedberg Department of Comparative and Applied Economics University of California — Berkeley Michael Amante Department of Economics 

Colorado State University Denver Claremont McKenna College Merrimack College New England Institute of Technology UConn School of Medicine Wisconsin School of Engineering University of Wisconsin — Milwaukee University of Wisconsin — Oshkosh University of Wisconsin — Racine University of Wisconsin — Red Wing University of Wisconsin — Stevens Point University of Wisconsin — Stevens Point 

Thomas Jefferson, 1777—1826 Who Is Mike Barnacle? 

Nucleus, _p_ =0.95 



WebText 

Well, at the start, this was clearly a project designed to help people get the gist of classic art in its myriad ways. Now we find ourselves with an interesting set of recordings of 200 BC. Who are these guys? This one, apparently, are the descendants of Greek historian Euclid. He famously analyzed straight lines so we know those are straight. 

In late 1998, a UW-Madison group led by James Thomson was the first to isolate and culture human embryonic stem cells, master undifferentiated cells that arise at the earliest stages of development and are capable of becoming any of the 220 types of cells and tissues in the human body. 

Figure 13: More example generations from an initial tag line. All generations available at https: //github.com/ari-holtzman/degen 

16 

