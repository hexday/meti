"""
Force Join Middleware – checks if user has joined required channels.
"""

import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, Bot
from aiogram.types import Message, TelegramObject

from database.session import get_session
from database.repositories import AdRepository
from bot.keyboards import get_force_join_keyboard

logger = logging.getLogger("meti.middleware.force_join")


class ForceJoinMiddleware(BaseMiddleware):
    """
    Checks if user is a member of required channels.
    Only applies to private chats.
    """

    def __init__(self, bot: Bot):
        self.bot = bot

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        # Only check in private chats
        if event.chat.type != "private":
            return await handler(event, data)

        user = event.from_user
        if user is None:
            return await handler(event, data)

        async with get_session() as session:
            repo = AdRepository(session)
            channels = await repo.get_active_channels()

            if not channels:
                return await handler(event, data)

            # Check membership for each channel
            not_joined = []
            for ch in channels:
                try:
                    member = await self.bot.get_chat_member(
                        chat_id=ch.channel_id,
                        user_id=user.id,
                    )
                    if member.status in ("left", "kicked"):
                        not_joined.append(ch)
                except Exception as e:
                    logger.warning(f"Failed to check channel {ch.channel_username}: {e}")
                    # Don't block user if we can't check
                    continue

            if not_joined:
                keyboard = get_force_join_keyboard(not_joined)
                await event.answer(
                    "سلام رفیق! 😊\n\n"
                    "برای استفاده از من لازمه اول تو کانال‌های زیر عضو بشی:\n",
                    reply_markup=keyboard,
                )
                return

        return await handler(event, data)
