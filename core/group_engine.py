"""
MeTi Group Social Engine v2.2
==============================
- Responds to name/tag/reply
- Reads group conversation for context
- Learns from messages (anonymous tagging)
- Merges private+group memories for each user
- Spontaneous participation (rare, smart)
- 24h buffer auto-cleanup
"""

from __future__ import annotations

import json
import logging
import random
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

import yaml
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import GroupMessageBuffer
from database.repositories.group_repo import GroupRepository
from database.repositories.memory_repo import MemoryRepository

logger = logging.getLogger("meti.group")


def _cfg(name: str, default):
    try:
        from config import settings
        return getattr(settings, name, default)
    except (RuntimeError, Exception):
        return default


_GROUP_YAML_PATH = Path(__file__).parent.parent / "personality" / "group.yaml"


def _load_group_config() -> dict:
    if _GROUP_YAML_PATH.exists():
        with open(_GROUP_YAML_PATH, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


_group_cfg: dict = _load_group_config()


def reload_group_config() -> None:
    global _group_cfg
    _group_cfg = _load_group_config()


# ── Data classes ──

@dataclass
class RelevanceReport:
    total: int = 0
    signals: dict[str, int] = field(default_factory=dict)
    trigger_type: str = "none"
    matched_memory_keys: list[str] = field(default_factory=list)
    matched_habits: list[str] = field(default_factory=list)
    matched_jokes: list[str] = field(default_factory=list)
    is_serious_mood: bool = False
    is_argument: bool = False


@dataclass
class ParticipationDecision:
    should_respond: bool = False
    reason: str = ""
    report: RelevanceReport = field(default_factory=RelevanceReport)
    response_hint: str = ""


# ══════════════════════════════════════
# 1. MESSAGE OBSERVER
# ══════════════════════════════════════

class MessageObserver:
    def __init__(self, bot_username: str, bot_id: int = 0):
        self.bot_username = bot_username.lower().replace("@", "")
        self.bot_id = bot_id
        self._weights = _group_cfg.get("relevance_weights", {})
        self._name_triggers = _group_cfg.get("name_triggers", ["متی", "مِتی", "meti"])
        self._question_indicators = _group_cfg.get("question_indicators", ["؟"])
        self._habit_triggers = _group_cfg.get("habit_triggers", {})
        self._serious_kw = _group_cfg.get("serious_mood_keywords", [])
        self._argument_kw = _group_cfg.get("argument_keywords", [])

    def score(self, message: Message, user_memories: list[str],
              user_habits: list[str], inside_jokes: list[dict]) -> RelevanceReport:

        report = RelevanceReport()
        text = (message.text or "").strip()
        text_lower = text.lower()
        if not text:
            return report

        # 1. @mention
        if f"@{self.bot_username}" in text_lower:
            s = self._weights.get("mentioned_at", 100)
            report.signals["mentioned_at"] = s
            report.total += s
            report.trigger_type = "mention"

        # 2. Reply to MeTi (by username OR by user id)
        if message.reply_to_message and message.reply_to_message.from_user:
            reply_user = message.reply_to_message.from_user
            is_reply = False
            if reply_user.username and reply_user.username.lower() == self.bot_username:
                is_reply = True
            if self.bot_id and reply_user.id == self.bot_id:
                is_reply = True
            if is_reply:
                s = self._weights.get("replied_to", 100)
                report.signals["replied_to"] = s
                report.total += s
                report.trigger_type = "reply"

        # 3. Name called (flexible matching)
        for trigger in self._name_triggers:
            if trigger.lower() in text_lower:
                s = self._weights.get("name_called", 90)
                report.signals["name_called"] = s
                report.total += s
                if report.trigger_type == "none":
                    report.trigger_type = "name"
                break

        # 4. Direct question to MeTi
        if report.trigger_type in ("name", "mention"):
            for qi in self._question_indicators:
                if qi in text:
                    s = self._weights.get("direct_question", 75)
                    if "direct_question" not in report.signals:
                        report.signals["direct_question"] = s
                        report.total += s
                        report.trigger_type = "question"
                    break

        # 5. General question
        if report.trigger_type == "none":
            for qi in self._question_indicators:
                if qi in text:
                    s = self._weights.get("contains_question", 20)
                    report.signals["contains_question"] = s
                    report.total += s
                    break

        # 6. Memory match
        if user_memories:
            for mem_key in user_memories:
                if len(mem_key) >= 3 and mem_key.lower() in text_lower:
                    s = self._weights.get("memory_match", 40)
                    report.signals["memory_match"] = s
                    report.total += s
                    report.matched_memory_keys.append(mem_key)
                    if report.trigger_type == "none":
                        report.trigger_type = "memory"
                    break

        # 7. Habit match
        for habit_name, keywords in self._habit_triggers.items():
            for kw in keywords:
                if kw in text_lower:
                    s = self._weights.get("user_habit_match", 35)
                    report.signals["user_habit_match"] = s
                    report.total += s
                    report.matched_habits.append(habit_name)
                    if report.trigger_type == "none":
                        report.trigger_type = "habit"
                    break
            if report.matched_habits:
                break

        # 8. Inside joke
        for joke in inside_jokes:
            joke_text = joke.get("text", "") if isinstance(joke, dict) else str(joke)
            if joke_text and len(joke_text) >= 3 and joke_text.lower() in text_lower:
                s = self._weights.get("inside_joke_match", 45)
                report.signals["inside_joke_match"] = s
                report.total += s
                report.matched_jokes.append(joke_text)
                if report.trigger_type == "none":
                    report.trigger_type = "joke"
                break

        # 9. Mood detection
        for kw in self._serious_kw:
            if kw in text_lower:
                report.is_serious_mood = True
                break
        for kw in self._argument_kw:
            if kw in text_lower:
                report.is_argument = True
                break

        return report


# ══════════════════════════════════════
# 2. PARTICIPATION GATE
# ══════════════════════════════════════

class ParticipationGate:
    def __init__(self):
        self._rules = _group_cfg.get("interruption_rules", {})
        self._last_response_time: dict[int, float] = {}
        self._last_response_by_meti: dict[int, bool] = {}
        self._messages_since_response: dict[int, int] = {}

    def record_message(self, chat_id: int, is_meti: bool) -> None:
        if is_meti:
            self._last_response_time[chat_id] = time.time()
            self._last_response_by_meti[chat_id] = True
            self._messages_since_response[chat_id] = 0
        else:
            self._last_response_by_meti[chat_id] = False
            self._messages_since_response[chat_id] = self._messages_since_response.get(chat_id, 0) + 1

    def decide(self, chat_id: int, report: RelevanceReport) -> ParticipationDecision:
        decision = ParticipationDecision(report=report)

        # Hard triggers: always respond
        if report.total >= 90 and report.trigger_type in ("mention", "reply", "name", "question"):
            decision.should_respond = True
            decision.reason = f"direct_{report.trigger_type}"
            decision.response_hint = self._build_hint(report)
            return decision

        # Never interrupt serious/arguments
        if report.is_serious_mood:
            return ParticipationDecision(report=report, reason="serious_mood")
        if report.is_argument:
            return ParticipationDecision(report=report, reason="argument")

        # No back-to-back
        if self._last_response_by_meti.get(chat_id, False):
            if report.trigger_type not in ("mention", "reply", "name", "question"):
                return ParticipationDecision(report=report, reason="back_to_back")

        # Cooldown
        cooldown = self._rules.get("cooldown_after_response_seconds", _cfg("GROUP_COOLDOWN_SECONDS", 45))
        last = self._last_response_time.get(chat_id, 0)
        if time.time() - last < cooldown:
            if report.trigger_type not in ("mention", "reply", "name", "question"):
                return ParticipationDecision(report=report, reason="cooldown")

        # Min messages between spontaneous
        min_msgs = self._rules.get("min_messages_between_spontaneous", 4)
        if self._messages_since_response.get(chat_id, 999) < min_msgs:
            if report.trigger_type not in ("mention", "reply", "name", "question"):
                return ParticipationDecision(report=report, reason="too_few_msgs")

        # Social triggers (probabilistic)
        threshold = _cfg("GROUP_RELEVANCE_THRESHOLD", 30)
        spont_threshold = _cfg("GROUP_SPONTANEOUS_THRESHOLD", 55)

        if report.total >= threshold:
            if report.trigger_type in ("memory", "habit", "joke"):
                if report.total >= spont_threshold:
                    decision.should_respond = True
                    decision.reason = f"social_{report.trigger_type}"
                    decision.response_hint = self._build_hint(report)
                    return decision
                chance = min(0.30, report.total / 200.0)
                if random.random() < chance:
                    decision.should_respond = True
                    decision.reason = f"prob_{report.trigger_type}"
                    decision.response_hint = self._build_hint(report)
                    return decision

            if report.total >= spont_threshold:
                if random.random() < 0.12:
                    decision.should_respond = True
                    decision.reason = "organic"
                    decision.response_hint = self._build_hint(report)
                    return decision

        return ParticipationDecision(report=report, reason="below_threshold")

    def _build_hint(self, report: RelevanceReport) -> str:
        parts = []
        if report.trigger_type == "mention": parts.append("تگ شدی")
        elif report.trigger_type == "reply": parts.append("ریپلای به تو")
        elif report.trigger_type == "name": parts.append("اسمت رو صدا زدن")
        elif report.trigger_type == "question": parts.append("ازت سوال پرسیدن")
        elif report.trigger_type == "memory": parts.append(f"حافظه: {', '.join(report.matched_memory_keys[:2])}")
        elif report.trigger_type == "habit": parts.append(f"عادت: {', '.join(report.matched_habits[:2])}")
        elif report.trigger_type == "joke": parts.append(f"جوک داخلی: {', '.join(report.matched_jokes[:2])}")
        return " | ".join(parts)


# ══════════════════════════════════════
# 3. CONTEXT BUILDER
# ══════════════════════════════════════

class GroupContextBuilder:
    def __init__(self, repo: GroupRepository):
        self.repo = repo

    async def build(self, chat_id: int, current_user_id: int, decision: ParticipationDecision) -> str:
        summary = await self.repo.get_context_summary(chat_id)
        recent = await self.repo.get_recent_messages(chat_id, limit=_cfg("GROUP_BUFFER_SIZE", 20))

        parts = []
        parts.append(f"گروه: «{summary.get('title', '?')}» | پیام‌ها: {summary.get('message_count', 0)}")

        # Recent conversation
        if recent:
            parts.append("\n── مکالمه اخیر ──")
            for msg in recent[-15:]:
                name = msg.first_name or msg.username or "?"
                parts.append(f"[{name}]: {msg.content[:150]}")

        # Inside jokes
        jokes = summary.get("jokes", [])
        if jokes:
            parts.append("\n── جوک‌های داخلی ──")
            for j in jokes[:5]:
                parts.append(f"• {j.get('text', '') if isinstance(j, dict) else j}")

        # Topics
        topics = summary.get("topics", [])
        if topics:
            parts.append(f"\n── موضوعات: {', '.join(topics[:6])}")

        # User habits
        habits = summary.get("user_habits", {}).get(str(current_user_id), [])
        if habits:
            h_texts = [h.get("habit", "") if isinstance(h, dict) else str(h) for h in habits[:4]]
            parts.append(f"\n── عادت‌های این کاربر: {', '.join(h_texts)}")

        # Hint
        if decision.response_hint:
            parts.append(f"\n── علت جواب: {decision.response_hint}")

        # Rules
        parts.append("\n── قوانین ──")
        parts.append("حداکثر ۱-۲ جمله. مثل عضو گروه حرف بزن. اسپم نکن.")
        if decision.reason.startswith("social_") or decision.reason.startswith("prob_") or decision.reason == "organic":
            parts.append("خودت خواستی حرف بزنی — خیلی طبیعی باش.")

        return "\n".join(parts)


# ══════════════════════════════════════
# 4. GROUP MEMORY TRACKER
# ══════════════════════════════════════

class GroupMemoryTracker:
    def __init__(self, repo: GroupRepository):
        self.repo = repo

    async def process_ai_response(self, chat_id: int, ai_response: str) -> None:
        data = self._extract_json(ai_response)
        if not data:
            return
        for joke in data.get("jokes", []):
            if isinstance(joke, str) and joke.strip():
                await self.repo.add_joke(chat_id, joke.strip())
        for note in data.get("culture", []):
            if isinstance(note, str) and note.strip():
                await self.repo.add_culture_note(chat_id, note.strip())

    def _extract_json(self, text: str) -> Optional[dict]:
        try:
            start = text.find('{"group_memory"')
            if start == -1:
                start = text.find('{ "group_memory"')
            if start == -1:
                return None
            depth = 0
            end = start
            for i in range(start, len(text)):
                if text[i] == '{': depth += 1
                elif text[i] == '}':
                    depth -= 1
                    if depth == 0: end = i + 1; break
            return json.loads(text[start:end]).get("group_memory", {})
        except (json.JSONDecodeError, ValueError):
            return None

    def clean_response(self, text: str) -> str:
        from .memory import _find_balanced_json
        span = _find_balanced_json(text, "group_memory")
        if span is not None:
            text = text[:span[0]] + text[span[1]:]
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r'  +', ' ', text)
        return text.strip()


# ══════════════════════════════════════
# 5. ORCHESTRATOR
# ══════════════════════════════════════

class GroupSocialEngine:
    def __init__(self, session: AsyncSession, bot_username: str, bot_id: int = 0):
        self.session = session
        self.repo = GroupRepository(session)
        self.memory_repo = MemoryRepository(session)
        self.observer = MessageObserver(bot_username, bot_id=bot_id)
        self.gate = _participation_gate
        self.context_builder = GroupContextBuilder(self.repo)
        self.memory_tracker = GroupMemoryTracker(self.repo)
        self.bot_username = bot_username

    async def observe(self, message: Message) -> ParticipationDecision:
        if not message.text or not message.from_user:
            return ParticipationDecision(reason="no_text")

        user_id = message.from_user.id
        chat_id = message.chat.id
        text = message.text.strip()

        # Buffer
        is_reply = False
        if message.reply_to_message and message.reply_to_message.from_user:
            ru = message.reply_to_message.from_user
            if (ru.username and ru.username.lower() == self.bot_username.lower()) or \
               (self.observer.bot_id and ru.id == self.observer.bot_id):
                is_reply = True

        await self.repo.buffer_message(
            chat_id=chat_id, user_id=user_id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            content=text[:500], is_reply_to_meti=is_reply,
        )
        await self.repo.track_user_activity(
            chat_id=chat_id, user_id=user_id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        await self.repo.increment_message_count(chat_id)
        self.gate.record_message(chat_id, is_meti=False)

        # Get context for scoring
        user_memory_keys = await self._get_user_memory_keys(user_id, chat_id)
        user_habits = await self.repo.get_user_habits(chat_id, user_id)
        inside_jokes = await self.repo.get_inside_jokes(chat_id, limit=10)

        report = self.observer.score(message, user_memory_keys, user_habits, inside_jokes)
        decision = self.gate.decide(chat_id, report)

        logger.info(
            f"Group {chat_id} | user={user_id} | score={report.total} | "
            f"trigger={report.trigger_type} | respond={decision.should_respond} | reason={decision.reason}"
        )
        return decision

    async def build_context(self, chat_id: int, user_id: int, decision: ParticipationDecision) -> str:
        return await self.context_builder.build(chat_id, user_id, decision)

    async def after_response(self, chat_id: int, ai_response: str) -> str:
        self.gate.record_message(chat_id, is_meti=True)
        await self.repo.record_meti_response(chat_id)
        await self.memory_tracker.process_ai_response(chat_id, ai_response)
        cleaned = self.memory_tracker.clean_response(ai_response)
        await self.repo.prune_buffer(chat_id, keep=_cfg("GROUP_BUFFER_PRUNE_KEEP", 50))
        return cleaned

    async def track_habit(self, chat_id: int, user_id: int, habit: str) -> None:
        await self.repo.record_habit(chat_id, user_id, habit)

    async def _get_user_memory_keys(self, user_id: int, chat_id: int) -> list[str]:
        """Get merged private + group memory keys."""
        try:
            memories = await self.memory_repo.get_relevant(
                user_id=user_id, chat_id=chat_id, limit=15
            )
            return [m.key for m in memories]
        except Exception:
            return []


_participation_gate = ParticipationGate()
