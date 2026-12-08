from __future__ import annotations

import json
import math
import re
from collections import Counter
from typing import Any

WORD_RE = re.compile(r"[a-z0-9]+")
# Matches WhatsApp exports: "[12/03/26, 10:15:20 AM] Name: msg" or "12/03/2026, 10:15 - Name: msg"
WHATSAPP_LINE_RE = re.compile(
    r"^(?:\[?\d{1,4}[/-]\d{1,2}[/-]\d{2,4},?\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?\]?\s*(?:-\s*)?)"
    r"([^:\n]{1,60}):\s+(.*)$"
)
# Matches generic "Speaker: message" lines (ignoring URLs like http://)
SPEAKER_LINE_RE = re.compile(r"^([A-Za-z0-9_ .'-]{1,50}):\s+(.*)$")


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokenization for lexical retrieval."""
    return WORD_RE.findall(text.lower())


def chunk_text(text: str, max_chars: int = 750, overlap: int = 120) -> list[str]:
    """Split text into overlapping chunks along paragraph and sentence boundaries."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", cleaned) if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            sentences = re.split(r"(?<=[.!?])\s+", para)
            buf = ""
            for sent in sentences:
                if len(sent) > max_chars:
                    if buf:
                        chunks.append(buf)
                        buf = ""
                    step = max(1, max_chars - overlap)
                    for i in range(0, len(sent), step):
                        part = sent[i : i + max_chars].strip()
                        if part:
                            chunks.append(part)
                elif len(buf) + len(sent) + 1 <= max_chars:
                    buf = f"{buf} {sent}".strip()
                else:
                    if buf:
                        chunks.append(buf)
                    tail = buf[-overlap:].strip() if overlap and buf else ""
                    buf = f"{tail} {sent}".strip() if tail and len(tail) + len(sent) + 1 <= max_chars else sent
            if buf:
                chunks.append(buf)
            continue

        if not current:
            current = para
        elif len(current) + len(para) + 2 <= max_chars:
            current = f"{current}\n\n{para}"
        else:
            chunks.append(current)
            tail = current[-overlap:].strip() if overlap else ""
            if tail and len(tail) + len(para) + 2 <= max_chars:
                current = f"{tail}\n\n{para}"
            else:
                current = para

    if current:
        chunks.append(current)
    return chunks


def cosine_similarity(a: list[float] | None, b: list[float] | None) -> float:
    """Compute cosine similarity between two embedding vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


def score_bm25(query: str, documents: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
    """Compute Okapi BM25 lexical relevance scores for a list of documents."""
    if not documents:
        return []
    query_tokens = tokenize(query)
    if not query_tokens:
        return [0.0] * len(documents)

    tokenized_docs = [tokenize(doc) for doc in documents]
    doc_count = len(tokenized_docs)
    avg_dl = sum(len(d) for d in tokenized_docs) / max(1, doc_count)
    if avg_dl == 0:
        return [0.0] * len(documents)

    df: Counter[str] = Counter()
    doc_tfs: list[Counter[str]] = []
    for tokens in tokenized_docs:
        counts = Counter(tokens)
        doc_tfs.append(counts)
        for term in counts:
            df[term] += 1

    scores: list[float] = []
    for tokens, tf_map in zip(tokenized_docs, doc_tfs):
        dl = len(tokens)
        score = 0.0
        for term in query_tokens:
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            n_q = df.get(term, 0)
            idf = math.log(1.0 + (doc_count - n_q + 0.5) / (n_q + 0.5))
            denom = tf + k1 * (1.0 - b + b * (dl / avg_dl))
            score += idf * ((tf * (k1 + 1.0)) / denom)
        scores.append(score)

    max_score = max(scores, default=0.0)
    if max_score > 0.0:
        return [s / max_score for s in scores]
    return scores


def hybrid_rank(
    query: str,
    items: list[dict[str, Any]],
    text_key: str,
    query_embedding: list[float] | None = None,
    top_k: int = 4,
) -> list[tuple[dict[str, Any], float]]:
    """Rank candidate items using normalized BM25 plus optional embedding cosine similarity."""
    if not items or top_k <= 0:
        return []

    texts = [str(item.get(text_key, "")) for item in items]
    lexical_scores = score_bm25(query, texts)

    ranked: list[tuple[dict[str, Any], float]] = []
    for item, lex in zip(items, lexical_scores):
        item_emb = item.get("embedding")
        if query_embedding and item_emb:
            sem = cosine_similarity(query_embedding, item_emb)
            score = 0.65 * sem + 0.35 * lex
        else:
            score = lex
        ranked.append((item, round(float(score), 4)))

    ranked.sort(key=lambda pair: pair[1], reverse=True)
    # Keep positive matches first; if none match lexically, fall back to top items when few exist
    positive = [pair for pair in ranked if pair[1] > 0.0]
    if positive:
        return positive[:top_k]
    return ranked[: min(top_k, len(ranked))]


def parse_chat_transcript(raw_text: str, owner_name: str) -> list[tuple[str, str]]:
    """Parse WhatsApp exports, 'Speaker: text' transcripts, or JSON into (user, owner_reply) pairs."""
    stripped = raw_text.strip()
    if not stripped:
        return []

    owner_norm = owner_name.strip().lower()

    # 1. Try JSON payload first (either [{"user": ..., "reply": ...}] or [{"role"/"speaker", "content"}])
    if stripped.startswith("[") or stripped.startswith("{"):
        try:
            data = json.loads(stripped)
            if isinstance(data, dict) and "messages" in data:
                data = data["messages"]
            if isinstance(data, list):
                pairs = _pairs_from_json_list(data, owner_norm)
                if pairs:
                    return pairs
        except json.JSONDecodeError:
            pass

    # 2. Parse line-by-line transcript (WhatsApp or Speaker: text)
    turns: list[tuple[str, str]] = []
    for raw_line in stripped.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        wa_match = WHATSAPP_LINE_RE.match(line)
        if wa_match:
            speaker, msg = wa_match.group(1).strip(), wa_match.group(2).strip()
            if _is_system_noise(msg):
                continue
            _append_turn(turns, speaker, msg)
            continue

        sp_match = SPEAKER_LINE_RE.match(line)
        if sp_match and not sp_match.group(1).lower().startswith(("http", "https")):
            speaker, msg = sp_match.group(1).strip(), sp_match.group(2).strip()
            _append_turn(turns, speaker, msg)
            continue

        if turns:
            prev_speaker, prev_msg = turns[-1]
            turns[-1] = (prev_speaker, f"{prev_msg}\n{line}")

    return _group_turns_into_pairs(turns, owner_norm)


def _is_system_noise(msg: str) -> bool:
    lower = msg.lower()
    return lower in {"<media omitted>", "null", "this message was deleted", "you deleted this message"}


def _append_turn(turns: list[tuple[str, str]], speaker: str, msg: str) -> None:
    if not msg:
        return
    if turns and turns[-1][0].lower() == speaker.lower():
        prev_speaker, prev_msg = turns[-1]
        turns[-1] = (prev_speaker, f"{prev_msg}\n{msg}")
    else:
        turns.append((speaker, msg))


def _group_turns_into_pairs(turns: list[tuple[str, str]], owner_norm: str) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    pending_user: list[str] = []
    for speaker, msg in turns:
        is_owner = speaker.strip().lower() == owner_norm
        if not is_owner:
            pending_user.append(msg)
        else:
            if pending_user:
                pairs.append(("\n".join(pending_user), msg))
                pending_user = []
    return pairs


def _pairs_from_json_list(items: list[Any], owner_norm: str) -> list[tuple[str, str]]:
    direct_pairs: list[tuple[str, str]] = []
    turns: list[tuple[str, str]] = []

    for item in items:
        if not isinstance(item, dict):
            continue
        if "user_message" in item and "bot_reply" in item:
            u, b = str(item["user_message"]).strip(), str(item["bot_reply"]).strip()
            if u and b:
                direct_pairs.append((u, b))
        elif "user" in item and ("reply" in item or "assistant" in item):
            u = str(item["user"]).strip()
            b = str(item.get("reply") or item.get("assistant") or "").strip()
            if u and b:
                direct_pairs.append((u, b))
        elif "content" in item or "text" in item or "message" in item:
            msg = str(item.get("content") or item.get("text") or item.get("message") or "").strip()
            speaker = str(item.get("speaker") or item.get("sender") or item.get("role") or "").strip()
            if speaker and msg:
                norm = "assistant" if speaker.lower() in {"assistant", "bot", "me", owner_norm} else "user"
                _append_turn(turns, owner_norm if norm == "assistant" else "other", msg)

    if direct_pairs:
        return direct_pairs
    return _group_turns_into_pairs(turns, owner_norm)
