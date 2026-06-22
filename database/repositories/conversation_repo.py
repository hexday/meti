"""
Conversation Repository – stores recent chat history for context.
"""

from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Conversation


class ConversationRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def add_message(
        self,
        user_id: int,
        chat_id: int,
        role: str,
        content: str,
    ) -> Conversation:
        msg = Conversation(
            user_id=user_id,
            chat_id=chat_id,
            role=role,
            content=content,
        )
        self.session.add(msg)
        await self.session.flush()
        return msg

    async def get_recent(
        self,
        user_id: int,
        chat_id: int,
        limit: int = 20,
    ) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .where(
                Conversation.user_id == user_id,
                Conversation.chat_id == chat_id,
            )
            .order_by(Conversation.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        messages = list(result.scalars().all())
        messages.reverse()  # Chronological order
        return messages

    async def prune(self, user_id: int, chat_id: int, keep: int = 30) -> int:
        """Remove old messages beyond `keep` count."""
        # Get the ID of the Nth newest message
        subq = (
            select(Conversation.id)
            .where(
                Conversation.user_id == user_id,
                Conversation.chat_id == chat_id,
            )
            .order_by(Conversation.created_at.desc())
            .offset(keep)
            .limit(1)
        )
        result = await self.session.execute(subq)
        cutoff_id = result.scalar_one_or_none()

        if cutoff_id is None:
            return 0

        stmt = delete(Conversation).where(
            Conversation.user_id == user_id,
            Conversation.chat_id == chat_id,
            Conversation.id <= cutoff_id,
        )
        result = await self.session.execute(stmt)
        return result.rowcount  # type: ignore

    async def count_for_user(self, user_id: int) -> int:
        stmt = (
            select(func.count())
            .select_from(Conversation)
            .where(Conversation.user_id == user_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()
