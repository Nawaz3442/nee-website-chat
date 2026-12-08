from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import AsyncIterator, Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from backend.config import BASE_DIR, Settings, get_settings
from backend.llm import LLMService
from backend.models import (
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationSummary,
    HealthResponse,
    KnowledgeCreate,
    KnowledgeDoc,
    PersonaConfig,
    PersonaUpdate,
    PublicBotConfig,
    RetrievedSnippet,
    StyleExample,
    StyleExampleCreate,
    StyleImportRequest,
    StyleImportResponse,
)
from backend.prompt_builder import build_system_prompt
from backend.rag import chunk_text, hybrid_rank, parse_chat_transcript
from backend.store import BotStore

FRONTEND_DIR = BASE_DIR / "frontend"


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    """Create and configure the TwinBot FastAPI application."""
    cfg = settings or get_settings()
    store = BotStore(cfg.db_path)
    llm = LLMService(cfg)

    app = FastAPI(
        title="TwinBot Personal AI API",
        description="Personal AI bot backend with persona studio, few-shot style matching, hybrid RAG, and streaming chat.",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.settings = cfg
    app.state.store = store
    app.state.llm = llm

    def verify_api_key(
        x_api_key: Optional[str] = Header(default=None),
        authorization: Optional[str] = Header(default=None),
    ) -> None:
        expected = cfg.bot_api_key
        if not expected:
            return
        token = (x_api_key or "").strip()
        if not token and authorization and authorization.lower().startswith("bearer "):
            token = authorization[7:].strip()
        if not token or not secrets.compare_digest(token, expected):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing API key.",
            )

    @app.get("/api/health", response_model=HealthResponse, tags=["System"])
    async def health() -> HealthResponse:
        persona = store.get_persona()
        provider, model = llm.active_provider_and_model(persona)
        return HealthResponse(
            status="ok",
            active_provider=provider,
            active_model=model,
            gemini_configured=bool(cfg.gemini_api_key),
            openai_configured=bool(cfg.openai_api_key or cfg.openai_base_url),
            auth_required=bool(cfg.bot_api_key),
            knowledge_docs=store.count_knowledge_docs(),
            style_examples=store.count_examples(),
        )

    @app.get("/api/public-config", response_model=PublicBotConfig, tags=["System"])
    async def public_config() -> PublicBotConfig:
        persona = store.get_persona()
        provider, _ = llm.active_provider_and_model(persona)
        return PublicBotConfig(
            name=persona.name,
            role=persona.role,
            greeting=persona.greeting,
            starter_prompts=persona.starter_prompts,
            accent_color=persona.accent_color,
            avatar_image=persona.avatar_image,
            demo_mode=provider == "demo",
        )

    # --- Persona ---

    @app.get("/api/persona", response_model=PersonaConfig, dependencies=[Depends(verify_api_key)], tags=["Persona"])
    async def get_persona() -> PersonaConfig:
        return store.get_persona()

    @app.put("/api/persona", response_model=PersonaConfig, dependencies=[Depends(verify_api_key)], tags=["Persona"])
    async def update_persona(payload: PersonaUpdate) -> PersonaConfig:
        return store.update_persona(payload)

    # --- Style Examples ---

    @app.get("/api/examples", response_model=list[StyleExample], dependencies=[Depends(verify_api_key)], tags=["Style"])
    async def list_examples() -> list[StyleExample]:
        return store.list_examples()

    @app.post("/api/examples", response_model=StyleExample, status_code=201, dependencies=[Depends(verify_api_key)], tags=["Style"])
    async def create_example(payload: StyleExampleCreate) -> StyleExample:
        persona = store.get_persona()
        embedding = await llm.embed_text(
            f"{payload.user_message}\n{payload.bot_reply}",
            provider=persona.provider,
        )
        return store.add_example(
            user_message=payload.user_message,
            bot_reply=payload.bot_reply,
            tag=payload.tag,
            embedding=embedding,
        )

    @app.post("/api/examples/import", response_model=StyleImportResponse, status_code=201, dependencies=[Depends(verify_api_key)], tags=["Style"])
    async def import_examples(payload: StyleImportRequest) -> StyleImportResponse:
        pairs = parse_chat_transcript(payload.transcript, payload.owner_name)
        if not pairs:
            raise HTTPException(
                status_code=400,
                detail="No user/reply pairs found. Check your owner name or transcript format.",
            )
        persona = store.get_persona()
        created: list[StyleExample] = []
        for user_msg, bot_reply in pairs[:100]:
            emb = await llm.embed_text(f"{user_msg}\n{bot_reply}", provider=persona.provider)
            created.append(
                store.add_example(
                    user_message=user_msg,
                    bot_reply=bot_reply,
                    tag=payload.tag,
                    embedding=emb,
                )
            )
        return StyleImportResponse(imported_count=len(created), examples=created)

    @app.delete("/api/examples/{example_id}", dependencies=[Depends(verify_api_key)], tags=["Style"])
    async def delete_example(example_id: int) -> dict[str, bool]:
        if not store.delete_example(example_id):
            raise HTTPException(status_code=404, detail="Style example not found.")
        return {"deleted": True}

    # --- Knowledge Base ---

    @app.get("/api/knowledge", response_model=list[KnowledgeDoc], dependencies=[Depends(verify_api_key)], tags=["Knowledge"])
    async def list_knowledge() -> list[KnowledgeDoc]:
        return store.list_knowledge_docs()

    @app.post("/api/knowledge", response_model=KnowledgeDoc, status_code=201, dependencies=[Depends(verify_api_key)], tags=["Knowledge"])
    async def create_knowledge(payload: KnowledgeCreate) -> KnowledgeDoc:
        persona = store.get_persona()
        chunks = chunk_text(payload.content)
        embeddings = [await llm.embed_text(c, provider=persona.provider) for c in chunks]
        return store.add_knowledge_doc(
            title=payload.title,
            content=payload.content,
            source=payload.source,
            embeddings=embeddings,
        )

    @app.post("/api/knowledge/upload", response_model=KnowledgeDoc, status_code=201, dependencies=[Depends(verify_api_key)], tags=["Knowledge"])
    async def upload_knowledge(file: UploadFile = File(...)) -> KnowledgeDoc:
        filename = file.filename or "uploaded.txt"
        raw_bytes = await file.read()
        if len(raw_bytes) > 1_000_000:
            raise HTTPException(status_code=413, detail="File exceeds 1 MB limit.")
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail="Only UTF-8 text files (.txt, .md, .json, .csv) are supported.") from exc
        if not text.strip():
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        persona = store.get_persona()
        chunks = chunk_text(text)
        embeddings = [await llm.embed_text(c, provider=persona.provider) for c in chunks]
        return store.add_knowledge_doc(
            title=Path(filename).stem or filename,
            content=text,
            source=f"upload:{filename}",
            embeddings=embeddings,
        )

    @app.delete("/api/knowledge/{doc_id}", dependencies=[Depends(verify_api_key)], tags=["Knowledge"])
    async def delete_knowledge(doc_id: int) -> dict[str, bool]:
        if not store.delete_knowledge_doc(doc_id):
            raise HTTPException(status_code=404, detail="Knowledge document not found.")
        return {"deleted": True}

    # --- Conversations ---

    @app.get("/api/conversations", response_model=list[ConversationSummary], dependencies=[Depends(verify_api_key)], tags=["Conversations"])
    async def list_conversations() -> list[ConversationSummary]:
        return store.list_conversations()

    @app.get("/api/conversations/{conversation_id}", response_model=ConversationDetail, dependencies=[Depends(verify_api_key)], tags=["Conversations"])
    async def get_conversation(conversation_id: str) -> ConversationDetail:
        detail = store.get_conversation(conversation_id)
        if not detail:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return detail

    @app.delete("/api/conversations/{conversation_id}", dependencies=[Depends(verify_api_key)], tags=["Conversations"])
    async def delete_conversation(conversation_id: str) -> dict[str, bool]:
        if not store.delete_conversation(conversation_id):
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return {"deleted": True}

    # --- Chat & Retrieval Helper ---

    async def _prepare_turn(req: ChatRequest) -> tuple[str, PersonaConfig, list, str, list[RetrievedSnippet]]:
        persona = store.get_persona()
        conv_id = store.ensure_conversation(
            conversation_id=req.conversation_id,
            title=req.message[:60],
            channel=req.channel,
            external_user_id=req.external_user_id,
        )
        history = store.get_recent_messages(conv_id, limit=16)

        query_emb = await llm.embed_text(req.message, provider=persona.provider)

        knowledge_chunks = store.list_knowledge_chunks()
        ranked_knowledge = hybrid_rank(
            query=req.message,
            items=knowledge_chunks,
            text_key="content",
            query_embedding=query_emb,
            top_k=req.top_k_knowledge,
        )
        knowledge_snippets = [
            RetrievedSnippet(
                kind="knowledge",
                title=str(item["title"]),
                text=str(item["content"]),
                score=score,
            )
            for item, score in ranked_knowledge
        ]

        examples = store.list_examples_with_embeddings()
        ranked_examples = hybrid_rank(
            query=req.message,
            items=examples,
            text_key="search_text",
            query_embedding=query_emb,
            top_k=req.top_k_examples,
        )
        example_snippets = [
            RetrievedSnippet(
                kind="example",
                title=f"Example ({item['tag']})",
                text=f"Person: {item['user_message']}\nYou: {item['bot_reply']}",
                score=score,
            )
            for item, score in ranked_examples
        ]

        system_prompt = build_system_prompt(persona, knowledge_snippets, example_snippets)
        retrieved = knowledge_snippets + example_snippets
        return conv_id, persona, history, system_prompt, retrieved

    @app.post("/api/chat", response_model=ChatResponse, dependencies=[Depends(verify_api_key)], tags=["Chat"])
    async def chat(req: ChatRequest) -> ChatResponse:
        conv_id, persona, history, system_prompt, retrieved = await _prepare_turn(req)
        try:
            reply, provider, model = await llm.generate_reply(
                persona=persona,
                system_prompt=system_prompt,
                history=history,
                user_message=req.message,
                retrieved=retrieved,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"LLM provider error: {exc}") from exc

        store.add_message(conv_id, "user", req.message)
        store.add_message(conv_id, "assistant", reply, retrieved=retrieved, provider=provider, model=model)
        return ChatResponse(
            conversation_id=conv_id,
            reply=reply,
            provider=provider,
            model=model,
            retrieved=retrieved,
        )

    @app.post("/api/chat/stream", dependencies=[Depends(verify_api_key)], tags=["Chat"])
    async def chat_stream(req: ChatRequest) -> StreamingResponse:
        conv_id, persona, history, system_prompt, retrieved = await _prepare_turn(req)
        provider, model = llm.active_provider_and_model(persona)

        async def event_generator() -> AsyncIterator[str]:
            meta_payload = {
                "conversation_id": conv_id,
                "provider": provider,
                "model": model,
                "retrieved": [s.model_dump() for s in retrieved],
            }
            yield f"event: meta\ndata: {json.dumps(meta_payload)}\n\n"

            store.add_message(conv_id, "user", req.message)
            collected: list[str] = []
            try:
                async for chunk in llm.stream_reply(
                    persona=persona,
                    system_prompt=system_prompt,
                    history=history,
                    user_message=req.message,
                    retrieved=retrieved,
                ):
                    collected.append(chunk)
                    yield f"event: token\ndata: {json.dumps({'text': chunk})}\n\n"
            except Exception as exc:
                yield f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n"
                return

            full_reply = "".join(collected).strip()
            store.add_message(
                conv_id,
                "assistant",
                full_reply,
                retrieved=retrieved,
                provider=provider,
                model=model,
            )
            yield f"event: done\ndata: {json.dumps({'conversation_id': conv_id, 'reply': full_reply})}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    # --- Frontend & Embeddable Widget ---

    if FRONTEND_DIR.exists():
        @app.get("/", include_in_schema=False)
        async def serve_index() -> FileResponse:
            return FileResponse(FRONTEND_DIR / "index.html")

        @app.get("/bot", include_in_schema=False)
        async def serve_bot_card() -> FileResponse:
            return FileResponse(FRONTEND_DIR / "bot.html")

        @app.get("/widget.js", include_in_schema=False)
        async def serve_widget() -> FileResponse:
            return FileResponse(FRONTEND_DIR / "widget.js", media_type="application/javascript")

        app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    return app


app = create_app()
