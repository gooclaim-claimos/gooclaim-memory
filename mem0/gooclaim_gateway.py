"""Gooclaim: who every model call is billed to at the gateway (LiteLLM).

LiteLLM reads the request's ``user`` field as the end customer: it meters spend against it,
audits it, and refuses a call once that customer is over budget. Gooclaim Memory holds the
platform's mapping precedent (no tenant's data), so its calls are the platform's own work and
are named ``system`` — the platform tenant every Gooclaim service uses (gooclaim-shared
``PLATFORM_TENANT``). The value comes from ``MEM0_GATEWAY_USER`` (compose defaults it to
``system``); the server refuses to start without it.

🔴 Every embedding and extraction call reached LiteLLM with no ``user`` at all, so its cost
and audit named nobody (MEMORY-01, L008).
"""

from __future__ import annotations

import os

GATEWAY_USER_ENV = "MEM0_GATEWAY_USER"


def gateway_user() -> str | None:
    """The gateway's ``user`` for this process, or None when it is not configured."""
    value = (os.getenv(GATEWAY_USER_ENV) or "").strip()
    return value or None
