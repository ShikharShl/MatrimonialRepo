from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class UserCredential(Base):
    __tablename__ = "user_credentials"

    account_id: Mapped[str] = mapped_column(String(32), primary_key=True, index=True)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True, index=True)
    mobile_number: Mapped[str | None] = mapped_column(
        String(32), unique=True, nullable=True, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    signup_method: Mapped[str] = mapped_column(String(32), nullable=False)
    profile_manager: Mapped[str] = mapped_column(String(32), nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    profile: Mapped["UserProfileRow | None"] = relationship(
        "UserProfileRow", back_populates="user", uselist=False
    )


class UserProfileRow(Base):
    __tablename__ = "user_profiles"

    profile_id: Mapped[str] = mapped_column(String(32), primary_key=True, index=True)
    account_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("user_credentials.account_id"), unique=True, nullable=False
    )

    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    gender: Mapped[str] = mapped_column(String(32), nullable=False)
    height_cm: Mapped[int] = mapped_column(Integer, nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(120), nullable=False)
    country: Mapped[str] = mapped_column(String(120), nullable=False)
    religion: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    caste: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    mother_tongue: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    degree: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    occupation: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    income_range: Mapped[str | None] = mapped_column(String(64), nullable=True)
    diet: Mapped[str | None] = mapped_column(String(32), nullable=True)
    marital_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    premium_tier: Mapped[str] = mapped_column(String(32), default="free", nullable=False)
    profile_json: Mapped[str] = mapped_column(Text, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    user: Mapped[UserCredential] = relationship("UserCredential", back_populates="profile")
