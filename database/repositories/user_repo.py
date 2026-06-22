"""
User Repository – CRUD operations for User model.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User, FriendshipLevel


def _calc_level(score: float) -> FriendshipLevel:
    if score >= 80:
        return FriendshipLevel.BEST_FRIEND
    if score >= 60:
        return FriendshipLevel.CLOSE_FRIEND
    if score >= 40:
        return FriendshipLevel.FRIEND
    if score >= 20:
        return FriendshipLevel.ACQUAINTANCE
    return FriendshipLevel.STRANGER


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create(
        self,
        user_id: int,
        username: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        language_code: Optional[str] = None,
    ) -> User:
        stmt = select(User).where(User.id == user_id)
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()

        if user is None:
            user = User(
                id=user_id,
                username=username,
                first_name=first_name,
                last_name=last_name,
                language_code=language_code,
                first_seen=datetime.utcnow(),
                last_active=datetime.utcnow(),
            )
            self.session.add(user)
            await self.session.flush()
        else:
            # Update profile info
            user.username = username
            user.first_name = first_name
            user.last_name = last_name
            user.last_active = datetime.utcnow()

        return user

    async def get(self, user_id: int) -> Optional[User]:
        stmt = select(User).where(User.id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def increment_message_count(self, user_id: int) -> None:
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(
                message_count=User.message_count + 1,
                last_active=datetime.utcnow(),
            )
        )
        await self.session.execute(stmt)

    async def update_friendship(self, user: User, increment: float, daily_cap: float) -> User:
        now = datetime.utcnow()

        # Reset daily cap if new day
        if user.last_friendship_reset is None or user.last_friendship_reset.date() < now.date():
            user.daily_friendship_gained = 0.0
            user.last_friendship_reset = now

        # Apply cap
        allowed = min(increment, daily_cap - user.daily_friendship_gained)
        if allowed <= 0:
            return user

        user.friendship_score = min(100.0, user.friendship_score + allowed)
        user.daily_friendship_gained += allowed
        user.friendship_level = _calc_level(user.friendship_score)

        return user

    async def decay_friendship(self, user: User, rate: float, days_inactive: int) -> User:
        decay = rate * days_inactive
        user.friendship_score = max(0.0, user.friendship_score - decay)
        user.friendship_level = _calc_level(user.friendship_score)
        return user

    async def count_total(self) -> int:
        stmt = select(func.count()).select_from(User)
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def count_active(self, since: datetime) -> int:
        stmt = (
            select(func.count())
            .select_from(User)
            .where(User.last_active >= since)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def get_all_ids(self) -> list[int]:
        stmt = select(User.id).where(User.is_blocked == False)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def block_user(self, user_id: int) -> None:
        stmt = update(User).where(User.id == user_id).values(is_blocked=True)
        await self.session.execute(stmt)

    async def unblock_user(self, user_id: int) -> None:
        stmt = update(User).where(User.id == user_id).values(is_blocked=False)
        await self.session.execute(stmt)
