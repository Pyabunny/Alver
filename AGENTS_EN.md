# Working on Alver

[中文](AGENTS.md) · [Documentation](docs/README.md) · [Contributing](CONTRIBUTING_EN.md)

These rules cover [Pyabunny/Alver](https://github.com/Pyabunny/Alver). Keep both languages in sync. `CLAUDE.md` and `CLAUDE_EN.md` import the corresponding guides directly.

## 1. Before editing

- Prefer Chinese for collaboration. Check task boundaries, directory instructions, `git status --short --branch` and relevant diffs. Preserve staged, unstaged and untracked work and other worktrees. Handle small changes directly without duplicate delegation or reviews.
- If `.codegraph/` exists at the root, use `codegraph_explore` or `codegraph explore "symbol or question"` first for code navigation, calls and impact analysis. Skip an absent index and leave creation to the owner. Use `rg`, `git grep` or direct reads for literals, documentation, configuration and gaps.
- Verify the implementation and tests on the active branch. Follow the [rename guide](docs/alver-migration.md) to preserve accounts, App slugs, release history, custom settings, storage and protocol identities.
- Keep credentials out of source. Never commit `config/connection.json`, `config/.setup-token`, `.deploy/deployment.env`, logs, caches or local databases. Isolate test data and mock external services.

## 2. Development and verification

Use Python 3.14+ on native Windows 11 x86_64 PowerShell, Linux x86_64/arm64 with glibc ≥ 2.28 or Apple Silicon macOS 14+. Alpine and musl are unsupported. Normal startup uses a prebuilt WebUI. Frontend and docs contributors need Node.js.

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

`uv sync --locked` creates `.venv` and installs the editable updater. Alternatively run `python -m pip install -r requirements-dev.txt` and test with that interpreter. Mirror the pip and Docker runtime requirements from `requirements.txt` in `pyproject.toml`, align the development group with `requirements-dev.txt`, update `uv.lock` and run `tests/test_uv_pyproject.py`. Running `run_ruff.py` without `--check` edits files.

Run focused and full regressions as appropriate. Use pytest and pytest-asyncio in `test_*.py`. Mock MySQL, Redis, GitHub, AI providers and ChromaDB. Keep portable tests active everywhere. Gate only genuine prerequisites such as POSIX scripts, Linux isolation, systemd and link privileges. CI has no coverage threshold.

## 3. Request paths and conventions

| Location | What to check |
| --- | --- |
| `backend/main.py` and `backend/core/` | FastAPI lifecycle, bootstrap, authentication, health and middleware. Register background tasks through `create_registered_background_task` for database reset admission and shutdown |
| `backend/api/webhook.py` and `backend/workers/review_worker.py` | GitHub events, PR analysis, AI review, comments and Check Runs. Handle duplicate and reordered events and cancellations without republishing |
| `backend/api/v1/`, `backend/services/` and `backend/models/` | Keep route handlers thin. Put business rules in services and persistence in asynchronous SQLAlchemy sessions. Make migrations repeatable and preserve rows |
| `backend/webui/` and `web/` | React and TypeScript render all pages. Keep SPA entry, saved-link redirects, protocol callbacks, authentication and SSE helpers on the server |
| `updater/`, `sandboxer/`, `docker/` and `start.sh` | Independent Host Updater and sandbox packages each have their own `src/` and `tests/`. Check deployment templates and management scripts together |

Use four spaces, English identifiers, Chinese or bilingual comments and `ruff.toml` with `py314`. Avoid blocking I/O in async code. Propagate cancellation and make retries, rollback and failure states explicit. Use `backend/core/time_service.py` and aware model types from `backend/models/time_types.py`. Never call `datetime.now()` directly or persist naive datetimes. Preserve native Windows handles, cross-process locks, secure reads and path admission.

## 4. Configuration, interface and documentation

- Start with `Settings` defaults and apply `app_config` overrides. Deep merge `strategy.*` and `label.*` with defaults and tolerate removed keys. Preserve false, zero and explicit empty values. Resolve model capabilities, context and output limits, streamed usage, endpoints and timeouts from metadata and provider configuration. Keep provider differences in adapters.
- `/app/settings/{category}` uses `/api/v1/config-center`. `config_metadata.py` holds descriptors and immutable defaults. `config_center_service.py` and `config_store.py` validate, reset fields and persist revisions. `config_runtime.py` applies committed changes across processes. Preserve redirects. Backup imports through `setup_service.py` must preserve deployment connection strings, Redis addresses and any new deployment-only fields.
- Edit `web/src/` and `features/settings/` with both `backend/webui/translations/zh-CN.yaml` and `en.yaml`. Run `uv run python -m scripts.sync_webui_translations --write` and verify with `--check`. After API changes run `uv run python -m scripts.export_webui_schema` and `npm run api:types --prefix web`. Check permissions, both languages, narrow screens, empty and error states and saved links.
- `docs/README.md` serves GitHub and VitePress. Maintain navigation, exclusions and links in `docs/.vitepress/config.mjs`. Exclude `docs/superpowers/` from the site. Use full GitHub URLs for root files. Follow [docs maintenance](docs/DOCS_MAINTENANCE.md) and update both `README.md` and `README_EN.md` for user-facing changes.

## 5. Notifications

Read [Notification Center](docs/NOTIFICATION_CENTER.md) before changing the pipeline and update it for contract changes.

1. Emit through `notification_events.emit_event` or `notification_business.emit_task_event`. Use `notification_dispatch.py` and the Provider registry in `notification_service.py`. Reuse endpoints, deliveries, settings and announcements. Keep private Telegram binding. Avoid direct worker sends, parallel delivery systems and authentication redesigns.
2. Persist critical transitions and events in one transaction. Event emission must neither commit nor perform external I/O. Bulk SQL bypasses ORM outbox hooks, so explicitly emit only for transitioned rows. Preserve conditional updates, cancellation snapshots and locks. Roll back, retry with fresh sessions within bounds, then propagate failures. Do not replay imports or migrations. Emit `payment.failed` atomically on gateway expiry, distinct from voluntary cancellation. Lock and refresh competing orders. Hold Agent retry quota and task locks through queue commit.
3. Enforce uniqueness by event, resource, audience and persisted round or reset. Reuse snapshots within rounds. Notify on new rounds even before iteration one. Advance Agent and scan `execution_round` under lock and preserve resume and iteration counters and legacy round-zero keys. Never deduplicate by timing, local flags or random IDs.
4. Make user and exact-endpoint fanout atomic and unique. Use SQL claims, bounded leases, token fencing, durable attempts, restart recovery and shared budgets with MySQL microsecond precision. Retry only failed endpoints. Lost acknowledgements may duplicate delivery. Explicit denial, disablement and unbinding terminate delivery. Persist retry times for eligibility failures. Distinguish transient, rate-limit, credential, configuration, security and exhausted outcomes. Scope Webhook Retry-After to one target. Preserve failures and cancellation.
5. Check current role, status, resource access, exact endpoint ownership, verification and preferences at fanout, history reads, sending and retries. Scope PRs and Issues to authorized authors, owners and admins. Scans require admins. Agent tasks require `started_by` or admins, including organizations. Match GitHub identities case-insensitively on both databases across all routes. Subscriptions grant no access. Never broadcast empty audiences. Use internal IDs without address or channel fallback.
6. Default new events to inbox and require matching external subscriptions. Exclude Webhooks, shared or unverified targets for security, quota, payment and refund events regardless of flags. Preserve private binding roles and legacy announcement routing, reads and publication. Exclude delegated rows in SQL before pagination. Authorize detail links. Preserve quota denial and orphan cleanup when optional alerts fail. Capture reasons and safe IDs before rollback. Propagate primary failures. SQL alert failure must preserve Redis MFA lockout. Document cross-store degradation.
7. Share authorization and network policy for Webhook creation, verification, tests and delivery. Require public HTTPS on 443 without credentials, query or fragment. Validate every DNS answer, pin admitted addresses, verify TLS names and reject private, loopback, link-local, reserved and transition addresses. Keep admin allowlisting, disable environment proxies and redirects and bound DNS, connection, read and response sizes. Sign raw bodies with timestamped HMAC and stable event IDs. Invalidate verification on key replacement.
8. Release locks before ownership challenges. Fence results by owner, address, enabled state, generation and encrypted credential. Consume email codes atomically with expiry and attempt checks. Advance generations on disable, re-enable and credential changes. Imports never rewind them and clear challenges. Accept positive generations independent of Provider versions. Test export, restore and re-export. Reverify imported Webhooks. Persist minimal summaries with the secret service for credentials. Exclude plaintext, private findings and raw responses.
9. Use additive, idempotent MySQL and PostgreSQL migrations preserving IDs, outcomes, attempts, snapshots, reads, configuration and bindings. Reuse `tests/test_notification_*`. For transactions, claims and schema changes run `test_notification_live_db_646.py` on both isolated databases via `notification-databases.yml`. Distinguish fixtures from real delivery. Never target production recipients for tests.

## 6. Pricing and billing

- One Credit equals 1,000,000 integer micro Credits. Store balances, reservations and ledger deltas as integers. Use validated `Decimal` with an independent precision context for prices, FX and costs. Reject floats, negatives, non-finite values and ambiguous units. Price tokens per million and measure requests, documents and searches. Sum unrounded costs before rounding cumulative dues upward and settling the delta. Retain proportional refund remainders with cumulative integer arithmetic.
- `billing_service.py` publishes append-only prices keyed by `account_id + provider_id + model_id + call_kind`. Resolve providers from accounts. Generic prices are only for explicitly unbound auxiliary or historical calls. Use exact NO PAD identities on MySQL and preserve immutable rows, indexes and defaults.
- `billing_price_identity.py` prices `chat_stream` as `chat` while retaining actual kinds, raw usage and pinned legacy snapshots. Price compression, embedding and reranking separately. Freeze prices, usage semantics, currency, FX, markup and conversion before dispatch. Freeze trusted payer, source, operation, policy and scan ownership at admission. Client fields, webhooks, later role changes and switches cannot reinterpret them.
- Charge actual fallback account, provider and model usage with cache and reasoning semantics. Respect `stream_usage`. Missing usage differs from zero. Never bill `TokenTracker` estimates. Route missing prices, unknown currencies and conflicting evidence to `pending_pricing` or `pending_reconciliation`. Extract complete embedding batches and validate rerank results inside the attempt. Keep failed usage and frozen failure policy and allow valid non-strict partial rankings. For individual, global and local-day totals validate reconciliation links, routing and audit events before excluding older observations.
- Validate every route and fallback before activation. `payment_enabled` controls sales only. Preserve wallet, history and admin pricing. Keep append-only ledgers, snapshots, entitlements, reservations, debt and reconciliation audits with established order, wallet and operation locking. Use current locking reads after MySQL repeatable-read races. Check historical successful redemptions and backfill only replay links. Roll back losing orders, redemptions and slots in a savepoint, return the winner and preserve caller transactions. Propagate unrelated integrity errors.
- Match native refund ID, provider, source, order, amount and currency. Replay early Stripe refunds after learning the payment reference and drain busy receipts after commit. Verified terminal Stripe and Paddle receipts supersede nonterminal ones with original evidence and `superseded` audits. Never automatically repeat an unknown outcome. Require integer minor units matching the intent. Hold ambiguous or mismatched refunds for reconciliation and block rejection until verified.
- Partial cash refunds require proportional policy and Credits-only snapshots. Reject unrepresentable amounts before intent or hold. Verified full native refunds may revoke the entire source under default policy. Recompute summaries from remaining same-plan entitlements. Rechain queued periods using purchased durations while preserving active periods, snapshots, benefits and audit history. Emit sensitive `billing.low_balance` in the transaction and preserve historical reads.
- Use shared CSRF for cookie payment replays and consistent nonempty Bearer selection. Audit adjustments only for new transactions. Keep platform calls observable. Verify concurrency, replay, rounding, failure and refunds with isolated prices and mocked gateways. Update [billing](docs/billing-2.md), acceptance evidence and both languages. Never change live prices or call real payment gateways in tests.

## 7. Logs, credentials and observability

- Use Loguru through `backend/core/logging_bridge.py` for interception, console, file, filtering, redaction and retention. Preserve original module, file, function, line and timestamp including queues and `stacklevel`. Avoid extra sinks and raw credential or traceback prints. Filter both sinks via cached live Settings, defaulting to INFO in production and DEBUG in unconfigured development. Avoid per-record external calls, file reads or redundant scans. Restart to reload `logging_bridge`, `log_context` and `log_sanitizer`.
- Use `logger.exception` or `logger.opt(exception=True).error` in handlers, `logger.opt(exception=exc)` for specific exceptions and `exc_info=True` only with standard logging. Preserve severity, identity, type, args, causes, context, notes and groups. Keep stack diagnostics with `diagnose` and `backtrace` disabled.
- Apply `log_sanitizer.py` to messages, fields, patchers, headers, OAuth, URLs, queries and exceptions before formatting, queueing, output or storage. Scope credentials with `sensitive_log_scope` through retries, fallback and stream cleanup. Transfer inherited and current redaction knowledge to escaping chains, groups and leaves before resetting ContextVar. Never expose `_log_redaction_secrets` or exception dictionaries. Use `sanitize_exception_text` before copying or truncating and `sanitize_text` or `sanitize` for other data. Keep safe counters, status, endpoints and diagnostics.
- Use `log_context.py` helpers `log_context`, `task_logging`, `traced_operation`, `invocation_log_fields` and `update_log_context` for structured request, session, task, invocation, work unit, thread, attempt, logical call, tool and worker IDs. Generate request IDs locally. Clear unrelated context on new lanes. Bind actual identities from clone through report and failure, and observed attempts before SDK calls. Never invent IDs. Retain billing operation, feature, payer, order and audit state. Flush alone cannot prove commit. Exclude redeem codes, prompts, payment payloads and full pricing snapshots.
- Copy on update and restore in the same task's `finally`. Propagate thread context or snapshots. Restore consumer context before yield and keep correlation, redaction and failures during `aclose()`. Preserve JSON Lines `text`, `record` and IDs. Bound local Activity reads by authorized session without caching or arbitrary paths. Rotate at 50 MB, retain 10 days and cap archives at 500 MiB, excluding active files. Compose, sandboxd and runners use `json-file` at `50m` × 3. Recreate containers for changes.
- Hand the Setup Token off privately beside the active connection configuration with POSIX `0600` or ACL-capable Windows storage, protected current-user DACL and non-inheritable handles. Publish only after atomic replacement. Never log it. Revoke memory on completion. Cleanup failure only warrants a safe warning and cannot undo committed state or block restart.
- Exercise real sinks, source, re-logging, encoded and opaque secrets, level changes, isolation, cancellation, stream closure, reload, Activity correlation and Setup using `test_logging_*`, `test_log_context.py`, `test_operational_logs.py`, `test_activity_observability_attempts.py`, `test_hot_reload.py` and `test_setup_token.py`.

## 8. Build, review and delivery

- `backend/core/webui_distribution.py` verifies frontend version and assets at startup. Release, source archives and Docker share the output of `webui-build.yml`. Coordinate channel changes across `backend/services/container_registry.py`, `backend/core/build_info.py`, updater `registry.py` and WebUI Version Manager. Exercise stable and development immutable tags, manifests, digests and rollback. Preserve old packages and three-image consistency.
- Host Updater, sandboxd and read-only Landlock/seccomp isolation require Linux. Build native binaries in the pinned Python 3.14 Bookworm environment from `updater/build/build.sh` with glibc 2.36 baseline. Align `updater-build.yml` and `release-on-pr-merge.yml` and run `bash updater/build/run-fresh-runtime-smoke.sh /absolute/path/to/binary`. Use `sandbox-quality.yml` to validate both images and actual isolation.
- Review the effective diff against the base and stated intent. Give reproducible failures. Check resource and admin permissions, CSRF, paths, network restrictions, races, idempotency, retries, migration and API compatibility. Preserve endpoints, request semantics and response fields. Add positive and negative regressions for high-risk changes. Leave formatting and imports to Ruff. Rerun pytest, Ruff, formatting and diff checks after rebasing notification or shared infrastructure changes.
- Contributors and agents need explicit authorization to commit, push, merge or release. Use English Conventional Commits. Branch `feature/*` from and into `develop`. Start `release/x.y.z` from `develop` and `hotfix/x.y.z` from `main`, targeting `main` for both. Never push directly to `main` or `develop`. Align release version and both READMEs and follow the repository's post-merge sync. Inspect triggers first. `main` may publish releases and Pages, while `develop` publishes development images.
- Explain behavior, verification, configuration, database and deployment impact in PRs. Link related issues and include screenshots for interface changes. Distinguish local work, remote state, CI, merge, release and deployment, including unverified scope.
