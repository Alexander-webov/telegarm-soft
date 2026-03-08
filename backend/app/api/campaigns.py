from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from app.core.database import get_db
from app.models.models import Campaign, CampaignStatus, CampaignType

router = APIRouter()


class CampaignCreate(BaseModel):
    name: str
    campaign_type: CampaignType = CampaignType.dm
    message_text: str
    message_media: Optional[str] = None
    target_channels: Optional[list[str]] = None
    target_user_ids: Optional[list[int]] = None
    sender_account_ids: Optional[list[int]] = None
    scheduled_at: Optional[datetime] = None
    max_recipients: Optional[int] = None
    delay_between: int = 30
    offer_url: Optional[str] = None
    utm_source: Optional[str] = None


class CampaignOut(BaseModel):
    id: int
    name: str
    campaign_type: str
    status: str
    message_text: str
    sent_count: int
    delivered_count: int
    failed_count: int
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]

    class Config:
        from_attributes = True


@router.get("/", response_model=list[CampaignOut])
async def list_campaigns(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Campaign).order_by(Campaign.created_at.desc())
    )
    return result.scalars().all()


@router.post("/", response_model=CampaignOut)
async def create_campaign(data: CampaignCreate, db: AsyncSession = Depends(get_db)):
    campaign = Campaign(**data.model_dump())
    db.add(campaign)
    await db.commit()
    await db.refresh(campaign)
    return campaign


@router.post("/{campaign_id}/start")
async def start_campaign(campaign_id: int, db: AsyncSession = Depends(get_db)):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    if campaign.status == CampaignStatus.running:
        raise HTTPException(400, "Campaign already running")

    from app.workers.tasks import run_campaign
    run_campaign.apply_async(args=[campaign_id], queue="mailing")

    return {"status": "queued", "campaign_id": campaign_id}


@router.post("/{campaign_id}/pause")
async def pause_campaign(campaign_id: int, db: AsyncSession = Depends(get_db)):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    campaign.status = CampaignStatus.paused
    await db.commit()
    return {"status": "paused"}


@router.delete("/{campaign_id}")
async def delete_campaign(campaign_id: int, db: AsyncSession = Depends(get_db)):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    await db.delete(campaign)
    await db.commit()
    return {"status": "deleted"}


@router.get("/stats/summary")
async def campaigns_summary(db: AsyncSession = Depends(get_db)):
    total = await db.scalar(select(func.count(Campaign.id)))
    running = await db.scalar(select(func.count(Campaign.id)).where(Campaign.status == CampaignStatus.running))
    total_sent = await db.scalar(select(func.sum(Campaign.sent_count))) or 0
    return {
        "total": total,
        "running": running,
        "total_sent": total_sent,
    }
