"""
Трекер UTM-ссылок и постбэков от CPA-сетей.
"""
import hashlib
import random
import string
from datetime import datetime
from typing import Optional

from fastapi import Request
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models.models import TrackLink, Conversion
from app.core.config import settings


def generate_slug(length: int = 8) -> str:
    chars = string.ascii_letters + string.digits
    return ''.join(random.choices(chars, k=length))


class TrackerService:

    async def create_link(
        self,
        db: AsyncSession,
        destination_url: str,
        campaign_id: Optional[int] = None,
        channel_username: Optional[str] = None,
    ) -> TrackLink:
        """Создать трекинговую ссылку."""
        slug = generate_slug()
        # Гарантируем уникальность
        while await db.scalar(select(TrackLink).where(TrackLink.slug == slug)):
            slug = generate_slug()

        link = TrackLink(
            slug=slug,
            destination_url=destination_url,
            campaign_id=campaign_id,
            channel_username=channel_username,
        )
        db.add(link)
        await db.commit()
        await db.refresh(link)

        logger.info(f"Created track link: {settings.TRACKER_BASE_URL}/{slug} → {destination_url}")
        return link

    async def handle_click(
        self,
        db: AsyncSession,
        slug: str,
        request: Request,
    ) -> Optional[str]:
        """
        Обработать клик по ссылке.
        Возвращает URL для редиректа.
        """
        link = await db.scalar(select(TrackLink).where(TrackLink.slug == slug))
        if not link:
            return None

        # Обновляем счётчики
        await db.execute(
            update(TrackLink)
            .where(TrackLink.id == link.id)
            .values(clicks=TrackLink.clicks + 1)
        )

        # Записываем событие клика
        ip = request.client.host if request.client else None
        ua = request.headers.get("user-agent", "")

        conversion = Conversion(
            link_id=link.id,
            event_type="click",
            ip=ip,
            user_agent=ua[:500] if ua else None,
        )
        db.add(conversion)
        await db.commit()

        return link.destination_url

    async def handle_postback(
        self,
        db: AsyncSession,
        slug: str,
        event_type: str,
        payout: Optional[float] = None,
        sub_id: Optional[str] = None,
        extra_data: Optional[dict] = None,
    ) -> bool:
        """
        Обработать постбэк от CPA-сети.
        event_type: lead / sale / deposit / reject
        """
        link = await db.scalar(select(TrackLink).where(TrackLink.slug == slug))
        if not link:
            logger.warning(f"Postback: link not found for slug={slug}")
            return False

        conversion = Conversion(
            link_id=link.id,
            event_type=event_type,
            payout=payout,
            sub_id=sub_id,
            extra_data=extra_data or {},
        )
        db.add(conversion)
        await db.commit()

        logger.success(f"Postback: {event_type} | slug={slug} | payout={payout}")
        return True

    async def get_stats(self, db: AsyncSession, campaign_id: Optional[int] = None) -> dict:
        """Статистика по кликам и конверсиям."""
        query = select(TrackLink)
        if campaign_id:
            query = query.where(TrackLink.campaign_id == campaign_id)

        links = (await db.execute(query)).scalars().all()
        link_ids = [l.id for l in links]

        if not link_ids:
            return {'clicks': 0, 'leads': 0, 'sales': 0, 'revenue': 0.0, 'cr': 0.0}

        # Конверсии
        conv_result = await db.execute(
            select(Conversion).where(Conversion.link_id.in_(link_ids))
        )
        conversions = conv_result.scalars().all()

        total_clicks = sum(l.clicks for l in links)
        leads = sum(1 for c in conversions if c.event_type == 'lead')
        sales = sum(1 for c in conversions if c.event_type == 'sale')
        revenue = sum(c.payout or 0 for c in conversions if c.payout)
        cr = (leads / total_clicks * 100) if total_clicks > 0 else 0

        return {
            'clicks': total_clicks,
            'leads': leads,
            'sales': sales,
            'revenue': round(revenue, 2),
            'cr': round(cr, 2),
        }


tracker_service = TrackerService()
