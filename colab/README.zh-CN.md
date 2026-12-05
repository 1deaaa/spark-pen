# SparkPen Google Colab 一键部署与自动关机手册

> 替代 AutoDL 的轻量持久化方案：依赖 **Google Drive 缓存** + **官方 `colab-mcp`** + **`runtime.unassign()` 自动释放 GPU**。

## 为什么不需要往 Colab 塞 SSH 公钥？

1. **官方 `colab-mcp` 已替代 SSH 隧道**：本机 Antigravity 通过 `colab-mcp` 直接与浏览器里的 Colab 会话双向通信（写 Cell、执行命令、读输出），不需要像旧教程那样用 ngrok / cloudflared 搭脆弱的 SSH 反向隧道，也避免触碰 Colab 对第三方代理/SSH 隧道的服务条款限制。
2. **环境与缓存持久化靠 Google Drive**：每次新开机都是干净容器，但只要把 `HF_HOME`、`UV_CACHE_DIR`、数据包和输出全挂在 `/content/drive/MyDrive/sparkpen-colab`，`setup_env.sh` 跑一次只需约 1–2 分钟（无需重复下载 18GB 模型权重）。

## 首次准备（只需做一次，约 2 分钟）

1. 在你的 Google Drive 根目录新建文件夹：`MyDrive/sparkpen-colab/`（以及子目录 `bundles/`）。
2. 把本仓库这两个文件上传到 `MyDrive/sparkpen-colab/`：
   - `colab/setup_env.sh`
   - `colab/sparkpen_colab_runner.ipynb`
3. 把本机已核验的最小上传包（仅 1.57 MiB，**不要上传 18GB 9B 权重**，Colab 直接从 Hugging Face 拉到 Drive 缓存更快）上传到 `MyDrive/sparkpen-colab/bundles/`：
   - `artifacts/context-creation-20261018/sparkpen-csft56-upload-20261018.tar.gz`
4. 在 Antigravity 右上角 `...` → **MCP Servers** 刷新（或新开会话），确认 `colab-mcp` 已加载。

## 以后每次使用的标准流程

1. Chrome 登录你的 Google AI Pro 账号（关掉旧的已断开 Colab 标签页）。
2. 告诉主 Agent 要在 Colab 跑什么任务；主 Agent 调用 `colab-mcp` 的 `open_colab_browser_connection`。
3. 浏览器弹出 Colab 后点一下 **Connect**，按需选卡：
   - 9B 调试/轻训：**L4 (24GB)** 或 **A100 40GB**；
   - 27B Dense / Qwen4-35B-A3B：**A100 80GB (High Memory)**。
4. 主 Agent 自动运行 `setup_env.sh` 与任务；脚本外层自带 `try ... finally`，产出校验同步到 Google Drive 后**自动执行 `runtime.unassign()` 关机停计费**。
