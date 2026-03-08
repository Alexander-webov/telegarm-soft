"""tracker.py"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.models.models import TrackLink
from app.services.tracker_service import tracker_service

router = APIRouter()

class LinkCreate(BaseModel):
    destination_url: str
    campaign_id: Optional[int] = None
    channel_username: Optional[str] = None

@router.post("/links")
async def create_link(data: LinkCreate, db: AsyncSession = Depends(get_db)):
    link = await tracker_service.create_link(db, **data.model_dump())
    from app.core.config import settings
    return {
        "id": link.id,
        "slug": link.slug,
        "short_url": f"{settings.TRACKER_BASE_URL}/{link.slug}",
        "destination_url": link.destination_url,
    }

@router.get("/links")
async def list_links(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(TrackLink).order_by(TrackLink.created_at.desc()))
    links = result.scalars().all()
    from app.core.config import settings
    return [
        {
            "id": l.id, "slug": l.slug,
            "short_url": f"{settings.TRACKER_BASE_URL}/{l.slug}",
            "destination_url": l.destination_url,
            "clicks": l.clicks, "campaign_id": l.campaign_id,
        }
        for l in links
    ]

@router.get("/stats")
async def global_stats(db: AsyncSession = Depends(get_db)):
    return await tracker_service.get_stats(db)
