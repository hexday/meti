"""
MeTi i18n v2.5
===============
4-language support: fa (Persian), en (English), ru (Russian), ar (Arabic).
Language detected from Telegram user's language_code.
"""

import logging
from typing import Optional

logger = logging.getLogger("meti.i18n")

SUPPORTED_LANGS = {"fa", "en", "ru", "ar"}
DEFAULT_LANG = "fa"

# ── Strings ──
_STRINGS: dict[str, dict[str, str]] = {
    "welcome_new": {
        "fa": "سلام! من مِتی‌ام 😎 یه رفیق تلگرامی.\nباهام حرف بزن، تسک بذار، یا فقط گپ بزنیم! 💬",
        "en": "Hey! I'm MeTi 😎 Your Telegram buddy.\nChat with me, set reminders, or just hang out! 💬",
        "ru": "Привет! Я MeTi 😎 Твой друг в Телеграме.\nОбщайся, ставь напоминания, или просто болтай! 💬",
        "ar": "مرحباً! أنا MeTi 😎 صديقك في تلغرام.\nتحدث معي، أنشئ تذكيرات، أو دردش فقط! 💬",
    },
    "help": {
        "fa": "💬 حرف بزن\n📝 تسک و یادآوری\n🧠 حافظه\n📊 سطح رفاقت",
        "en": "💬 Chat\n📝 Tasks & reminders\n🧠 Memory\n📊 Friendship level",
        "ru": "💬 Общение\n📝 Задачи и напоминания\n🧠 Память\n📊 Уровень дружбы",
        "ar": "💬 محادثة\n📝 مهام وتذكيرات\n🧠 ذاكرة\n📊 مستوى الصداقة",
    },
    "menu_prompt": {
        "fa": "بفرما رفیق! چیکار کنم؟ 😊",
        "en": "What can I do for you? 😊",
        "ru": "Чем могу помочь? 😊",
        "ar": "كيف أقدر أساعدك؟ 😊",
    },
    "error_retry": {
        "fa": "یه لحظه هنگ کردم 😅 دوباره بگو؟",
        "en": "Oops, brain freeze 😅 Say that again?",
        "ru": "Ой, завис 😅 Повтори?",
        "ar": "لحظة، تعلقت 😅 قلها مرة ثانية؟",
    },
    "error_group": {
        "fa": "😐",
        "en": "😐",
        "ru": "😐",
        "ar": "😐",
    },
    "text_only": {
        "fa": "فعلاً فقط متن میفهمم 😅",
        "en": "I only understand text for now 😅",
        "ru": "Пока понимаю только текст 😅",
        "ar": "حالياً أفهم النصوص فقط 😅",
    },
    "rate_limited": {
        "fa": "آروم‌تر داش 😅 یه کم صبر کن",
        "en": "Slow down buddy 😅 Wait a moment",
        "ru": "Помедленнее 😅 Подожди немного",
        "ar": "بالراحة 😅 انتظر شوي",
    },
    "task_done": {
        "fa": "✅ آفرین! انجام شد 💪",
        "en": "✅ Nice! Done 💪",
        "ru": "✅ Отлично! Сделано 💪",
        "ar": "✅ أحسنت! تم 💪",
    },
    "task_cancelled": {
        "fa": "❌ لغو شد",
        "en": "❌ Cancelled",
        "ru": "❌ Отменено",
        "ar": "❌ تم الإلغاء",
    },
    "friendship_label": {
        "fa": {"stranger": "غریبه", "acquaintance": "آشنا", "friend": "رفیق", "close_friend": "رفیق صمیمی", "best_friend": "بهترین رفیق"},
        "en": {"stranger": "Stranger", "acquaintance": "Acquaintance", "friend": "Friend", "close_friend": "Close Friend", "best_friend": "Best Friend"},
        "ru": {"stranger": "Незнакомец", "acquaintance": "Знакомый", "friend": "Друг", "close_friend": "Близкий друг", "best_friend": "Лучший друг"},
        "ar": {"stranger": "غريب", "acquaintance": "معرفة", "friend": "صديق", "close_friend": "صديق مقرب", "best_friend": "أفضل صديق"},
    },
}


def detect_lang(language_code: Optional[str]) -> str:
    """Detect user language from Telegram language_code."""
    if not language_code:
        return DEFAULT_LANG
    code = language_code.lower().split("-")[0].split("_")[0]
    if code in SUPPORTED_LANGS:
        return code
    # Mappings for common codes
    if code in ("per", "fas"):
        return "fa"
    if code in ("ara",):
        return "ar"
    if code in ("rus",):
        return "ru"
    # Default to English for unknown languages
    if code not in ("fa", "en", "ru", "ar"):
        return "en"
    return DEFAULT_LANG


def t(key: str, lang: str = "fa") -> str:
    """Get translated string."""
    strings = _STRINGS.get(key, {})
    return strings.get(lang, strings.get("fa", strings.get("en", key)))


def t_friendship(level_value: str, lang: str = "fa") -> str:
    """Get friendship level label in language."""
    labels = _STRINGS.get("friendship_label", {}).get(lang, {})
    return labels.get(level_value, level_value)
