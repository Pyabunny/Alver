# 从 Sakura AI 升级到 Alver

GitHub 上的同一仓库现为 [Pyabunny/Alver](https://github.com/Pyabunny/Alver)，仓库 ID 仍为 `1170480489`。在线用户沿用[原登录入口](https://ai.firefly520.top/app/login)和[文档域名](https://sakura-ai.pyabunny.com/)。无需重新注册、解绑 GitHub 或重新配对认证器。

## 源码部署

先确认 `origin` 指向原官方项目。使用个人 Fork 的维护者只需更新指向官方仓库的远端，例如 `upstream`。在干净的工作目录中操作。

```bash
git remote -v
git remote set-url origin https://github.com/Pyabunny/Alver.git
git fetch origin
git status --short --branch
```

等相应分支包含更名提交后，在当前跟踪分支执行 `git pull --ff-only` 和 `uv sync --locked`。保留原目录及虚拟环境。用现有进程管理器重启。开发环境可运行 `npm ci --prefix web` 和 `npm run build --prefix web`。根工程元数据名为 `pyabunny-alver`，按源码安装，不要从 PyPI 安装同名第三方软件。旧的官方 `SAKURA_UPDATE_REPO` 值会映射到新仓库，其他 Fork 的配置继续生效。

## Docker 与 Host Updater

1. 在原安装目录备份数据库、持久卷、`config/connection.json`、加密密钥和 `.deploy/deployment.env`。将备份放到仅管理员能访问的位置。记录 Web、sandboxd、runner 的完整镜像引用、版本和本机更新器版本。
2. 在 Linux 上查看现有服务。自定义目录请替换第一行。保留原 Compose 项目名和数据库，切勿为了改名卸载、删卷或重跑初始化。

```bash
cd /opt/sakura-ai
sudo ./start.sh --status
sudo docker compose --project-name sakura-ai --env-file .deploy/deployment.env -f docker/docker-compose.prod.yml ps
```

3. v3.2.6 仍使用 `ghcr.io/sakura520222/sakura-ai` 及原发布附件。新包公开并验证前，保留当前镜像和更新目录。后续稳定版与开发版的 Web 发布目标为 `ghcr.io/pyabunny/alver`，分别使用 `vX.Y.Z` 与 `latest`、`dev-<UTC时间>-vX.Y.Z-<SHA>` 与 `edge`。辅助镜像和 Docker Hub 命名空间保持不变。版本管理器仅在当前部署已固定到受信任的新包 digest 后使用该包的目录。不可只改 Web 镜像，也不可将旧标签指向新内容。
4. 跨包升级前，核对[正式发布](https://github.com/Pyabunny/Alver/releases)的 `update-manifest.json`、`agent-sandbox-manifest.json` 和 `SHA256SUMS`。旧版更新器可能只信任原仓库。待支持 Alver 的启动脚本及更新器正式发布后，按[部署指南](DEPLOYMENT.md)在原目录更新脚本和对应架构的更新器，核验校验和，再在版本管理器确认完整三镜像目标。若目录还没有新包、校验失败或缺少匹配的辅助镜像，停留在当前版本。
5. 核对 `GET /health` 返回的 `status`、`version` 和 `build`，再登录检查「设置 → 关于」、中英文切换及原仓库权限。监控应以 `status` 判定健康，`service` 显示名由 `Sakura AI` 变为 `Alver`。若更新失败，先检查更新器回滚结果，按备份恢复同一批次的部署状态、三个镜像和原脚本。数据库发生变更时配套恢复原备份。

## 保留的旧标识

| 范围 | 保留理由 |
| --- | --- |
| GitHub App `sakura-ai-bot`、账号、作者及 [Android 项目](https://github.com/Sakura520222/Sakura-AI-APP) | 独立身份与权限，仓库改名不会迁移这些资源 |
| `Sakura AI Review`、`Sakura AI - Analysis`、`Sakura AI - Findings`、`sakura-ai:v1:…` | required checks、CI 过滤、历史 Check Run 恢复，展示标题改用 Alver |
| `sakura-ai-…` 评论标记、`sakura-agent` 分支、旧签名、`X-Sakura-*` 请求头 | 避免重复发评，保持任务、签名与去重协议 |
| `SAKURA_*`、`sakura_*`、`.sakura/`、`SAKURA.md`、`sakura_ai`、`SakuraAI` 锁目录 | 配置、数据库、工具接口、项目记忆、进程锁和缓存兼容 |
| `sakura.language`、`sakura.theme`、注册凭证、事件名、旧配置备份格式 | 已安装客户端、偏好与恢复兼容。已保存的自定义发件名、提示词、模板不会被改写 |
| `/opt/sakura-ai`、`/run/sakura-ai*`、`sakura-ai-updater`、`sakura_ai_updater`、`sakura_ai_sandboxer` | 既有服务单元、CLI、包导入、卷和 socket 不变 |
| `com.sakura-ai.*`、`ghcr.io/pyabunny/sakura-ai`、旧 WebUI ZIP 和更新器文件名 | 接受过渡期清单，保留 OCI 标签、解析器、发布下载与缓存契约 |
| 历史迁移指南、研发记录、旧截图、测试快照 | 记录当时版本，保留原文。旧版[更名记录](RENAME_MIGRATION_GUIDE.md)中的命令不适用于这次升级 |

域名、GitHub App 安装、组织包权限和公开可见性、外部 webhook 接收端、独立客户端及第三方分发渠道由各自维护者管理。切换前单独核验访问权限和更新能力。

## English summary

Existing users keep their accounts, login URL, app installation and data. Update the official Git remote as shown above. Keep fork remotes and custom settings. After the rename reaches your branch, fast-forward and run `uv sync --locked` from source. No PyPI installation is required.

Back up the database, volumes, keys, deployment state and pinned image identities together. Keep the v3.2.6 package until a verified Alver release and compatible Host Updater are available. Verify both manifests and checksums, then confirm the complete three-image update. Check `/health`, the About page and access to existing repositories. Restore the previous complete deployment if verification fails. Check names, webhook headers, markers, storage keys, service names, installation paths and updater asset names remain compatible.
