from __future__ import annotations
import enum
from datetime import datetime, timezone
from sqlalchemy import (
    BigInteger, DateTime, Float, ForeignKey, Integer,
    String, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# Возвращаем классы статусов, чтобы импорты не падали
class AccountStatus(str, enum.Enum):
    NEW = "new"
    ACTIVE = "active"
    CHECKED = "checked"
    ERROR = "error"
    COLLECTOR = "collector"


class CheckStatus(str, enum.Enum):
    CREATED = "created"
    ACTIVATED = "activated"
    ERROR = "error"


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    phone: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    session_enc: Mapped[str] = mapped_column(Text)
    
    # В базе это всё еще строка, но в коде мы можем использовать AccountStatus.NEW
    status: Mapped[str] = mapped_column(String(20), default="new", index=True)
    
    points: Mapped[int] = mapped_column(Integer, default=0)
    balance: Mapped[float] = mapped_column(Float, default=0.0)
    is_premium: Mapped[bool] = mapped_column(default=False)
    
    last_error: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow,
    )

    checks: Mapped[list[Check]] = relationship(
        back_populates="account", cascade="all, delete-orphan",
    )


class Check(Base):
    __tablename__ = "checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True,
    )
    amount_usd: Mapped[float] = mapped_column(Float, default=0.10)
    activations: Mapped[int] = mapped_column(Integer, default=1)
    link: Mapped[str | None] = mapped_column(Text, default=None)
    
    status: Mapped[str] = mapped_column(String(20), default="created", index=True)
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow,
    )

    account: Mapped[Account] = relationship(back_populates="checks")


class LogEntry(Base):
    __tablename__ = "log_entries"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(64), index=True)
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"), index=True,
    )
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True,
    )