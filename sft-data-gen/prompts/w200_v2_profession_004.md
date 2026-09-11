# W200 v2 项目试批：闭馆之后

使用 `literary-author-v2.md` 作为新创作的固定作者入口。你是文学执行器，不是评审员和装配器。

## 输入来源

- 项目种子目录：`workspace/seeds/w200_v2_profession_004/`
- 委任清单：`workspace/manifests/w200_v2_profession_004.jsonl`
- 固定作者入口：`literary-author-v2.md`
- 真实格式和上下文说明：`agents.md`、`production-guide.md`
- ARC 格式范例：`ARC_AI_Format.arc`

## 任务

为委任清单中的 4 个独立 story_unit 各生成一个原稿。每个文件只写对应的一个 ARC 场景单元，使用委任中的文件名和目标；四个目标是 1800、2600、3600、1600 个可见正文字符，其中字符数是软目标，不要注水或机械截断。项目没有可用的前文正文，也没有 StoryMemory；不要伪造前文、状态文件或质量工单。

请自主决定具体叙事实现、语言、节奏和细节。职业细节只服务于现场任务和人物关系，不要把工作常识写成考题。遵守真实 ARC 格式、角色标签和单元边界。不要读取 `workspace/oracles/`、`workspace/reviews/`、`workspace/candidates/`、`workspace/assembled/`、`workspace/revisions/`、`workspace/accepted/` 中的任何文件，也不要查看旧 P2/R2 原稿、旧评审、分数或返修材料。评测答案和机器审计字段不属于作者输入。不要把当前批次、版本、审核、返修过程写入正文或 `<conception>`。

## 写入边界

运行器会在本轮消息末尾提供唯一可写的候选绝对目录；请用 `run_command` 通过该绝对路径写入文件，不要调用仅支持 artifact 目录的 `write_to_file`。下面的 `workspace/candidates/...` 只是逻辑目录标识，不要据此猜测其他路径。

只允许写入运行器提供的候选绝对目录，且只创建委任中对应的 4 个 `.arc` 文件。不要修改输入文件或任何项目协议，不要写 JSONL，不要填写 `actual`、`validators`、`judge_votes`、保存回执或 `provenance`。完成后只报告文件路径与客观障碍。
