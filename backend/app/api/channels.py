"""channels.py"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.models.models import Channel, ChannelStatus, ChannelKeyword

router = APIRouter()

class ChannelCreate(BaseModel):
    username: str
    category: Optional[str] = None
    is_monitored: bool = True
    is_parsing: bool = False
    ad_price: Optional[float] = None

@router.get("/")
async def list_channels(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Channel).order_by(Channel.subscribers.desc()))
    channels = result.scalars().all()
    return [
        {
            "id": c.id, "username": c.username, "title": c.title,
            "category": c.category, "subscribers": c.subscribers,
            "avg_views": c.avg_views, "er_percent": c.er_percent,
            "posts_per_day": c.posts_per_day, "bot_percent": c.bot_percent,
            "ad_price": c.ad_price, "is_monitored": c.is_monitored,
            "is_parsing": c.is_parsing, "status": c.status,
            "last_parsed": c.last_parsed,
        }
        for c in channels
    ]

@router.post("/")
async def add_channel(data: ChannelCreate, db: AsyncSession = Depends(get_db)):
    username = data.username.lstrip("@")
    existing = await db.scalar(select(Channel).where(Channel.username == username))
    if existing:
        raise HTTPException(400, "Channel already exists")
    channel = Channel(username=username, **{k: v for k, v in data.model_dump().items() if k != 'username'})
    db.add(channel)
    await db.commit()
    await db.refresh(channel)
    return {"id": channel.id, "username": channel.username}

@router.post("/{channel_id}/parse")
async def trigger_parse(channel_id: int, account_id: int, limit: int = 100, db: AsyncSession = Depends(get_db)):
    channel = await db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(404, "Channel not found")
    from app.workers.tasks import parse_channel
    parse_channel.apply_async(args=[channel_id, account_id, limit], queue="parsing")
    return {"status": "queued"}

@router.post("/{channel_id}/parse-members")
async def trigger_parse_members(channel_id: int, account_id: int, limit: int = 5000, db: AsyncSession = Depends(get_db)):
    channel = await db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(404, "Channel not found")
    from app.workers.tasks import parse_members
    parse_members.apply_async(args=[channel.username, account_id, limit], queue="parsing")
    return {"status": "queued"}

@router.delete("/{channel_id}")
async def delete_channel(channel_id: int, db: AsyncSession = Depends(get_db)):
    channel = await db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(404, "Not found")
    await db.delete(channel)
    await db.commit()
    return {"status": "deleted"}

@router.get("/keywords")
async def list_keywords(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ChannelKeyword).order_by(ChannelKeyword.hit_count.desc()))
    kws = result.scalars().all()
    return [{"id": k.id, "keyword": k.keyword, "hit_count": k.hit_count, "is_global": k.is_global} for k in kws]

@router.post("/keywords")
async def add_keyword(keyword: str, is_global: bool = True, channel_id: Optional[int] = None, db: AsyncSession = Depends(get_db)):
    kw = ChannelKeyword(keyword=keyword, is_global=is_global, channel_id=channel_id)
    db.add(kw)
    await db.commit()
    return {"id": kw.id, "keyword": keyword}
