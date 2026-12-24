# ChainScope

![Flow of funds around one address](docs/screenshots/address.png)

ChainScope is a backend and a web app for watching what happens on Ethereum-compatible chains without ever touching the parts of a wallet that actually move money. It pulls blocks and transactions off a chain through plain JSON-RPC, keeps a normalized copy in Postgres, builds a picture of how addresses relate to each other, runs that data through a rule engine you configure yourself, and surfaces everything through a REST API and a React front end.

Nothing in here signs a transaction, holds a key, or touches a wallet. That's on purpose — this is a monitoring and investigation tool, not a trading or custody system. A risk score coming out of this project means "these rules matched," full stop. It's not a verdict, and the README says so again further down because it matters.

## Try it

Open https://chainscope-omega.vercel.app and press **View demo**. To run it on your own machine:

```bash
docker compose up --build
```

Then open http://localhost:3000 and sign in with `demo.analyst@example.com` / `ChangeMe1234!`. The first start loads a fictional case: 612 ETH leave a token bridge, three wallets split the money, and one collector address joins it again. The scores and alerts are not typed in, the real rules produce them from the seeded blocks.

To index a real chain, put your RPC address in `examples/networks/ethereum-sepolia.json`, set `enabled` to `true`, and run `docker compose --profile live up --build`.

## What it actually does

- Indexes blocks, native transfers, receipts, contract creation, and ERC-20/721/1155 transfers from any Ethereum-compatible RPC
- Notices when the chain reorganizes and repairs its own canonical view instead of silently going stale
- Scores addresses against configurable rules (large transfers, fan-in/fan-out, watchlist hits, dormant-address wakeups, and so on) with a score you can always trace back to the findings that produced it
- Builds bounded transaction graphs and flags fan-in/fan-out/circular patterns without letting a query wander off and eat the whole chain
- Keeps watchlists, labels, investigations, and alerts scoped per workspace, with role-based access on top
- Fires HMAC-signed webhooks, hardened against SSRF, when something worth flagging happens
- Runs every expensive job — indexing, risk evaluation, graph analysis, alert delivery — through a Postgres-backed queue instead of blocking the API

## How the pieces fit together

```mermaid
flowchart LR
    subgraph Clients
        UI[Web app]
        CL[API clients]
    end
    subgraph API["API process"]
        REST[FastAPI REST API]
    end
    subgraph Indexer["Indexer process"]
        IDX[Chain Sync Service]
    end
    subgraph Worker["Worker process"]
        WRK[Job Worker]
    end
    RPC[(Ethereum JSON-RPC)]
    DB[(PostgreSQL)]

    UI --> REST
    CL --> REST
    REST --> DB
    IDX --> RPC
    IDX --> DB
    WRK --> DB
    DB -. jobs .-> WRK
```

Three separate processes, one shared database. The API never does the heavy lifting itself — it writes jobs and reads results, that's it.

### Where things live

```
src/chainscope/
  api/            FastAPI app, v1 routers, middleware, error mapping
  security/       auth, JWT, password hashing, encryption, role checks
  auth/           thin re-export layer over security/, kept for import ergonomics
  domain/         shared domain-level concepts
  models/         SQLAlchemy ORM models
  schemas/        Pydantic request/response schemas
  repositories/   one data-access class per aggregate
  blockchain/     JSON-RPC client, batching, rate limiting, event decoding
  indexing/       chain sync, reorg manager, gap detector, advisory locks
  jobs/           the Postgres-backed queue: leasing, worker, handlers
  analytics/      the aggregate/summary queries behind the dashboard endpoints
  risk/           rule schemas, evaluators, scoring, evaluation service
  graph/          bounded graph builder and pattern detectors
  watchlists/     watchlist service, CSV import, matcher
  alerts/         alert manager, webhook dispatcher, SSRF guard
  investigations/ case management for analysts
  services/       cross-cutting application services
  database/       async engine/session wiring
  config/         settings and network configuration loading
  common/         enums, errors, pagination, shared types
  cli/            administrative commands (Typer)
frontend/         React web app (see below)
tests/            API and indexing tests against a real PostgreSQL
alembic/          schema migrations
examples/         sample network configs, risk rules, CSV, webhook payload, RPC fixtures
```

## The web app

React and TypeScript, built with Vite, served by nginx. nginx also forwards `/api` to the API, so the browser only sees one origin.

| | |
|---|---|
| ![Overview](docs/screenshots/overview.png) | ![Alerts](docs/screenshots/alerts.png) |
| ![Investigation](docs/screenshots/investigation.png) | ![Sign in](docs/screenshots/sign-in.png) |

- **The graph reads from left to right.** Senders are on the left of the address and recipients on the right (`src/flow.ts`). Small wallets in a full column become one node that opens on click.
- **Colour means risk and nothing else**, and the level is always written next to it. Red lines lead from a watched address to the one you are looking at, orange lines are a circular transfer.
- **"Why this score"** lists the rules that matched and what each one saw.
- Amounts stay `BigInt` until they are rounded for display, for the same reason that the API sends them as strings.
- The access token lives in memory only. The refresh token is in `sessionStorage`, so it is gone when the tab closes.

## Why it's read-only, and how that's enforced

The JSON-RPC client (`blockchain/rpc_client.py`) only knows about a fixed allow-list of read methods — `eth_getBlockByNumber`, `eth_getLogs`, `eth_call`, that kind of thing. There's no signing method anywhere in that list, no private-key handling code anywhere in the project, and no wallet SDK in the dependencies. This isn't a policy written in a comment somewhere; it's the only thing the client is physically capable of calling.

## What gets indexed

Blocks, native transfers, receipts and their status, contract creation, gas and fees, and ERC-20/721/1155 transfer events. Standard transfer events are recognized by matching a log's `topic0` against the well-known Keccak-256 signature hashes — those are hardcoded constants (`blockchain/constants.py`) rather than computed at runtime, since they're public and never change and didn't seem worth a hashing dependency.

## How indexing actually runs

1. The indexer grabs a Postgres advisory lock scoped to that specific network, so two processes never fight over the same chain (but different networks index independently and concurrently).
2. It checks the RPC's reported chain ID against configuration before it writes anything.
3. It reads the last checkpoint and figures out what block range comes next.
4. Blocks in that range get fetched concurrently — batched RPC calls, bounded concurrency — because waiting on one block at a time is slow.
5. Even though fetching is concurrent, blocks are applied to the canonical store one at a time, strictly in order. A block can't be committed before its parent because verifying its parent hash is meaningless otherwise.
6. Each block's transactions, receipts, and decoded transfers are written idempotently, so re-running over a range you've already indexed is just a no-op.

## Confirmations and finality

Every network has a `confirmation_depth`. A block flips from `pending` to `confirmed` once the chain has moved that many blocks past it — not before. Indexed transfer totals are never presented as a live wallet balance; if you want an actual balance, that's a separate, explicit RPC call.

## Reorgs

```mermaid
flowchart TD
    A[New block fetched] --> B{Parent hash matches\ncanonical head?}
    B -- yes --> C[Append as canonical]
    B -- no --> D[Walk back bounded by\nmax_reorg_depth to find\ncommon ancestor]
    D --> E{Ancestor found\nwithin bound?}
    E -- no --> F[Mark degraded,\nrequire manual recovery]
    E -- yes --> G[Mark descendant blocks/txs\nnon-canonical, never deleted]
    G --> H[Increment canonical_epoch]
    H --> I[Insert replacement canonical branch]
    I --> J[Downstream jobs re-evaluate\nusing epoch fencing]
```

When a reorg happens, nothing gets deleted — the old blocks and their derived records just get marked non-canonical and stay in the database. Recovery is idempotent, so replaying the same divergence twice doesn't break anything. If the common ancestor can't be found within `max_reorg_depth`, the checkpoint gets marked degraded instead of quietly guessing wrong.

The trickier problem is what happens to a risk-evaluation or graph job that started *before* a reorg and is still running when the reorg lands. The checkpoint keeps a `canonical_epoch` counter that increments on every reorg. Jobs record the epoch they saw when they started, and their write at the end is a conditional transaction — it only commits if the epoch is still what it was. If it moved, the job's result gets thrown away instead of writing a finding against data that's no longer canonical, and the job gets rescheduled.

## The job queue

Anything expensive — backfill, receipt/transfer extraction, address aggregation, risk evaluation, graph analysis, alert delivery, historical recalculation — goes through a Postgres-backed queue rather than running inline in the API.

- Claims are atomic: `SELECT ... FOR UPDATE SKIP LOCKED`.
- Every claim bumps a lease fencing token, and a job's write is a conditional update gated on that token. That way a worker that's just slow — not actually dead — can't overwrite results after stale-lease recovery has already handed its job to someone else.
- For risk and graph jobs specifically, the lease token and the canonical-epoch check both have to still be valid — either one going stale is enough to throw the result away.
- Failed jobs back off exponentially with jitter, retry up to `max_attempts`, then land in a dead-letter state you can retry manually or through the CLI.

## Risk rules and scoring

Rules are typed Pydantic discriminated unions (`risk/rule_configs.py`) — no `eval`, no `exec`, nothing dynamically imported. Sixteen categories are supported out of the box: large transfers, frequency spikes, rapid in-and-out movement, repeated failures, fan-in/fan-out, circular paths, watchlist interaction, labeled-address interaction, dormant addresses waking up, and a couple of generic threshold rules.

Scoring combines a rule's weight, a severity multiplier, and recency decay (older findings matter less), caps how much any single rule can pile on through repeated findings, and lands on a 0–100 score mapped to five levels. Every number is traceable back to the findings and rule versions that produced it — nothing about the score is a black box.

**Worth repeating: a score is a rule match, not an accusation.** It doesn't mean an address did anything illegal, and it's not investment or legal advice.

## Graph limits

Graph construction (`graph/builder.py`) is bounded by `max_nodes`, `max_edges`, and `max_depth` — go past any of them and it raises rather than quietly chewing through the whole chain. There's no arbitrary graph-query endpoint, just the fixed address-centered traversal and pattern detectors (fan-in, fan-out, circular paths, high-degree addresses, dense clusters — built on NetworkX).

## Watchlists, labels, and alerts

Watchlists, labels, and investigations are all scoped to a workspace (on-chain data itself isn't, since it's public either way). CSV import checks network, address format, row/file-size limits, and duplicates, and reports back per-row instead of failing the whole file because one line was bad.

Alerts are fingerprinted and cooldown-gated so the same condition doesn't spam you every time it re-triggers. State transitions follow a fixed graph (Open → Acknowledged/Investigating/Dismissed → Resolved/Dismissed) with full history kept. Webhooks are HMAC-signed, retried with backoff, and checked against SSRF before every send — http/https only, no embedded credentials, resolved IPs checked against loopback/private/link-local/reserved/multicast/metadata ranges, redirects re-validated and capped, and the connection is pinned to the exact IP that was validated (not re-resolved at connect time, which would reopen a DNS-rebinding gap).

## Investigations

Analysts can pull related addresses, transactions, and alerts into an investigation, move it through a status lifecycle (Open → In Progress → Pending Review → Closed/Archived), leave plain-text notes, and get a full audit trail of who changed what.

## Auth and roles

Access tokens are short-lived JWTs; refresh tokens rotate on use and can be revoked. Passwords go through Argon2. Roles are Owner, Analyst, Investigator, and Viewer — Owner runs the workspace and its members/rules/integrations, Analyst owns rules/watchlists/labels/analytics, Investigator owns investigations/alerts/notes, Viewer just reads.

## Getting it running

### Postgres

```bash
createdb chainscope
cp .env.example .env
```

Fill in `CHAINSCOPE_DATABASE_URL`, `CHAINSCOPE_JWT_SECRET_KEY`, and `CHAINSCOPE_ENCRYPTION_KEY` (32 random bytes, hex-encoded) before running this anywhere that isn't your laptop — startup checks for real values on those. Network definitions are plain JSON files under `CHAINSCOPE_NETWORKS_CONFIG_PATH` (see `examples/networks/` for local/Sepolia/generic-EVM samples).

### Migrations

```bash
alembic upgrade head
alembic downgrade -1
alembic revision -m "description" --autogenerate
```

### Running the three processes

```bash
# API
uvicorn chainscope.api.app:app --host 0.0.0.0 --port 8000

# Indexer — one process per network you want indexed
chainscope-admin start-indexer --network-id ethereum-sepolia

# Worker
chainscope-admin start-worker

# Web app on http://localhost:3000, forwards /api to port 8000
cd frontend && npm ci && npm run dev
```

### The public demo on Vercel

`vercel.json` puts the web app and the API (`vercel_app.py`) behind one address, with a Neon database. The build runs the migrations and loads the fictional case, and a daily cron job calls `/api/v1/demo/reset` to load it again. The indexer and the worker need to run all the time, so they are not part of the demo.

Besides the database, the project needs `CHAINSCOPE_JWT_SECRET_KEY`, `CHAINSCOPE_ENCRYPTION_KEY`, `CRON_SECRET`, `CHAINSCOPE_ENVIRONMENT=production` and `CHAINSCOPE_TRUSTED_HOSTS`. `CHAINSCOPE_DEMO=true` turns on the reset, which **deletes every row in the database**, and `VITE_DEMO=true` shows the "View demo" button.

### Tests

```bash
pip install -e ".[dev]"
CHAINSCOPE_TEST_DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/chainscope_test pytest
cd frontend && npm test
```

The backend tests drop and recreate every table in that database, so give them one of their own.

### Backfilling history

```bash
chainscope-admin backfill --network-id ethereum-sepolia --start-block 5000000 --end-block 5001000 --yes
```

## CLI commands

| Command | What it does |
|---|---|
| `create-user` | Creates an initial user |
| `seed-dev-data` | Loads fictional data for local development (never runs on its own) |
| `validate-network` | Checks a network's config is sane |
| `check-rpc` | Pings an RPC endpoint and reports what it sees |
| `start-indexer` | Starts the indexer for one network |
| `start-worker` | Starts a job worker |
| `backfill` | Runs a historical backfill over a block range |
| `detect-gaps-cmd` | Finds gaps in what's been indexed |
| `repair-gap` | Repairs one gap |
| `recalculate-address` | Recomputes one address's aggregates |
| `reevaluate-rule` | Re-runs risk evaluation for one address |
| `recover-stale-jobs` | Recovers jobs whose lease expired |
| `retry-dead-letters` | Retries dead-lettered jobs |
| `indexer-status` | Prints checkpoint status for a network |

Anything that mutates state takes `--yes` to skip the confirmation prompt.

## Examples

`examples/api_requests.http` has register/login/workspace/address/graph/search/analytics calls ready to fire. `examples/risk_rules.json` shows what a rule definition looks like, `examples/watchlist.csv` is a sample bulk-import file, `examples/webhook_payload.json` is the shape a webhook receiver should expect, and `examples/rpc_fixtures/` has small fictional JSON-RPC responses for reference.

## A few decisions worth explaining

- JSON-RPC is a thin HTTPX client rather than a full web3 library, mainly so the read-only allow-list stays explicit and easy to audit at a glance.
- Standard transfer-event signatures are hardcoded rather than computed at runtime — they're public, permanent constants, and pulling in a hashing dependency just to recompute them felt like the wrong trade.
- Blockchain amounts are `NUMERIC`/decimal strings everywhere, never floats, because a `uint256` can need up to 78 digits and floats would just quietly lose precision.
- Reorgs never delete data; canonical filtering happens at query time, so the full history is still there if you need to go back and check something.
- Everything heavy runs through the job queue so the API process stays fast and just answers questions.

## Where the numbers come from, and where they stop meaning what you'd hope

- Analytics and indexer status reflect what's been indexed, which can lag behind the live chain — none of it claims to be real-time.
- Risk findings are rule matches against indexed public data. They are not proof of fraud, not a legal conclusion, and not financial advice — nothing in this system makes that kind of determination, and it shouldn't be treated as if it does.
- Native/token totals on an address profile come from indexed transfer history, not a live balance check, unless you explicitly ask the RPC for one.

## Known limitations

- EVM-only for now — no non-EVM chains.
- Graph pattern detection works on the bounded subgraph fetched for a given request, not the entire chain's history.
- Webhook delivery and RPC error-rate numbers are operational signals to keep an eye on, not something to build an SLA around.
