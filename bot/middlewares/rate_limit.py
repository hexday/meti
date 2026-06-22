"""
Rate Limiting — Multi-language responses
"""

import time, logging
from collections import defaultdict
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from config import settings
from core.i18n import detect_lang, t

logger = logging.getLogger("meti.middleware.rate_limit")


class RateLimitMiddleware(BaseMiddleware):
    def __init__(self):
        self._timestamps: dict[int, list[float]] = defaultdict(list)

    async def __call__(self, handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: Dict[str, Any]) -> Any:
        if not isinstance(event, Message): return await handler(event, data)
        user = event.from_user
        if not user: return await handler(event, data)

        uid = user.id
        now = time.time()
        window = settings.RATE_LIMIT_WINDOW

        self._timestamps[uid] = [ts for ts in self._timestamps[uid] if now - ts < window]

        if len(self._timestamps[uid]) >= settings.RATE_LIMIT_MESSAGES:
            lang = detect_lang(user.language_code)
            await event.answer(t("rate_limited", lang))
            return

        self._timestamps[uid].append(now)
        return await handler(event, data)
