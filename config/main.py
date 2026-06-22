"""
MeTi Configuration Module v2.3
================================
4 API Keys + Dual Agent architecture.
Backward compatible with old .env files.
"""

from __future__ import annotations

import re
import sys
import logging
from pathlib import Path
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings

logger = logging.getLogger("meti.config")

_DEFAULT_DB_PATH = Path(__file__).parent.parent / "data" / "meti.db"
_DEFAULT_DB_URL = f"sqlite+aiosqlite:///{_DEFAULT_DB_PATH}"

_TOKEN_RE = re.compile(r"^\d+:[A-Za-z0-9_-]+$")
_PLACEHOLDER_VALUES = frozenset({
    "placeholder", "your_telegram_bot_token_here",
    "your_openrouter_api_key_here", "YOUR_BOT_TOKEN",
    "YOUR_API_KEY", "xxx", "test", "token",
})


class Settings(BaseSettings):
    # ── Telegram ──
    BOT_TOKEN: str = Field(..., description="Telegram Bot Token")
    BOT_USERNAME: str = Field(default="MeTi_bot")
    ADMIN_IDS: list[int] = Field(default_factory=list)

    # ── Database ──
    DATABASE_URL: str = Field(default=_DEFAULT_DB_URL)

    # ── OpenRouter: 4 API Keys ──
    OPENROUTER_API_KEY: str = Field(default="", description="Primary API key")
    OPENROUTER_API_KEY_2: str = Field(default="")
    OPENROUTER_API_KEY_3: str = Field(default="")
    OPENROUTER_API_KEY_4: str = Field(default="")
    OPENROUTER_BASE_URL: str = Field(default="https://openrouter.ai/api/v1")

    # ── AI Models ──
    # Old single-model field (backward compat — used as first responder if set)
    AI_MODEL: str = Field(default="")

    # New dual-agent fields
    THINKER_MODEL: str = Field(
        default="meta-llama/llama-3.3-70b-instruct:free",
        description="Agent 1: Lightweight analyzer",
    )
    RESPONDER_MODELS: list[str] = Field(
        default_factory=lambda: [
            "qwen/qwen3-235b-a22b",
            "deepseek/deepseek-chat-v3-0324",
            "mistralai/mistral-medium-3",
        ],
        description="Agent 2: Response generators (tried in order)",
    )
    AI_FALLBACK_MODELS: list[str] = Field(default_factory=list)  # backward compat

    AI_TEMPERATURE: float = Field(default=0.85, ge=0.0, le=2.0)
    AI_MAX_TOKENS: int = Field(default=512)

    # ── Memory ──
    MAX_CONVERSATION_HISTORY: int = Field(default=20)
    MEMORY_RETRIEVAL_LIMIT: int = Field(default=10)

    # ── Friendship ──
    FRIENDSHIP_MSG_INCREMENT: float = Field(default=0.3)
    FRIENDSHIP_TASK_INCREMENT: float = Field(default=2.0)
    FRIENDSHIP_DAILY_CAP: float = Field(default=5.0)
    FRIENDSHIP_DECAY_RATE: float = Field(default=0.5)

    # ── Scheduler ──
    REMINDER_RETRY_MINUTES: list[int] = Field(default_factory=lambda: [10, 5, 1])
    SCHEDULER_TIMEZONE: str = Field(default="Asia/Tehran")

    # ── Ads ──
    AD_COOLDOWN_HOURS: int = Field(default=4)
    FORCE_JOIN_CHANNELS: list[str] = Field(default_factory=list)

    # ── Rate Limiting ──
    RATE_LIMIT_MESSAGES: int = Field(default=30)
    RATE_LIMIT_WINDOW: int = Field(default=60)

    # ── Group ──
    GROUP_RESPONSE_CHANCE: float = Field(default=0.05)
    GROUP_RELEVANCE_THRESHOLD: int = Field(default=30)
    GROUP_SPONTANEOUS_THRESHOLD: int = Field(default=55)
    GROUP_COOLDOWN_SECONDS: int = Field(default=45)
    GROUP_MAX_RESPONSE_TOKENS: int = Field(default=150)
    GROUP_BUFFER_SIZE: int = Field(default=20)
    GROUP_BUFFER_PRUNE_KEEP: int = Field(default=50)

    # ── Presence ──
    PRESENCE_ENABLED: bool = Field(default=True)
    PRESENCE_ABSENCE_HOURS: int = Field(default=8)
    PRESENCE_FOLLOWUP_CHANCE: float = Field(default=0.4)

    # ── Social Learning ──
    SOCIAL_LEARNING_ENABLED: bool = Field(default=True)

    # ── Feature Toggles ──
    FEATURE_MEMORY: bool = Field(default=True)
    FEATURE_TASKS: bool = Field(default=True)
    FEATURE_FRIENDSHIP: bool = Field(default=True)
    FEATURE_GROUP_ENGINE: bool = Field(default=True)
    FEATURE_PRESENCE: bool = Field(default=True)
    FEATURE_SOCIAL_LEARNING: bool = Field(default=True)
    FEATURE_ADS: bool = Field(default=True)
    FEATURE_DUAL_AGENT: bool = Field(default=True)

    # ── Logging ──
    LOG_LEVEL: str = Field(default="INFO")

    # ── Computed ──

    @property
    def OPENROUTER_API_KEYS(self) -> list[str]:
        """All non-empty API keys."""
        keys = []
        for k in [self.OPENROUTER_API_KEY, self.OPENROUTER_API_KEY_2,
                   self.OPENROUTER_API_KEY_3, self.OPENROUTER_API_KEY_4]:
            if k and k.strip() and k.lower() not in _PLACEHOLDER_VALUES:
                keys.append(k.strip())
        return keys

    @property
    def effective_responder_models(self) -> list[str]:
        """Responder models, with AI_MODEL prepended if set (backward compat)."""
        models = list(self.RESPONDER_MODELS)
        # If user set AI_MODEL in old .env, use it as first choice
        if self.AI_MODEL and self.AI_MODEL.strip():
            m = self.AI_MODEL.strip()
            if m not in models:
                models.insert(0, m)
        # Also add old fallback models
        for m in self.AI_FALLBACK_MODELS:
            if m and m not in models:
                models.append(m)
        return models

    # ── Validators ──

    @field_validator("BOT_TOKEN")
    @classmethod
    def validate_bot_token(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("BOT_TOKEN is empty.")
        if v.lower() in _PLACEHOLDER_VALUES:
            raise ValueError(f"BOT_TOKEN is placeholder: '{v}'")
        if not _TOKEN_RE.match(v):
            raise ValueError(f"BOT_TOKEN format invalid: '{v[:20]}...'")
        return v

    @field_validator("OPENROUTER_API_KEY")
    @classmethod
    def validate_primary_key(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("OPENROUTER_API_KEY is empty.")
        if v.lower() in _PLACEHOLDER_VALUES:
            raise ValueError(f"OPENROUTER_API_KEY is placeholder: '{v}'")
        return v

    @field_validator("ADMIN_IDS")
    @classmethod
    def validate_admin_ids(cls, v: list[int]) -> list[int]:
        for uid in v:
            if uid < 1:
                raise ValueError(f"Invalid admin ID: {uid}")
        return v

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
        "extra": "ignore",  # ← Ignore unknown .env vars (backward compat)
    }


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    if _settings is None:
        raise RuntimeError("Settings not loaded yet.")
    return _settings


def load_settings() -> Settings:
    global _settings
    try:
        _settings = Settings()  # type: ignore[call-arg]
    except Exception as e:
        print(f"\n❌ Configuration Error:\n   {e}\n")
        sys.exit(1)
    return _settings


class _SettingsProxy:
    def __getattr__(self, name: str):
        return getattr(get_settings(), name)
    def __setattr__(self, name: str, value):
        setattr(get_settings(), name, value)
    def __repr__(self):
        return "<SettingsProxy>" if _settings is None else repr(_settings)


settings = _SettingsProxy()
