"""
MeTi Keyboard Layouts  v2
Modern Telegram inline keyboards with Persian UI.
"""

from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from database.models import ForcedChannel


def get_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 وضعیت رفاقت", callback_data="friendship_status"),
                InlineKeyboardButton(text="📝 تسک‌هام", callback_data="my_tasks"),
            ],
            [
                InlineKeyboardButton(text="🧠 حافظه", callback_data="my_memories"),
                InlineKeyboardButton(text="ℹ️ درباره من", callback_data="about_meti"),
            ],
        ]
    )


def get_task_keyboard(task_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text="✅ انجام دادم", callback_data=f"task_done:{task_id}"),
            InlineKeyboardButton(text="❌ لغو", callback_data=f"task_cancel:{task_id}"),
        ]]
    )


def get_admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 آمار", callback_data="admin_stats"),
                InlineKeyboardButton(text="🧠 حافظه", callback_data="admin_memory"),
            ],
            [
                InlineKeyboardButton(text="📢 تبلیغات", callback_data="admin_ads"),
                InlineKeyboardButton(text="📨 ارسال همگانی", callback_data="admin_broadcast"),
            ],
            [
                InlineKeyboardButton(text="🔗 کانال اجباری", callback_data="admin_channels"),
                InlineKeyboardButton(text="🤖 مدل", callback_data="admin_model"),
            ],
            [
                InlineKeyboardButton(text="⚙️ فیچرها", callback_data="admin_features"),
                InlineKeyboardButton(text="🔄 ریلود", callback_data="admin_reload"),
            ],
        ]
    )


def get_force_join_keyboard(channels: list[ForcedChannel]) -> InlineKeyboardMarkup:
    buttons = []
    for ch in channels:
        buttons.append([InlineKeyboardButton(
            text=f"📢 عضویت در {ch.channel_title}",
            url=f"https://t.me/{ch.channel_username}",
        )])
    buttons.append([InlineKeyboardButton(text="✅ عضو شدم", callback_data="check_join")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_ad_keyboard(button_text: str | None, button_url: str | None, ad_id: int) -> InlineKeyboardMarkup | None:
    if not button_text or not button_url:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=button_text, url=button_url)]]
    )


def get_confirm_keyboard(action: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text="✅ بله", callback_data=f"confirm:{action}"),
            InlineKeyboardButton(text="❌ خیر", callback_data=f"cancel:{action}"),
        ]]
    )


def get_stats_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📈 ۲۴ ساعت", callback_data="stats_24h"),
                InlineKeyboardButton(text="📊 ۷ روز", callback_data="stats_7d"),
            ],
            [InlineKeyboardButton(text="🔙 برگشت", callback_data="admin_panel")],
        ]
    )
