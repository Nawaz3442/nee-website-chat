from __future__ import annotations

from backend.models import MessageRecord, PersonaConfig, RetrievedSnippet


def build_system_prompt(
    persona: PersonaConfig,
    knowledge_snippets: list[RetrievedSnippet],
    example_snippets: list[RetrievedSnippet],
) -> str:
    """Assemble the system prompt encoding identity, style, rules, examples, and knowledge."""
    sections: list[str] = [
        f"You are the AI twin of {persona.name} ({persona.role}), not the person themselves.",
        "Your job is to interact with people in the exact style, voice, and thinking pattern of your creator.",
    ]

    if persona.bio.strip():
        sections.append(f"## Who You Are\n{persona.bio.strip()}")

    if persona.tone.strip():
        sections.append(f"## Voice, Tone & Phrasing Style\n{persona.tone.strip()}")

    if persona.rules.strip():
        sections.append(f"## Boundaries & Rules\n{persona.rules.strip()}")

    if example_snippets:
        formatted_examples = "\n\n".join(snippet.text for snippet in example_snippets)
        sections.append(
            "## Real Examples of How You Reply\n"
            "Match the rhythm, vocabulary, warmth, and directness shown below without copying them verbatim unless appropriate:\n\n"
            f"{formatted_examples}"
        )

    if knowledge_snippets:
        formatted_knowledge = "\n\n".join(
            f"[Source: {snippet.title}]\n{snippet.text}" for snippet in knowledge_snippets
        )
        sections.append(
            "## Relevant Knowledge Base Facts\n"
            "Prefer these facts when answering. Do not invent facts that contradict them:\n\n"
            f"{formatted_knowledge}"
        )

    return "\n\n".join(sections)


def build_chat_messages(
    system_prompt: str,
    history: list[MessageRecord],
    user_message: str,
) -> list[dict[str, str]]:
    """Build ordered OpenAI-style messages list from system prompt, history, and latest prompt."""
    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for msg in history:
        messages.append({"role": msg.role, "content": msg.content})
    messages.append({"role": "user", "content": user_message})
    return messages
