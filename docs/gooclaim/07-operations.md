# 07 — Operations

## Health

| Check | How |
|---|---|
| API alive | `GET /health` returns `{"status": "ok"}`, no key needed; Docker's healthcheck runs it (`docker compose ps` shows `healthy`). `make health` checks the same `GET /health` |
| API answering and key accepted | `GET /memories?user_id=<ns>&agent_id=<ns>&top_k=1` with `X-API-Key` — the same probe the memory MCP's `/ready` uses |
| Dashboard | `GET /api/health` on the dashboard |
| Postgres | `docker compose exec -T postgres pg_isready`; shell: `docker compose exec postgres psql -U postgres` (Postgres is not published on the host) |
| Effective config | `GET /configure` (admin or key; secrets redacted) |

`/health` is liveness only. Readiness (key accepted, database answering) is the memory
MCP's `/ready`.

## Admin tasks (from `server/`)

| Task | Command |
|---|---|
| Logs | `make logs` |
| First admin + API key without the wizard | `make bootstrap` |
| Reset an admin password | `make reset-admin-password EMAIL=... PASSWORD=...` |
| Trim request logs | `make prune-logs` (keeps `REQUEST_LOG_RETENTION_DAYS`, default 30); not scheduled by default |
| Stop | `make down` |
| Delete all data | `make clean` — removes the Postgres volume |

## State to know about

- **Memories**: Postgres `POSTGRES_DB`, table `POSTGRES_COLLECTION_NAME`.
- **Runtime config overrides**: app database (`mem0_app`), `settings.config_overrides`.
  These beat the environment at every start, except a model or embedder override that
  would leave the gateway, which is logged ("Stored ... override would leave the gateway;
  not applied") and skipped. If a model change in `.env` seems to have no effect, look
  here first (`GET /configure`).
- **History**: SQLite at `HISTORY_DB_PATH` inside the `server/history` bind mount.
- **Request log**: `request_logs` grows with every request (health and docs paths are
  skipped) until pruned.

## Common failures

| Symptom | Likely cause |
|---|---|
| API exits at start with "JWT_SECRET is required" | `JWT_SECRET` empty and auth enabled |
| API exits at start with "MEM0_GATEWAY_USER is required" | `MEM0_GATEWAY_USER` empty or unset |
| API exits at start with "Provider keys go around the gateway" | A provider key (`ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `AZURE_OPENAI_API_KEY`) is set in `.env`; remove it |
| `POST /configure` returns 400 "Model calls go through the platform gateway only" | The override changes the provider or sets a key or base URL; only model names and other settings may change |
| A code change on the instance has no effect | The source is baked into the image; rebuild with `docker compose up -d --build` |
| Dashboard does not start | It waits for the API to be healthy; check the API's log and `GET /health` |
| Every route 401 | No `ADMIN_API_KEY` and no admin user; or the caller's key is wrong |
| `POST /memories` or `/search` returns 5xx | Gateway unreachable, gateway key invalid, or the task name not mapped for this key on the gateway. Check the API log (request id in `X-Request-ID`) and the gateway's logs |
| LLM calls rejected for an unsupported parameter | mem0 sends `temperature`/`top_p`; some models reject them. The gateway must drop unsupported params for the task name used |
| "no pq wrapper available" | An image without libpq. The one image (`server/Dockerfile`) installs `libpq5`, and `server/requirements.txt` pins `psycopg[binary]`, which bundles it; rebuild |
| Memory MCP `/ready` fails, API fine | Wrong `MEMORY_API_URL` or `MEMORY_API_KEY` in the memory MCP |
