from __future__ import annotations

import asyncio
import codecs
import json
from contextlib import suppress
from typing import AsyncGenerator, AsyncIterator, Optional

from google import genai
from google.genai import types
from openai import AsyncOpenAI

from backend.config import APPLE_MODEL_COMMAND, Settings
from backend.models import MessageRecord, PersonaConfig, RetrievedSnippet


class LLMService:
    """Async LLM gateway for Apple Intelligence, Gemini, OpenAI/Ollama, and demo mode."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def active_provider_and_model(self, persona: PersonaConfig) -> tuple[str, str]:
        provider = self.settings.resolve_provider(persona.provider)
        if provider == "apple":
            return provider, "apple-on-device"
        if provider == "gemini":
            return provider, persona.model.strip() or self.settings.default_gemini_model
        if provider == "openai":
            return provider, persona.model.strip() or self.settings.default_openai_model
        return "demo", "twinbot-local-demo"

    async def embed_text(self, text: str, provider: str | None = None) -> list[float] | None:
        """Compute an embedding vector when a live embedding-capable API is configured."""
        cleaned = text.strip()
        if not cleaned:
            return None
        chosen = self.settings.resolve_provider(provider)
        try:
            if chosen == "gemini" and self.settings.gemini_api_key:
                client = genai.Client(api_key=self.settings.gemini_api_key)
                resp = await client.aio.models.embed_content(
                    model="text-embedding-004",
                    contents=cleaned,
                )
                if resp.embeddings and resp.embeddings[0].values:
                    return list(resp.embeddings[0].values)
            elif chosen == "openai" and self.settings.openai_api_key:
                client = AsyncOpenAI(
                    api_key=self.settings.openai_api_key,
                    base_url=self.settings.openai_base_url or None,
                )
                resp = await client.embeddings.create(
                    model="text-embedding-3-small",
                    input=cleaned,
                )
                if resp.data and resp.data[0].embedding:
                    return list(resp.data[0].embedding)
        except Exception:
            return None
        return None

    async def generate_reply(
        self,
        persona: PersonaConfig,
        system_prompt: str,
        history: list[MessageRecord],
        user_message: str,
        retrieved: list[RetrievedSnippet],
    ) -> tuple[str, str, str]:
        """Generate a complete response and return (reply_text, provider, model)."""
        provider, model = self.active_provider_and_model(persona)
        if provider == "apple":
            chunks = [part async for part in self._apple_stream(system_prompt, history, user_message, persona.temperature)]
            return "".join(chunks).strip(), provider, model
        if provider == "gemini":
            text = await self._gemini_generate(model, system_prompt, history, user_message, persona.temperature)
            return text, provider, model
        if provider == "openai":
            text = await self._openai_generate(model, system_prompt, history, user_message, persona.temperature)
            return text, provider, model
        text = self._demo_reply(persona, user_message, retrieved)
        return text, provider, model

    async def stream_reply(
        self,
        persona: PersonaConfig,
        system_prompt: str,
        history: list[MessageRecord],
        user_message: str,
        retrieved: list[RetrievedSnippet],
        max_tokens: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        """Yield incremental text chunks from the active LLM provider."""
        provider, model = self.active_provider_and_model(persona)
        if provider == "apple":
            async for chunk in self._apple_stream(system_prompt, history, user_message, persona.temperature, max_tokens):
                yield chunk
            return
        if provider == "gemini":
            async for chunk in self._gemini_stream(
                model, system_prompt, history, user_message, persona.temperature, max_tokens
            ):
                yield chunk
            return
        if provider == "openai":
            async for chunk in self._openai_stream(
                model, system_prompt, history, user_message, persona.temperature, max_tokens
            ):
                yield chunk
            return

        # Demo streaming simulation for immediate local testing without API keys
        demo_text = self._demo_reply(persona, user_message, retrieved)
        words = demo_text.split(" ")
        for idx, word in enumerate(words):
            suffix = " " if idx < len(words) - 1 else ""
            yield word + suffix
            await asyncio.sleep(0.015)

    async def _apple_stream(
        self, system_prompt: str, history: list[MessageRecord], user_message: str, temperature: float,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[str]:
        prompt = user_message
        if history:
            # The on-device model has a smaller context window than hosted models.
            turns = "\n".join(f"{msg.role}: {msg.content[:600]}" for msg in history[-4:])
            prompt = f"Recent conversation:\n{turns}\n\nCurrent message:\n{user_message}"
        request = json.dumps({
            "instructions": system_prompt, "prompt": prompt, "temperature": temperature, "maxTokens": max_tokens,
        })
        process = await asyncio.create_subprocess_exec(
            *APPLE_MODEL_COMMAND,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        assert process.stdin is not None and process.stdout is not None
        decoder = codecs.getincrementaldecoder("utf-8")()
        emitted = False
        try:
            process.stdin.write(request.encode("utf-8"))
            await process.stdin.drain()
            process.stdin.close()
            while chunk := await asyncio.wait_for(process.stdout.read(4096), timeout=60):
                text = decoder.decode(chunk)
                if text:
                    emitted = True
                    yield text
            tail = decoder.decode(b"", final=True)
            if tail:
                yield tail
            status = await asyncio.wait_for(process.wait(), timeout=5)
            if status == 2:
                raise RuntimeError("This chat is too long for Apple Intelligence. Shorten the message or start a new chat.")
            if status or not emitted:
                raise RuntimeError("Apple Intelligence could not answer. Try rephrasing or selecting another provider.")
        except (asyncio.TimeoutError, BrokenPipeError, ConnectionResetError) as exc:
            raise RuntimeError("Apple Intelligence did not respond. Try again in a moment.") from exc
        finally:
            if process.returncode is None:
                with suppress(ProcessLookupError):
                    process.kill()
                await process.wait()

    def _to_gemini_contents(
        self, history: list[MessageRecord], user_message: str
    ) -> list[types.Content]:
        contents: list[types.Content] = []
        for msg in history:
            role = "model" if msg.role == "assistant" else "user"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg.content)]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))
        return contents

    async def _gemini_generate(
        self,
        model: str,
        system_prompt: str,
        history: list[MessageRecord],
        user_message: str,
        temperature: float,
    ) -> str:
        client = genai.Client(api_key=self.settings.gemini_api_key)
        response = await client.aio.models.generate_content(
            model=model,
            contents=self._to_gemini_contents(history, user_message),
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=temperature,
            ),
        )
        return (response.text or "").strip()

    async def _gemini_stream(
        self,
        model: str,
        system_prompt: str,
        history: list[MessageRecord],
        user_message: str,
        temperature: float,
        max_tokens: Optional[int],
    ) -> AsyncIterator[str]:
        thinking = (
            types.ThinkingConfig(thinking_budget=0)
            if max_tokens and model.rsplit("/", 1)[-1].startswith("gemini-2.5-flash") else None
        )
        async with genai.Client(api_key=self.settings.gemini_api_key).aio as client:
            stream = await client.models.generate_content_stream(
                model=model,
                contents=self._to_gemini_contents(history, user_message),
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                    thinking_config=thinking,
                ),
            )
            async for chunk in stream:
                if chunk.text:
                    yield chunk.text

    def _to_openai_messages(
        self, system_prompt: str, history: list[MessageRecord], user_message: str
    ) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        for msg in history:
            messages.append({"role": msg.role, "content": msg.content})
        messages.append({"role": "user", "content": user_message})
        return messages

    async def _openai_generate(
        self,
        model: str,
        system_prompt: str,
        history: list[MessageRecord],
        user_message: str,
        temperature: float,
    ) -> str:
        client = AsyncOpenAI(
            api_key=self.settings.openai_api_key or "ollama",
            base_url=self.settings.openai_base_url or None,
        )
        resp = await client.chat.completions.create(
            model=model,
            messages=self._to_openai_messages(system_prompt, history, user_message),  # type: ignore[arg-type]
            temperature=temperature,
        )
        return (resp.choices[0].message.content or "").strip()

    async def _openai_stream(
        self,
        model: str,
        system_prompt: str,
        history: list[MessageRecord],
        user_message: str,
        temperature: float,
        max_tokens: Optional[int],
    ) -> AsyncIterator[str]:
        limits = {"max_completion_tokens": max_tokens} if max_tokens else {}
        async with AsyncOpenAI(
            api_key=self.settings.openai_api_key or "ollama",
            base_url=self.settings.openai_base_url or None,
        ) as client:
            stream = await client.chat.completions.create(
                model=model,
                messages=self._to_openai_messages(system_prompt, history, user_message),  # type: ignore[arg-type]
                temperature=temperature,
                stream=True,
                **limits,
            )
            async with stream:
                async for chunk in stream:
                    delta = chunk.choices[0].delta.content if chunk.choices else None
                    if delta:
                        yield delta

    def _demo_reply(
        self,
        persona: PersonaConfig,
        user_message: str,
        retrieved: list[RetrievedSnippet],
    ) -> str:
        knowledge_hits = [s for s in retrieved if s.kind == "knowledge" and s.score > 0]
        example_hits = [s for s in retrieved if s.kind == "example" and s.score > 0]

        parts: list[str] = [
            f"[Demo Mode — {persona.name}] I received: \"{user_message.strip()}\"."
        ]
        if knowledge_hits:
            top = knowledge_hits[0]
            parts.append(
                f"From your knowledge base ({top.title}): {top.text[:260]}"
                + ("..." if len(top.text) > 260 else "")
            )
        elif example_hits:
            parts.append(
                "Matched your personal style example:\n" + example_hits[0].text
            )
        else:
            parts.append(
                f"Persona active: {persona.role}. Tone: {persona.tone[:140]}"
            )

        parts.append(
            "Add GEMINI_API_KEY or OPENAI_API_KEY in your .env file to switch from Demo Mode to live AI responses."
        )
        return "\n\n".join(parts)
