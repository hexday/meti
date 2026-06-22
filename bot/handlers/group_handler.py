"""
MeTi Group Chat Handler v2.2
Observes all messages, responds smartly.
"""

import logging

from aiogram import Router
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters import GroupFilter
from config import settings
from core.brain import Brain
from core.group_engine import GroupSocialEngine
from database.models import User

logger = logging.getLogger("meti.handlers.group")
router = Router(name="group")


@router.message(GroupFilter())
async def handle_group_message(
    message: Message,
    db_user: User,
    db_session: AsyncSession,
    **kwargs,
):
    if not message.text:
        return

    # Get bot's own id for reply detection
    bot_me = await message.bot.me()
    bot_id = bot_me.id if bot_me else 0

    engine = GroupSocialEngine(
        session=db_session,
        bot_username=settings.BOT_USERNAME,
        bot_id=bot_id,
    )

    decision = await engine.observe(message)

    if not decision.should_respond:
        return

    logger.info(
        f"Responding in group {message.chat.id} | "
        f"user={db_user.id} | reason={decision.reason} | "
        f"trigger={decision.report.trigger_type}"
    )

    group_context = await engine.build_context(
        chat_id=message.chat.id,
        user_id=db_user.id,
        decision=decision,
    )

    try:
        await message.chat.do("typing")
    except Exception:
        pass

    try:
        brain = Brain(session=db_session)
        raw_response = await brain.think(
            user=db_user,
            message_text=message.text,
            chat_id=message.chat.id,
            is_group=True,
            group_context=group_context,
        )

        clean_response = await engine.after_response(
            chat_id=message.chat.id,
            ai_response=raw_response,
        )
        if not clean_response:
            clean_response = raw_response

        # Track habits
        if decision.report.matched_habits:
            for habit in decision.report.matched_habits:
                await engine.track_habit(message.chat.id, db_user.id, habit)

        # Reply for direct, plain for organic
        if decision.report.trigger_type in ("mention", "reply", "name", "question"):
            await message.reply(clean_response)
        else:
            await message.answer(clean_response)

    except Exception as e:
        logger.error(f"Group handler error: {e}", exc_info=True)
