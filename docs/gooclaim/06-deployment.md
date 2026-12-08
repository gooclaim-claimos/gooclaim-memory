# 06 — Deployment

## Where it runs

Only on **dev**, on AWS: the `server/` stack (API, dashboard, pgvector Postgres) runs as
Docker containers on a dev EC2 instance, managed with Docker Compose. There is no UAT or
production deployment, and nothing runs on Kubernetes, Azure or Azure Key Vault.

Unlike Gooclaim's own services, this stack is **not** deployed through the platform's
per-service deploy script. The platform's direct-AI check (`gooclaim-infra`,
`scripts/no_direct_ai.py`) covers it only in its `audit` mode, which inspects every
running container for provider keys.

## Deploying a change

1. Merge to `release/dev` and run the tests locally (there is no server CI).
2. On the instance, bring the stack's code to the `release/dev` commit (ship only
   git-tracked files, for example from `git archive`; never copy a local `.env`).
3. Keep the instance's own `server/.env` (mode 600). It holds the gateway key, Postgres
   password, `JWT_SECRET` and `ADMIN_API_KEY`, and must not be committed or printed.
4. From `server/`: `docker compose up -d --build`. The source is baked into the one
   image (`server/Dockerfile`); nothing is mounted over it, so every code change needs this
   rebuild. The `mem0` service waits for Postgres, then runs `alembic upgrade head` before
   uvicorn, so app-database migrations apply on start.
5. Verify (see [07-operations](07-operations.md)): `docker compose ps` shows the API
   healthy (its healthcheck calls `GET /health`), `GET /configure` shows the task names
   `memory.extract` / `memory.embed` (the gateway's address is read from the environment,
   so it is not in the configuration), and the memory MCP's `/ready` is healthy.

## Required environment on dev

`OPENAI_API_KEY` (this service's gateway key), `OPENAI_BASE_URL` (gateway `/v1`),
`MEM0_GATEWAY_USER=system`, `MEM0_DEFAULT_LLM_MODEL=memory.extract`,
`MEM0_DEFAULT_EMBEDDER_MODEL=memory.embed`, `JWT_SECRET`, `ADMIN_API_KEY`,
`POSTGRES_PASSWORD`, and `DASHBOARD_URL` and `NEXT_PUBLIC_API_URL` set to the public
dashboard and API addresses. Compose passes these from `server/.env`.

Defaults that need nothing: `MEM0_TELEMETRY` (`false`), `NEXT_PUBLIC_INSTANCE_NAME`
(`Gooclaim Memory`), `MEM0_BIND` (`127.0.0.1`). The server refuses to start without
`OPENAI_BASE_URL` or `MEM0_GATEWAY_USER`, with `OPENAI_API_BASE` set to another address,
or with any provider key set to a non-empty value.

## Before the first deploy of this layout

- The compose project is `gooclaim-memory` (in the file), the live stack's own name, so
  `docker compose up` reuses its containers and database volume. Check that no override
  file on the instance publishes ports or mounts `server/` again.
- The reverse proxy must proxy to `127.0.0.1:8888` (API) and `127.0.0.1:3000`
  (dashboard): both are published on the loopback only.
- The memory MCP's `MEMORY_API_URL` must be the API's TLS address (a container on another
  network, or another host, cannot reach the loopback).
- In `server/.env`: remove any provider key; set `OPENAI_BASE_URL`.
- Read `settings.config_overrides` in the `mem0_app` database: a stored model or embedder
  override that names another provider or carries a key is dropped at start.

## Network

The API (host port 8888) and dashboard (3000) are published on the instance's loopback
(`MEM0_BIND`, default `127.0.0.1`); the reverse proxy on the instance serves them over
TLS. Set `MEM0_BIND` only if the proxy cannot reach loopback. Postgres is not published:
only the API reaches it, on the Docker network. The memory MCP reaches the API through its
configured `MEMORY_API_URL`.

## Rollback

- Code: check out the previous `release/dev` commit on the instance and
  `docker compose up -d --build` again.
- Data: the Postgres volume (`postgres_db`) and the `server/history` directory survive
  `docker compose down`; `docker compose down -v` (`make clean`) deletes the volume and
  every memory. Migrations have no automated down-path in this flow; back up the database
  before applying new ones.

## Notes

- The image runs the `mem0/` and `server/` code of the commit it was built from; a restart
  changes nothing. To change either, change this repository and rebuild.
- `server/Dockerfile` builds from the repository root (`docker build -f server/Dockerfile .`).
  Its own command does not run migrations; compose's does. If the image is run without
  compose, run `alembic upgrade head` separately.
- Every service restarts after a reboot (`restart: unless-stopped`).
