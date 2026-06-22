"""
/start, /help, /menu — Multi-language
"""

import logging
from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

from bot.filters import PrivateFilter
from bot.keyboards import get_main_keyboard
from core.personality import personality_engine
from core.i18n import detect_lang, t
from database.models import User, FriendshipLevel

logger = logging.getLogger("meti.handlers.start")
router = Router(name="start")


@router.message(CommandStart(), PrivateFilter())
async def cmd_start(message: Message, db_user: User, **kwargs):
    lang = detect_lang(db_user.language_code)
    level = FriendshipLevel(db_user.friendship_level)
    greeting = personality_engine.get_greeting(level)

    if db_user.message_count == 0:
        text = t("welcome_new", lang)
    else:
        text = greeting

    await message.answer(text, reply_markup=get_main_keyboard())


@router.message(Command("help"), PrivateFilter())
async def cmd_help(message: Message, db_user: User, **kwargs):
    lang = detect_lang(db_user.language_code)
    title = {"fa": "مِتی – رفیقت", "en": "MeTi – Your Buddy",
             "ru": "MeTi – Твой друг", "ar": "MeTi – صديقك"}.get(lang, "MeTi")
    await message.answer(f"🤙 <b>{title}</b>\n\n{t('help', lang)}")


@router.message(Command("menu"), PrivateFilter())
async def cmd_menu(message: Message, db_user: User, **kwargs):
    lang = detect_lang(db_user.language_code)
    await message.answer(t("menu_prompt", lang), reply_markup=get_main_keyboard())
