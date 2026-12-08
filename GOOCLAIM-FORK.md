# GOOCLAIM — Fork Notes

`mem0` is a **fork** of the upstream [mem0ai/mem0](https://github.com/mem0ai/mem0),
deployed as **Gooclaim Memory** (the mapping precedent store: `mem0` API + `mem0-dashboard`
+ pgvector Postgres, from `server/`). Gooclaim's changes are small and marked
(`GOOCLAIM DEVIATION` or `Gooclaim:` comments); the full list is in `README.md`
("How This Fork Differs From Upstream"), `CLAUDE.md` and `docs/gooclaim/09-development.md`.

## Branch strategy (Gooclaim)
- **`main`** — upstream mirror. Sync upstream here; do NOT put Gooclaim changes on main.
- **`release/dev`** (default) — deployable dev branch: upstream + Gooclaim changes. Maintainer direct-push; others PR + review.
- **`release/uat` / `release/prd`** — promotion branches (PR + review/approval).
- **`develop`** — older integration branch; no longer part of the flow.

Flow for our changes: `feature/fix/chore/docs/* → release/dev → release/uat → release/prd`.
Pull upstream into `main`, then merge `main → release/dev` to adopt upstream updates.

## Deploy
- Dev only, on AWS: the `server/` stack runs as Docker Compose containers on a dev EC2
  instance (one image, built from `server/Dockerfile`). No Kubernetes, no Azure.
- The API and dashboard are published on the instance's loopback; a reverse proxy serves
  them over TLS. Postgres is not published.
- Every model call goes through the platform's LiteLLM gateway (`OPENAI_BASE_URL` +
  this service's gateway key, task names `memory.extract` / `memory.embed`); the server
  refuses provider keys and provider overrides.
- Secrets live in the instance's `server/.env` (never committed, never in an image).

## Push gate
No server CI on the Gooclaim side. Run `pytest tests/test_gooclaim_*.py` (and the server
tests, see `docs/gooclaim/08-testing.md`) before pushing. Keep changes minimal +
rebase-friendly against upstream.

## Do not
- Don't edit upstream's docs (`docs/` outside `docs/gooclaim/`, `AGENTS.md`, `LLM.md`).
  Gooclaim documentation lives in `README.md`, `CLAUDE.md`, this file and `docs/gooclaim/`;
  `server/README.md` is upstream's with Gooclaim-relevant corrections only.
- Don't commit secrets; `.env` stays on the instance.
