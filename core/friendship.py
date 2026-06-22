"""
MeTi Friendship Engine
Manages friendship scores, levels, and behavior adaptation.
"""

import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import User, FriendshipLevel
from database.repositories import UserRepository

logger = logging.getLogger("meti.friendship")


class FriendshipEngine:
    """Manages friendship progression and decay."""

    def __init__(self, session: AsyncSession):
        self.repo = UserRepository(session)

    async def process_interaction(self, user: User) -> User:
        """
        Called on every user message.
        Increments friendship score within daily cap.
        """
        user = await self.repo.update_friendship(
            user=user,
            increment=settings.FRIENDSHIP_MSG_INCREMENT,
            daily_cap=settings.FRIENDSHIP_DAILY_CAP,
        )
        logger.debug(
            f"User {user.id} friendship: {user.friendship_score:.1f} "
            f"({user.friendship_level})"
        )
        return user

    async def process_task_completion(self, user: User) -> User:
        """Bonus friendship for completing tasks."""
        user = await self.repo.update_friendship(
            user=user,
            increment=settings.FRIENDSHIP_TASK_INCREMENT,
            daily_cap=settings.FRIENDSHIP_DAILY_CAP * 2,  # Higher cap for tasks
        )
        return user

    async def check_decay(self, user: User) -> User:
        """Apply friendship decay for inactivity."""
        if user.last_active is None:
            return user

        now = datetime.utcnow()
        days_inactive = (now - user.last_active).days

        if days_inactive > 1:
            user = await self.repo.decay_friendship(
                user=user,
                rate=settings.FRIENDSHIP_DECAY_RATE,
                days_inactive=days_inactive,
            )
            logger.info(
                f"Friendship decay for user {user.id}: "
                f"-{settings.FRIENDSHIP_DECAY_RATE * days_inactive:.1f} "
                f"(now {user.friendship_score:.1f})"
            )

        return user

    @staticmethod
    def get_level(score: float) -> FriendshipLevel:
        if score >= 80:
            return FriendshipLevel.BEST_FRIEND
        if score >= 60:
            return FriendshipLevel.CLOSE_FRIEND
        if score >= 40:
            return FriendshipLevel.FRIEND
        if score >= 20:
            return FriendshipLevel.ACQUAINTANCE
        return FriendshipLevel.STRANGER

    @staticmethod
    def get_level_label(level: FriendshipLevel) -> str:
        labels = {
            FriendshipLevel.STRANGER: "غریبه",
            FriendshipLevel.ACQUAINTANCE: "آشنا",
            FriendshipLevel.FRIEND: "رفیق",
            FriendshipLevel.CLOSE_FRIEND: "رفیق صمیمی",
            FriendshipLevel.BEST_FRIEND: "بهترین رفیق",
        }
        return labels.get(level, "غریبه")

    @staticmethod
    def get_behavior_config(level: FriendshipLevel) -> dict:
        """Get behavior parameters based on friendship level."""
        configs = {
            FriendshipLevel.STRANGER: {
                "humor": 0.3,
                "sarcasm": 0.0,
                "roasting": False,
                "slang_level": 0.1,
                "initiative": 0.1,
                "formality": 0.5,
            },
            FriendshipLevel.ACQUAINTANCE: {
                "humor": 0.5,
                "sarcasm": 0.1,
                "roasting": False,
                "slang_level": 0.3,
                "initiative": 0.3,
                "formality": 0.3,
            },
            FriendshipLevel.FRIEND: {
                "humor": 0.7,
                "sarcasm": 0.3,
                "roasting": True,
                "slang_level": 0.5,
                "initiative": 0.5,
                "formality": 0.1,
            },
            FriendshipLevel.CLOSE_FRIEND: {
                "humor": 0.85,
                "sarcasm": 0.5,
                "roasting": True,
                "slang_level": 0.7,
                "initiative": 0.7,
                "formality": 0.0,
            },
            FriendshipLevel.BEST_FRIEND: {
                "humor": 0.95,
                "sarcasm": 0.7,
                "roasting": True,
                "slang_level": 0.9,
                "initiative": 0.9,
                "formality": 0.0,
            },
        }
        return configs.get(level, configs[FriendshipLevel.STRANGER])
