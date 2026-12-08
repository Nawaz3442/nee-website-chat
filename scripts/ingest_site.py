from __future__ import annotations

import argparse
import asyncio
import html
import re
from pathlib import Path
from typing import Iterable

from backend.config import get_settings
from backend.llm import LLMService
from backend.rag import chunk_text
from backend.store import BotStore

SUPPORTED_EXTS = {".html", ".htm", ".md", ".txt", ".json", ".csv", ".jsx", ".tsx", ".astro", ".vue"}
SKIP_DIRS = {"node_modules", ".git", ".next", "dist", "build", ".venv", "__pycache__", ".nuxt"}

SCRIPT_STYLE_RE = re.compile(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", re.DOTALL | re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"[ \t]+")
MULTI_NL_RE = re.compile(r"\n{3,}")


def extract_readable_text(path: Path, raw: str) -> str:
    """Convert HTML or text/code pages into clean readable text for RAG ingestion."""
    ext = path.suffix.lower()
    if ext in {".html", ".htm"}:
        no_code = SCRIPT_STYLE_RE.sub(" ", raw)
        text = TAG_RE.sub("\n", no_code)
        text = html.unescape(text)
    else:
        text = raw

    lines = [WS_RE.sub(" ", line).strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return MULTI_NL_RE.sub("\n\n", cleaned).strip()


def iter_site_files(root: Path) -> Iterable[Path]:
    """Yield supported content files from a website directory while skipping build/vendor folders."""
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in SUPPORTED_EXTS:
            yield path


async def ingest_directory(site_dir: Path, store: BotStore, llm: LLMService) -> int:
    """Ingest readable files from a website directory into the bot knowledge base."""
    if not site_dir.exists() or not site_dir.is_dir():
        raise FileNotFoundError(f"Directory not found: {site_dir}")

    persona = store.get_persona()
    count = 0
    for file_path in iter_site_files(site_dir):
        try:
            raw = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        cleaned = extract_readable_text(file_path, raw)
        if len(cleaned) < 25:
            continue
        rel = str(file_path.relative_to(site_dir))
        chunks = chunk_text(cleaned)
        embeddings = [await llm.embed_text(c, provider=persona.provider) for c in chunks]
        store.add_knowledge_doc(
            title=f"Site: {rel}",
            content=cleaned,
            source=f"site:{rel}",
            embeddings=embeddings,
        )
        count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest a local website folder into TwinBot's knowledge base.")
    parser.add_argument("site_dir", type=Path, help="Path to your website folder")
    args = parser.parse_args()

    cfg = get_settings()
    store = BotStore(cfg.db_path)
    llm = LLMService(cfg)
    added = asyncio.run(ingest_directory(args.site_dir.resolve(), store, llm))
    print(f"Ingested {added} files into {cfg.db_path}")


if __name__ == "__main__":
    main()
