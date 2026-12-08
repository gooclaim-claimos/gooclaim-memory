# 08 — Testing

## Gooclaim's guard tests

Every fork deviation is guarded (branding only in that the mem0-cloud upsell stays gone) by a test in the root `tests/` folder, so
an upstream merge that drops one fails:

| File | Guards |
|---|---|
| `tests/test_gooclaim_mem0_comes_from_this_repo.py` | `server/requirements.txt` never names `mem0ai`; the compose start command installs nothing; one image (`dev.Dockerfile` gone) that installs the checkout's `mem0/`, with no `--reload`; `.dockerignore` keeps `.env` files, `.git` and `server/history` out; the `litellm` cap |
| `tests/test_gooclaim_deployment.py` | Every service restarts after a reboot; the API waits for Postgres and runs `server/Dockerfile` without `--reload` or a bind mount; API and dashboard published on `MEM0_BIND` only, Postgres not published; `DASHBOARD_URL`, `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_INSTANCE_NAME` come from `.env`; telemetry off by default (server and library) and `MEM0_GATEWAY_USER` defaulted; the API healthcheck and the dashboard's wait for it; no provider SDK in `server/requirements.txt`; the sample env names the gateway and no provider key; the app database name is fixed where `init-db.sh` creates it; no mem0-cloud upsell in the dashboard |
| `tests/test_gooclaim_gateway.py` | Extraction and embedding calls send `user=system`; a blank `MEM0_GATEWAY_USER` is no user; the server refuses to start without it or with a provider key; `POST /configure` overrides that change the provider or set a key or base URL are refused while a model name may change; a stored override that leaves the gateway is not applied |

They read files or use recording stubs, so they need no Postgres, gateway or model access.
They import this repository's `mem0`, so run them in an environment where it is installed
(the Hatch dev environment below).

## Upstream server tests

Upstream's tests that cover the server Gooclaim runs, also in `tests/`:

| File | Covers |
|---|---|
| `tests/test_server_auth.py` | Auth modes through FastAPI's TestClient (admin key, API keys, disabled mode, CRUD through auth) |
| `tests/test_server_params.py` | Request parameters passed through to `mem0.Memory` |
| `tests/test_api_keys_router.py` | `/api-keys` router |

They patch `Memory.from_config`, so they need no Postgres or model access, but the server
refuses to start without its environment: set `JWT_SECRET`, `OPENAI_BASE_URL` and
`MEM0_GATEWAY_USER` when you run them.

## Running

From the repo root, with [Hatch](https://hatch.pypa.io/):

```bash
hatch run dev_py_3_12:pytest tests/test_gooclaim_*.py   # the fork's guards
make test                                   # hatch run test -> pytest tests/ (whole suite)
hatch run dev_py_3_12:pytest tests/test_server_auth.py tests/test_server_params.py tests/test_api_keys_router.py
make lint                                   # ruff check
```

The Hatch dev environments install the `llms` extra, so they resolve `litellm` within the
fork's `<1.107.0` cap.

There is no server CI for Gooclaim branches. Run the guard tests and the server tests
locally before pushing to `release/dev`.

## End-to-end check on dev

The meaningful proof is a round trip through the real stack:

1. Through the memory MCP (or directly with `X-API-Key`), `POST /memories` a synthetic
   memory with `infer=false` into a test namespace (not Precedent's).
2. `POST /search` for it and confirm it comes back with a score.
3. Confirm the gateway logged the embedding call under this service's key, with user
   `system`.
4. `DELETE /memories/{id}` to remove it.

Never use real tenant data for this.
