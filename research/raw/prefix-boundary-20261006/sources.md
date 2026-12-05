# 2026-10-06 推理边界核验来源

检索日期：2026-10-06。以下是原始链接与必要摘录的释义，不是新文学能力基准。

## 1. Qwopus 原作者模板与模型卡

- [chat_template.jinja](https://huggingface.co/Jackrong/Qwopus3.5-9B-v3/blob/main/chat_template.jinja)
- [模型卡](https://huggingface.co/Jackrong/Qwopus3.5-9B-v3)
- 查到的模板在 `add_generation_prompt` 时固定输出 assistant 角色标记和打开的
  `<think>`；最后一条无推理 assistant 成品则渲染为空思考块后接正文。
- 作者把模型定位为推理增强蒸馏模型，声明训练了过程推理；其自报代码/知识测试
  不证明关闭思考后的文学效果，也不证明 SparkPen 的故障机制。
- 证据等级：一手实现/作者声明。实验以本地被冻结模板和实际 token 指纹为准，
  不用网页 `main` 代替本地 checkpoint 身份。

## 2. 官方 Qwen3.5-9B 模型卡

- [Instruct / Non-Thinking Mode](https://huggingface.co/Qwen/Qwen3.5-9B#instruct-or-non-thinking-mode)
- 官方介绍通过 API 的 `chat_template_kwargs.enable_thinking=False` 请求非思考模式，
  不支持把 `/nothink` 当作通用软切换。
- 证据等级：上游官方文档。此开关依赖实际模板实现；Qwopus 本地模板忽略该字段，
  不能据此宣称原作者正式支持该模式。

## 3. 可复核的本地证据

- `sft-data-gen/final_only_labels.py`：空思考块不计入监督，只监督 conception、正文、EOS。
- 本地模板末尾无思考开关分支；对全部八题，传入开关前后渲染全文相等。
- 全部32条训练的首个监督 token 之前的 ID 与显式空思考预填逐项相等。
- 全部八题的原模板输入 token/template 摘要与既有云端 B1 原文记录一致。
- 机器审计：`artifacts/prefix-boundary-20261006/package-ready/manifest.json`。

本地审计确认的是条件前缀差异，不是因果根因。还缺实际生成与内容回归，不能写成
“关闭思考解决了复读”或“训练错了”。
