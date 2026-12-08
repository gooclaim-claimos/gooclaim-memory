# 09 — Development

## Branches

| Branch | State |
|---|---|
| `release/dev` | Default and deployable. Upstream `42cf18c` + every Gooclaim change below |
| `release/uat` | Behind `release/dev`: has only the first customizations commit and the fork notes |
| `release/prd` | Behind `release/dev`: has only the first customizations commit |
| `develop` | Older integration branch: has only the first customizations commit |
| `main` | Upstream mirror, still at `42cf18c` (not synced since the fork) |

Flow for Gooclaim changes: `feature|fix|chore|docs/<x>` → `release/dev` → `release/uat` →
`release/prd`. No Gooclaim changes on `main`.

## Fork changes

`git log --oneline upstream/main..HEAD` lists the commits. This is the same list as in
`README.md` and `CLAUDE.md`; keep the three in step.

| Change | Files |
|---|---|
| **One image**: compose builds `server/Dockerfile` (`libpq5`, `psycopg[binary]`, no uvicorn `--reload`, no bind mount of `server/` over `/app`); `dev.Dockerfile` is deleted, so a code change means a rebuild | `server/Dockerfile`, `server/docker-compose.yaml`, `server/requirements.txt` |
| **mem0 from this repository**: the image installs this checkout's `mem0/`, never PyPI's `mem0ai`; nothing is installed at container start; `.env` files never enter an image | `server/requirements.txt`, `server/Dockerfile`, `server/docker-compose.yaml`, `.dockerignore` |
| **litellm cap**: `litellm>=1.83.7,<1.107.0` in the `llms` extra (1.107.0 was a compromised release) | `pyproject.toml` |
| **Gateway only**: every extraction and embedding call sends `user=<MEM0_GATEWAY_USER>`; `openai` (the gateway) is the only provider; `POST /configure` refuses a provider change or a key/address override; stored overrides that would leave the gateway are not applied; the server refuses to start without `MEM0_GATEWAY_USER` or with a provider key set; no Anthropic or Google SDK installed | `mem0/gooclaim_gateway.py`, `mem0/llms/openai.py`, `mem0/embeddings/openai.py`, `server/gateway_policy.py`, `server/main.py`, `server/server_state.py`, `server/requirements.txt` |
| **Restart policy and database wait**: every service `restart: unless-stopped`; the API waits for Postgres before migrating | `server/docker-compose.yaml` |
| **Loopback ports**: API and dashboard published on `${MEM0_BIND:-127.0.0.1}`; Postgres not published | `server/docker-compose.yaml` |
| **Settings from `.env`**: `DASHBOARD_URL`, `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_INSTANCE_NAME`; the sample env names the gateway and no provider key | `server/docker-compose.yaml`, `server/.env.example` |
| **Telemetry off by default**, for the server and the mem0 library | `server/docker-compose.yaml`, `server/telemetry.py` |
| **Health**: `GET /health` (liveness, no key) with a Docker healthcheck; the dashboard waits for the API to be healthy | `server/main.py`, `server/docker-compose.yaml` |
| **Fixed app database**: `mem0_app`, no longer a setting | `server/db.py` |
| **Branding**: OpenAPI title "Gooclaim Memory API"; dashboard branding; the "Cloud features (Pro)" nav, the mem0-cloud upsell pages (analytics, categories, export, webhooks) and their banners removed; the login page describes the mapping precedent | `server/main.py`, `server/dashboard/**` |
| **Guard tests** for every deviation above (branding: only that the mem0-cloud upsell stays gone) | `tests/test_gooclaim_*.py` |
| Fork notes | `GOOCLAIM-FORK.md` |

Rules for new changes:

- Change as little upstream code as possible; prefer configuration.
- Mark every deviation in the file (`GOOCLAIM DEVIATION` comment) so a merge does not drop
  it silently, and add a guard to `tests/test_gooclaim_*.py`.
- Add the change to the list above, in `README.md` and in `CLAUDE.md`.
- Gooclaim documentation goes in `README.md`, `CLAUDE.md` and `docs/gooclaim/` only.

## Merging upstream

```bash
git fetch upstream
git checkout main && git merge --ff-only upstream/main && git push origin main
git checkout release/dev && git merge main      # or a feature branch off release/dev
```

Then check, in order:

1. `hatch run dev_py_3_12:pytest tests/test_gooclaim_*.py` is green: it covers the
   `litellm` cap, the one image, mem0 from this repository, the gateway and the compose
   settings (see [08-testing](08-testing.md)).
2. Upstream changes to `mem0/llms/openai.py` or `mem0/embeddings/openai.py` keep the
   `user` line, and a new upstream provider or base-URL key is added to
   `server/gateway_policy.py` if it could route around the gateway.
3. `server/main.py` still has the Gooclaim title and `/health` (title conflicts are
   cosmetic).
4. Dashboard branding files, the removed Pro nav (`main-nav.tsx`) and the removed upsell
   pages — upstream edits to the dashboard will conflict here most often.
5. `README.md` / `CLAUDE.md`: keep Gooclaim's versions; upstream's are in `AGENTS.md` and
   upstream's own history.
6. Any change to `server/main.py` `DEFAULT_CONFIG`, `server/auth.py`, `server/alembic/`,
   or the routes the memory MCP calls (`/memories`, `/search`) — re-run the server tests
   and the end-to-end check in [08-testing](08-testing.md).

## GOOCLAIM-FORK.md

Short fork notes: branch strategy, how dev is deployed, the push gate, and what not to
edit. It points to the change list above rather than repeating it.
