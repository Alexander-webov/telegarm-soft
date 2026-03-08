"""
Единый реестр офферов:
- Собственные офферы (просто ссылки)
- Admitad
- LeadGid
- Alfaleads

Автоматически создаёт UTM-ссылки для каждого оффера.
"""
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Float, Boolean, DateTime, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


class Offer(Base):
    """Оффер в реестре (своя таблица для всех сетей)."""
    __tablename__ = "offers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[Optional[str]] = mapped_column(String(100))

    # Источник
    network: Mapped[str] = mapped_column(String(50), default="own")  # own/admitad/leadgid/alfaleads
    external_id: Mapped[Optional[str]] = mapped_column(String(100))  # ID в партнёрке

    # Ссылки
    destination_url: Mapped[str] = mapped_column(String(500))
    preview_url: Mapped[Optional[str]] = mapped_column(String(500))

    # Финансы
    payout: Mapped[Optional[float]] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(10), default="USD")
    payout_type: Mapped[str] = mapped_column(String(20), default="CPA")  # CPA/CPL/CPI/RevShare

    # Статистика
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    leads: Mapped[int] = mapped_column(Integer, default=0)
    revenue: Mapped[float] = mapped_column(Float, default=0.0)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    geo: Mapped[Optional[list]] = mapped_column(JSON)  # ['RU', 'UA', 'KZ']
    tags: Mapped[Optional[list]] = mapped_column(JSON)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
