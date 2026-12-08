# 11 — Security

## Access

- Auth is on by default. `AUTH_DISABLED=true` opens every route and is for a laptop only.
- Services use `X-API-Key`. Gooclaim's memory MCP sends `ADMIN_API_KEY`, which carries the
  admin role: it can also call `POST /configure`, bulk delete and `/reset`. The memory MCP
  limits what callers can do by exposing only add, search, list and delete-by-id.
- Dashboard users sign in with email and password (bcrypt), get 30-minute JWTs and
  single-use 30-day refresh tokens. Register, login and refresh are rate-limited per IP
  (5, 10 and 20 per minute).
- Dashboard API keys are stored only as bcrypt hashes; the full key is shown once.
- This server does not use `gooclaim-auth` tokens. Gooclaim identity is enforced one hop
  earlier, by the memory MCP's auth middleware.
- `GET /health` is the only route that needs no key; it returns `{"status": "ok"}` and
  reads nothing.

## Network

- The API (8888) and dashboard (3000) are published only on the instance's loopback
  (`MEM0_BIND`, default `127.0.0.1`); the reverse proxy on the instance serves them over
  TLS. Do not set `MEM0_BIND` to `0.0.0.0`: the API itself speaks plain HTTP.
- Postgres is not published at all; only the API reaches it, on the Docker network.

## Secrets

Secrets reach the containers as environment variables from the instance's `server/.env`:
`OPENAI_API_KEY` (this service's LiteLLM gateway key, never a provider key), `JWT_SECRET`,
`ADMIN_API_KEY`, `POSTGRES_PASSWORD`. The file is never committed. `GET /configure`
redacts keys named like `api_key`, `password`, `secret`, `token`.

## Model access

All model traffic goes to the LiteLLM gateway (`OPENAI_BASE_URL`), and the code enforces
it (`server/gateway_policy.py`):

- `openai`, the gateway's wire format, is the only provider; no Anthropic or Google SDK is
  installed in the image.
- `POST /configure` returns 400 for an override that changes the LLM or embedder provider
  or sets `api_key` or a base-URL key; a stored override that would do so is not applied
  at start.
- The server refuses to start with `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `GEMINI_API_KEY`,
  `OPENROUTER_API_KEY` or `AZURE_OPENAI_API_KEY` set, or without `MEM0_GATEWAY_USER`.
- Every extraction and embedding call sends `user=<MEM0_GATEWAY_USER>` (`system`), so the
  gateway meters, budgets and audits it.

The platform's direct-AI `audit` check also flags provider keys in running containers.

## Data rules

- Precedent stores schema, not member data: column names, canonical fields, a tenant's own
  code values, and a one-way tenant reference. Never a value from a tenant's file.
- The namespace is fixed by the memory MCP. A future consumer whose memories are about
  people must get a separate namespace that never crosses tenants.
- Memory text also lands in the SQLite history file and in Postgres; both must be treated
  as the same sensitivity as the memories.

## Telemetry

Telemetry is off unless `MEM0_TELEMETRY=true`, for both the server (`server/telemetry.py`)
and the mem0 library: compose defaults it to `false`, and `server/telemetry.py` sets the
same default before the library loads. When on, both send anonymous events to mem0's
PostHog project, and the server's onboarding events carry the admin's email domain and the
setup wizard's use-case text. Gooclaim environments leave it off.

## Supply chain

- `pyproject.toml` caps `litellm` below 1.107.0 (a compromised release). The server image
  does not install the `llms` extra, so this guards development installs of this tree.
- The server runs this repository's own `mem0/`, installed into the image from the checked-out
  commit; `server/requirements.txt` does not name `mem0ai` and the compose start command installs
  nothing (`tests/test_gooclaim_mem0_comes_from_this_repo.py`). Other dependencies are still
  version ranges, resolved at build time.
- Compose runs the one image as built: no bind mount of `server/` and no `--reload`, so code
  edited on the instance does not run until the image is rebuilt; build from a clean
  checkout of the reviewed commit, since the build reads the working tree.
- A root `.dockerignore` keeps `.env` files, `.git` and `node_modules` out of the images.
