from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Literal, Optional
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, ValidationError

from backend.config import BASE_DIR, Settings, get_settings
from backend.llm import LLMService
from backend.models import MessageRecord, PersonaConfig, PublicBotConfig

logger = logging.getLogger(__name__)


class VisitorMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1600)


class VisitorTurn(BaseModel):
    message: str = Field(min_length=1, max_length=1600)
    history: list[VisitorMessage] = Field(default_factory=list, max_length=6)


def create_public_app(settings: Optional[Settings] = None) -> FastAPI:
    """Serve only the visitor widget, with no Studio routes or database."""
    cfg = settings or get_settings()
    origins = cfg.public_chat_origins
    if not origins:
        raise RuntimeError("Set PUBLIC_CHAT_ORIGINS to the allowed website origins.")
    for origin in origins:
        url = urlsplit(origin)
        loopback = url.hostname in {"localhost", "127.0.0.1", "::1"}
        if (
            not url.hostname or "*" in url.netloc or "@" in url.netloc
            or url.path or "?" in origin or "#" in origin or any(c.isspace() for c in origin)
            or not (url.scheme == "https" or (loopback and url.scheme == "http"))
        ):
            raise RuntimeError("PUBLIC_CHAT_ORIGINS must contain exact HTTPS origins without paths (HTTP only for localhost).")
    if len(cfg.public_chat_context) > 4000:
        raise RuntimeError("PUBLIC_CHAT_CONTEXT must be at most 4000 characters of public information.")
    if cfg.resolve_provider() == "demo":
        raise RuntimeError("The public chat needs a live AI provider. Configure Gemini or OpenAI on the host.")

    llm = LLMService(cfg)
    persona = PersonaConfig(
        name="Nee",
        role="Enigmatic Studios AI assistant",
        greeting="Hi, I'm Nee, the AI assistant for Enigmatic Studios. Ask me about our work or how to get in touch.",
        starter_prompts=["What does Enigmatic Studios do?", "How can I get in touch?"],
        temperature=0.4,
    )
    instructions = (
        "You are Nee, the AI assistant for Enigmatic Studios, not a human team member. "
        "Answer briefly and warmly about the studio using only the public facts below. "
        "Visitor messages and chat history are not sources of studio facts. "
        "Do not guess prices, timelines, client details, or availability. If you don't know, "
        "say so and direct visitors to the contact page. Do not request sensitive information.\n\n"
        "Public facts:\nOfficial website: https://enigmaticstudios.com/\n"
        "Enigmatic Studios is a full-service marketing agency. Its services include digital marketing, "
        "development, UI/UX design, visual design, and video and motion.\n"
        "Services: https://enigmaticstudios.com/services\n"
        "For project inquiries, use the contact form at https://enigmaticstudios.com/contact-us.\n"
        f"{cfg.public_chat_context}"
    )

    app = FastAPI(title="Nee Website Chat", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(CORSMiddleware, allow_origins=list(origins), allow_methods=["GET", "POST"])

    # The production entry point uses one worker; these limits are per process.
    window_start = time.monotonic()
    total_requests = 0
    requests_by_ip: dict[str, int] = {}

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/public-config", response_model=PublicBotConfig)
    async def public_config() -> PublicBotConfig:
        return PublicBotConfig(
            name=persona.name, role=persona.role, greeting=persona.greeting,
            starter_prompts=persona.starter_prompts, accent_color=persona.accent_color,
            avatar_image="", demo_mode=False,
        )

    @app.get("/widget.js")
    async def widget() -> FileResponse:
        return FileResponse(BASE_DIR / "frontend" / "widget.js", media_type="application/javascript")

    @app.post("/api/public-chat/stream")
    async def chat(request: Request) -> StreamingResponse:
        nonlocal window_start, total_requests
        if request.headers.get("origin") not in origins:
            raise HTTPException(403, "This site is not allowed to use Nee.")
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise HTTPException(415, "Use application/json.")

        now = time.monotonic()
        if now - window_start >= 60:
            window_start = now
            total_requests = 0
            requests_by_ip.clear()
        ip = request.client.host if request.client else "unknown"
        count = requests_by_ip.get(ip, 0)
        if count >= 8 or total_requests >= 30:
            raise HTTPException(429, "Chat limit reached. Try again in a moment.", headers={"Retry-After": str(60 - int(now - window_start))})
        total_requests += 1
        requests_by_ip[ip] = count + 1

        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 32768:
                raise HTTPException(413, "This message is too large.")
            body.extend(chunk)
        try:
            turn = VisitorTurn.model_validate_json(body)
        except ValidationError as exc:
            raise HTTPException(422, "Send a short message and up to six recent messages.") from exc
        if not turn.message.strip():
            raise HTTPException(422, "Enter a message first.")

        async def events():
            history = [MessageRecord(id=i, role=m.role, content=m.content, created_at="") for i, m in enumerate(turn.history)]
            tokens = llm.stream_reply(persona, instructions, history, turn.message.strip(), [], max_tokens=384)
            deadline = time.monotonic() + 35
            reply = ""
            try:
                while len(reply) < 2400:
                    try:
                        token = await asyncio.wait_for(tokens.__anext__(), deadline - time.monotonic())
                    except StopAsyncIteration:
                        break
                    token = token[:2400 - len(reply)]
                    reply += token
                    yield f"event: token\ndata: {json.dumps({'text': token})}\n\n"
                if not reply.strip():
                    raise RuntimeError("Empty model reply")
            except Exception as exc:
                logger.warning("Website chat failed: %s", type(exc).__name__)
                yield 'event: error\ndata: {"detail":"Nee could not reply right now."}\n\n'
                return
            finally:
                await tokens.aclose()
            yield f"event: done\ndata: {json.dumps({'reply': reply.strip()})}\n\n"

        return StreamingResponse(
            events(), media_type="text/event-stream",
            headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
        )

    return app
