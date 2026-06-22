"""
Group Repository v2.2
With 24h buffer auto-cleanup.
"""

import json
from typing import Optional
from datetime import datetime, timezone, timedelta

from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import GroupContext, GroupMessageBuffer


class GroupRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create(self, chat_id: int, chat_title: Optional[str] = None) -> GroupContext:
        stmt = select(GroupContext).where(GroupContext.chat_id == chat_id)
        result = await self.session.execute(stmt)
        ctx = result.scalar_one_or_none()

        if ctx is None:
            ctx = GroupContext(
                chat_id=chat_id, chat_title=chat_title,
                recurring_topics="[]", inside_jokes="[]",
                active_users="{}", user_habits="{}",
                user_nicknames="{}", group_culture="[]",
                message_count=0, meti_response_count=0,
                last_activity=datetime.utcnow(),
            )
            self.session.add(ctx)
            await self.session.flush()
        else:
            if chat_title and chat_title != ctx.chat_title:
                ctx.chat_title = chat_title
            ctx.last_activity = datetime.utcnow()
        return ctx

    async def increment_message_count(self, chat_id: int) -> int:
        ctx = await self.get_or_create(chat_id)
        ctx.message_count = (ctx.message_count or 0) + 1
        return ctx.message_count

    async def record_meti_response(self, chat_id: int) -> None:
        ctx = await self.get_or_create(chat_id)
        ctx.meti_response_count = (ctx.meti_response_count or 0) + 1
        ctx.last_meti_response = datetime.utcnow()

    async def track_user_activity(self, chat_id: int, user_id: int,
                                   username: Optional[str], first_name: Optional[str] = None) -> None:
        ctx = await self.get_or_create(chat_id)
        users = json.loads(ctx.active_users or "{}")
        uid = str(user_id)
        prev_count = users.get(uid, {}).get("msg_count", 0)
        users[uid] = {
            "username": username, "first_name": first_name,
            "msg_count": prev_count + 1,
            "last_seen": datetime.utcnow().isoformat(),
        }
        ctx.active_users = json.dumps(users, ensure_ascii=False)

    async def add_topic(self, chat_id: int, topic: str) -> None:
        ctx = await self.get_or_create(chat_id)
        topics = json.loads(ctx.recurring_topics or "[]")
        for t in topics:
            if isinstance(t, dict) and t.get("text", "").lower() == topic.lower():
                t["count"] = t.get("count", 1) + 1
                ctx.recurring_topics = json.dumps(topics, ensure_ascii=False)
                return
        topics.append({"text": topic, "count": 1})
        if len(topics) > 50:
            topics.sort(key=lambda x: x.get("count", 0) if isinstance(x, dict) else 0, reverse=True)
            topics = topics[:50]
        ctx.recurring_topics = json.dumps(topics, ensure_ascii=False)

    async def get_top_topics(self, chat_id: int, limit: int = 8) -> list[str]:
        ctx = await self.get_or_create(chat_id)
        topics = json.loads(ctx.recurring_topics or "[]")
        enriched = []
        for t in topics:
            if isinstance(t, dict):
                enriched.append((t.get("text", ""), t.get("count", 1)))
            else:
                enriched.append((str(t), 1))
        enriched.sort(key=lambda x: x[1], reverse=True)
        return [text for text, _ in enriched[:limit]]

    async def add_joke(self, chat_id: int, joke_text: str, origin_user_id: Optional[int] = None) -> None:
        ctx = await self.get_or_create(chat_id)
        jokes = json.loads(ctx.inside_jokes or "[]")
        for j in jokes:
            if isinstance(j, dict) and j.get("text", "").lower() == joke_text.lower():
                j["count"] = j.get("count", 1) + 1
                ctx.inside_jokes = json.dumps(jokes, ensure_ascii=False)
                return
        jokes.append({"text": joke_text, "origin_user": origin_user_id, "count": 1,
                       "created": datetime.utcnow().isoformat()})
        if len(jokes) > 40:
            jokes.sort(key=lambda x: x.get("count", 0) if isinstance(x, dict) else 0, reverse=True)
            jokes = jokes[:40]
        ctx.inside_jokes = json.dumps(jokes, ensure_ascii=False)

    async def get_inside_jokes(self, chat_id: int, limit: int = 6) -> list[dict]:
        ctx = await self.get_or_create(chat_id)
        jokes = json.loads(ctx.inside_jokes or "[]")
        normalised = []
        for j in jokes:
            if isinstance(j, dict):
                normalised.append(j)
            else:
                normalised.append({"text": str(j), "count": 1})
        normalised.sort(key=lambda x: x.get("count", 0), reverse=True)
        return normalised[:limit]

    async def record_habit(self, chat_id: int, user_id: int, habit: str) -> None:
        ctx = await self.get_or_create(chat_id)
        habits = json.loads(ctx.user_habits or "{}")
        uid = str(user_id)
        user_habits = habits.get(uid, [])
        for h in user_habits:
            if isinstance(h, dict) and h.get("habit", "").lower() == habit.lower():
                h["count"] = h.get("count", 1) + 1
                habits[uid] = user_habits
                ctx.user_habits = json.dumps(habits, ensure_ascii=False)
                return
        user_habits.append({"habit": habit, "count": 1})
        if len(user_habits) > 20:
            user_habits.sort(key=lambda x: x.get("count", 0) if isinstance(x, dict) else 0, reverse=True)
            user_habits = user_habits[:20]
        habits[uid] = user_habits
        ctx.user_habits = json.dumps(habits, ensure_ascii=False)

    async def get_user_habits(self, chat_id: int, user_id: int) -> list[str]:
        ctx = await self.get_or_create(chat_id)
        habits = json.loads(ctx.user_habits or "{}")
        return [h.get("habit", "") if isinstance(h, dict) else str(h) for h in habits.get(str(user_id), [])]

    async def add_culture_note(self, chat_id: int, note: str) -> None:
        ctx = await self.get_or_create(chat_id)
        culture = json.loads(ctx.group_culture or "[]")
        if note not in culture:
            culture.append(note)
            if len(culture) > 25:
                culture = culture[-25:]
        ctx.group_culture = json.dumps(culture, ensure_ascii=False)

    async def get_context_summary(self, chat_id: int) -> dict:
        ctx = await self.get_or_create(chat_id)
        return {
            "title": ctx.chat_title,
            "message_count": ctx.message_count or 0,
            "meti_response_count": ctx.meti_response_count or 0,
            "topics": await self.get_top_topics(chat_id, 8),
            "jokes": await self.get_inside_jokes(chat_id, 6),
            "culture": json.loads(ctx.group_culture or "[]"),
            "active_users": json.loads(ctx.active_users or "{}"),
            "user_habits": json.loads(ctx.user_habits or "{}"),
            "nicknames": json.loads(ctx.user_nicknames or "{}"),
        }

    # ── Message Buffer with 24h auto-cleanup ──

    async def buffer_message(self, chat_id: int, user_id: int, username: Optional[str],
                              first_name: Optional[str], content: str, is_reply_to_meti: bool = False) -> None:
        msg = GroupMessageBuffer(
            chat_id=chat_id, user_id=user_id, username=username,
            first_name=first_name, content=content, is_reply_to_meti=is_reply_to_meti,
        )
        self.session.add(msg)
        await self.session.flush()

    async def get_recent_messages(self, chat_id: int, limit: int = 20) -> list[GroupMessageBuffer]:
        stmt = (
            select(GroupMessageBuffer)
            .where(GroupMessageBuffer.chat_id == chat_id)
            .order_by(GroupMessageBuffer.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        messages = list(result.scalars().all())
        messages.reverse()
        return messages

    async def prune_buffer(self, chat_id: int, keep: int = 50) -> int:
        """Delete old messages AND anything older than 24 hours."""
        now = datetime.utcnow()
        cutoff_time = now - timedelta(hours=24)

        # Delete messages older than 24h
        stmt_time = delete(GroupMessageBuffer).where(
            GroupMessageBuffer.chat_id == chat_id,
            GroupMessageBuffer.created_at < cutoff_time,
        )
        r1 = await self.session.execute(stmt_time)

        # Also keep max `keep` messages
        subq = (
            select(GroupMessageBuffer.id)
            .where(GroupMessageBuffer.chat_id == chat_id)
            .order_by(GroupMessageBuffer.created_at.desc())
            .offset(keep).limit(1)
        )
        result = await self.session.execute(subq)
        cutoff_id = result.scalar_one_or_none()
        r2_count = 0
        if cutoff_id:
            stmt_count = delete(GroupMessageBuffer).where(
                GroupMessageBuffer.chat_id == chat_id,
                GroupMessageBuffer.id <= cutoff_id,
            )
            r2 = await self.session.execute(stmt_count)
            r2_count = r2.rowcount or 0

        return (r1.rowcount or 0) + r2_count
