"""
MeTi Memory Engine v2.5
========================
- Dual memory (private + group)
- Training tags for data extraction
- Calendar context (Miladi + Shahanshahi)
"""

import json, logging, re
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from database.models import MemoryCategory, Memory
from database.repositories import MemoryRepository

logger = logging.getLogger("meti.memory")

CATEGORY_MAP: dict[str, MemoryCategory] = {
    "personal": MemoryCategory.PERSONAL, "education": MemoryCategory.EDUCATION,
    "work": MemoryCategory.WORK, "interest": MemoryCategory.INTEREST,
    "goal": MemoryCategory.GOAL, "habit": MemoryCategory.HABIT,
    "relationship": MemoryCategory.RELATIONSHIP, "event": MemoryCategory.EVENT,
    "preference": MemoryCategory.PREFERENCE, "achievement": MemoryCategory.ACHIEVEMENT,
}

_PERMANENT_CATEGORIES = {
    MemoryCategory.PERSONAL, MemoryCategory.EDUCATION, MemoryCategory.WORK,
    MemoryCategory.INTEREST, MemoryCategory.GOAL, MemoryCategory.ACHIEVEMENT,
}

TRAINING_TAGS = {
    MemoryCategory.PERSONAL: "user_profile", MemoryCategory.EDUCATION: "user_education",
    MemoryCategory.WORK: "user_work", MemoryCategory.INTEREST: "user_interest",
    MemoryCategory.GOAL: "user_goal", MemoryCategory.HABIT: "user_behavior",
    MemoryCategory.RELATIONSHIP: "user_social", MemoryCategory.EVENT: "user_event",
    MemoryCategory.PREFERENCE: "user_preference", MemoryCategory.ACHIEVEMENT: "user_achievement",
}


def _find_balanced_json(text: str, marker: str) -> tuple[int, int] | None:
    start = text.find(f'"{marker}"')
    if start == -1: start = text.find(f"'{marker}'")
    if start == -1: return None
    bs = text.rfind('{', 0, start)
    if bs == -1: return None
    d = 0
    for i in range(bs, len(text)):
        if text[i] == '{': d += 1
        elif text[i] == '}':
            d -= 1
            if d == 0: return (bs, i + 1)
    return None


class MemoryEngine:
    def __init__(self, session: AsyncSession):
        self.repo = MemoryRepository(session)
        self.session = session

    async def process_memory_updates(self, user_id: int, ai_response: str, chat_id: int = 0) -> list[dict]:
        updates = self._extract_memory_json(ai_response)
        stored = []
        for item in updates:
            cat_str, key, value = item.get("category", ""), item.get("key", ""), item.get("value", "")
            if not key or not value: continue
            category = CATEGORY_MAP.get(cat_str.lower())
            if not category: continue
            is_perm = category in _PERMANENT_CATEGORIES
            tag = TRAINING_TAGS.get(category, "unknown")
            try:
                await self.repo.upsert(user_id=user_id, category=category, key=key,
                                       value=value, chat_id=chat_id, is_permanent=is_perm)
                stored.append({"category": cat_str, "key": key, "value": value, "tag": tag, "permanent": is_perm})
            except Exception as e:
                logger.error(f"Memory store: {e}")
        return stored

    def _extract_memory_json(self, text: str) -> list[dict]:
        span = _find_balanced_json(text, "memory_update")
        if not span: return []
        try:
            data = json.loads(text[span[0]:span[1]])
            if data.get("memory_update") and "items" in data: return data["items"]
        except: pass
        return []

    async def get_formatted_memories(self, user_id: int, chat_id: int = 0, limit: int = 10, lang: str = "fa") -> str:
        memories = await self.repo.get_relevant(user_id=user_id, chat_id=chat_id, limit=limit)
        if not memories:
            return {"fa": "اطلاعاتی نداری. آشنا شو.", "en": "No info yet. Get to know them.",
                    "ru": "Нет данных. Познакомься.", "ar": "لا معلومات بعد."}.get(lang, "No data.")

        from .calendar_utils import now_iran, miladi_to_shahanshahi
        now = now_iran()
        sy = miladi_to_shahanshahi(now.year)
        date_line = {"fa": f"📅 امروز: {now.strftime('%Y-%m-%d')} | {sy} شاهنشاهی",
                     "en": f"📅 Today: {now.strftime('%Y-%m-%d')} | {sy} Imperial",
                     "ru": f"📅 Сегодня: {now.strftime('%Y-%m-%d')} | {sy} Имперский",
                     "ar": f"📅 اليوم: {now.strftime('%Y-%m-%d')} | {sy} شاهنشاهي"}.get(lang, f"📅 {now.strftime('%Y-%m-%d')}")

        lines = [date_line]
        labels = {
            "personal": "🧑 شخصی", "education": "📚 تحصیلات", "work": "💼 کار",
            "interest": "🎯 علایق", "goal": "🎯 اهداف", "habit": "🔄 عادت‌ها",
            "relationship": "👥 روابط", "event": "📅 رویدادها",
            "preference": "❤️ ترجیحات", "achievement": "🏆 دستاوردها",
        }
        grouped: dict[str, list[str]] = {}
        for mem in memories:
            cn = mem.category.value if isinstance(mem.category, MemoryCategory) else str(mem.category)
            grouped.setdefault(cn, []).append(f"{mem.key}: {mem.value} {'🔒' if mem.is_permanent else '⏳'}")
        for cat, items in grouped.items():
            lines.append(f"{labels.get(cat, cat)}:")
            for item in items: lines.append(f"  - {item}")
        return "\n".join(lines)

    def clean_response(self, text: str) -> str:
        span = _find_balanced_json(text, "memory_update")
        if span: text = text[:span[0]] + text[span[1]:]
        return re.sub(r'\n{3,}', '\n\n', re.sub(r'  +', ' ', text)).strip()
