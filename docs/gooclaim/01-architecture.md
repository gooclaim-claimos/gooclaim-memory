# 01 — Architecture

## Components

Defined in `server/docker-compose.yaml`:

| Service | Build / image | Container port | Host port (compose) |
|---|---|---|---|
| `mem0` (API) | `server/Dockerfile`, context = repo root | 8000 | `${MEM0_BIND:-127.0.0.1}:8888` |
| `postgres` | `pgvector/pgvector` for Postgres 17, by digest | 5432 | not published |
| `mem0-dashboard` | `server/dashboard/Dockerfile` | 3000 | `${MEM0_BIND:-127.0.0.1}:3000` |

There is one API image, `server/Dockerfile`; compose builds it and runs it as built (no
bind mount of the source, no `--reload`). The image's own command does not run Alembic
migrations; the compose command does (see below). Every service has
`restart: unless-stopped`. The API has a Docker healthcheck on `GET /health`, and the
dashboard starts only once the API is healthy. Postgres is reachable only on the Docker
network (`postgres:5432`).

## The API process

`server/main.py` at import time:

1. Fails startup if `JWT_SECRET` is empty and `AUTH_DISABLED` is not set, if
   `MEM0_GATEWAY_USER` is empty, or if a provider key is set (`server/gateway_policy.py`,
   `check_environment`).
2. Builds `DEFAULT_CONFIG` (`server/main.py:119-138`):
   - `vector_store`: `pgvector` on `POSTGRES_*`, table `POSTGRES_COLLECTION_NAME`.
   - `llm`: provider `openai`, model `MEM0_DEFAULT_LLM_MODEL`, temperature 0.2.
   - `embedder`: provider `openai`, model `MEM0_DEFAULT_EMBEDDER_MODEL`.
   - `history_db_path`: `HISTORY_DB_PATH` (SQLite).
3. `server_state.initialize_state` merges any overrides saved in the app database
   (`settings` row `config_overrides`, written by `POST /configure`) over that config, and
   builds one `mem0.Memory`. A stored model or embedder override that would leave the
   gateway is logged and not applied.
4. Mounts the memory routes plus `/auth`, `/api-keys`, `/entities`, `/requests`.
5. CORS allows only `DASHBOARD_URL`.

The compose command for `mem0` waits until Postgres accepts connections, then runs:

```
alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8000
```

The `mem0` library is this repository's `mem0/`, installed into site-packages by
`server/Dockerfile` when the image is built. Nothing is installed at container start, and
PyPI's `mem0ai` is never used. A code change takes effect only through a rebuild.

## How model calls reach the gateway

mem0's OpenAI LLM uses `config.openai_base_url or OPENAI_BASE_URL or
https://api.openai.com/v1` (`mem0/llms/openai.py:52`); the embedder checks
`OPENAI_API_BASE` first, then `OPENAI_BASE_URL` (`mem0/embeddings/openai.py:23-28`).
Gooclaim sets:

- `OPENAI_BASE_URL` = the LiteLLM gateway's `/v1` URL
- `OPENAI_API_KEY` = this service's gateway key
- `MEM0_DEFAULT_LLM_MODEL` / `MEM0_DEFAULT_EMBEDDER_MODEL` = the gateway task names
  `memory.extract` / `memory.embed`; the Console maps each to a real model
- `MEM0_GATEWAY_USER` = `system` (the compose default): the platform's own work

The code enforces the gateway (`server/gateway_policy.py`):

- `openai` (the gateway's wire format) is the only LLM and embedder provider;
  `GET /configure/providers` lists only it, and no other provider SDK is installed.
- `POST /configure` returns 400 for an override that changes the provider or sets
  `api_key` or a base-URL key (`base_url`, `openai_base_url`, `azure_kwargs`, and so on).
- Stored overrides that would do the same are not applied at start.
- The server refuses to start without `MEM0_GATEWAY_USER`, or with `ANTHROPIC_API_KEY`,
  `GOOGLE_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` or `AZURE_OPENAI_API_KEY` set.

Model calls happen on:

- `POST /memories` with `infer` true (fact extraction, LLM) and always for embedding;
- `POST /search` (embedding of the query);
- `PUT /memories/{id}` with new text (embedding);
- `POST /generate-instructions` (LLM).

Precedent writes with `infer=False`, so its traffic is embedding calls only. Every
extraction and embedding call sends `user=<MEM0_GATEWAY_USER>`
(`mem0/gooclaim_gateway.py`), so the gateway meters, budgets and audits it under that name.

## Data flow for Precedent

```
activation in connector-hub
  └─ POST memory-mcp /v1/memory/add  (infer=false, metadata = column key, field, tenant ref)
       └─ POST /memories  {messages, user_id, agent_id, metadata, infer:false}
            └─ embed text via gateway ─▶ insert row in pgvector table; history in SQLite

agent drafting a mapping (mapping MCP)
  └─ POST memory-mcp /v1/memory/search  (one search per column)
       └─ POST /search {query, user_id, agent_id, top_k}
            └─ embed query via gateway ─▶ nearest rows
  └─ mapping MCP filters by exact column key in metadata, counts distinct tenant refs
```

## Storage

- Postgres database `POSTGRES_DB`: vector table (HNSW index by default, 1536 dimensions
  by default).
- Postgres database `mem0_app` (a fixed name in `server/db.py`, created by
  `server/init-db.sh`): users, API keys,
  request logs, refresh-token ids, settings.
- SQLite file `HISTORY_DB_PATH`: per-memory change history.
