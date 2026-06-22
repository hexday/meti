"""
Chat type filters.
"""

from aiogram.filters import BaseFilter
from aiogram.types import Message


class GroupFilter(BaseFilter):
    """Passes for group and supergroup chats."""

    async def __call__(self, message: Message) -> bool:
        return message.chat.type in ("group", "supergroup")


class PrivateFilter(BaseFilter):
    """Passes for private (DM) chats."""

    async def __call__(self, message: Message) -> bool:
        return message.chat.type == "private"
