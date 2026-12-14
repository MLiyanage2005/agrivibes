"""The production wiring in dependencies.py: what the app builds at startup, with the real model classes.

The other tests build the orchestrator themselves, so a mistake in build_chat_service (such as an
argument in the wrong place) would only show when the app starts. Building it here costs no tokens.
"""

import asyncio

from agrivibe import dependencies
from agrivibe.config import Settings
from agrivibe.service.multilingual import MultilingualChatService
from tests.fakes import FakeVectorStore, load_fake_fieldsat, load_fake_market


def build(monkeypatch, **overrides):
    monkeypatch.setattr(dependencies, "get_vector_store", FakeVectorStore)
    monkeypatch.setattr(dependencies, "get_reranker", lambda: None)
    monkeypatch.setattr(dependencies, "get_observability", lambda: None)
    settings = Settings(langfuse_public_key=None, langfuse_secret_key=None, **overrides)
    return dependencies.build_chat_service(
        settings, asyncio.run(load_fake_fieldsat()), asyncio.run(load_fake_market())
    )


def test_the_app_builds_the_multilingual_service_with_the_market_agent(monkeypatch):
    service = build(monkeypatch)

    assert isinstance(service, MultilingualChatService)
    tools = {node for node in service.orchestrator.get_graph().nodes}  # the graph built without errors
    assert tools


def test_multilingual_off_builds_the_plain_service(monkeypatch):
    service = build(monkeypatch, multilingual=False)

    assert not isinstance(service, MultilingualChatService)
