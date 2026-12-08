from __future__ import annotations

import asyncio
from pathlib import Path

from backend.config import Settings
from backend.llm import LLMService
from backend.store import BotStore
from scripts.ingest_site import ingest_directory


def test_ingest_directory_extracts_html_and_skips_node_modules(tmp_path: Path) -> None:
    site_dir = tmp_path / "enigmatic_site"
    site_dir.mkdir()
    (site_dir / "index.html").write_text(
        """
        <html>
          <head><title>Enigmatic</title><style>body{color:red}</style></head>
          <body>
            <h1>Enigmatic Studio</h1>
            <p>We craft bespoke digital products and interactive AI experiences.</p>
            <script>console.log("ignore me");</script>
          </body>
        </html>
        """,
        encoding="utf-8",
    )
    nm = site_dir / "node_modules" / "pkg"
    nm.mkdir(parents=True)
    (nm / "readme.md").write_text("Ignored dependency file that should not be ingested.", encoding="utf-8")

    settings = Settings(
        gemini_api_key="",
        openai_api_key="",
        openai_base_url="",
        default_provider="demo",
        default_gemini_model="gemini-2.5-flash",
        default_openai_model="gpt-4o-mini",
        bot_api_key="",
        host="127.0.0.1",
        port=8000,
        db_path=tmp_path / "bot.db",
    )
    store = BotStore(settings.db_path)
    llm = LLMService(settings)

    added = asyncio.run(ingest_directory(site_dir, store, llm))
    assert added == 1
    docs = store.list_knowledge_docs()
    assert len(docs) == 1
    assert "Enigmatic Studio" in docs[0].content
    assert "ignore me" not in docs[0].content
