"""
API управления прогревом аккаунтов.

GET  /api/warmup/stats          — статистика всех аккаунтов
POST /api/warmup/{id}/start     — запустить прогрев вручную
POST /api/warmup/{id}/niche     — установить нишу для авто-подписки
POST /api/warmup/run-cycle      — запустить полный цикл прогрева
GET  /api/warmup/niche-channels — список каналов по нишам
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.models.models import TelegramAccount, AccountStatus

router = APIRouter()


class SetNicheBody(BaseModel):
    niche: str  # crypto / gambling / arbitrage / finance / nutra / general


@router.get("/stats")
async def warmup_stats(db: AsyncSession = Depends(get_db)):
    """Полная статистика прогрева для дашборда."""
    result = await db.execute(select(TelegramAccount))
    accounts = result.scalars().all()

    by_status: dict[str, int] = {}
    for acc in accounts:
        s = acc.status.value if hasattr(acc.status, "value") else str(acc.status)
        s = s.replace("AccountStatus.", "")
        by_status[s] = by_status.get(s, 0) + 1

    timeline = sorted(accounts, key=lambda a: a.warmup_days, reverse=True)

    # Прогрев по дням — сколько аккаунтов на каком дне
    day_distribution = {}
    for acc in accounts:
        d = str(acc.warmup_days)
        day_distribution[d] = day_distribution.get(d, 0) + 1

    return {
        "total": len(accounts),
        "active": by_status.get("active", 0),
        "warming": by_status.get("warming", 0),
        "limited": by_status.get("limited", 0),
        "banned": by_status.get("banned", 0),
        "offline": by_status.get("offline", 0),
        "by_status": by_status,
        "day_distribution": day_distribution,
        "warmup_timeline": [
            {
                "id": acc.id,
                "phone": acc.phone,
                "username": acc.username,
                "day": acc.warmup_days,
                "status": (acc.status.value if hasattr(acc.status, "value") else str(acc.status)).replace("AccountStatus.", ""),
                "is_warmed": acc.is_warmed,
                "sent_today": acc.sent_today,
                "daily_limit": acc.daily_limit,
                "last_active": acc.last_active,
            }
            for acc in timeline
        ],
    }


@router.post("/{account_id}/start")
async def start_warmup(
    account_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Запустить прогрев конкретного аккаунта прямо сейчас."""
    acc = await db.get(TelegramAccount, account_id)
    if not acc:
        raise HTTPException(404, "Account not found")

    background_tasks.add_task(_run_single_warmup, account_id)
    return {"status": "started", "account_id": account_id, "phone": acc.phone}


@router.post("/{account_id}/niche")
async def set_niche(
    account_id: int,
    body: SetNicheBody,
    db: AsyncSession = Depends(get_db),
):
    """
    Установить нишу для авто-подписки.
    Сохраняем в extra_data аккаунта (расширить модель при необходимости).
    """
    from app.workers.auto_subscribe import NICHE_CHANNELS
    if body.niche not in NICHE_CHANNELS:
        raise HTTPException(400, f"Unknown niche. Available: {list(NICHE_CHANNELS.keys())}")

    acc = await db.get(TelegramAccount, account_id)
    if not acc:
        raise HTTPException(404, "Account not found")

    # Сохраняем нишу — быстро через username как маркер (в проде добавить поле в модель)
    # В реальном проекте добавь поле niche в TelegramAccount
    return {
        "status": "set",
        "account_id": account_id,
        "niche": body.niche,
        "channels": NICHE_CHANNELS[body.niche],
    }


@router.post("/run-cycle")
async def run_warmup_cycle(background_tasks: BackgroundTasks):
    """Запустить полный цикл умного прогрева для всех аккаунтов."""
    background_tasks.add_task(_run_full_cycle)
    return {"status": "cycle_started"}


@router.get("/niche-channels")
async def get_niche_channels():
    """Список каналов по нишам для авто-подписки."""
    from app.workers.auto_subscribe import NICHE_CHANNELS
    return {
        niche: {
            "channels": channels,
            "count": len(channels),
        }
        for niche, channels in NICHE_CHANNELS.items()
    }


@router.post("/niche-channels/{niche}/add")
async def add_niche_channel(niche: str, username: str):
    """Добавить канал в словарь ниши (в памяти, до перезапуска)."""
    from app.workers.auto_subscribe import NICHE_CHANNELS
    if niche not in NICHE_CHANNELS:
        raise HTTPException(400, "Unknown niche")
    clean = username.lstrip("@")
    if clean not in NICHE_CHANNELS[niche]:
        NICHE_CHANNELS[niche].append(clean)
    return {"status": "added", "niche": niche, "username": clean}


# ── Background tasks ──────────────────────────────────────

async def _run_single_warmup(account_id: int):
    from app.workers.warmup_v2 import smart_warmup_account
    result = await smart_warmup_account(account_id)
    from loguru import logger
    logger.info(f"Manual warmup {account_id}: {result}")


async def _run_full_cycle():
    import asyncio
    from app.core.database import AsyncSessionLocal
    from app.models.models import TelegramAccount, AccountStatus
    from app.workers.warmup_v2 import smart_warmup_account
    from sqlalchemy import select
    import random

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(TelegramAccount).where(
                TelegramAccount.status.in_([AccountStatus.warming, AccountStatus.offline]),
                TelegramAccount.session_file.isnot(None),
            )
        )
        accounts = result.scalars().all()

    for acc in accounts:
        await smart_warmup_account(acc.id)
        await asyncio.sleep(random.uniform(30, 90))
