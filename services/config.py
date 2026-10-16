"""Configuration de l'assistant IA, lue depuis les variables d'environnement."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from database.connection import load_dotenv_file

DEFAULT_MODEL = "claude-sonnet-4-5"
DEFAULT_TIMEOUT = 30.0


@dataclass(frozen=True)
class AISettings:
    api_key: str = field(default="", repr=False)
    model: str = DEFAULT_MODEL
    timeout: float = DEFAULT_TIMEOUT

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)


def load_ai_settings() -> AISettings:
    load_dotenv_file()
    key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    model = os.getenv("ANTHROPIC_MODEL", "").strip() or DEFAULT_MODEL
    try:
        timeout = float(os.getenv("AI_TIMEOUT_SECONDS", DEFAULT_TIMEOUT))
    except ValueError:
        timeout = DEFAULT_TIMEOUT
    return AISettings(api_key=key, model=model, timeout=timeout)
