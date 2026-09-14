# AutoDL 实例开关机 API 调查

> 核验日期：2026-09-14  
> 目的：判断 SparkPen 能否由 Agent 稳定、合规地自主启动普通 AutoDL 实例。

## 结论

AutoDL 的公开稳定生命周期 API 当前只面向“容器实例 Pro”。现有普通容器实例虽然
可以调用网页控制台使用的内部接口，但该接口未进入公开 API 文档，可能随前端改版
变化，也没有长期兼容承诺。SparkPen 不应把它接入无人值守训练主链路。

当前普通实例继续由用户在网页控制台开机；若未来确需稳定的自动开机、关机、状态
查询和费用保护，应先备份环境和数据，再新建 Pro 实例并使用 Developer Token。
不能把普通实例 UUID 直接传给 Pro API，也不能假设普通实例可原地升级为 Pro。

## 官方公开能力

AutoDL [公共 API 文档](https://www.autodl.com/docs/common_api/) 当前列出余额、镜像、
专用 NFS 等接口，没有普通实例的 list/status/power_on/power_off。

[容器实例 Pro API](https://www.autodl.com/docs/instance_pro_api/) 提供：

- `/api/v1/dev/instance/pro/list`
- `/api/v1/dev/instance/pro/status`
- `/api/v1/dev/instance/pro/power_on`
- `/api/v1/dev/instance/pro/power_off`
- `/api/v1/dev/instance/pro/release`

Pro API 使用 `pro-...` 实例 ID 和 Developer Token；开机请求的 `payload` 为 `gpu`，
官方文档明确写明暂不支持 API 无卡开机。创建接口目前默认按量计费。

## 普通实例网页内部接口

2026-09-14 检查 AutoDL 生产前端资源
[instance.4daa8be5.js](https://www.autodl.com/assets/instance.4daa8be5.js)，其中可见：

```text
start: "api/v1/instance/power_on"
stop: "api/v1/instance/power_off"
findAll: "api/v1/instance"
```

社区项目 [Hockwang/autodl-remote](https://github.com/Hockwang/autodl-remote) 的
`autodl.py` 也使用下列网页接口：

```text
POST https://www.autodl.com/api/v1/instance/power_on
{"instance_uuid": "...", "payload": "gpu" 或 "non_gpu"}
```

该证据只能说明接口目前存在，不能把它提升为官方稳定 API。它依赖网页登录 JWT，
端点、请求体、鉴权和风控均可能变化。AutoDL
[服务协议](https://www.autodl.com/docs/agreements/) 对未经授权的接取方式及账号凭据
责任也给出了风险边界，因此本项目不自动调用该内部接口。

## 迁移与安全边界

- 弹性部署不是普通持久实例的替代品；官方
  [弹性部署文档](https://www.autodl.com/docs/elastic_deploy/) 说明停止后不能重新开机。
- 本地数据盘不应视为可靠备份，迁移或释放实例前按
  [实例数据说明](https://www.autodl.com/docs/instance_data/) 备份重要产物。
- Developer Token 与网页登录 JWT 是两套凭据；均不得写入 Git、研究日志、命令行
  参数或 Agent 对话。
- 本机凭据优先存 Windows Credential Manager/SecretManagement，CI 使用平台 Secret，
  运行时再注入 `AUTODL_TOKEN`；日志必须脱敏。

## 对 SparkPen 的执行规则

1. 当前普通实例：用户网页开机，Agent 可在 SSH 可达后执行已冻结 runner，并在完成后
   通过 SSH 关机；计费停止仍由控制台确认。
2. 不逆向保存网页登录 JWT，不把网页内部接口写入自动训练脚本。
3. 需要真正无人值守开机时：迁移到 Pro，先在独立小任务验证 list/status/power_on/
   power_off 与费用保护，再纳入正式工作流。
4. 未完成 Pro 迁移前，文档只能写“SSH 后可自动执行/关机”，不能写“Agent 可自主
   开机”。
