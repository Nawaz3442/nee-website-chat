from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field


DEFAULT_GREETING = "Hi! I'm Nee's AI twin. Ask me about Nee's work, projects, or how to get in touch."
Provider = Literal["auto", "apple", "gemini", "openai", "demo"]
AvatarImage = Annotated[
    str, Field(max_length=100_000, pattern=r"^(?:data:image/jpeg;base64,/9j/[A-Za-z0-9+/]+={0,2})?$")
]


class PersonaConfig(BaseModel):
    """Configuration describing who the bot represents and how they communicate."""

    name: str = Field(..., min_length=1, max_length=100)
    role: str = Field(..., min_length=1, max_length=160)
    bio: str = Field(default="", max_length=4000)
    tone: str = Field(default="", max_length=2000)
    rules: str = Field(default="", max_length=3000)
    greeting: str = Field(default=DEFAULT_GREETING, max_length=500)
    starter_prompts: list[str] = Field(default_factory=list, max_length=8)
    accent_color: str = Field(default="#f59e0b", max_length=32)
    avatar_image: AvatarImage = ""
    provider: Provider = "auto"
    model: str = Field(default="", max_length=120)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    updated_at: str = ""


class PersonaUpdate(BaseModel):
    """Payload to update the active bot persona."""

    name: str = Field(..., min_length=1, max_length=100)
    role: str = Field(..., min_length=1, max_length=160)
    bio: str = Field(default="", max_length=4000)
    tone: str = Field(default="", max_length=2000)
    rules: str = Field(default="", max_length=3000)
    greeting: str = Field(default=DEFAULT_GREETING, max_length=500)
    starter_prompts: list[str] = Field(default_factory=list, max_length=8)
    accent_color: str = Field(default="#f59e0b", max_length=32)
    avatar_image: Optional[AvatarImage] = None
    provider: Provider = "auto"
    model: str = Field(default="", max_length=120)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)


class StyleExample(BaseModel):
    """A real user-prompt to owner-reply pair demonstrating personal style."""

    id: int
    user_message: str
    bot_reply: str
    tag: str = "general"
    created_at: str


class StyleExampleCreate(BaseModel):
    """Create a single style example pair."""

    user_message: str = Field(..., min_length=1, max_length=4000)
    bot_reply: str = Field(..., min_length=1, max_length=4000)
    tag: str = Field(default="general", max_length=80)


class StyleImportRequest(BaseModel):
    """Import multiple style examples from chat transcripts or JSON."""

    transcript: str = Field(..., min_length=1, max_length=200000)
    owner_name: str = Field(..., min_length=1, max_length=100)
    tag: str = Field(default="imported", max_length=80)


class StyleImportResponse(BaseModel):
    """Summary of imported style examples."""

    imported_count: int
    examples: list[StyleExample]


class KnowledgeDoc(BaseModel):
    """Stored knowledge document with chunk count."""

    id: int
    title: str
    source: str
    content: str
    chunk_count: int
    created_at: str


class KnowledgeCreate(BaseModel):
    """Create a knowledge document from pasted text."""

    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1, max_length=200000)
    source: str = Field(default="manual", max_length=120)


class RetrievedSnippet(BaseModel):
    """A single retrieved knowledge chunk or style example."""

    kind: Literal["knowledge", "example"]
    title: str
    text: str
    score: float


class ChatRequest(BaseModel):
    """Incoming chat message from Web UI or external app."""

    message: str = Field(..., min_length=1, max_length=12000)
    conversation_id: Optional[str] = Field(default=None, max_length=120)
    channel: str = Field(default="web", max_length=60)
    external_user_id: Optional[str] = Field(default=None, max_length=120)
    top_k_knowledge: int = Field(default=4, ge=0, le=10)
    top_k_examples: int = Field(default=4, ge=0, le=10)


class ChatResponse(BaseModel):
    """Full non-streaming chat reply with grounding metadata."""

    conversation_id: str
    reply: str
    provider: str
    model: str
    retrieved: list[RetrievedSnippet] = Field(default_factory=list)


class MessageRecord(BaseModel):
    """A persisted message inside a conversation."""

    id: int
    role: Literal["user", "assistant"]
    content: str
    provider: Optional[str] = None
    model: Optional[str] = None
    retrieved: list[RetrievedSnippet] = Field(default_factory=list)
    created_at: str


class ConversationSummary(BaseModel):
    """Summary metadata for a conversation thread."""

    id: str
    title: str
    channel: str
    external_user_id: Optional[str] = None
    message_count: int
    updated_at: str


class ConversationDetail(BaseModel):
    """Conversation metadata plus ordered messages."""

    id: str
    title: str
    channel: str
    external_user_id: Optional[str] = None
    messages: list[MessageRecord]


class PublicBotConfig(BaseModel):
    """Public-safe bot card metadata for widgets and shareable /bot pages."""

    name: str
    role: str
    greeting: str
    starter_prompts: list[str]
    accent_color: str
    avatar_image: AvatarImage
    demo_mode: bool


class HealthResponse(BaseModel):
    """Server health and provider availability."""

    status: Literal["ok"]
    active_provider: str
    active_model: str
    gemini_configured: bool
    openai_configured: bool
    auth_required: bool
    knowledge_docs: int
    style_examples: int
