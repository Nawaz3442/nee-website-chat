from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import Settings


def make_client(tmp_path: Path, bot_api_key: str = "") -> TestClient:
    settings = Settings(
        gemini_api_key="",
        openai_api_key="",
        openai_base_url="",
        default_provider="demo",
        default_gemini_model="gemini-2.5-flash",
        default_openai_model="gpt-4o-mini",
        bot_api_key=bot_api_key,
        host="127.0.0.1",
        port=8000,
        db_path=tmp_path / "test_bot.db",
    )
    return TestClient(create_app(settings))


def test_health_persona_and_chat_flow(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["active_provider"] == "demo"

    # Update persona
    res = client.put(
        "/api/persona",
        json={
            "name": "Alex",
            "role": "Product Engineer Twin",
            "bio": "Builds Python & web apps.",
            "tone": "Direct, friendly, concise.",
            "rules": "Never overpromise timelines.",
            "greeting": "Hey! Ask me anything.",
            "starter_prompts": ["How can I work with Alex?", "Tell me about your journey"],
            "accent_color": "#f59e0b",
            "provider": "demo",
            "model": "",
            "temperature": 0.5,
        },
    )
    assert res.status_code == 200
    assert res.json()["name"] == "Alex"
    assert res.json()["starter_prompts"] == ["How can I work with Alex?", "Tell me about your journey"]

    # Public config route works without auth and exposes starter prompts
    pub = client.get("/api/public-config")
    assert pub.status_code == 200
    assert pub.json()["name"] == "Alex"
    assert len(pub.json()["starter_prompts"]) == 2

    # Add knowledge doc
    kb = client.post(
        "/api/knowledge",
        json={
            "title": "Availability",
            "content": "Office hours are Tuesday and Thursday from 2pm to 4pm EST.",
            "source": "manual",
        },
    )
    assert kb.status_code == 201

    # Import chat style examples
    imp = client.post(
        "/api/examples/import",
        json={
            "owner_name": "Alex",
            "tag": "slack",
            "transcript": "Sam: Got time for office hours?\nAlex: Yep! Drop by Tuesday or Thursday afternoon.",
        },
    )
    assert imp.status_code == 201
    assert imp.json()["imported_count"] == 1

    # Chat endpoint (non-streaming)
    chat = client.post("/api/chat", json={"message": "When are your office hours?"})
    assert chat.status_code == 200
    body = chat.json()
    assert "Tuesday and Thursday" in body["reply"]
    conv_id = body["conversation_id"]
    assert any(s["kind"] == "knowledge" for s in body["retrieved"])

    # Streaming endpoint
    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"message": "Thanks!", "conversation_id": conv_id},
    ) as stream_res:
        assert stream_res.status_code == 200
        raw = "".join(stream_res.iter_text())
        assert "event: meta" in raw
        assert "event: token" in raw
        assert "event: done" in raw

    # Conversation persistence check
    detail = client.get(f"/api/conversations/{conv_id}")
    assert detail.status_code == 200
    assert len(detail.json()["messages"]) == 4


def test_file_upload_and_optional_api_key_auth(tmp_path: Path) -> None:
    client = make_client(tmp_path, bot_api_key="secret-token")

    # Missing key rejected
    assert client.get("/api/persona").status_code == 401

    # Valid X-API-Key accepted
    headers = {"X-API-Key": "secret-token"}
    assert client.get("/api/persona", headers=headers).status_code == 200

    # Upload UTF-8 file
    upload = client.post(
        "/api/knowledge/upload",
        headers=headers,
        files={"file": ("faq.md", b"Q: Favorite stack?\nA: FastAPI plus vanilla web.", "text/markdown")},
    )
    assert upload.status_code == 201
    assert upload.json()["title"] == "faq"

    # Frontend root, standalone /bot card, & widget script load
    assert client.get("/").status_code == 200
    assert client.get("/bot").status_code == 200
    assert client.get("/widget.js").status_code == 200
