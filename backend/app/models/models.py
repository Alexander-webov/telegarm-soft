from datetime import datetime
from typing import Optional
from sqlalchemy import (
    String, Integer, BigInteger, Boolean, DateTime, Float,
    ForeignKey, Text, JSON, Enum as SAEnum
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
import enum


# ══════════════════════════════════════════════════════════
#  ENUMS
# ══════════════════════════════════════════════════════════

class AccountStatus(str, enum.Enum):
    active = "active"
    warming = "warming"
    limited = "limited"
    banned = "banned"
    offline = "offline"


class ChannelStatus(str, enum.Enum):
    active = "active"
    paused = "paused"
    error = "error"


class CampaignStatus(str, enum.Enum):
    draft = "draft"
    scheduled = "scheduled"
    running = "running"
    paused = "paused"
    done = "done"
    failed = "failed"


class CampaignType(str, enum.Enum):
    dm = "dm"           # личные сообщения
    comment = "comment" # комментарии
    invite = "invite"   # инвайтинг
    post = "post"       # постинг в чаты


# ══════════════════════════════════════════════════════════
#  TELEGRAM ACCOUNTS
# ══════════════════════════════════════════════════════════

class TelegramAccount(Base):
    __tablename__ = "telegram_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(100))
    first_name: Mapped[Optional[str]] = mapped_column(String(100))
    tg_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    session_file: Mapped[Optional[str]] = mapped_column(String(255))  # путь к .session файлу
    status: Mapped[AccountStatus] = mapped_column(SAEnum(AccountStatus), default=AccountStatus.offline)

    proxy_id: Mapped[Optional[int]] = mapped_column(ForeignKey("proxies.id"))
    proxy: Mapped[Optional["Proxy"]] = relationship("Proxy")

    # Лимиты
    daily_limit: Mapped[int] = mapped_column(Integer, default=50)
    sent_today: Mapped[int] = mapped_column(Integer, default=0)
    delay_min: Mapped[int] = mapped_column(Integer, default=20)   # сек
    delay_max: Mapped[int] = mapped_column(Integer, default=60)   # сек

    # Прогрев
    is_warmed: Mapped[bool] = mapped_column(Boolean, default=False)
    warmup_days: Mapped[int] = mapped_column(Integer, default=0)

    last_active: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    messages: Mapped[list["SentMessage"]] = relationship("SentMessage", back_populates="account")


# ══════════════════════════════════════════════════════════
#  PROXIES
# ══════════════════════════════════════════════════════════

class Proxy(Base):
    __tablename__ = "proxies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    host: Mapped[str] = mapped_column(String(255))
    port: Mapped[int] = mapped_column(Integer)
    username: Mapped[Optional[str]] = mapped_column(String(100))
    password: Mapped[Optional[str]] = mapped_column(String(100))
    proxy_type: Mapped[str] = mapped_column(String(20), default="socks5")  # socks5/http
    country: Mapped[Optional[str]] = mapped_column(String(10))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    ping_ms: Mapped[Optional[int]] = mapped_column(Integer)
    last_checked: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    @property
    def url(self) -> str:
        auth = f"{self.username}:{self.password}@" if self.username else ""
        return f"{self.proxy_type}://{auth}{self.host}:{self.port}"


# ══════════════════════════════════════════════════════════
#  CHANNELS
# ══════════════════════════════════════════════════════════

class Channel(Base):
    __tablename__ = "channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    title: Mapped[Optional[str]] = mapped_column(String(255))
    tg_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    category: Mapped[Optional[str]] = mapped_column(String(100))
    description: Mapped[Optional[str]] = mapped_column(Text)

    # Метрики
    subscribers: Mapped[Optional[int]] = mapped_column(Integer)
    avg_views: Mapped[Optional[int]] = mapped_column(Integer)
    er_percent: Mapped[Optional[float]] = mapped_column(Float)
    posts_per_day: Mapped[Optional[float]] = mapped_column(Float)
    bot_percent: Mapped[Optional[float]] = mapped_column(Float)  # % ботов

    # Цена рекламы
    ad_price: Mapped[Optional[float]] = mapped_column(Float)

    # Управление
    is_monitored: Mapped[bool] = mapped_column(Boolean, default=True)
    is_parsing: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[ChannelStatus] = mapped_column(SAEnum(ChannelStatus), default=ChannelStatus.active)

    last_parsed: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    posts: Mapped[list["Post"]] = relationship("Post", back_populates="channel")
    keywords: Mapped[list["ChannelKeyword"]] = relationship("ChannelKeyword", back_populates="channel")


class ChannelKeyword(Base):
    __tablename__ = "channel_keywords"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    channel_id: Mapped[Optional[int]] = mapped_column(ForeignKey("channels.id"))
    channel: Mapped[Optional["Channel"]] = relationship("Channel", back_populates="keywords")
    keyword: Mapped[str] = mapped_column(String(100))
    hit_count: Mapped[int] = mapped_column(Integer, default=0)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False)  # глобальное кл.слово


# ══════════════════════════════════════════════════════════
#  POSTS (спаршенные)
# ══════════════════════════════════════════════════════════

class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    channel_id: Mapped[int] = mapped_column(ForeignKey("channels.id"))
    channel: Mapped["Channel"] = relationship("Channel", back_populates="posts")

    tg_message_id: Mapped[int] = mapped_column(Integer)
    text: Mapped[Optional[str]] = mapped_column(Text)
    views: Mapped[Optional[int]] = mapped_column(Integer)
    forwards: Mapped[Optional[int]] = mapped_column(Integer)
    reactions: Mapped[Optional[int]] = mapped_column(Integer)
    has_media: Mapped[bool] = mapped_column(Boolean, default=False)
    is_ad: Mapped[bool] = mapped_column(Boolean, default=False)     # рекламный пост
    matched_keywords: Mapped[Optional[list]] = mapped_column(JSON)  # ключевые слова

    posted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    parsed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# ══════════════════════════════════════════════════════════
#  PARSED USERS (база для рассылки)
# ══════════════════════════════════════════════════════════

class ParsedUser(Base):
    __tablename__ = "parsed_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tg_id: Mapped[Optional[int]] = mapped_column(BigInteger, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(100))
    last_name: Mapped[Optional[str]] = mapped_column(String(100))
    phone: Mapped[Optional[str]] = mapped_column(String(20))

    source_channel: Mapped[Optional[str]] = mapped_column(String(100))  # откуда спаршен
    is_bot: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)  # не заблокировал

    last_online: Mapped[Optional[datetime]] = mapped_column(DateTime)
    parsed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    messages_received: Mapped[list["SentMessage"]] = relationship("SentMessage", back_populates="recipient")


# ══════════════════════════════════════════════════════════
#  CAMPAIGNS (рассылки)
# ══════════════════════════════════════════════════════════

class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    campaign_type: Mapped[CampaignType] = mapped_column(SAEnum(CampaignType), default=CampaignType.dm)
    status: Mapped[CampaignStatus] = mapped_column(SAEnum(CampaignStatus), default=CampaignStatus.draft)

    # Текст
    message_text: Mapped[str] = mapped_column(Text)
    message_media: Mapped[Optional[str]] = mapped_column(String(500))  # путь к медиа

    # Целевые каналы (источник аудитории)
    target_channels: Mapped[Optional[list]] = mapped_column(JSON)  # [username, ...]
    target_user_ids: Mapped[Optional[list]] = mapped_column(JSON)  # конкретные юзеры

    # Аккаунты-отправители
    sender_account_ids: Mapped[Optional[list]] = mapped_column(JSON)

    # Расписание
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    # Лимиты
    max_recipients: Mapped[Optional[int]] = mapped_column(Integer)
    delay_between: Mapped[int] = mapped_column(Integer, default=30)  # сек

    # Статистика
    sent_count: Mapped[int] = mapped_column(Integer, default=0)
    delivered_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    blocked_count: Mapped[int] = mapped_column(Integer, default=0)

    # Оффер / трекинг
    offer_url: Mapped[Optional[str]] = mapped_column(String(500))
    utm_source: Mapped[Optional[str]] = mapped_column(String(100))

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    messages: Mapped[list["SentMessage"]] = relationship("SentMessage", back_populates="campaign")


class SentMessage(Base):
    __tablename__ = "sent_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    campaign_id: Mapped[Optional[int]] = mapped_column(ForeignKey("campaigns.id"))
    campaign: Mapped[Optional["Campaign"]] = relationship("Campaign", back_populates="messages")

    account_id: Mapped[Optional[int]] = mapped_column(ForeignKey("telegram_accounts.id"))
    account: Mapped[Optional["TelegramAccount"]] = relationship("TelegramAccount", back_populates="messages")

    recipient_id: Mapped[Optional[int]] = mapped_column(ForeignKey("parsed_users.id"))
    recipient: Mapped[Optional["ParsedUser"]] = relationship("ParsedUser", back_populates="messages_received")

    recipient_tg_id: Mapped[Optional[int]] = mapped_column(BigInteger)

    is_delivered: Mapped[bool] = mapped_column(Boolean, default=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    error_text: Mapped[Optional[str]] = mapped_column(String(500))

    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# ══════════════════════════════════════════════════════════
#  TRACKER (UTM ссылки и конверсии)
# ══════════════════════════════════════════════════════════

class TrackLink(Base):
    __tablename__ = "track_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    destination_url: Mapped[str] = mapped_column(String(500))

    campaign_id: Mapped[Optional[int]] = mapped_column(ForeignKey("campaigns.id"))
    channel_username: Mapped[Optional[str]] = mapped_column(String(100))

    clicks: Mapped[int] = mapped_column(Integer, default=0)
    unique_clicks: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversions: Mapped[list["Conversion"]] = relationship("Conversion", back_populates="link")


class Conversion(Base):
    __tablename__ = "conversions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    link_id: Mapped[int] = mapped_column(ForeignKey("track_links.id"))
    link: Mapped["TrackLink"] = relationship("TrackLink", back_populates="conversions")

    event_type: Mapped[str] = mapped_column(String(50))   # click/lead/sale/deposit
    payout: Mapped[Optional[float]] = mapped_column(Float)
    sub_id: Mapped[Optional[str]] = mapped_column(String(100))
    ip: Mapped[Optional[str]] = mapped_column(String(45))
    user_agent: Mapped[Optional[str]] = mapped_column(String(500))
    extra_data: Mapped[Optional[dict]] = mapped_column(JSON)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# ══════════════════════════════════════════════════════════
#  BOT FUNNELS
# ══════════════════════════════════════════════════════════

class Funnel(Base):
    __tablename__ = "funnels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    offer_url: Mapped[Optional[str]] = mapped_column(String(500))
    steps: Mapped[list] = mapped_column(JSON, default=list)  # шаги воронки

    total_starts: Mapped[int] = mapped_column(Integer, default=0)
    total_completions: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FunnelSession(Base):
    __tablename__ = "funnel_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    funnel_id: Mapped[int] = mapped_column(ForeignKey("funnels.id"))
    tg_user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    current_step: Mapped[int] = mapped_column(Integer, default=0)
    data: Mapped[Optional[dict]] = mapped_column(JSON)  # ответы пользователя
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
