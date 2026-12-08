from __future__ import annotations

import json

from backend.rag import chunk_text, hybrid_rank, parse_chat_transcript, score_bm25


def test_chunk_text_splits_long_content_with_overlap() -> None:
    paragraphs = [f"Paragraph {i}: " + ("word " * 60) for i in range(5)]
    text = "\n\n".join(paragraphs)
    chunks = chunk_text(text, max_chars=450, overlap=80)
    assert len(chunks) >= 4
    assert all(len(c) <= 450 for c in chunks)


def test_bm25_and_hybrid_rank_prioritize_relevant_match() -> None:
    items = [
        {"title": "Cooking", "content": "Pasta recipe with garlic and olive oil."},
        {"title": "Pricing", "content": "My consulting rate is $120 per hour for backend architecture."},
        {"title": "Travel", "content": "Flights to Tokyo depart on Tuesday mornings."},
    ]
    scores = score_bm25("What is your hourly consulting rate?", [i["content"] for i in items])
    assert scores[1] > scores[0]
    assert scores[1] > scores[2]

    ranked = hybrid_rank("consulting rate", items, text_key="content", top_k=2)
    assert ranked[0][0]["title"] == "Pricing"


def test_parse_chat_transcript_whatsapp_and_json() -> None:
    wa_log = """
[12/03/26, 10:15:10 AM] Sam: Hey! Are you available Friday?
[12/03/26, 10:15:40 AM] Sam: Need help with FastAPI.
[12/03/26, 10:16:05 AM] Alex: Yep, Friday morning works! Send over the repo link.
[12/03/26, 10:17:00 AM] Sam: <Media omitted>
[12/03/26, 10:18:00 AM] Sam: Cool, thanks!
[12/03/26, 10:18:30 AM] Alex: Anytime, catch you Friday.
""".strip()

    pairs = parse_chat_transcript(wa_log, owner_name="Alex")
    assert len(pairs) == 2
    assert "Are you available Friday?" in pairs[0][0]
    assert "Need help with FastAPI." in pairs[0][0]
    assert pairs[0][1] == "Yep, Friday morning works! Send over the repo link."
    assert pairs[1] == ("Cool, thanks!", "Anytime, catch you Friday.")

    json_log = json.dumps(
        [
            {"user": "How fast do you reply?", "reply": "Usually within an hour during weekdays."},
            {"user": "Do you take weekends?", "reply": "Only for urgent launches."},
        ]
    )
    json_pairs = parse_chat_transcript(json_log, owner_name="Alex")
    assert len(json_pairs) == 2
    assert json_pairs[0][1] == "Usually within an hour during weekdays."
