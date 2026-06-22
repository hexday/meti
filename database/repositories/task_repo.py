"""
Task Repository – CRUD for tasks and reminders.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Task, TaskStatus


class TaskRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        user_id: int,
        chat_id: int,
        title: str,
        description: Optional[str] = None,
        due_at: Optional[datetime] = None,
    ) -> Task:
        task = Task(
            user_id=user_id,
            chat_id=chat_id,
            title=title,
            description=description,
            due_at=due_at,
        )
        self.session.add(task)
        await self.session.flush()
        return task

    async def get_pending_for_user(self, user_id: int) -> list[Task]:
        stmt = (
            select(Task)
            .where(
                Task.user_id == user_id,
                Task.status == TaskStatus.PENDING,
            )
            .order_by(Task.due_at.asc().nullslast())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_due_tasks(self, before: datetime) -> list[Task]:
        """Get all tasks whose due_at is <= before and still pending."""
        stmt = (
            select(Task)
            .where(
                Task.status.in_([TaskStatus.PENDING, TaskStatus.REMINDED]),
                Task.due_at.isnot(None),
                Task.due_at <= before,
            )
            .order_by(Task.due_at.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def mark_done(self, task_id: int) -> None:
        stmt = (
            update(Task)
            .where(Task.id == task_id)
            .values(status=TaskStatus.DONE)
        )
        await self.session.execute(stmt)

    async def mark_cancelled(self, task_id: int) -> None:
        stmt = (
            update(Task)
            .where(Task.id == task_id)
            .values(status=TaskStatus.CANCELLED)
        )
        await self.session.execute(stmt)

    async def mark_reminded(self, task_id: int) -> None:
        stmt = (
            update(Task)
            .where(Task.id == task_id)
            .values(
                status=TaskStatus.REMINDED,
                reminder_count=Task.reminder_count + 1,
                last_reminded=datetime.utcnow(),
            )
        )
        await self.session.execute(stmt)

    async def get_by_id(self, task_id: int) -> Optional[Task]:
        stmt = select(Task).where(Task.id == task_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
