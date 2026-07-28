# Progress

## C7 broker-authoritative adaptive-client position contract — 2026-07-28

Status: implemented for read-only Paper reconciliation.

- Extended the normalized Paper position contract with optional Broker average-entry
  and current-price fields. The scoped read endpoint forwards these values without
  adding any write permission or Alpaca credential exposure.
- Cloud-repository acceptance: 33 tests passed, Ruff clean, and strict mypy success
  across 29 source files.

## C1 repository extraction and API isolation - 2026-07-22

Status: implemented and locally verified; production TLS/reverse-proxy provisioning is
not performed by this repository.

- Created an independent package, dependency set, virtual-environment boundary, runtime
  roots, engineering rules, and Git history.
- Removed all imports of the AI investment `kernel`, `execution`, `research`, and
  `data_plane` packages.
- Added the single Alpaca SIP owner, idempotent raw event ledger, and versioned
  point-in-time feature library.
- Added immutable parameterized, safe-expression, and container-isolated Python strategy
  definitions with `strategy_id`-scoped artifacts and derived signals.
- Added separate hashed bearer-token scopes for AI feature access and collaborator
  signal access. Cross-strategy signal reads fail closed.
- Added only `/health`, `/v1/features/{symbol}`, and
  `/v1/strategies/{strategy_id}/signals`; raw-market proxy and order routes do not exist.
- Custom Python requires a digest-pinned, non-root, networkless, read-only container with
  dropped capabilities, no-new-privileges, and CPU/memory/PID/time limits.
- Repository acceptance: 7 tests passed, Ruff clean, and strict mypy success across
  18 source files.

## C2 scoped market-data and Paper service - 2026-07-22

Status: implemented, credential migration completed, and the local loopback deployment
is running; public internet deployment still requires an HTTPS reverse proxy.

- Added separate `market-data:read`, `paper:read`, and `paper:write` scopes. Collaborator
  `signals:read` tokens cannot read raw events, call provider adapters, inspect Paper
  state, or submit/cancel Paper orders.
- Added normalized raw SIP event polling plus historical bars, quotes, and news routes
  backed by cloud-owned Alpaca credentials; no generic upstream proxy is exposed.
- Added long-only Paper account, positions, open-order, idempotent lookup, submit, close,
  and cancel routes. Cloud Broker writes remain disabled by default.
- Added an atomic credential migration tool that removes Alpaca credentials from the AI
  environment, stores them only in this repository's ignored environment, and issues
  hashed least-privilege service tokens without displaying secrets.
- Installed a current-user loopback API startup entry after Windows denied non-elevated
  scheduled-task registration. The service listens only on `127.0.0.1:8765`.
- End-to-end read-only verification reported an active Paper account, authenticated SIP
  data for AAPL, and zero submitted orders.
- Repository acceptance: 10 tests passed, Ruff clean, and strict mypy success across
  23 source files.

## C3 complete API contract and target platform design - 2026-07-22

Status: current v1 contract documented and automatically verified; target `/v2` remains
an explicitly labeled design and is not presented as implemented.

- Added an importable OpenAPI 3.1 contract for exactly the 13 currently implemented HTTP
  operations, including scopes, parameters, request/response schemas, examples, errors,
  idempotency rules, `Cache-Control: no-store`, and the Paper write gate.
- Replaced the short API summary with a complete Chinese reference covering security
  boundaries, token issuance, every route, field examples, error handling, retries,
  cursor behavior, deployment, and known limitations.
- Explicitly documented that current v1 Paper routes are account-global compatibility
  routes and are not yet isolated by `strategy_id`.
- Added a separate target-platform contract for strategy/version management, selection,
  backtests, strategy Paper subledgers, reviews, Python sandbox jobs, artifacts, audit,
  token lifecycle, quotas, migration, and staged acceptance.
- Added executable documentation tests that verify the exact route/scope inventory,
  write-gate errors, local OpenAPI references, forbidden route/secret exclusions, and
  the implemented-versus-target labeling.
- Repository acceptance: 15 tests passed, Ruff clean, and strict mypy success across
  24 source files.

## C4 public repository release hygiene - 2026-07-22

Status: implemented; GitHub CI execution is pending the branch push.

- Corrected the repository boundary description so the documented normalized
  `market-data:read` routes are not confused with collaborator signal access.
- Added an explicit upstream market-data redistribution notice; publishing the software
  does not publish or sublicense market data.
- Added least-privilege GitHub Actions verification for pytest, Ruff, and strict mypy.
- Added a security reporting policy that prohibits public disclosure of credentials,
  account data, runtime databases, orders, and proprietary market-data samples.

## C5 lease-driven realtime SIP runtime - 2026-07-22

Status: implemented, locally deployed, and verified with live SIP events; the API remains
loopback-only and production internet deployment still requires TLS and service supervision.

- Added a bounded `market-data:write` subscription lease. The AI client declares its
  current locked symbols and receives a replay cursor before reading normalized events.
- The single SIP owner now waits safely with no lease, retains one connection while the
  leased symbol union is unchanged, and reconnects only when that union changes.
- Preserved every minute bar and sampled quote traffic to one observation per symbol per
  UTC second so a high-rate symbol cannot starve the event loop or bar ingestion.
- Added restart loops to the local API and SIP-owner runners, duplicate-process checks to
  the installer, and automatic revocation of old service tokens during credential rotation.
- Live acceptance consumed 1,067 events in a bounded AI session, then sustained the
  continuous session across multiple poll intervals; eight selected symbols each produced
  a minute bar, local quote timestamps continued advancing, and no order was submitted.
- Repository acceptance: 21 tests passed, Ruff clean, and strict mypy success across
  26 source files.

## C6 observable and resumable market-data delivery - 2026-07-23

Status: implemented and locally verified; the service now distinguishes liveness,
readiness, data availability, and historical coverage. Public multi-node deployment
remains an external infrastructure task.

- Preserved the exact `/health` response for old monitors and added `/ready` for the raw
  ledger, active subscription union, fresh owner heartbeat, connected state, and symbol
  parity.
- Persisted the single SIP owner's startup, connection, reconnect, error, heartbeat,
  symbol-union, and last-event state without exposing provider exception text or secrets.
- Added scoped `/v1/market-data/status` diagnostics with subscription membership,
  first/last event, last bar/quote, counts, sequence, age, market session, reason codes,
  and a machine-readable fallback recommendation.
- Added durable Server-Sent Events at `/v1/market-data/stream`. Event IDs are the raw
  ledger sequence, heartbeats keep intermediaries alive, and `after`/`Last-Event-ID`
  provide disconnect-safe replay.
- Kept the original `bars` and `quotes` arrays and added per-symbol `coverage`. Empty
  regular-session bar responses, boundary gaps, skipped minutes, whole-day candidates,
  invalid timestamps, and source latency are explicit instead of collapsing to `[]`.
- Deliberately labels the weekday session approximation and unobserved external IBKR
  execution health; market health is never presented as an execution/fill guarantee.
- Updated the complete OpenAPI/human contract to 17 current operations. Repository
  acceptance: 28 tests passed, Ruff clean, and strict mypy clean.
