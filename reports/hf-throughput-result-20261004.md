# HF 双精度吞吐探针结果

## 结果

完整真实 prompt 为 19,178 tokens，两种精度各冷/热两次请求全部完成，脚本退出码 0。
上下文容量 65,536、生成 256 tokens、batch1，实际 seed 均为 499733964。
模型、任务、解码与软件环境相同；BF16/INT8 使用独立进程，BF16 先执行。

| 精度/请求 | 首 token 秒 | 请求总秒 | 首 token 后 tok/s | peak allocated GiB |
|---|---:|---:|---:|---:|
| BF16 冷 | 41.170 | 51.925 | 23.712 | 20.653 |
| BF16 热 | 3.668 | 13.703 | 25.411 | 20.654 |
| INT8 冷 | 4.295 | 38.195 | 7.522 | 14.195 |
| INT8 热 | 3.466 | 37.584 | 7.474 | 14.196 |

热请求解码 BF16 约为 INT8 的 3.40 倍。BF16 冷请求有明显首次额外耗时，不能将全部
归因于 prefill：编译、初始化等成本未单独剖析，且两进程共享已有环境缓存。
热请求不表示跨请求 KV 前缀缓存命中；这里仅指同进程第二次生成。

## 实际运行路径

生成包装为 `unsloth.models.vision.unsloth_base_fast_generate`。
24 个线性注意力模块均绑定 FLA 的 chunk 与 fused recurrent gated delta rule；
causal_conv1d_fn 缺失，update 绑定 Transformers 的 torch 实现。
函数来源是运行态绑定证据，不是 profiler 的内核命中计数。未安装 causal-conv1d、
未升级 Torch/Transformers/Unsloth，也没有通过改环境版本伪装编译兼容性。

## 下一步

选择 BF16 执行基座/B1/B10 的同精度四题双 seed 方向筛选，保留完整 12,288 completion。
短探针尚未覆盖长生成与 adapter 峰值，不声明 24 次一定无 OOM 或稳定在相同吞吐。
矩阵每组四题设 45 分钟成本时限，终态后同步原文、评分与关机。
所有 BF16 证据单独报告，不与旧 INT8/Q8 分数相减，不声明文学质量已改善。

## 原始证据

`artifacts/measurement-review-20261004/hf-matched/hf-throughput-evidence-20261004.tar.gz`
已核对远端与本地 SHA256 一致：
`8a303d06571261bd419824a084e48e56fb42dd3e7be5b423cdc9ab5d9ac88409`。
解压目录包含 throughput.json、两种精度 runtime、环境、逐题响应、耗时与完整日志。
