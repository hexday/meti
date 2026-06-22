"""
MeTi Scheduler v2.4
====================
- UTC comparison for SQLite
- Shamsi date in reminders
- 2-min grace period for new tasks
- 30-min overdue cutoff
"""

import logging
import random
from datetime import datetime, timezone, timedelta

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from database.repositories import TaskRepository, MemoryRepository
from database.models import TaskStatus
from database.session import get_session
from .calendar_utils import format_datetime_iran

logger = logging.getLogger("meti.scheduler")

REMINDER_MSGS = [
    "داش {time_display} «{title}» داری 😑 آماده‌ای؟ 👀",
    "هی رفیق! {time_display} «{title}» داری. یادت نره! 😏",
    "«{title}» {time_display} شروع میشه. حله؟ 💪",
    "داداش {time_display} «{title}»! بجنب 🏃",
]

OVERDUE_MSGS = [
    "داش «{title}» رد شد! اوکیه؟ 😐",
    "هی! «{title}» تموم شد. انجامش دادی؟ 🤔",
]


class ReminderScheduler:
    def __init__(self, bot: Bot):
        self.bot = bot

    async def check_and_send_reminders(self) -> int:
        sent = 0
        now_utc = datetime.utcnow()

        async with get_session() as session:
            repo = TaskRepository(session)
            window = now_utc + timedelta(minutes=15)
            tasks = await repo.get_due_tasks(before=window)

            for task in tasks:
                if task.status in (TaskStatus.CANCELLED, TaskStatus.DONE):
                    continue
                if task.due_at is None:
                    continue

                due = task.due_at

                # Skip just-created tasks (< 2 min old)
                if task.created_at:
                    if (now_utc - task.created_at).total_seconds() < 120:
                        continue

                minutes_until = int((due - now_utc).total_seconds() / 60)

                # Skip if reminded < 3 min ago
                if task.last_reminded:
                    if (now_utc - task.last_reminded).total_seconds() < 180:
                        continue

                # Format time in Shamsi for display
                from .task_detector import _utc_to_iran
                iran_time = _utc_to_iran(due)
                time_display = format_datetime_iran(iran_time)

                if minutes_until < -30:
                    continue  # too overdue
                elif minutes_until < -2:
                    msg = random.choice(OVERDUE_MSGS).format(title=task.title)
                elif minutes_until <= 15:
                    msg = random.choice(REMINDER_MSGS).format(
                        title=task.title, time_display=time_display
                    )
                else:
                    continue

                keyboard = InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✅ انجام دادم", callback_data=f"task_done:{task.id}"),
                    InlineKeyboardButton(text="❌ لغو", callback_data=f"task_cancel:{task.id}"),
                ]])

                try:
                    await self.bot.send_message(chat_id=task.chat_id, text=msg, reply_markup=keyboard)
                    await repo.mark_reminded(task.id)
                    sent += 1
                    logger.info(f"Reminder: #{task.id} '{task.title}' ({minutes_until}min)")
                except Exception as e:
                    logger.error(f"Reminder failed: #{task.id}: {e}")

            # Cleanup expired memories
            try:
                cleaned = await MemoryRepository(session).cleanup_expired()
                if cleaned > 0:
                    logger.info(f"Cleaned {cleaned} expired memories")
            except Exception as e:
                logger.error(f"Memory cleanup: {e}")

        return sent
