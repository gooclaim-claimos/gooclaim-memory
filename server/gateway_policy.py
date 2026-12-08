"""Gooclaim: every model call goes through the platform's gateway (LiteLLM) — enforced here.

The gateway speaks OpenAI's API, so ``openai`` is the only model provider; its address and key
come from the environment (``OPENAI_BASE_URL`` / ``OPENAI_API_KEY``) and nowhere else. A
``POST /configure`` override may change a model name or a setting, never the provider, the
address or the key, and a stored override that does is not applied at start.

🔴 Before (MEMORY-01, L010): anthropic and gemini were "bundled", their SDKs installed, and an
admin ``POST /configure`` could switch to them — the override persisted and was re-applied over
the environment at every start. Only a sentence in the docs forbade it.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List

from mem0.gooclaim_gateway import GATEWAY_USER_ENV, gateway_user

#: The only provider: the gateway is OpenAI-compatible.
MODEL_PROVIDERS = ("openai",)

#: What an override may never set on the model or the embedder: where calls go and with what key.
GATEWAY_OWNED_KEYS = frozenset(
    {
        "api_key",
        "base_url",
        "openai_base_url",
        "openrouter_base_url",
        "azure_kwargs",
        "http_client_proxies",
        "deepseek_base_url",
        "lmstudio_base_url",
        "ollama_base_url",
        "vllm_base_url",
    }
)

#: Provider keys that would send calls around the gateway. None may be set in this container.
DIRECT_PROVIDER_ENV = (
    "ANTHROPIC_API_KEY",
    "GOOGLE_API_KEY",
    "GEMINI_API_KEY",
    "OPENROUTER_API_KEY",
    "AZURE_OPENAI_API_KEY",
)


class OutsideGateway(ValueError):
    """A configuration that would send a model call around the gateway."""


def outside_gateway(config: Dict[str, Any]) -> List[str]:
    """Every part of `config` that would leave the gateway, in words (empty = fine)."""
    found: List[str] = []
    for part in ("llm", "embedder"):
        section = config.get(part)
        if not isinstance(section, dict):
            continue
        provider = section.get("provider")
        if provider is not None and provider not in MODEL_PROVIDERS:
            found.append(f"{part}.provider '{provider}' (only {', '.join(MODEL_PROVIDERS)}: the gateway)")
        settings = section.get("config")
        if isinstance(settings, dict):
            found.extend(f"{part}.config.{key}" for key in sorted(GATEWAY_OWNED_KEYS & settings.keys()))
    return found


def refuse_outside_gateway(config: Dict[str, Any]) -> None:
    """Raise `OutsideGateway` naming what in `config` would leave the gateway."""
    if found := outside_gateway(config):
        raise OutsideGateway(
            "Model calls go through the platform gateway only; this override would change: "
            + "; ".join(found)
            + ". Set the gateway in OPENAI_BASE_URL / OPENAI_API_KEY."
        )


def gateway_safe_overrides(overrides: Dict[str, Any]) -> Dict[str, Any]:
    """Stored overrides without a model or embedder part that would leave the gateway."""
    kept = dict(overrides)
    for part in ("llm", "embedder"):
        if part in kept and outside_gateway({part: kept[part]}):
            logging.error("Stored %s override would leave the gateway; not applied.", part)
            kept.pop(part)
    return kept


def check_environment() -> None:
    """Refuse to start without the gateway's user, or with a key that goes around the gateway."""
    if gateway_user() is None:
        raise RuntimeError(
            f"{GATEWAY_USER_ENV} is required: every model call names who it is billed to at the "
            "gateway (`system` — the platform's own work)."
        )
    if direct := [name for name in DIRECT_PROVIDER_ENV if os.environ.get(name)]:
        raise RuntimeError("Provider keys go around the gateway and are not allowed here: " + ", ".join(direct))
