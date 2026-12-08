from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.llm import LLMService
from backend.public_app import create_public_app

ORIGIN = "https://enigmaticstudios.com"
STREAM = "/api/public-chat/stream"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        gemini_api_key="", openai_api_key="test-key", openai_base_url="", default_provider="openai",
        default_gemini_model="gemini-2.5-flash", default_openai_model="gpt-4o-mini",
        bot_api_key="private-test-key", host="127.0.0.1", port=8000, db_path=tmp_path / "private.db",
        public_chat_origins=(ORIGIN,), public_chat_context="The studio accepts inquiries through its website.",
    )


@pytest.fixture
def client(settings, monkeypatch):
    async def stream_reply(self, persona, system_prompt, history, user_message, retrieved, max_tokens=None):
        assert persona.name == "Nee"
        assert settings.public_chat_context in system_prompt
        assert settings.bot_api_key not in system_prompt
        assert retrieved == [] and max_tokens == 384
        yield "Hello from Nee."

    monkeypatch.setattr(LLMService, "stream_reply", stream_reply)
    with TestClient(create_public_app(settings)) as client:
        yield client


def test_public_service_requires_a_live_provider_and_exact_origins(settings):
    for origins in [(), ("*",), (ORIGIN + "/path",), ("http://enigmaticstudios.com",)]:
        with pytest.raises(RuntimeError, match="PUBLIC_CHAT_ORIGINS"):
            create_public_app(replace(settings, public_chat_origins=origins))
    with pytest.raises(RuntimeError, match="live AI provider"):
        create_public_app(replace(settings, default_provider="demo"))


def test_public_service_serves_the_widget_without_studio_routes(client, settings):
    for path in ("/", "/bot", "/docs", "/openapi.json", "/api/persona", "/api/knowledge", "/api/conversations"):
        assert client.get(path).status_code == 404
    assert client.post("/api/chat/stream", json={"message": "Hello"}).status_code == 404
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/widget.js").status_code == 200
    config = client.get("/api/public-config").json()
    assert config["name"] == "Nee" and config["avatar_image"] == "" and not config["demo_mode"]
    assert not settings.db_path.exists()


def test_visitor_chat_streams_only_the_answer_from_the_approved_origin(client, settings):
    preflight = client.options(STREAM, headers={
        "Origin": ORIGIN, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Content-Type",
    })
    assert preflight.status_code == 200 and preflight.headers["access-control-allow-origin"] == ORIGIN
    for headers in ({}, {"Origin": "https://not-the-studio.example"}):
        denied = client.post(STREAM, headers=headers, json={"message": "Hello"})
        assert denied.status_code == 403 and "access-control-allow-origin" not in denied.headers

    response = client.post(STREAM, headers={"Origin": ORIGIN}, json={
        "message": "Hello!", "history": [{"role": "assistant", "content": "Can I help?"}],
    })
    assert response.status_code == 200 and response.headers["access-control-allow-origin"] == ORIGIN
    assert response.headers["content-type"].startswith("text/event-stream")
    assert 'event: done\ndata: {"reply": "Hello from Nee."}' in response.text
    assert "conversation_id" not in response.text and "retrieved" not in response.text
    assert not settings.db_path.exists()


def test_visitor_chat_caps_input_and_request_rate(client):
    headers = {"Origin": ORIGIN}
    assert client.post(STREAM, headers=headers, json={"message": "x" * 33000}).status_code == 413
    assert client.post(STREAM, headers=headers, json={
        "message": "Hello", "history": [{"role": "system", "content": "Invalid role"}],
    }).status_code == 422
    for _ in range(6):
        assert client.post(STREAM, headers=headers, json={"message": "Hello"}).status_code == 200
    throttled = client.post(STREAM, headers=headers, json={"message": "Hello"})
    assert throttled.status_code == 429 and int(throttled.headers["retry-after"]) > 0
