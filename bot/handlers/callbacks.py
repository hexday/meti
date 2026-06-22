"""
Callback Query Handlers – inline keyboard interactions.
"""

import logging
from datetime import datetime, timezone, timedelta

from aiogram import Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from bot.keyboards import get_main_keyboard
from core.friendship import FriendshipEngine
from database.models import User, FriendshipLevel, TaskStatus
from database.repositories import (
    MemoryRepository,
    TaskRepository,
    UserRepository,
    AdRepository,
)
from database.session import get_session

logger = logging.getLogger("meti.handlers.callbacks")

router = Router(name="callbacks")


# ── Friendship Status ──

@router.callback_query(lambda c: c.data == "friendship_status")
async def cb_friendship_status(callback: CallbackQuery, db_user: User, **kwargs):
    level = FriendshipLevel(db_user.friendship_level)
    label = FriendshipEngine.get_level_label(level)
    score = db_user.friendship_score

    # Progress bar
    filled = int(score / 10)
    bar = "🟢" * filled + "⚪" * (10 - filled)

    # Next level info
    if score < 20:
        next_label = "آشنا"
        remaining = 20 - score
    elif score < 40:
        next_label = "رفیق"
        remaining = 40 - score
    elif score < 60:
        next_label = "رفیق صمیمی"
        remaining = 60 - score
    elif score < 80:
        next_label = "بهترین رفیق"
        remaining = 80 - score
    else:
        next_label = None
        remaining = 0

    text = (
        f"📊 **وضعیت رفاقت**\n\n"
        f"سطح: **{label}**\n"
        f"امتیاز: **{score:.0f}/100**\n"
        f"{bar}\n\n"
        f"پیام‌ها: {db_user.message_count}\n"
    )

    if next_label:
        text += f"\n🎯 تا سطح «{next_label}»: {remaining:.0f} امتیاز دیگه"
    else:
        text += "\n🏆 بالاترین سطح رفاقت! دمت گرم رفیق ❤️"

    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=get_main_keyboard())
    await callback.answer()


# ── My Tasks ──

@router.callback_query(lambda c: c.data == "my_tasks")
async def cb_my_tasks(callback: CallbackQuery, db_user: User, db_session: AsyncSession, **kwargs):
    repo = TaskRepository(db_session)
    tasks = await repo.get_pending_for_user(db_user.id)

    if not tasks:
        text = "📝 تسکی نداری فعلاً! 😌\n\nهر وقت کاری داشتی بگو ثبتش کنم."
    else:
        text = "📝 **تسک‌های فعال:**\n\n"
        for i, task in enumerate(tasks[:10], 1):
            status_emoji = "⏳" if task.status == TaskStatus.PENDING else "🔔"
            due = ""
            if task.due_at:
                due = f" | ⏰ {task.due_at.strftime('%m/%d %H:%M')}"
            text += f"{i}. {status_emoji} {task.title}{due}\n"

    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=get_main_keyboard())
    await callback.answer()


# ── My Memories ──

@router.callback_query(lambda c: c.data == "my_memories")
async def cb_my_memories(callback: CallbackQuery, db_user: User, db_session: AsyncSession, **kwargs):
    repo = MemoryRepository(db_session)
    memories = await repo.get_all_for_user(db_user.id, limit=20)

    if not memories:
        text = "🧠 هنوز چیزی ازت نمیدونم!\n\nبیشتر حرف بزن تا بیشتر بشناسمت 😊"
    else:
        text = "🧠 **چیزایی که یادمه ازت:**\n\n"
        for mem in memories:
            text += f"• **{mem.key}**: {mem.value}\n"

    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=get_main_keyboard())
    await callback.answer()


# ── About MeTi ──

@router.callback_query(lambda c: c.data == "about_meti")
async def cb_about_meti(callback: CallbackQuery, **kwargs):
    text = (
        "🤖 **مِتی – رفیق تلگرامیت**\n\n"
        "من یه رفیق هوشمندم که:\n"
        "💬 باهات حرف میزنم\n"
        "🧠 چیزایی که میگی رو یادم میمونه\n"
        "📝 تسک و یادآوری ثبت میکنم\n"
        "😄 شوخی میکنم و حالتو خوب میکنم\n\n"
        "هرچی بیشتر باهام حرف بزنی، بیشتر رفیق میشیم! ❤️\n\n"
        "ورژن ۱.۰ 🚀"
    )
    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=get_main_keyboard())
    await callback.answer()


# ── Task Done / Cancel ──

@router.callback_query(lambda c: c.data and c.data.startswith("task_done:"))
async def cb_task_done(callback: CallbackQuery, db_user: User, db_session: AsyncSession, **kwargs):
    task_id = int(callback.data.split(":")[1])
    repo = TaskRepository(db_session)
    task = await repo.get_by_id(task_id)

    if task and task.user_id == db_user.id:
        await repo.mark_done(task_id)

        # Friendship bonus
        user_repo = UserRepository(db_session)
        from config import settings
        await user_repo.update_friendship(db_user, settings.FRIENDSHIP_TASK_INCREMENT, settings.FRIENDSHIP_DAILY_CAP * 2)

        await callback.message.edit_text(
            f"✅ آفرین! «{task.title}» انجام شد! 💪\n\nیه ذره رفاقتمونم بیشتر شد 😎"
        )
    else:
        await callback.answer("این تسک مال تو نیست! 😑", show_alert=True)

    await callback.answer()


@router.callback_query(lambda c: c.data and c.data.startswith("task_cancel:"))
async def cb_task_cancel(callback: CallbackQuery, db_user: User, db_session: AsyncSession, **kwargs):
    task_id = int(callback.data.split(":")[1])
    repo = TaskRepository(db_session)
    task = await repo.get_by_id(task_id)

    if task and task.user_id == db_user.id:
        await repo.mark_cancelled(task_id)
        await callback.message.edit_text(
            f"❌ «{task.title}» لغو شد.\n\nهر وقت خواستی دوباره بگو ثبتش کنم 😊"
        )
    else:
        await callback.answer("این تسک مال تو نیست! 😑", show_alert=True)

    await callback.answer()


# ── Force Join Check ──

@router.callback_query(lambda c: c.data == "check_join")
async def cb_check_join(callback: CallbackQuery, **kwargs):
    from aiogram import Bot

    bot: Bot = callback.bot  # type: ignore

    async with get_session() as session:
        repo = AdRepository(session)
        channels = await repo.get_active_channels()

        all_joined = True
        for ch in channels:
            try:
                member = await bot.get_chat_member(
                    chat_id=ch.channel_id,
                    user_id=callback.from_user.id,
                )
                if member.status in ("left", "kicked"):
                    all_joined = False
                    break
            except Exception:
                continue

        if all_joined:
            await callback.message.edit_text(
                "عالیه! حالا میتونی از من استفاده کنی 😎\n\n"
                "بزن /start تا شروع کنیم!"
            )
        else:
            await callback.answer(
                "هنوز تو همه کانال‌ها عضو نشدی! 😐",
                show_alert=True,
            )
