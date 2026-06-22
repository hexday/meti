"""
Memory Repository v2.2
Dual memory: chat_id=0 for private, chat_id>0 for group-specific.
Supports permanent vs cached (24h expiry) memories.
"""

from datetime import datetime, timezone, timedelta
from typing import Optional

from sqlalchemy import select, update, delete, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Memory, MemoryCategory


class MemoryRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert(
        self,
        user_id: int,
        category: MemoryCategory,
        key: str,
        value: str,
        chat_id: int = 0,
        confidence: float = 1.0,
        is_permanent: bool = False,
    ) -> Memory:
        stmt = select(Memory).where(
            Memory.user_id == user_id,
            Memory.chat_id == chat_id,
            Memory.category == category,
            Memory.key == key,
        )
        result = await self.session.execute(stmt)
        memory = result.scalar_one_or_none()

        now = datetime.utcnow()
        if memory:
            memory.value = value
            memory.confidence = confidence
            memory.updated_at = now
            if is_permanent:
                memory.is_permanent = True
        else:
            memory = Memory(
                user_id=user_id,
                chat_id=chat_id,
                category=category,
                key=key,
                value=value,
                confidence=confidence,
                is_permanent=is_permanent,
            )
            self.session.add(memory)

        await self.session.flush()
        return memory

    async def get_relevant(
        self,
        user_id: int,
        categories: list[MemoryCategory] | None = None,
        chat_id: int | None = None,
        limit: int = 10,
    ) -> list[Memory]:
        """Get memories. If chat_id given, merge private(0) + group memories."""
        stmt = select(Memory).where(Memory.user_id == user_id)

        if chat_id is not None:
            # Merge: private memories (chat_id=0) + this group's memories
            stmt = stmt.where(or_(Memory.chat_id == 0, Memory.chat_id == chat_id))
        else:
            stmt = stmt.where(Memory.chat_id == 0)

        if categories:
            stmt = stmt.where(Memory.category.in_(categories))

        stmt = stmt.order_by(
            Memory.is_permanent.desc(),
            Memory.times_referenced.desc(),
            Memory.updated_at.desc(),
        ).limit(limit)

        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_for_user(self, user_id: int, limit: int = 50) -> list[Memory]:
        stmt = (
            select(Memory)
            .where(Memory.user_id == user_id)
            .order_by(Memory.is_permanent.desc(), Memory.updated_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def increment_reference(self, memory_id: int) -> None:
        stmt = update(Memory).where(Memory.id == memory_id).values(
            times_referenced=Memory.times_referenced + 1
        )
        await self.session.execute(stmt)

    async def delete_memory(self, memory_id: int) -> None:
        stmt = delete(Memory).where(Memory.id == memory_id)
        await self.session.execute(stmt)

    async def cleanup_expired(self) -> int:
        """Delete non-permanent memories older than 24 hours."""
        # Use naive UTC to match SQLite storage (no timezone info)
        cutoff = datetime.utcnow() - timedelta(hours=24)
        stmt = delete(Memory).where(
            and_(
                Memory.is_permanent == False,
                Memory.updated_at < cutoff,
            )
        )
        result = await self.session.execute(stmt)
        return result.rowcount or 0

    async def search_by_key(self, user_id: int, keyword: str) -> list[Memory]:
        stmt = (
            select(Memory)
            .where(Memory.user_id == user_id, Memory.key.ilike(f"%{keyword}%"))
            .limit(10)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
