"""GOOCLAIM DEVIATION guard: every model call goes through the gateway, named `system` (MEMORY-01)."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from mem0.embeddings.openai import OpenAIEmbedding
from mem0.gooclaim_gateway import GATEWAY_USER_ENV, gateway_user
from mem0.llms.openai import OpenAILLM

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
import gateway_policy  # noqa: E402 — the server's module, from its folder


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if "input" in kwargs:
            return SimpleNamespace(
                data=[SimpleNamespace(embedding=[0.0], index=i) for i, _ in enumerate(kwargs["input"])]
            )
        message = SimpleNamespace(content="ok", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


@pytest.fixture
def gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-gateway")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://gateway.test/v1")
    monkeypatch.setenv(GATEWAY_USER_ENV, "system")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)


def test_an_extraction_call_names_the_platform(gateway: None) -> None:
    llm = OpenAILLM({"model": "memory.extract"})
    recorder = _Recorder()
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=recorder))
    llm.generate_response([{"role": "user", "content": "hi"}])
    assert recorder.calls[0]["user"] == "system"


def test_every_embedding_call_names_the_platform(gateway: None) -> None:
    embedder = OpenAIEmbedding()
    recorder = _Recorder()
    embedder.client = SimpleNamespace(embeddings=recorder)
    embedder.embed("one")
    embedder.embed_batch(["a", "b"])
    assert [call["user"] for call in recorder.calls] == ["system", "system"]


def test_a_blank_user_is_no_user(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(GATEWAY_USER_ENV, "  ")
    assert gateway_user() is None


def test_the_server_refuses_to_start_without_the_user_or_with_a_provider_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_BASE_URL", "http://gateway.test/v1")
    monkeypatch.delenv("OPENAI_API_BASE", raising=False)
    monkeypatch.delenv(GATEWAY_USER_ENV, raising=False)
    with pytest.raises(RuntimeError, match=GATEWAY_USER_ENV):
        gateway_policy.check_environment()
    monkeypatch.setenv(GATEWAY_USER_ENV, "system")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant")
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        gateway_policy.check_environment()


@pytest.mark.parametrize(
    "override",
    [
        {"llm": {"provider": "anthropic"}},
        {"embedder": {"provider": "gemini"}},
        {"llm": {"config": {"openai_base_url": "https://api.openai.com/v1"}}},
        {"embedder": {"config": {"api_key": "sk-direct"}}},
    ],
)
def test_an_override_that_leaves_the_gateway_is_refused(override: dict[str, Any]) -> None:
    with pytest.raises(gateway_policy.OutsideGateway):
        gateway_policy.refuse_outside_gateway(override)


def test_a_model_name_or_setting_may_change() -> None:
    gateway_policy.refuse_outside_gateway(
        {"llm": {"provider": "openai", "config": {"model": "memory.extract", "temperature": 0.1}}}
    )


def test_a_stored_override_that_leaves_the_gateway_is_not_applied() -> None:
    kept = gateway_policy.gateway_safe_overrides(
        {"llm": {"provider": "anthropic"}, "embedder": {"config": {"model": "memory.embed"}}, "version": "v1.1"}
    )
    assert kept == {"embedder": {"config": {"model": "memory.embed"}}, "version": "v1.1"}


def test_the_server_refuses_to_start_without_the_gateway_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(GATEWAY_USER_ENV, "system")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_BASE_URL"):
        gateway_policy.check_environment()
    monkeypatch.setenv("OPENAI_BASE_URL", "http://gateway.test/v1")
    monkeypatch.setenv("OPENAI_API_BASE", "https://api.openai.com/v1")
    with pytest.raises(RuntimeError, match="OPENAI_API_BASE"):
        gateway_policy.check_environment()


def test_an_empty_provider_key_is_not_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(GATEWAY_USER_ENV, "system")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://gateway.test/v1")
    monkeypatch.delenv("OPENAI_API_BASE", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    gateway_policy.check_environment()


@pytest.mark.parametrize(
    "override",
    [
        {"reranker": {"provider": "llm_reranker", "config": {"api_key": "sk-direct"}}},
        {"reranker": {"provider": "openai", "config": {"llm": {"config": {"openai_base_url": "https://x"}}}}},
        {"llm": {"provider": "openai", "config": {"nested": {"base_url": "https://x"}}}},
    ],
)
def test_a_nested_or_reranker_way_around_the_gateway_is_refused(override: dict[str, Any]) -> None:
    with pytest.raises(gateway_policy.OutsideGateway):
        gateway_policy.refuse_outside_gateway(override)
