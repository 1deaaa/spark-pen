# AGY工具schema异常：来源与恢复边界

检索日期：2026-10-18。用途：外部CLI的工程恢复，不是文学训练方法或效果证据。

- 官方headless文档：https://antigravity.google/docs/cli/headless
- 权限文档入口：https://antigravity.google/docs/cli/permissions
- 本地事实：AGY 1.4.2的`--help`没有列出按本次调用删除内置工具schema的开关。本次
  外部检索与页面打开未返回可核对正文；以上是既有手册记录的官方入口，不能列为本次
  已核读证据。恢复依据是本机help、真实NDJSON和同模型其他成功会话，未验证官方修复
  方案，也不据此断言产品不存在其他设置。
- 原始错误：`INVALID_ARGUMENT`，`parameters.properties[action].enum[3]: cannot be empty`。
  发生于开始创作前；同模型其他独立会话成功。失败目录没有正文，原始NDJSON保留在
  `.tmp/antigravity/20261018-200538438-51736-b145e044/`。
- 恢复决定：只对这个精确错误、且物理目录尚无文件的调用，用新唯一目录重试一次。
  保留失败目录与日志；重启队列也不重置重试次数。成功稿、未知错误、有部分正文或二次
  失败均不适用，不改模型、权限与文学提示词，不把恢复成功称作根因修复。
