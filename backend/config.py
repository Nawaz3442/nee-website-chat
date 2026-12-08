from __future__ import annotations

import os
import platform
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
APPLE_MODEL_COMMAND = ("/usr/bin/swift", str(BASE_DIR / "backend" / "apple_model.swift"))
load_dotenv(BASE_DIR / ".env")


@lru_cache(maxsize=1)
def apple_model_available() -> bool:
    if sys.platform != "darwin" or platform.machine() != "arm64":
        return False
    if int(platform.mac_ver()[0].split(".")[0] or "0") < 26:
        return False

    quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    try:
        # Check the toolchain first so the Swift shim cannot open an install prompt.
        subprocess.run(["/usr/bin/xcode-select", "-p"], check=True, timeout=2, **quiet)
        return subprocess.run([*APPLE_MODEL_COMMAND, "--available"], timeout=12, **quiet).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


@dataclass
class Settings:
    """Application configuration loaded from environment variables."""

    gemini_api_key: str
    openai_api_key: str
    openai_base_url: str
    default_provider: str
    default_gemini_model: str
    default_openai_model: str
    bot_api_key: str
    host: str
    port: int
    db_path: Path
    apple_available: bool = False
    public_chat_origins: tuple[str, ...] = ()
    public_chat_context: str = ""

    @classmethod
    def from_env(cls) -> Settings:
        raw_db = os.getenv("DB_PATH", "data/bot.db")
        db_path = Path(raw_db)
        if not db_path.is_absolute():
            db_path = BASE_DIR / db_path
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_base_url=os.getenv("OPENAI_BASE_URL", "").strip(),
            default_provider=os.getenv("DEFAULT_PROVIDER", "auto").strip().lower() or "auto",
            default_gemini_model=os.getenv("DEFAULT_GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
            or "gemini-3.5-flash-lite",
            default_openai_model=os.getenv("DEFAULT_OPENAI_MODEL", "gpt-4o-mini").strip()
            or "gpt-4o-mini",
            bot_api_key=os.getenv("BOT_API_KEY", "").strip(),
            host=os.getenv("HOST", "127.0.0.1").strip() or "127.0.0.1",
            port=int(os.getenv("PORT", "8000")),
            db_path=db_path,
            apple_available=apple_model_available(),
            public_chat_origins=tuple(
                origin.strip()
                for origin in os.getenv("PUBLIC_CHAT_ORIGINS", "").split(",")
                if origin.strip()
            ),
            public_chat_context=os.getenv("PUBLIC_CHAT_CONTEXT", "").strip(),
        )

    def resolve_provider(self, requested: str | None = None) -> str:
        """Pick an active LLM provider based on request, config, and available keys."""
        choice = (requested or "auto").strip().lower()
        if choice in {"", "auto"}:
            choice = self.default_provider
        if choice == "auto":
            if self.gemini_api_key:
                return "gemini"
            if self.openai_api_key or self.openai_base_url:
                return "openai"
            return "apple" if self.apple_available else "demo"
        if choice == "apple":
            return "apple" if self.apple_available else "demo"
        if choice == "gemini" and not self.gemini_api_key:
            return "demo"
        if choice == "openai" and not (self.openai_api_key or self.openai_base_url):
            return "demo"
        if choice in {"gemini", "openai", "demo"}:
            return choice
        return "demo"


def get_settings() -> Settings:
    """Return freshly loaded settings from environment."""
    return Settings.from_env()
