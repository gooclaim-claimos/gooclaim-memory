"""GOOCLAIM DEVIATION guard: the deployment files keep what CLAUDE.md says a merge must keep.

🔴 The fork's one guard test checked only that mem0 comes from the checkout (MEMORY-04 L015);
a merge from upstream could drop the restart policy, the database wait, the loopback ports
or the telemetry default with every test green. Each deviation is asserted here.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = (ROOT / "server" / "docker-compose.yaml").read_text()


def _code(text: str) -> str:
    """`text` without its comment lines — what runs, not what the comments explain."""
    return "\n".join(line for line in text.splitlines() if not line.strip().startswith("#"))


def _service(name: str) -> str:
    """The compose text of one service: from its key to the next top-level service key."""
    match = re.search(rf"^  {re.escape(name)}:\n(.*?)(?=^  [\w-]+:\n|^\S)", COMPOSE, re.M | re.S)
    assert match, name
    return match.group(1)


def test_every_service_comes_back_after_a_reboot() -> None:
    for name in ("mem0", "postgres", "mem0-dashboard"):
        assert "restart: unless-stopped" in _service(name), name


def test_logs_are_rotated_and_the_database_image_cannot_change_by_itself() -> None:
    """INFRA-15: 50 MB x 3 for each; a moved tag once meant another Debian under a live database."""
    assert 'max-size: "50m"' in COMPOSE and 'max-file: "3"' in COMPOSE
    for name in ("mem0", "postgres", "mem0-dashboard"):
        assert "logging: *rotated" in _service(name), name
    assert re.search(r"image: pgvector/pgvector:[\w.-]+-pg17-bookworm@sha256:[0-9a-f]{64}$", _service("postgres"), re.M)


def test_the_api_waits_for_its_database_and_runs_the_reviewed_commit() -> None:
    api = _service("mem0")
    assert 'socket.create_connection((\\"postgres\\", 5432)' in api
    assert "dockerfile: server/Dockerfile" in api
    assert "--reload" not in _code(api) and ".:/app" not in _code(api)


def test_nothing_is_published_beyond_the_boxs_loopback() -> None:
    """MEMORY-02 L001/L002: the API and dashboard on MEM0_BIND (127.0.0.1); Postgres not at all."""
    assert '"${MEM0_BIND:-127.0.0.1}:8888:8000"' in _service("mem0")
    assert '"${MEM0_BIND:-127.0.0.1}:3000:3000"' in _service("mem0-dashboard")
    assert "ports:" not in _service("postgres")


def test_hosts_and_names_come_from_the_env_file() -> None:
    """MEMORY-02 L006: a value fixed in compose's environment: beats .env, so none is fixed."""
    assert "DASHBOARD_URL=${DASHBOARD_URL:-" in COMPOSE
    assert "NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL:-" in COMPOSE
    assert "NEXT_PUBLIC_INSTANCE_NAME=${NEXT_PUBLIC_INSTANCE_NAME:-Gooclaim Memory}" in COMPOSE


def test_telemetry_is_off_unless_asked_for_and_calls_name_the_platform() -> None:
    assert "MEM0_TELEMETRY=${MEM0_TELEMETRY:-false}" in COMPOSE
    assert "MEM0_GATEWAY_USER=${MEM0_GATEWAY_USER:-system}" in COMPOSE
    telemetry = (ROOT / "server" / "telemetry.py").read_text()
    assert 'os.environ.setdefault("MEM0_TELEMETRY", "false")' in telemetry
    assert telemetry.index("setdefault") < telemetry.index("import mem0")


def test_a_hung_api_is_marked_unhealthy() -> None:
    assert "/health" in _service("mem0") and "healthcheck:" in _service("mem0")
    assert re.search(r"mem0:\n\s+condition: service_healthy", _service("mem0-dashboard"))


def test_no_provider_sdk_is_installed_in_the_server() -> None:
    names = (ROOT / "server" / "requirements.txt").read_text()
    assert not re.search(r"^(anthropic|google-generativeai)\b", names, re.M)


def test_the_sample_env_names_the_gateway_and_no_provider_key() -> None:
    sample = (ROOT / "server" / ".env.example").read_text()
    assert re.search(r"^OPENAI_BASE_URL=", sample, re.M)
    assert re.search(r"^MEM0_GATEWAY_USER=system$", sample, re.M)
    assert not re.search(r"ANTHROPIC_API_KEY|GOOGLE_API_KEY|APP_DB_NAME|T5\d\d", sample)


def test_the_app_database_name_is_fixed_where_it_is_created() -> None:
    """MEMORY-03 L029: one name, the one init-db.sh creates — never a setting."""
    db = (ROOT / "server" / "db.py").read_text()
    assert 'APP_DB_NAME = "mem0_app"' in db and 'os.environ.get("APP_DB_NAME"' not in db
    assert "CREATE DATABASE mem0_app" in (ROOT / "server" / "init-db.sh").read_text()
    assert "APP_DB_NAME" not in COMPOSE


def test_no_mem0_cloud_upsell_ships_in_the_dashboard() -> None:
    """MEMORY-03 L020: the vendor's cloud upsell pages and banners are gone, and stay gone."""
    src = ROOT / "server" / "dashboard" / "src"
    found = [str(p.relative_to(src)) for p in src.rglob("*.ts*") if "app.mem0.ai" in p.read_text()]
    assert found == []


def test_the_server_wires_the_gateway_rules_in() -> None:
    """The helpers are tested in test_gooclaim_gateway; here, that the server uses them."""
    main = (ROOT / "server" / "main.py").read_text()
    assert "\ncheck_environment()\n" in main
    assert "refuse_outside_gateway(config)" in main
    assert '@app.get("/health"' in main
    assert "gateway_safe_overrides(stored)" in (ROOT / "server" / "server_state.py").read_text()


def test_the_compose_project_is_the_live_stacks() -> None:
    assert "name: gooclaim-memory" in COMPOSE.splitlines()
