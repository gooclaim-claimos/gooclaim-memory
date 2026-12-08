# 05 — Configuration

The server has no settings class; values are read with `os.environ.get` at import time.
Sources are named per variable. `server/.env.example` is Gooclaim's sample: the gateway
address and key, `MEM0_GATEWAY_USER`, `MEM0_BIND`, the public addresses, the gateway task
names, telemetry off, and no provider keys.

## API — model access

| Variable | Default | Required | Read in |
|---|---|---|---|
| `OPENAI_API_KEY` | none | yes | `server/main.py:114` — this service's LiteLLM gateway key |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | yes for Gooclaim | mem0 library (`mem0/llms/openai.py:52`, `mem0/embeddings/openai.py:23-28`) — gateway `/v1` URL |
| `OPENAI_API_BASE` | unset | leave unset | Embedder reads it before `OPENAI_BASE_URL`; if set, it must point to the gateway too |
| `MEM0_GATEWAY_USER` | `system` (compose and sample) | yes | `mem0/gooclaim_gateway.py` — sent as `user` on every extraction and embedding call; the server refuses to start without it |
| `MEM0_DEFAULT_LLM_MODEL` | `gpt-4.1-nano-2025-04-14` (code); `memory.extract` (sample) | set it | `server/main.py:116` — the gateway task name |
| `MEM0_DEFAULT_EMBEDDER_MODEL` | `text-embedding-3-small` (code); `memory.embed` (sample) | set it | `server/main.py:117` — the gateway task name |

The gateway key maps each task name to a real model; that mapping is set in the Console,
not here. The embedding model must produce 1536 dimensions (the pgvector default).

`ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` and
`AZURE_OPENAI_API_KEY` must not be set: the server refuses to start if any is
(`server/gateway_policy.py`, `check_environment`).

## API — auth

| Variable | Default | Required | Read in |
|---|---|---|---|
| `JWT_SECRET` | empty | yes | `server/auth.py:15`; startup raises without it (`server/main.py:89-93`) |
| `ADMIN_API_KEY` | empty | yes for Gooclaim | `server/auth.py:19`; under 16 characters logs a warning |
| `AUTH_DISABLED` | false | no | `server/auth.py:20`; `1/true/yes/on` opens every route |

## API — storage

| Variable | Default | Required | Read in |
|---|---|---|---|
| `POSTGRES_HOST` | `postgres` | no | `server/main.py:107`, `server/db.py:14` |
| `POSTGRES_PORT` | `5432` | no | `server/main.py:108`, `server/db.py:15` |
| `POSTGRES_USER` | `postgres` | no | `server/main.py:110`, `server/db.py:16` |
| `POSTGRES_PASSWORD` | `postgres` (code); compose requires a value | yes | `server/main.py:111`, `server/db.py:17` |
| `POSTGRES_DB` | `postgres` | no | `server/main.py:109` — vector table's database |
| `POSTGRES_COLLECTION_NAME` | `memories` | no | `server/main.py:112` |
| `HISTORY_DB_PATH` | `/app/history/history.db` | no | `server/main.py:115` |

The app database (users, keys, logs, settings) is always `mem0_app`: a fixed name in
`server/db.py`, the one `server/init-db.sh` creates. It is not a setting.

## API — other

| Variable | Default | Required | Read in |
|---|---|---|---|
| `DASHBOARD_URL` | `http://localhost:3000` | set it | `server/main.py:161` — sole CORS origin; the public dashboard address. Passed from `.env` by compose |
| `MEM0_TELEMETRY` | `false` | no | `server/telemetry.py:24,33` and the mem0 library (the server sets the default before the library loads); `true` turns it on |
| `MEM0_TELEMETRY_STATE_PATH` | `/app/history/telemetry.json` | no | `server/telemetry.py:34` |
| `REQUEST_LOG_RETENTION_DAYS` | `30` | no | `server/scripts/prune_request_logs.py:17` |

## Compose

| Variable | Default | Purpose |
|---|---|---|
| `MEM0_BIND` | `127.0.0.1` | Host address the API (8888) and dashboard (3000) are published on. Loopback: the reverse proxy serves them over TLS. Set it only if the proxy cannot reach loopback |

Postgres is not published; for a shell use `docker compose exec postgres psql -U postgres`.

## Dashboard

| Variable | Compose value | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | from `.env`, default `http://localhost:8888` | API URL used by the browser (the public API address); substituted into the build at start by `entrypoint.sh` |
| `API_INTERNAL_URL` | `http://mem0:8000` (fixed) | API URL used server-side |
| `NEXT_PUBLIC_INSTANCE_NAME` | from `.env`, default `Gooclaim Memory` | Instance label |

## Config that is not in the environment

`POST /configure` (admin) merges a JSON patch into the running config and stores it in the
app database (`settings`, key `config_overrides`). On every start those overrides are
merged over `DEFAULT_CONFIG`, so they win over the environment. After any change to model
or gateway settings, check `GET /configure` (secrets are redacted) to see what is
actually in force.

The gateway is enforced in code (`server/gateway_policy.py`): `POST /configure` returns 400
for an override that sets an LLM or embedder provider other than `openai`, or sets
`api_key` or a base-URL key (`base_url`, `openai_base_url`, `openrouter_base_url`,
`azure_kwargs`, `http_client_proxies`, and the other providers' base URLs). A model name or
another setting may change. A stored override that would leave the gateway is logged and
not applied at start.

## Callers' settings (for reference)

`gooclaim-memory-mcp` reaches this API with `MEMORY_API_URL`, `MEMORY_API_KEY` (sent as
`X-API-Key`), `MEMORY_API_TIMEOUT_SECONDS` (default 30), and fixes the namespace with
`PRECEDENT_USER_ID` (default `gooclaim-precedent`) and `PRECEDENT_APP` (default
`precedent`, sent as `agent_id`).
