"""
User Middleware – ensures every message has a user record.
"""

import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery, TelegramObject

from database.session import get_session
from database.repositories import UserRepository

logger = logging.getLogger("meti.middleware.user")


class UserMiddleware(BaseMiddleware):
    """
    Middleware that loads or creates the User record for every interaction.
    Attaches the User object to handler data.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = None

        if isinstance(event, Message):
            tg_user = event.from_user
        elif isinstance(event, CallbackQuery):
            tg_user = event.from_user
        else:
            return await handler(event, data)

        if tg_user is None:
            return await handler(event, data)

        async with get_session() as session:
            repo = UserRepository(session)
            user = await repo.get_or_create(
                user_id=tg_user.id,
                username=tg_user.username,
                first_name=tg_user.first_name,
                last_name=tg_user.last_name,
                language_code=tg_user.language_code,
            )

            # Check if blocked
            if user.is_blocked:
                logger.info(f"Blocked user {tg_user.id} tried to interact")
                return  # Silently ignore

            data["db_user"] = user
            data["db_session"] = session

            return await handler(event, data)
