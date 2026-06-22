"""
MeTi Database Models v2.2
SQLite compatible. All group + memory models.
"""

from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import Optional

from sqlalchemy import (
    BigInteger, Boolean, DateTime, Float, ForeignKey,
    Integer, String, Text, Enum, Index, UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, relationship, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class FriendshipLevel(str, PyEnum):
    STRANGER = "stranger"
    ACQUAINTANCE = "acquaintance"
    FRIEND = "friend"
    CLOSE_FRIEND = "close_friend"
    BEST_FRIEND = "best_friend"


class MemoryCategory(str, PyEnum):
    PERSONAL = "personal"
    EDUCATION = "education"
    WORK = "work"
    INTEREST = "interest"
    GOAL = "goal"
    HABIT = "habit"
    RELATIONSHIP = "relationship"
    EVENT = "event"
    PREFERENCE = "preference"
    ACHIEVEMENT = "achievement"


class TaskStatus(str, PyEnum):
    PENDING = "pending"
    REMINDED = "reminded"
    DONE = "done"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class AdType(str, PyEnum):
    BROADCAST = "broadcast"
    SPONSORED = "sponsored"
    FORCE_JOIN = "force_join"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    username: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    last_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    language_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)

    friendship_score: Mapped[float] = mapped_column(Float, default=0.0)
    friendship_level: Mapped[str] = mapped_column(
        Enum(FriendshipLevel), default=FriendshipLevel.STRANGER
    )
    daily_friendship_gained: Mapped[float] = mapped_column(Float, default=0.0)
    last_friendship_reset: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    message_count: Mapped[int] = mapped_column(Integer, default=0)
    last_active: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    first_seen: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.utcnow()
    )

    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    last_ad_shown: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    memories: Mapped[list["Memory"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    tasks: Mapped[list["Task"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    conversations: Mapped[list["Conversation"]] = relationship(back_populates="user", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_users_friendship", "friendship_score"),
        Index("ix_users_last_active", "last_active"),
    )


class Memory(Base):
    __tablename__ = "memories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    chat_id: Mapped[int] = mapped_column(BigInteger, default=0)  # 0=private, >0=group
    category: Mapped[str] = mapped_column(Enum(MemoryCategory))
    key: Mapped[str] = mapped_column(String(128))
    value: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    times_referenced: Mapped[int] = mapped_column(Integer, default=0)
    is_permanent: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.utcnow())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.utcnow())

    user: Mapped["User"] = relationship(back_populates="memories")

    __table_args__ = (
        UniqueConstraint("user_id", "chat_id", "category", "key", name="uq_user_chat_memory"),
        Index("ix_memories_user_cat", "user_id", "category"),
        Index("ix_memories_chat", "chat_id"),
    )


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    chat_id: Mapped[int] = mapped_column(BigInteger)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.utcnow())

    user: Mapped["User"] = relationship(back_populates="conversations")

    __table_args__ = (
        Index("ix_conv_user_chat", "user_id", "chat_id", "created_at"),
    )


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    chat_id: Mapped[int] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(String(256))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(Enum(TaskStatus), default=TaskStatus.PENDING)
    reminder_count: Mapped[int] = mapped_column(Integer, default=0)
    last_reminded: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.utcnow())

    user: Mapped["User"] = relationship(back_populates="tasks")

    __table_args__ = (
        Index("ix_tasks_due", "status", "due_at"),
        Index("ix_tasks_user", "user_id", "status"),
    )


class GroupContext(Base):
    __tablename__ = "group_contexts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    chat_title: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    recurring_topics: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    inside_jokes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    active_users: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_habits: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_nicknames: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    group_culture: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    message_count: Mapped[int] = mapped_column(Integer, default=0)
    meti_response_count: Mapped[int] = mapped_column(Integer, default=0)
    last_meti_response: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_activity: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.utcnow())

    __table_args__ = (Index("ix_group_chat", "chat_id"),)


class GroupMessageBuffer(Base):
    """Rolling buffer — auto-pruned. Cached messages expire after 24h."""
    __tablename__ = "group_message_buffer"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    user_id: Mapped[int] = mapped_column(BigInteger)
    username: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    content: Mapped[str] = mapped_column(Text)
    is_reply_to_meti: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.utcnow())

    __table_args__ = (Index("ix_grp_buf_chat_time", "chat_id", "created_at"),)


class Advertisement(Base):
    __tablename__ = "advertisements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ad_type: Mapped[str] = mapped_column(Enum(AdType))
    content: Mapped[str] = mapped_column(Text)
    media_file_id: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    button_text: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    button_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    impressions: Mapped[int] = mapped_column(Integer, default=0)
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.utcnow())
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class ForcedChannel(Base):
    __tablename__ = "forced_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    channel_id: Mapped[int] = mapped_column(BigInteger)
    channel_username: Mapped[str] = mapped_column(String(64))
    channel_title: Mapped[str] = mapped_column(String(256))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.utcnow())
