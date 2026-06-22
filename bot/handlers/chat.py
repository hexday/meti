"""
MeTi Private Chat Handler — Multi-language
"""

import logging
from aiogram import Router
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters import PrivateFilter
from config import settings
from core.brain import Brain
from core.presence import PresenceEngine
from core.i18n import detect_lang, t
from database.models import User

logger = logging.getLogger("meti.handlers.chat")
router = Router(name="chat")


@router.message(PrivateFilter())
async def handle_private_message(message: Message, db_user: User, db_session: AsyncSession, **kwargs):
    lang = detect_lang(db_user.language_code)

    if not message.text:
        await message.answer(t("text_only", lang))
        return

    await message.chat.do("typing")

    try:
        presence_prefix = ""
        if settings.FEATURE_PRESENCE:
            presence = PresenceEngine(session=db_session)
            greeting = await presence.get_presence_greeting(db_user)
            if greeting and db_user.message_count > 1:
                presence_prefix = greeting + "\n\n"
                followup = await presence.get_memory_followup(db_user)
                if followup:
                    presence_prefix += followup + "\n\n"

        brain = Brain(session=db_session)
        response = await brain.think(
            user=db_user, message_text=message.text,
            chat_id=message.chat.id, is_group=False,
        )

        if presence_prefix:
            await message.answer(presence_prefix.strip())
            if response and response.strip():
                await message.answer(response)
        else:
            await message.answer(response)

    except Exception as e:
        logger.error(f"Chat error user={db_user.id}: {e}", exc_info=True)
        await message.answer(t("error_retry", lang))
