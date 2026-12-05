# B1 公开 dev 补集操作单

## 开机前已准备

- 只补四题 × 基座/B1 × 两 seeds，共 16 次；旧四题不再生成，不跑 B10。
- 输入：`artifacts/public-dev-continuation-20261006/package/tasks.jsonl` 与 manifest。
- 脚本：`autodl/run_public_dev_remaining.sh`。环境/精度/解码沿用 10-04 BF16 实测。
- 开机包：`artifacts/public-dev-continuation-20261006/public-dev-code-20261006.tar.gz`，
  不含权重、训练数据和 blind；包 SHA256 见同目录 `package-checksums.md`。
- 不训练、不转换、不下载、不装依赖、不删除旧产物、不扩盘。

研究问题和分支见 `reports/b1-title-audit-and-public-regression-20261006.md`。
旧格式失败意味着原 B1 本轮不能达到完整 ARC 4/4；本轮用于回归覆盖，不借补集过门。

## 开机后立即执行

先用用户本次提供的端口公钥登录；限时确认 GPU 空闲、没有已有受管进程、旧任务终态、
数据盘能容纳日志小包。新包很小，不要求 merge 的 75GB 空闲。已有任务则续接，不重复启动。
模型、B1 adapter 都复用原目录；输入缺失、哈希或版本漂移直接失败，不临时升级镜像。

本地 SCP 上传包到 `/root/`，先核对远本包哈希，再创建新的
`/root/sparkpen-public-dev-code-20261006` 解压；目录已存在时检查身份和任务，不覆盖。

```bash
export SPARKPEN_REPO=/root/sparkpen-public-dev-code-20261006
export SPARKPEN_OUTPUT=/root/autodl-tmp/unsloth/outputs/public-dev-remaining-20261006
nohup bash "$SPARKPEN_REPO/autodl/run_public_dev_remaining.sh" \
  > /root/public-dev-remaining-20261006.driver.log 2>&1 < /dev/null &
task_pid=$!
bash "$SPARKPEN_REPO/autodl/wait_process_terminal.sh" "$task_pid" "$SPARKPEN_OUTPUT/terminal.exit"
```

保持工具会话阻塞，脚本内部每 5 秒静默检查，不委派子 Agent，不聊天轮询。
SSH 断开时先查真实 PID 与 terminal.exit，再续接等待；不启动第二份任务。
格式/长度失败是结果，不能提前终止余题；非零退出或缺终态保留 stderr 与部分响应。

## 终态、同步与关机

同步整个新输出目录和 driver.log：包含四组原文、run_config、environment、eval_report、
runtime、日志和 terminal.exit。压缩包远本 SHA256 相同、文件可读且行数符合实际终态后，
按已有授权执行 `shutdown -h now`；不把付费机器留着等文学审阅。
非零终态同样同步失败证据再关机，不自动重训或延长时限。平台计费状态由控制台最终确认。

本地解压到 `artifacts/public-dev-continuation-20261006/result/` 后合并：

```powershell
& D:/APP/conda/envs/unsloth/python.exe benchmark/independent_eval/continue_public_dev.py `
  --new-root artifacts/public-dev-continuation-20261006/result `
  --output artifacts/public-dev-continuation-20261006/assembled

foreach ($repeatSeed in @(3407, 3408)) {
  & D:/APP/conda/envs/unsloth/python.exe benchmark/independent_eval/offline_compare.py `
    --tasks benchmark/tasks/independent_eval_v1/dev.jsonl `
    --baseline "artifacts/public-dev-continuation-20261006/assembled/baseline/seed-$repeatSeed.jsonl" `
    --sft "artifacts/public-dev-continuation-20261006/assembled/b1/seed-$repeatSeed.jsonl" `
    --output "artifacts/public-dev-continuation-20261006/comparison/seed-$repeatSeed"
  if ($LASTEXITCODE -ne 0) { throw '离线评分失败，停止发布结论' }
}
```

合并器先校验原 dev/旧子集哈希、新旧配置和环境、逐题实际 seed、消息、模板、解码与
模型路径，拒绝缺行/重复/请求错误，按冻结 dev 顺序合并；不截短、不补标题、不删质量失败。
原始文件保留不动；组装产物在独立目录，不能覆盖已有组装结果。
分别报告每 seed 的八题结果，以及四项目长短响应、正文重复和文学抽样。
两个 seed 的重复不能当作八个独立项目，不为本轮补统计显著性主张。
