"""
MeTi Task Agent v2.5
=====================
- Dual calendar: Miladi + Shahanshahi
- 4-language date keywords
- Iran TZ → naive UTC for SQLite
"""

import json
import logging
import re
from datetime import datetime, timezone, timedelta
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from database.repositories import TaskRepository
from .memory import _find_balanced_json
from .calendar_utils import (
    IRAN_TZ, now_iran, format_datetime_iran,
    to_english_digits, miladi_to_shahanshahi, parse_shahanshahi_year,
)

logger = logging.getLogger("meti.task_agent")

PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
def normalize_digits(text: str) -> str:
    return text.translate(PERSIAN_DIGITS).translate(ARABIC_DIGITS)

def _iran_to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None: dt = dt.replace(tzinfo=IRAN_TZ)
    return dt.astimezone(timezone.utc).replace(tzinfo=None)

def _utc_to_iran(dt: datetime) -> datetime:
    if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IRAN_TZ)

# Multi-language relative date keywords
_RELATIVE_DATES = {
    "day_after_tomorrow": ["پس‌فردا", "پسفردا", "پس فردا", "послезавтра", "day after tomorrow", "بعد غد"],
    "tomorrow": ["فردا", "tomorrow", "завтра", "غدا", "غداً"],
    "today": ["امروز", "today", "сегодня", "اليوم"],
}

TASK_EXTRACT_PROMPT = """Extract task/reminder from this message.

Now: {now} (Iran Time, {sy} Imperial)

Message: "{message}"

JSON output:
{{"task_detected": true/false, "title": "short title", "date": "YYYY-MM-DD", "time": "HH:MM", "description": "detail"}}

Rules:
- Date MUST be YYYY-MM-DD (Gregorian)
- "فردا/tomorrow/завтра/غدا" = {tomorrow}
- "پسفردا" = {day_after}
- If no time mentioned, use 09:00
- JSON only, no explanation"""


class TaskDetector:
    def __init__(self, session: AsyncSession):
        self.repo = TaskRepository(session)

    async def process_response(self, user_id: int, chat_id: int, ai_response: str) -> Optional[dict]:
        task_data = self._extract_task_json(ai_response)
        if not task_data: return None
        title = task_data.get("title", "").strip()
        if not title: return None

        due_iran = self._parse_datetime(task_data.get("date", ""), task_data.get("time", ""))
        due_utc = None
        if due_iran:
            now = now_iran()
            if due_iran < now and due_iran.date() == now.date():
                due_iran += timedelta(days=1)
            due_utc = _iran_to_utc(due_iran)
            logger.info(f"Task: '{title}' → {format_datetime_iran(due_iran)} (UTC: {due_utc.strftime('%H:%M')})")

        try:
            task = await self.repo.create(user_id=user_id, chat_id=chat_id, title=title,
                                          description=task_data.get("description"), due_at=due_utc)
            return {"id": task.id, "title": title, "due_at": due_iran.isoformat() if due_iran else None}
        except Exception as e:
            logger.error(f"Task creation failed: {e}")
            return None

    async def extract_with_ai(self, pool, message_text: str, thinker_model: str) -> Optional[dict]:
        now = now_iran()
        sy = miladi_to_shahanshahi(now.year)
        prompt = TASK_EXTRACT_PROMPT.format(
            now=now.strftime("%Y-%m-%d %H:%M"), sy=sy,
            message=message_text[:300],
            tomorrow=(now + timedelta(days=1)).strftime("%Y-%m-%d"),
            day_after=(now + timedelta(days=2)).strftime("%Y-%m-%d"),
        )
        try:
            result = await pool.call(model=thinker_model,
                messages=[{"role": "system", "content": "JSON only."},
                          {"role": "user", "content": prompt}],
                max_tokens=150, temperature=0.1)
            if result:
                s, e = result.find("{"), result.rfind("}") + 1
                if s >= 0 and e > s:
                    data = json.loads(result[s:e])
                    if data.get("task_detected"): return data
        except Exception as e:
            logger.warning(f"AI task extraction: {e}")
        return None

    def _extract_task_json(self, text: str) -> Optional[dict]:
        span = _find_balanced_json(text, "task_detected")
        if not span: return None
        try:
            data = json.loads(text[span[0]:span[1]])
            return data if data.get("task_detected") else None
        except: return None

    def _parse_datetime(self, date_str: str, time_str: str) -> Optional[datetime]:
        if not date_str and not time_str: return None
        date_str = normalize_digits(date_str.strip())
        time_str = normalize_digits(time_str.strip())
        now = now_iran()
        target_date = now.date()

        # 1. Relative dates (multi-language, longer first)
        matched = False
        for kws in _RELATIVE_DATES["day_after_tomorrow"]:
            if kws in date_str:
                target_date = now.date() + timedelta(days=2); matched = True; break
        if not matched:
            for kws in _RELATIVE_DATES["tomorrow"]:
                if kws in date_str:
                    target_date = now.date() + timedelta(days=1); matched = True; break
        if not matched:
            for kws in _RELATIVE_DATES["today"]:
                if kws in date_str:
                    target_date = now.date(); matched = True; break

        # 2. Shahanshahi year (e.g. 2585)
        if not matched:
            sh_year = parse_shahanshahi_year(date_str)
            if sh_year:
                target_date = target_date.replace(year=sh_year)
                matched = True

        # 3. Miladi formats
        if not matched:
            for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%m/%d", "%d/%m/%Y"]:
                try:
                    p = datetime.strptime(date_str, fmt)
                    target_date = p.date()
                    if target_date.year == 1900: target_date = target_date.replace(year=now.year)
                    break
                except ValueError: continue

        # Parse time
        h, m = 9, 0
        if time_str:
            tc = re.sub(r'[^\d:]', '', time_str)
            if ':' in tc:
                parts = tc.split(':')
                try: h, m = int(parts[0]), int(parts[1]) if len(parts) > 1 else 0
                except: pass
            elif tc.isdigit(): h = int(tc)

        try:
            return datetime(target_date.year, target_date.month, target_date.day, h, m, tzinfo=IRAN_TZ)
        except: return None

    def clean_response(self, text: str) -> str:
        span = _find_balanced_json(text, "task_detected")
        if span: text = text[:span[0]] + text[span[1]:]
        return re.sub(r'\n{3,}', '\n\n', re.sub(r'  +', ' ', text)).strip()
