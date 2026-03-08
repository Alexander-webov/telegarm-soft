"""proxies.py"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.models.models import Proxy

router = APIRouter()

class ProxyCreate(BaseModel):
    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None
    proxy_type: str = "socks5"
    country: Optional[str] = None

@router.get("/")
async def list_proxies(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Proxy))
    proxies = result.scalars().all()
    return [
        {"id": p.id, "host": p.host, "port": p.port, "proxy_type": p.proxy_type,
         "country": p.country, "is_active": p.is_active, "ping_ms": p.ping_ms}
        for p in proxies
    ]

@router.post("/")
async def add_proxy(data: ProxyCreate, db: AsyncSession = Depends(get_db)):
    proxy = Proxy(**data.model_dump())
    db.add(proxy)
    await db.commit()
    await db.refresh(proxy)
    return {"id": proxy.id}

@router.post("/check-all")
async def check_all_proxies():
    from app.workers.tasks import check_proxies
    check_proxies.apply_async()
    return {"status": "queued"}

@router.delete("/{proxy_id}")
async def delete_proxy(proxy_id: int, db: AsyncSession = Depends(get_db)):
    proxy = await db.get(Proxy, proxy_id)
    if not proxy:
        raise HTTPException(404, "Not found")
    await db.delete(proxy)
    await db.commit()
    return {"status": "deleted"}
