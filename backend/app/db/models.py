"""
Database models.

Contains SQLAlchemy ORM models for core tables used by the AI agent.
Currently only structural information is defined, without any business logic.
"""

from __future__ import annotations

from datetime import datetime
from sqlalchemy.sql import func
from sqlalchemy import String, Text, TIMESTAMP, Boolean, Integer, UniqueConstraint, Index
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """
    Base class for all ORM models.

    New models should inherit from this class to ensure consistent metadata.
    """


class Message(Base):
    """
    Message entity.

    Represents a single message from any supported platform.
    Source of truth for all messages.
    """

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(length=64), nullable=False)
    chat_id: Mapped[str] = mapped_column(String(length=255), nullable=False)
    
    # Telegram-specific: unique message ID for deduplication
    telegram_message_id: Mapped[int | None] = mapped_column(nullable=True, index=True)
    
    sender_type: Mapped[str] = mapped_column(String(length=64), nullable=False)
    sender_name: Mapped[str] = mapped_column(String(length=255), nullable=True)
    message_text: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        index=True,
    )
    
    # Metadata
    is_edited: Mapped[bool] = mapped_column(default=False, nullable=False)
    has_media: Mapped[bool] = mapped_column(default=False, nullable=False)
    
    # Unique constraint: (platform, chat_id, telegram_message_id) for deduplication
    __table_args__ = (
        {"sqlite_autoincrement": True} if False else None,  # PostgreSQL doesn't need this
    )


class Chat(Base):
    """
    Chat entity.

    Stores meta-information about a conversation channel.
    """

    __tablename__ = "chats"

    chat_id: Mapped[str] = mapped_column(
        String(length=255),
        primary_key=True,
    )
    platform: Mapped[str] = mapped_column(String(length=64), nullable=False)
    contact_name: Mapped[str] = mapped_column(String(length=255), nullable=True)
    relation_type: Mapped[str] = mapped_column(String(length=64), nullable=True)
    last_message_time: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )


class StyleProfile(Base):
    """
    Style profile entity.

    Stores structured style analysis per chat and globally.
    Source of truth in PostgreSQL, synced to Qdrant for semantic search.
    """

    __tablename__ = "style_profiles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    chat_id: Mapped[str | None] = mapped_column(String(length=255), nullable=True, index=True)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    
    # Structured style data (JSON stored as Text)
    style_data: Mapped[str] = mapped_column(Text, nullable=False)  # JSON string
    
    # Versioning
    version: Mapped[str] = mapped_column(String(length=32), nullable=False, default="1.0")
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now()  # ← корректно для PostgreSQL
    )
    
    # Unique constraint: one profile per chat (or one global)
    __table_args__ = (
        UniqueConstraint("chat_id", "is_global", name="uq_style_profile_chat"),
    )


class ChatSummary(Base):
    """
    Chat summary entity.

    Stores summaries of conversations for long-term memory.
    """

    __tablename__ = "chat_summaries"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    chat_id: Mapped[str] = mapped_column(String(length=255), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(length=64), nullable=False)
    
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Time range covered by this summary
    start_time: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now()  # ← корректно для PostgreSQL
    )



