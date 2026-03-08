"""analytics.py"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.models.models import (
    Campaign, SentMessage, ParsedUser, Post, TelegramAccount,
    Channel, TrackLink, Conversion, CampaignStatus
)

router = APIRouter()

@router.get("/dashboard")
async def dashboard_stats(db: AsyncSession = Depends(get_db)):
    """Главная статистика для дашборда."""
    channels_count = await db.scalar(select(func.count(Channel.id))) or 0
    accounts_count = await db.scalar(select(func.count(TelegramAccount.id))) or 0
    campaigns_running = await db.scalar(
        select(func.count(Campaign.id)).where(Campaign.status == CampaignStatus.running)
    ) or 0
    total_sent = await db.scalar(select(func.sum(Campaign.sent_count))) or 0
    parsed_users = await db.scalar(select(func.count(ParsedUser.id))) or 0
    total_posts = await db.scalar(select(func.count(Post.id))) or 0

    # Конверсии
    total_clicks = await db.scalar(select(func.sum(TrackLink.clicks))) or 0
    leads = await db.scalar(
        select(func.count(Conversion.id)).where(Conversion.event_type == 'lead')
    ) or 0
    revenue = await db.scalar(
        select(func.sum(Conversion.payout)).where(Conversion.payout.isnot(None))
    ) or 0

    return {
        "channels": channels_count,
        "accounts": accounts_count,
        "campaigns_running": campaigns_running,
        "total_sent": int(total_sent),
        "parsed_users": parsed_users,
        "total_posts": total_posts,
        "clicks": int(total_clicks),
        "leads": leads,
        "revenue": float(revenue),
        "cr": round(leads / total_clicks * 100, 2) if total_clicks > 0 else 0,
    }

@router.get("/campaigns/{campaign_id}")
async def campaign_stats(campaign_id: int, db: AsyncSession = Depends(get_db)):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        return {}
    
    from app.services.tracker_service import tracker_service
    tracker_stats = await tracker_service.get_stats(db, campaign_id=campaign_id)
    
    delivery_rate = (
        campaign.delivered_count / campaign.sent_count * 100
        if campaign.sent_count > 0 else 0
    )
    
    return {
        "campaign_id": campaign_id,
        "name": campaign.name,
        "status": campaign.status,
        "sent": campaign.sent_count,
        "delivered": campaign.delivered_count,
        "failed": campaign.failed_count,
        "delivery_rate": round(delivery_rate, 1),
        **tracker_stats,
    }
