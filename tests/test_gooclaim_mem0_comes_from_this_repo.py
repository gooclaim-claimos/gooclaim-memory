"""GOOCLAIM DEVIATION guard: the server runs THIS repository's mem0, never PyPI's.

Upstream's compose command ran `pip install --force-reinstall --no-deps mem0ai`
on every start and requirements.txt floored `mem0ai>=0.1.48`, so a restart ran
whatever PyPI served that day — not the fork, not its litellm cap, not a
reviewed commit. These checks read the files that build and start the server.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "server"


def _requirement_names(path: Path) -> list[str]:
    names = []
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.append(re.split(r"[\s\[<>=!~;]", line, maxsplit=1)[0].lower())
    return names


def test_requirements_never_name_mem0ai() -> None:
    assert "mem0ai" not in _requirement_names(SERVER / "requirements.txt")


def test_the_compose_start_command_installs_nothing() -> None:
    compose = (SERVER / "docker-compose.yaml").read_text()
    assert "pip install" not in compose
    assert "mem0ai" not in compose


def test_the_one_image_installs_mem0_from_the_checkout() -> None:
    """One image (MEMORY-03): compose builds server/Dockerfile; dev.Dockerfile is gone. It
    installs the checkout with no extra — 🔴 both images named `.[graph]`, an extra that does
    not exist, so pip only warned (MEMORY-04 L011)."""
    assert not (SERVER / "dev.Dockerfile").exists()
    text = (SERVER / "Dockerfile").read_text()
    assert "COPY mem0 " in text
    assert re.search(r"pip install [^\n]*/opt/mem0-src\s*$", text, re.M)
    assert not re.search(r"pip install[^\n]*\bmem0ai\b", text)
    code = "\n".join(line for line in text.splitlines() if not line.strip().startswith("#"))
    assert "[graph]" not in code and "--reload" not in code


def test_an_instance_env_file_never_enters_an_image() -> None:
    """Every line the fork keeps in .dockerignore (MEMORY-04 L015: only two were checked)."""
    ignored = (ROOT / ".dockerignore").read_text().splitlines()
    for line in ("**/.env", "**/.env.*", "!**/.env.example", ".git", "server/history"):
        assert line in ignored, line
    dashboard = (SERVER / "dashboard" / ".dockerignore").read_text().splitlines()
    assert ".env" in dashboard and ".env.local" in dashboard


def test_the_litellm_cap_survives_a_merge() -> None:
    """litellm 1.107.0 was a compromised release; the cap must stay below it."""
    assert re.search(r'"litellm>=[\d.]+,<1\.107\.0"', (ROOT / "pyproject.toml").read_text())
