"""
MeTi Presence Engine
=====================
Makes MeTi feel alive by detecting user absence and proactively
following up on unfinished topics.

This is NOT a notification system.
This is a social presence system.
"""

import logging
import random
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

import yaml
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User, Memory, MemoryCategory
from database.repositories.memory_repo import MemoryRepository

logger = logging.getLogger("meti.presence")

_REACTIONS_PATH = Path(__file__).parent.parent / "personality" / "reactions.yaml"


def _load_reactions() -> dict:
    if _REACTIONS_PATH.exists():
        with open(_REACTIONS_PATH, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


_reactions_cfg: dict = _load_reactions()


class PresenceEngine:
    """
    Generates presence-aware greetings and proactive follow-ups.
    Called when a user sends their first message after absence.
    """

    def __init__(self, session: AsyncSession):
        self.memory_repo = MemoryRepository(session)

    async def get_presence_greeting(self, user: User) -> Optional[str]:
        """
        Check if user has been absent and generate a natural greeting.
        Returns None if no special greeting is needed.
        """
        if not user.last_active:
            return None

        now = datetime.utcnow()
        inactive_delta = now - user.last_active
        inactive_hours = inactive_delta.total_seconds() / 3600

        # Less than 4 hours → nothing special
        if inactive_hours < 4:
            return None

        greetings = _reactions_cfg.get("presence_greetings", {})

        if inactive_hours >= 48:
            # Gone for 2+ days
            templates = greetings.get("return_after_days", [])
        elif inactive_hours >= 8:
            # Gone for 8+ hours
            templates = greetings.get("return_after_hours", [])
        else:
            return None

        if not templates:
            return None

        return random.choice(templates)

    async def get_memory_followup(self, user: User) -> Optional[str]:
        """
        Check if there's an unfinished topic to follow up on.
        Returns a natural follow-up question or None.
        """
        # Only follow up if user has been gone for a while
        if not user.last_active:
            return None

        now = datetime.utcnow()
        inactive_hours = (now - user.last_active).total_seconds() / 3600

        if inactive_hours < 12:
            return None

        # 40% chance to follow up (don't always ask)
        if random.random() > 0.4:
            return None

        # Get goals/projects/events that might need follow-up
        followup_categories = [
            MemoryCategory.GOAL,
            MemoryCategory.EVENT,
            MemoryCategory.WORK,
            MemoryCategory.EDUCATION,
        ]

        memories = await self.memory_repo.get_relevant(
            user_id=user.id,
            categories=followup_categories,
            limit=5,
        )

        if not memories:
            return None

        memory = random.choice(memories)
        topic = memory.value

        templates = _reactions_cfg.get("proactive_memory_followups", [])
        if not templates:
            return f"راستی {topic} چی شد؟ 🤔"

        template = random.choice(templates)
        return template.format(topic=topic)

    async def build_presence_context(self, user: User) -> str:
        """
        Build presence-aware context to inject into the system prompt.
        """
        if not user.last_active:
            return ""

        now = datetime.utcnow()
        inactive_hours = (now - user.last_active).total_seconds() / 3600

        if inactive_hours < 4:
            return ""

        if inactive_hours >= 48:
            days = int(inactive_hours / 24)
            return f"\n⚠️ این کاربر {days} روزه نبوده. دلتنگی طبیعی نشون بده ولی اذیت نکن."
        elif inactive_hours >= 8:
            hours = int(inactive_hours)
            return f"\n⚠️ این کاربر {hours} ساعته نبوده. خوشحال باش از برگشتش."

        return ""
