# Alver 仓库协作指南

[English](AGENTS_EN.md) · [文档目录](docs/README.md) · [贡献指南](CONTRIBUTING.md)

本文件适用于整个 [Pyabunny/Alver](https://github.com/Pyabunny/Alver) 仓库。中文和英文版维护相同规则。`CLAUDE.md`、`CLAUDE_EN.md` 只引用对应语言的指南。修改规则时同步两版，避免在工具入口另写一套。

## 1. 开始工作

- 默认用中文沟通。先读任务范围、适用目录的规则、`git status --short --branch` 和相关差异。保护用户的暂存、未暂存、未跟踪文件及其他工作区。小改动直接完成，不重复派工或审查。
- 根目录已有 `.codegraph/` 时，查找实现、调用关系和影响范围先用 `codegraph_explore` 或 `codegraph explore "符号或问题"`。没有索引时跳过，不自行建立。字面量、文档、配置和索引遗漏可用 `rg`、`git grep` 或直接阅读。
- 先确认当前分支真实代码和测试，再决定改动。产品名为 Alver。涉及旧名称时先看[更名与升级](docs/alver-migration.md)，保留外部账号、App slug、历史产物、用户配置、存储和协议身份。
- 不硬编码凭据，不提交 `config/connection.json`、`config/.setup-token`、`.deploy/deployment.env`、日志、缓存或本地数据库。测试使用隔离数据和模拟外部服务。

## 2. 开发环境与验证

使用 Python 3.14+。支持 Windows 11 x86_64 原生 PowerShell、glibc ≥ 2.28 的 Linux x86_64/arm64 和 Apple Silicon macOS 14+。不支持 musl/Alpine。正常启动使用预构建 WebUI，只有前端开发和文档构建需要 Node.js。

```bash
uv sync --locked
uv run python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
uv run python scripts/dev_bootstrap.py
uv run python -m pytest -q
uv run python -m pytest tests/test_main.py -q
uv run python -m pytest updater/tests -q
uv run python -m pytest sandboxer/tests -q
uv run ruff check .
uv run python run_ruff.py --check
git diff --check
```

```bash
npm ci --prefix web
uv run python -m scripts.sync_webui_translations --check
npm run lint --prefix web
npm test --prefix web
npm run build --prefix web
npm run e2e --prefix web
npm ci --prefix docs
npm run dev --prefix docs
npm run build --prefix docs
docker compose -f docker/docker-compose.yml up --build
```

`uv sync --locked` 创建 `.venv` 并以 editable 方式安装更新器。经典 pip 路径使用 `python -m pip install -r requirements-dev.txt`，随后用同一解释器运行测试。`requirements.txt` 是 pip 与 Docker 的运行依赖来源，与 `pyproject.toml` 逐项同步。开发依赖组对齐 `requirements-dev.txt`，变更后更新 `uv.lock` 并运行 `tests/test_uv_pyproject.py`。`run_ruff.py` 不带 `--check` 会改文件。

按改动范围运行相关测试及完整回归。根目录测试用 pytest、pytest-asyncio，文件名 `test_*.py`。模拟 MySQL、Redis、GitHub、AI 和 ChromaDB。不得通过跳过可移植测试解决平台问题。仅 POSIX 脚本、Linux 隔离、systemd、链接权限等按真实前提判断。CI 不设覆盖率门槛。

## 3. 请求路径与代码约定

| 修改位置 | 应核对的行为 |
| --- | --- |
| `backend/main.py`、`backend/core/` | FastAPI 生命周期、启动配置、鉴权、健康检查和中间件。后台任务经 `create_registered_background_task` 注册，接受数据库重置监督器的准入与停机管理 |
| `backend/api/webhook.py`、`backend/workers/review_worker.py` | GitHub 事件、PR 分析、AI 审查、评论与 Check Run。重复、乱序和取消不能导致重复发布 |
| `backend/api/v1/`、`backend/services/`、`backend/models/` | 路由只负责输入、权限和响应。业务规则在服务层，SQLAlchemy 异步会话负责持久化。迁移需可重入并保留旧数据 |
| `backend/webui/`、`web/` | React + TypeScript 是唯一页面渲染器。后端保留 SPA 入口、旧链接重定向、协议回调、鉴权和 SSE 辅助逻辑 |
| `updater/`、`sandboxer/`、`docker/`、`start.sh` | 独立宿主更新器、沙箱服务、部署模板和管理脚本。两个 Python 子包都有独立的 `src/` 和 `tests/` |

使用四空格、英文标识符，注释可用中文或双语。遵循 `ruff.toml` 的 `py314` 设置。异步路径不执行阻塞 I/O，传播取消，明确重试、回滚和失败状态。通过 `backend/core/time_service.py` 获取时间，模型使用 `backend/models/time_types.py` 的时区感知类型，禁止直接调用 `datetime.now()` 或写入无时区时间。保留 Windows 原生句柄、跨进程排他锁、安全读取和路径准入检查。

## 4. 配置、界面与文档

- `Settings` 提供代码默认值。`app_config` 中的运行值优先，`strategy.*` 和 `label.*` 按默认结构深度合并，兼容已移除的键。保留 false、零和显式空值。模型能力、上下文和输出限制、流式用量、地址与超时取自元数据和提供方配置。提供方差异留在适配层。
- 设置页位于 `/app/settings/{category}`，接口为 `/api/v1/config-center`。`config_metadata.py` 定义描述符和不可变默认值，`config_center_service.py`、`config_store.py` 负责校验、单字段重置和持久修订，`config_runtime.py` 跨进程应用已提交变更。旧配置链接保留跳转。`setup_service.py` 导入备份时不得覆盖部署连接串、Redis 地址和新增的部署专用字段。
- 前端代码见 `web/src/`，设置模块见 `features/settings/`。可见文案同步 `backend/webui/translations/zh-CN.yaml` 与 `en.yaml`，用 `uv run python -m scripts.sync_webui_translations --write` 生成目录，再用 `--check` 验证。改 API 后运行 `uv run python -m scripts.export_webui_schema` 与 `npm run api:types --prefix web`。核对权限、双语、窄屏、空状态、错误路径和已保存链接。
- `docs/README.md` 是 GitHub 与 VitePress 共用目录。维护 `docs/.vitepress/config.mjs` 的导航、排除项及站点链接。`docs/superpowers/` 不公开构建。仓库根文件用完整 GitHub URL。参考 [文档维护](docs/DOCS_MAINTENANCE.md)。面向用户的变化同步 `README.md` 和 `README_EN.md`。

## 5. 通知

修改前阅读 [统一通知中心](docs/NOTIFICATION_CENTER.md)，契约变化同步该文档。

1. 业务统一经 `notification_events.emit_event` 或 `notification_business.emit_task_event`，由 `notification_dispatch.py` 和 `notification_service.py` 的 Provider 注册表发送。复用现有端点、投递、设置和公告表。Telegram Bot 只负责私聊绑定。禁止 Worker 直发、并行发送管线或新认证体系。
2. 关键状态与事件在同一数据库事务写入。事件函数不提交、不外调。ORM outbox 之外的批量 SQL 只为实际转换的行显式发事件，保留条件更新、取消快照和锁。失败回滚，用新会话有限重试，最终抛错。导入和迁移不补发历史事件。网关过期原子写入 `payment.failed`，主动取消单独处理。锁定并刷新竞争订单。Agent 重试配额和任务锁保持到队列提交。
3. 以事件类型、资源、受众和持久业务轮次建唯一约束。同轮回调复用原快照。新轮即使首轮迭代前失败也应通知。锁内推进 Agent 和扫描的 `execution_round`，保留恢复计数、迭代计数与旧零轮键。不得按回调时间、进程标记或随机 ID 去重。
4. 用户与端点扇出原子且唯一。使用 SQL 认领、有限租约、令牌校验、持久尝试次数、重启恢复和共享预算，MySQL 保留微秒精度。失败只重试对应端点。外部确认丢失仍可能重复。禁用、解绑或明确拒绝为终态，资格查询故障持久记录重试时间。区分暂时错误、限流、凭据、配置、安全与重试耗尽。Webhook 的 Retry-After 只影响该目标。保留后台异常和取消。
5. 扇出、读取历史、外发和重试均按当前角色、状态、资源范围、端点所有权、验证状态和偏好校验。PR/Issue 按作者、所有者或管理员，扫描限管理员，Agent 限 `started_by` 或管理员，组织仓库同样适用。两种数据库及所有入口统一忽略 GitHub 用户名大小写。订阅不授予权限，收件人为空不得广播。使用内部用户 ID，禁止换地址或换渠道兜底。
6. 新事件默认站内，外发需匹配订阅。安全、配额、付款和退款事件即使漏标也禁止 Webhook、共享或未验证目标。保持解绑时角色及旧公告路由、已读与发布语义。分页前用 SQL 排除委托公告。详情链接必须有效且有权限。配额耗尽告警失败仍保留拒绝结果与孤儿任务清理，回滚前保存原因与安全 ID。主数据库故障不可伪装成拒绝。MFA 的 SQL 告警失败不能撤销 Redis 锁定。记录跨存储降级边界。
7. Webhook 创建、验证、测试和发送共用授权及网络策略。只允许公网 HTTPS 443，禁止 URL 凭据、查询和片段。校验全部 DNS 结果，固定获准地址并验证 TLS 主机名，拒绝私网、回环、链路本地、保留和过渡地址。保留管理员白名单，禁用环境代理和重定向，限制 DNS、连接、读取和响应。签名使用原始请求体、时间戳 HMAC 与稳定事件 ID。替换密钥使验证失效。
8. 所有权挑战期间不持有数据库锁。结果须匹配所有者、地址、启用状态、配置代次和加密凭据。邮箱验证码原子消费并限制尝试与有效期。重新启用、禁用或替换凭据推进代次，导入不回退并清除挑战。备份中正整数代次独立于 Provider 版本。修改后验证导出、恢复和再导出。导入 Webhook 需重新验证。只存最小摘要和业务元数据，凭据用现有密钥服务，禁止明文、私密发现和原始响应。
9. 迁移在 MySQL/PostgreSQL 上增量且幂等，保留 ID、投递结果与尝试、发布快照、已读、配置及绑定。复用 `tests/test_notification_*`，事务、认领或表结构改动按 `notification-databases.yml` 在两种隔离数据库跑 `test_notification_live_db_646.py`。区分模拟接收器与真实投递，禁止发给生产收件人。

## 6. 价格与计费

- 1 Credit 等于 1,000,000 个整数微单位。余额、预留和流水用整数。价格、汇率与成本用独立精度上下文的 `Decimal`，拒绝浮点、负数、非有限值和歧义单位。Token 按百万计，请求、文档和搜索按实际用量计。先累计未舍入成本，再向上取整并只结算新增差额。比例退款用累计整数计算保留余数。
- `billing_service.py` 只追加按 `account_id + provider_id + model_id + call_kind` 区分的价格版本。按账号解析提供方，不跨账号或回退到通用价格。无账号价格只供明确未绑定的辅助或历史调用。MySQL 身份字段精确 NO PAD 比较，迁移保留不可变行、索引和默认值。
- `billing_price_identity.py` 将 `chat_stream` 定价归入 `chat`，实际调用、原始 Usage 与快照保留调用类型和旧锁价。压缩、嵌入和重排各自计价。发送前冻结价格、用量语义、币种、汇率、加价和兑换参数。入口事务锁定付费人、来源、操作与策略，扫描同时冻结归属。不可依赖客户端、Webhook 或后续角色和开关推定历史归属。
- 使用实际回退账号、模型和提供方的 Usage，保留缓存与推理差异。`stream_usage` 控制流式计量。缺失不等于零，禁止使用 `TokenTracker` 估算扣费。缺价、未知币种或证据矛盾进入 `pending_pricing` 或 `pending_reconciliation`。嵌入整批提取、重排结果校验在计量完成前执行。失败保留真实用量和冻结的失败策略，支持合法非严格部分排名。个人、全局和本地日趋势均验证选定的对账链接、路由身份和审计事件后才排除旧观察。
- 启用前检查所有计费路由及回退。`payment_enabled` 只控制销售入口，钱包、历史和后台定价独立可用。账本、购买快照、权益、预留、欠款与对账审计追加保存，保留订单、钱包、操作锁顺序。MySQL 可重复读并发冲突后用当前锁读。兑换先查历史成功订单，只补重放链接。唯一冲突用保存点回滚失败订单、兑换与占位，返回胜出订单，保留调用事务，其他完整性错误继续抛出。
- 退款按原生 ID、提供方、来源、订单、金额及币种核实。Stripe 获得支付引用后重放早到退款，提交后处理忙碌回执。Stripe/Paddle 已核验终态取代非终态，保留原证据与 `superseded` 审计。未知结果禁止自动二次退款。成功金额必须是匹配意图的整数最小货币单位。歧义或不匹配保留冻结与复核，查明前禁止驳回。
- 部分现金退款需比例策略和纯 Credits 快照。创建意图或冻结前拒绝网关无法表示的金额。全部原生退款经核实可按默认策略撤销完整权益。全额退款从同套餐剩余权益重算摘要，移除周期只按购买时长重排等待期，保留生效期、快照与剩余权益并记审计。低余额使用同事务敏感事件 `billing.low_balance`，保留历史已读。
- Cookie 请求重放支付事件使用共享 CSRF，Bearer 非空判定与鉴权一致。调整审计只随新交易插入。平台自付也须可观测。使用模拟网关、隔离价格验证并发、重放、舍入、失败和退款。同步 [计费文档](docs/billing-2.md)、验收证据和双语说明，禁止改生产价格或联系真实支付服务。

## 7. 日志、凭据与观测

- 应用日志用 Loguru，`backend/core/logging_bridge.py` 统一启动、标准库拦截、控制台与文件输出、过滤、脱敏和留存。保留标准记录的模块、文件、函数、行号、时间戳以及队列和 `stacklevel` 来源。不得私设 sink、打印凭据或原始 traceback。两个输出按缓存 Settings 动态过滤，生产默认 INFO，未配置的开发环境默认 DEBUG。避免逐条读取配置、访问外部服务或重复扫描。`logging_bridge`、`log_context` 和 `log_sanitizer` 只随进程重启加载。
- Loguru 的异常处理器中用 `logger.exception` 或 `logger.opt(exception=True).error`，记录指定异常用 `logger.opt(exception=exc)`。`exc_info=True` 仅用于标准 logging。保留级别、异常身份、类型、参数、因果链、上下文、备注和异常组。输出关闭 `diagnose` 与 `backtrace`，仍保留可用堆栈。
- `log_sanitizer.py` 在格式化、排队、输出和入库前清理消息、字段、补丁、头、OAuth、URL、查询和异常。用 `sensitive_log_scope` 覆盖真实凭据、重试、回退和流清理。异常逸出时先将继承与本次脱敏知识传给因果链、组与叶节点，再重置 ContextVar。禁止输出 `_log_redaction_secrets` 或异常字典。复制或截断前用 `sanitize_exception_text`，其他数据用 `sanitize_text` 或 `sanitize`。保留安全计数、状态码、端点和诊断信息。
- 用 `log_context.py` 的 `log_context`、`task_logging`、`traced_operation`、`invocation_log_fields`、`update_log_context` 关联请求、会话、任务、调用、工作单元、线程、尝试、逻辑调用、工具和 Worker。请求 ID 本地生成。新任务清除无关上下文，克隆至报告和失败路径全程绑定真实身份。SDK 前绑定已观测尝试，禁止虚构 ID。计费保留操作 ID、功能、付费方、订单和审计状态，flush 后不得声称已提交。禁止记录兑换码、提示词、支付原文和完整价格快照。
- 上下文复制后更新，在同任务的 `finally` 恢复。线程传递上下文或快照，异步生成器 yield 前还原消费者上下文，`aclose()` 使用自身关联与脱敏范围并保留清理错误。保持 JSON Lines 的 `text`、`record` 及结构化 ID。Activity 日志只允许授权会话查询有界的本地日志，禁缓存和任意文件读取。应用日志轮转 50 MB、10 天、历史上限 500 MiB，活动文件不删。Compose、sandboxd 和 runner 使用 `json-file` 的 `50m` × 3，调整后重建容器。
- Setup Token 只在生效连接配置旁私密交接。POSIX 为 `0600`，Windows 校验 ACL 能力，使用当前用户受保护 DACL 和不可继承句柄。原子替换后才可用，不写应用或 Docker 日志。完成即撤销内存凭据，清理失败只记安全警告，不撤销已提交状态或阻止重启。
- 验证真实控制台和文件输出、来源、异常重记、编码与不透明密钥、动态级别、并发隔离、取消、流关闭、热重载、Activity 匹配和 Setup。复用 `test_logging_*`、`test_log_context.py`、`test_operational_logs.py`、`test_activity_observability_attempts.py`、`test_hot_reload.py` 与 `test_setup_token.py`。

## 8. 构建、审查与交付

- `backend/core/webui_distribution.py` 启动时验证前端版本与产物。Release、源码包和 Docker 共用 `webui-build.yml` 构建结果。频道改动同步 `backend/services/container_registry.py`、`backend/core/build_info.py`、更新器 `registry.py` 与 WebUI 版本管理器，验证 stable 和 development 的不可变标签、清单、digest 与回滚，保留历史包和三镜像一致性。
- 宿主更新器、sandboxd 与 Landlock/seccomp 只读进程隔离要求 Linux。原生更新器按 `updater/build/build.sh` 的固定 Python 3.14 Bookworm 环境构建，glibc 基线 2.36。同步 `updater-build.yml` 和 `release-on-pr-merge.yml`，运行 `bash updater/build/run-fresh-runtime-smoke.sh /absolute/path/to/binary`。沙箱改动参考 `sandbox-quality.yml` 验证两个镜像与真实隔离。
- 审查以目标分支的实际差异和任务意图为准。给出可复现的失败条件，核对资源授权、管理员权限、CSRF、路径与网络限制、并发、幂等、重试、迁移和 API 兼容。保留端点、请求语义和响应字段。高风险修复增加正反例。格式和导入顺序交给 Ruff。涉及通知或共享基础设施的变基后重跑全套 pytest、Ruff、格式和差异检查。
- 未获明确授权不得自行提交、推送、合并或发布，协作者同样遵守。使用英文 Conventional Commits。日常从 `develop` 建 `feature/*` 并提到 `develop`。发布从 `develop` 建 `release/x.y.z`，热修从 `main` 建 `hotfix/x.y.z`，均提到 `main`。不得直推 `main` 或 `develop`。发布时同步版本和两份 README，合入后按仓库流程回同步。`main` 可能触发发布与 Pages，`develop` 会触发开发镜像。执行前先核对工作流。
- PR 说明行为、验证命令、配置、数据库和部署影响，关联相关 Issue，界面改动附截图。报告区分本地、远端、CI、合并、发版与部署状态，写明未验证范围。
