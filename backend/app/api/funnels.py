"""funnels.py"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.models.models import Funnel

router = APIRouter()

class FunnelCreate(BaseModel):
    name: str
    offer_url: Optional[str] = None
    steps: list = []

@router.get("/")
async def list_funnels(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Funnel))
    funnels = result.scalars().all()
    return [
        {
            "id": f.id, "name": f.name, "is_active": f.is_active,
            "offer_url": f.offer_url, "steps": f.steps,
            "total_starts": f.total_starts, "total_completions": f.total_completions,
            "cr": round(f.total_completions / f.total_starts * 100, 1) if f.total_starts > 0 else 0
        }
        for f in funnels
    ]

@router.post("/")
async def create_funnel(data: FunnelCreate, db: AsyncSession = Depends(get_db)):
    funnel = Funnel(**data.model_dump())
    db.add(funnel)
    await db.commit()
    await db.refresh(funnel)
    return {"id": funnel.id, "name": funnel.name}

@router.delete("/{funnel_id}")
async def delete_funnel(funnel_id: int, db: AsyncSession = Depends(get_db)):
    funnel = await db.get(Funnel, funnel_id)
    if not funnel:
        raise HTTPException(404, "Not found")
    await db.delete(funnel)
    await db.commit()
    return {"status": "deleted"}
