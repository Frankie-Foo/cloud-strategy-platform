# Cloud Strategy Platform

Independent cloud platform for shared Alpaca SIP ingestion, versioned point-in-time
features, isolated multi-strategy research, and least-privilege APIs.

This service owns Alpaca credentials and exposes a narrowly scoped Paper execution API.
It contains no Live endpoint, generic Alpaca proxy, TradePlan promotion, or short action.

## Repository boundary

- This repository owns the one cloud Alpaca SIP connection and its credentials.
- Strategy configuration, selection, backtest, Paper/shadow, and review artifacts are
  isolated by `strategy_id`.
- AI investment services use an HTTPS `features:read` token.
- AI market ingestion uses a separate `market-data:write` token, which can lease symbols
  and read the normalized event stream. Realtime clients use resumable SSE; the durable
  cursor endpoint remains available for compatibility.
- AI Paper execution uses a separate `paper:write` token; writes are disabled by default.
- Collaborators use a strategy-specific `signals:read` token.
- Normalized market events are exposed only to separately scoped AI service identities;
  collaborator tokens can read derived signals only.
- Alpaca credentials, arbitrary upstream requests, and generic proxy capabilities are
  never exposed by HTTP.
- Custom Python runs only in the locked-down container under
  `deploy/strategy-sandbox`.

API 文档分为三层：

- [当前 v1 完整接口手册](docs/API.md)：逐接口参数、响应、错误、权限和调用示例；
- [当前 v1 OpenAPI 3.1](docs/openapi-v1.json)：可导入 API 工具的机器可读合同；
- [完整多策略目标 API](docs/PLATFORM_API_TARGET.md)：尚未实现的 `/v2` 设计和验收边界，
  不与当前可调用接口混写。

Market-data operations deliberately separate process liveness from usable data:

- `/health` only proves that the HTTP process is alive;
- `/ready` proves that the raw ledger and the single SIP owner are currently ready;
- `/v1/market-data/status` reports active subscriptions, owner heartbeat/reconnect
  state, first/last observations, event age, and a fail-closed fallback recommendation;
- historical bars, quotes, and trades include a per-symbol `coverage` object; regular-session
  bar gaps and empty upstream responses are never represented as a healthy empty list.

## Verification

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m mypy --strict .
```

## Local administration

Register a strategy, issue a service token, and start the loopback API:

```powershell
.\.venv\Scripts\python -m scripts.register_strategy strategy.json --activate
.\.venv\Scripts\python -m scripts.issue_token `
  --principal ai-quant --scope features:read
.\.venv\Scripts\python -m scripts.issue_token `
  --principal ai-quant-market --scope market-data:write
.\.venv\Scripts\python -m scripts.issue_token `
  --principal ai-quant-execution --scope paper:write
.\.venv\Scripts\python -m scripts.serve_api --host 127.0.0.1 --port 8765
```

For the local AI-investment client, install the independent API and the single SIP owner
as per-user Windows services and start them immediately:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_local_api_task.ps1
```

The installer prefers restartable scheduled tasks. If Windows denies task registration,
it installs current-user Startup shortcuts instead. Both service runners restart after
an unexpected exit. Only the API listens on `127.0.0.1:8765`; the SIP owner keeps the
cloud-owned provider connection and writes under the ignored `runs/` directory.
Internet-facing deployment still requires HTTPS through a reverse proxy; never expose
the plain-HTTP API listener beyond localhost.

For production, keep the Python server on a private interface behind an authenticated
TLS reverse proxy. Never bind it directly to the public internet.

The SIP owner reads `ALPACA_API_KEY_ID` and `ALPACA_API_SECRET_KEY` only in its process:

```powershell
.\.venv\Scripts\python -m scripts.run_sip_owner
```

No other service identity should receive those two variables.

The realtime ledger keeps every minute bar, every trade print, and samples at most one
quote per symbol per UTC second. This preserves order-flow evidence and NBBO freshness
without allowing a high-rate symbol to starve minute bars or remaining subscriptions.

This repository still uses one local SQLite ledger and one active API/SIP-owner pair.
The readiness contract and restart loops make failure visible and recoverable, but they
do not constitute a tested multi-node SLA. Public HTTPS, an external supervisor, backups,
and failover storage remain deployment responsibilities; see the limitations in
`docs/API.md`.

## Market-data rights

Publishing this source code does not grant a right to redistribute Alpaca or exchange
market data. The `market-data:write` subscription and `market-data:read` routes are
intended for separately authorized,
owner-controlled services. Do not issue that scope to collaborators or expose those
routes as a public data feed. Alpaca states that its API data may not be redistributed;
obtain written permission or an appropriate enterprise agreement before any internal or
external redistribution. See Alpaca's
[redistribution notice](https://alpaca.markets/support/redistribute-alpaca-api) and your
current customer agreement.
