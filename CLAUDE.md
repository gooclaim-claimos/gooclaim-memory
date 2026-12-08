# CLAUDE.md — gooclaim-memory

Gooclaim's fork of upstream mem0 (`upstream` = mem0ai/mem0), run as **Gooclaim Memory**
on dev. Gooclaim runs only the `server/` stack (FastAPI API + Next.js dashboard +
pgvector Postgres). For upstream internals (SDK, providers, CLIs, plugins, upstream CI)
read `AGENTS.md` and `LLM.md` — they describe upstream, not Gooclaim's use.

Gooclaim docs: `README.md` and `docs/gooclaim/`. Everything else under `docs/` is
upstream's Mintlify site — do not edit it.

## What Gooclaim uses it for

- One consumer: **Precedent**, the cross-tenant mapping memory. connector-hub writes
  approved column mappings (`infer=False`); the mapping MCP recalls them.
- The only direct caller is `gooclaim-memory-mcp` (`gooclaim-mcp-server/services/memory`),
  using `POST /memories`, `POST /search`, `GET /memories`, `DELETE /memories/{id}` with
  `X-API-Key` = `ADMIN_API_KEY`.
- NOT conversation memory, NOT member profiles, NOT `openmemory/`.

## Fork changes (keep them small and marked)

`git log --oneline upstream/main..HEAD` — the changes on top of upstream `42cf18c`. This is
the one list; `README.md` and `docs/gooclaim/09-development.md` carry the same rows. Code and
deployment changes are marked in their files (`GOOCLAIM DEVIATION` or `Gooclaim:` comments)
and guarded by `tests/test_gooclaim_*.py`; an upstream merge must keep those tests green.

- **One image** (`server/Dockerfile`, `server/docker-compose.yaml`): compose builds
  `server/Dockerfile` — `libpq5`, `psycopg[binary]` (pinned in `server/requirements.txt`),
  no `--reload`, no bind mount of `server/` over `/app`. `dev.Dockerfile` is deleted. A code
  change means a rebuild.
- **mem0 from this repo** (`server/requirements.txt`, `server/Dockerfile`, compose, root
  `.dockerignore`): the image installs THIS checkout's `mem0/`, never PyPI's `mem0ai`;
  nothing is installed at container start; `.env` never enters an image.
- **litellm cap** (`pyproject.toml`): `litellm>=1.83.7,<1.107.0` (1.107.0 was a
  compromised release).
- **Gateway only** (`mem0/gooclaim_gateway.py`, `mem0/llms/openai.py`,
  `mem0/embeddings/openai.py`, `server/gateway_policy.py`, `server/main.py`,
  `server/server_state.py`, `server/requirements.txt`): every extraction and embedding call
  sends `user=<MEM0_GATEWAY_USER>`; `openai` (the gateway) is the only provider;
  `POST /configure` refuses a provider change or an `api_key` / base-URL key (400); stored
  overrides that would leave the gateway are not applied at start; the server refuses to
  start without `OPENAI_BASE_URL` or `MEM0_GATEWAY_USER`, with `OPENAI_API_BASE` elsewhere,
  or with a provider key in the env; the reranker and nested configs are checked too. No
  `anthropic` or `google-generativeai` SDK. No usage label is sent: memory's tasks are filed
  as `other`, which is how the platform reads a call without one (gooclaim-shared
  `ai_usage.read_label`), and its own gateway key names the service.
- **Restart policy and database wait** (compose): every service `restart: unless-stopped`;
  the API waits for Postgres before `alembic upgrade head`.
- **Loopback ports** (compose): API (8888) and dashboard (3000) published on
  `${MEM0_BIND:-127.0.0.1}`; Postgres not published.
- **Settings from `.env`** (compose, `server/.env.example`): `DASHBOARD_URL`,
  `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_INSTANCE_NAME`; the sample names the gateway and no
  provider key.
- **Telemetry off** (compose, `server/telemetry.py`): `MEM0_TELEMETRY` defaults to `false`
  for the server and the mem0 library.
- **Health** (`server/main.py`, compose): `GET /health` (no key, liveness), a Docker
  healthcheck on it; the dashboard waits for the API to be healthy.
- **Fixed app database** (`server/db.py`): `mem0_app`, no longer the `APP_DB_NAME` setting.
- **Branding** (`server/main.py`, `server/dashboard/**`): "Gooclaim Memory API" OpenAPI
  title; dashboard branding; "Cloud features (Pro)" nav, mem0-cloud upsell pages
  (analytics, categories, export, webhooks), locked-page and upgrade banners removed; the
  login page describes the mapping precedent.
- **Guard tests** (`tests/test_gooclaim_*.py`): every deviation above (branding: the mem0-cloud
  upsell must not come back; the look itself is not tested).
- **Fork notes**: `GOOCLAIM-FORK.md`.

## Layout that matters

```
server/main.py          app, DEFAULT_CONFIG (pgvector + openai LLM/embedder), memory routes
server/auth.py          Bearer JWT | X-API-Key (dashboard key or ADMIN_API_KEY) | AUTH_DISABLED
server/server_state.py  builds mem0.Memory; merges `settings.config_overrides` from Postgres
server/db.py models.py  app DB (`mem0_app`, fixed): users, api_keys, request_logs, refresh_token_jtis, settings
server/alembic/         migrations 001-006 for the app DB
server/docker-compose.yaml  mem0 (server/Dockerfile) + postgres (pgvector:pg17) + mem0-dashboard
server/gateway_policy.py  the gateway rule: provider, /configure refusal, startup checks
mem0/gooclaim_gateway.py  the gateway `user` every model call sends
server/dashboard/       Next.js UI
```

## Model calls

`DEFAULT_CONFIG` uses provider `openai` for both LLM and embedder. mem0's OpenAI LLM reads
`OPENAI_BASE_URL`; its embedder reads `OPENAI_API_BASE` then `OPENAI_BASE_URL`. Gooclaim
sets `OPENAI_BASE_URL` to the LiteLLM gateway and `OPENAI_API_KEY` to this service's gateway
key; `MEM0_DEFAULT_LLM_MODEL` / `MEM0_DEFAULT_EMBEDDER_MODEL` are gateway task names
(`memory.extract` / `memory.embed`), mapped to real models in the Console.

Enforced in code (`server/gateway_policy.py`): `openai` is the only provider,
`POST /configure` cannot change it or set a key or address, stored overrides that would do
so are dropped at start, and startup fails without `MEM0_GATEWAY_USER` or with
`ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` or
`AZURE_OPENAI_API_KEY` set. Every call sends `user=<MEM0_GATEWAY_USER>` (compose default
`system`, the platform's own work), so the gateway meters and audits it.

## Commands

```bash
# server stack (from server/)
make up | make down | make health | make logs
make bootstrap                      # first admin + API key from the terminal
make prune-logs                     # trims request_logs (REQUEST_LOG_RETENTION_DAYS)
make reset-admin-password EMAIL=... PASSWORD=...

# tests (repo root, Hatch)
hatch run dev_py_3_12:pytest tests/test_gooclaim_*.py   # the fork's guards
make test                           # hatch run test -> pytest tests/
hatch run dev_py_3_12:pytest tests/test_server_auth.py tests/test_server_params.py tests/test_api_keys_router.py
make lint                           # ruff
```

## Non-negotiable rules

- Every model call through the LiteLLM gateway. The server enforces it
  (`server/gateway_policy.py`); never weaken that check or add a provider SDK.
- Precedent namespace (`user_id` + `agent_id`) is fixed by the memory MCP, never by a caller.
  A per-tenant consumer gets its own namespace.
- Never store tenant row values or member data; column names and codes only.
- `MEM0_TELEMETRY=false` in any Gooclaim environment (the default).
- Never `AUTH_DISABLED=true` outside a laptop.
- Docs: English only; no secrets, IPs, hostnames, account ids or task ids in README/docs.
- Never commit changes you did not write; never commit `.env`.

## Do not touch without discussion

- Upstream code outside `server/` and the marked deviations — keep the diff rebase-friendly.
- `server/alembic/` migrations (upstream-owned chain).
- The `litellm` upper bound in `pyproject.toml`.
- `docs/` outside `docs/gooclaim/`; `AGENTS.md`, `LLM.md` (upstream files).

## Branches and merging upstream

`release/dev` is the default and deployable branch. `main` mirrors upstream (still at the
fork base). Flow: `feature|fix|chore|docs/<x>` → `release/dev` → `release/uat` →
`release/prd`. To adopt upstream: fetch `upstream`, update `main`, merge into
`release/dev`, re-check every fork change above survived (`pytest tests/test_gooclaim_*.py`).
No server CI — run tests locally.

## Deployment (dev)

The `server/` stack runs as Docker Compose containers on a dev EC2 instance (AWS). It is
not deployed through the platform's per-service deploy script; the platform's direct-AI
`audit` check covers its containers. Its `.env` lives on the instance. The API and dashboard
listen on the instance's loopback; a reverse proxy on the instance serves them over TLS.
No Kubernetes, no Azure, no Key Vault.
