"""
/api/offers  — единый реестр офферов всех сетей
/api/cpa     — статистика и синхронизация с партнёрками
/api/channels/discover — поиск новых каналов
"""
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, HttpUrl
from typing import Optional
from datetime import date

from app.core.database import get_db
from app.models.offers import Offer

# ══════════════════════════════════════════════════════════
#  OFFERS ROUTER
# ══════════════════════════════════════════════════════════

offers_router = APIRouter()


class OfferCreate(BaseModel):
    name: str
    description: Optional[str] = None
    category: Optional[str] = None
    network: str = "own"
    destination_url: str
    preview_url: Optional[str] = None
    payout: Optional[float] = None
    currency: str = "USD"
    payout_type: str = "CPA"
    geo: Optional[list[str]] = None
    tags: Optional[list[str]] = None


class OfferOut(BaseModel):
    id: int
    name: str
    description: Optional[str]
    category: Optional[str]
    network: str
    destination_url: str
    payout: Optional[float]
    currency: str
    payout_type: str
    clicks: int
    leads: int
    revenue: float
    is_active: bool
    geo: Optional[list]

    class Config:
        from_attributes = True


@offers_router.get("/", response_model=list[OfferOut])
async def list_offers(
    network: Optional[str] = None,
    category: Optional[str] = None,
    is_active: bool = True,
    db: AsyncSession = Depends(get_db),
):
    """Список всех офферов (свои + из сетей)."""
    query = select(Offer).where(Offer.is_active == is_active)
    if network:
        query = query.where(Offer.network == network)
    if category:
        query = query.where(Offer.category == category)
    query = query.order_by(Offer.payout.desc())

    result = await db.execute(query)
    return result.scalars().all()


@offers_router.post("/", response_model=OfferOut)
async def create_offer(data: OfferCreate, db: AsyncSession = Depends(get_db)):
    """Добавить свой оффер."""
    offer = Offer(**data.model_dump())
    db.add(offer)
    await db.commit()
    await db.refresh(offer)
    return offer


@offers_router.post("/{offer_id}/create-link")
async def create_offer_link(
    offer_id: int,
    campaign_id: Optional[int] = None,
    channel: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Создать UTM-ссылку для оффера."""
    offer = await db.get(Offer, offer_id)
    if not offer:
        raise HTTPException(404, "Offer not found")

    from app.services.tracker_service import tracker_service
    link = await tracker_service.create_link(
        db,
        destination_url=offer.destination_url,
        campaign_id=campaign_id,
        channel_username=channel,
    )
    from app.core.config import settings
    return {
        "offer_id": offer_id,
        "offer_name": offer.name,
        "slug": link.slug,
        "short_url": f"{settings.TRACKER_BASE_URL}/{link.slug}",
        "destination_url": offer.destination_url,
    }


@offers_router.delete("/{offer_id}")
async def delete_offer(offer_id: int, db: AsyncSession = Depends(get_db)):
    offer = await db.get(Offer, offer_id)
    if not offer:
        raise HTTPException(404, "Not found")
    await db.delete(offer)
    await db.commit()
    return {"status": "deleted"}


# ══════════════════════════════════════════════════════════
#  CPA ROUTER — синхронизация с сетями
# ══════════════════════════════════════════════════════════

cpa_router = APIRouter()


@cpa_router.get("/networks")
async def list_networks():
    """Список подключённых CPA-сетей."""
    from app.core.config import settings
    return [
        {
            "id": "own",
            "name": "Собственные офферы",
            "connected": True,
            "icon": "🔗",
        },
        {
            "id": "admitad",
            "name": "Admitad",
            "connected": bool(settings.ADMITAD_TOKEN),
            "icon": "🟦",
            "setup_url": "https://publishers.admitad.com/",
        },
        {
            "id": "leadgid",
            "name": "LeadGid",
            "connected": bool(settings.LEADGID_API_KEY),
            "icon": "🟩",
            "setup_url": "https://leadgid.com/",
        },
        {
            "id": "alfaleads",
            "name": "Alfaleads",
            "connected": bool(settings.ALFALEADS_API_KEY),
            "icon": "🟧",
            "setup_url": "https://alfaleads.com/",
        },
    ]


@cpa_router.post("/sync")
async def sync_offers(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Синхронизировать офферы из всех подключённых CPA-сетей."""
    background_tasks.add_task(_sync_all_networks, db)
    return {"status": "sync_started", "message": "Синхронизация офферов запущена в фоне"}


@cpa_router.get("/stats")
async def cpa_combined_stats(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
):
    """Сводная статистика по всем сетям за период."""
    from app.services.admitad_service import admitad_service
    from app.services.cpa_services import leadgid_service, alfaleads_service

    admitad_stats, leadgid_stats, alfaleads_stats = await asyncio.gather(
        admitad_service.get_stats(date_from, date_to),
        leadgid_service.get_stats(date_from, date_to),
        alfaleads_service.get_stats(date_from, date_to),
        return_exceptions=True,
    )

    def safe(s):
        return s if isinstance(s, dict) else {"clicks": 0, "leads": 0, "revenue": 0.0, "cr": 0.0}

    a, l, al = safe(admitad_stats), safe(leadgid_stats), safe(alfaleads_stats)

    total_clicks = a["clicks"] + l["clicks"] + al["clicks"]
    total_leads = a["leads"] + l["leads"] + al["leads"]
    total_revenue = a["revenue"] + l["revenue"] + al["revenue"]

    return {
        "total": {
            "clicks": total_clicks,
            "leads": total_leads,
            "revenue": round(total_revenue, 2),
            "cr": round(total_leads / total_clicks * 100, 2) if total_clicks else 0,
        },
        "by_network": {
            "admitad": a,
            "leadgid": l,
            "alfaleads": al,
        },
    }


@cpa_router.get("/offers/all")
async def get_all_network_offers():
    """Получить офферы напрямую из всех сетей (без сохранения в БД)."""
    from app.services.admitad_service import admitad_service
    from app.services.cpa_services import leadgid_service, alfaleads_service
    import asyncio

    admitad, leadgid, alfaleads = await asyncio.gather(
        admitad_service.get_offers(),
        leadgid_service.get_offers(),
        alfaleads_service.get_offers(),
        return_exceptions=True,
    )

    return {
        "admitad": admitad if isinstance(admitad, list) else [],
        "leadgid": leadgid if isinstance(leadgid, list) else [],
        "alfaleads": alfaleads if isinstance(alfaleads, list) else [],
        "total": sum([
            len(admitad) if isinstance(admitad, list) else 0,
            len(leadgid) if isinstance(leadgid, list) else 0,
            len(alfaleads) if isinstance(alfaleads, list) else 0,
        ]),
    }


async def _sync_all_networks(db: AsyncSession):
    """Фоновая задача: синхронизация офферов в БД."""
    from app.services.admitad_service import admitad_service
    from app.services.cpa_services import leadgid_service, alfaleads_service
    from sqlalchemy import select
    import asyncio

    all_offers = []
    for service, network in [
        (admitad_service, "admitad"),
        (leadgid_service, "leadgid"),
        (alfaleads_service, "alfaleads"),
    ]:
        try:
            offers = await service.get_offers()
            for o in offers:
                o["network"] = network
            all_offers.extend(offers)
        except Exception as e:
            from loguru import logger
            logger.error(f"Sync {network} error: {e}")

    async with db:
        for offer_data in all_offers:
            # Upsert по external_id + network
            existing = await db.scalar(
                select(Offer).where(
                    Offer.external_id == offer_data.get("id"),
                    Offer.network == offer_data.get("network"),
                )
            )
            if existing:
                existing.name = offer_data.get("name", existing.name)
                existing.payout = offer_data.get("payout", existing.payout)
                existing.description = offer_data.get("description", existing.description)
            else:
                db.add(Offer(
                    name=offer_data.get("name", ""),
                    description=offer_data.get("description"),
                    category=offer_data.get("category"),
                    network=offer_data.get("network", "own"),
                    external_id=offer_data.get("id"),
                    destination_url=offer_data.get("site_url") or offer_data.get("preview_url") or "",
                    payout=offer_data.get("payout"),
                    currency=offer_data.get("currency", "USD"),
                    payout_type=offer_data.get("payout_type", "CPA"),
                    geo=offer_data.get("geo"),
                    is_active=True,
                ))
        await db.commit()
    from loguru import logger
    logger.success(f"Synced {len(all_offers)} offers from all networks")


# ══════════════════════════════════════════════════════════
#  CHANNEL DISCOVERY ROUTER
# ══════════════════════════════════════════════════════════

import asyncio
discovery_router = APIRouter()


@discovery_router.get("/search")
async def search_channels(
    query: str = Query(..., description="Поисковый запрос"),
    account_id: int = Query(..., description="ID аккаунта для поиска"),
    limit: int = Query(20, le=50),
):
    """Поиск каналов в Telegram по запросу."""
    from app.services.channel_discovery import channel_discovery
    results = await channel_discovery.search_channels(account_id, query, limit)
    return {"query": query, "found": len(results), "channels": results}


@discovery_router.get("/by-category")
async def search_by_category(
    category: str = Query(..., description="crypto/gambling/arbitrage/finance/nutra"),
    account_id: int = Query(..., description="ID аккаунта"),
    limit_per_keyword: int = Query(10, le=20),
):
    """Найти каналы по категории (все ключевые слова ниши)."""
    from app.services.channel_discovery import channel_discovery, SEARCH_CATEGORIES

    if category not in SEARCH_CATEGORIES:
        raise HTTPException(400, f"Unknown category. Available: {list(SEARCH_CATEGORIES.keys())}")

    results = await channel_discovery.search_by_category(account_id, category, limit_per_keyword)
    return {"category": category, "found": len(results), "channels": results}


@discovery_router.get("/similar")
async def find_similar(
    username: str = Query(..., description="@username канала"),
    account_id: int = Query(...),
):
    """Найти похожие каналы через анализ форвардов."""
    from app.services.channel_discovery import channel_discovery
    results = await channel_discovery.get_similar_channels(account_id, username.lstrip("@"))
    return {"source": username, "similar": results}


@discovery_router.get("/enrich")
async def enrich_channel(
    username: str = Query(...),
    account_id: int = Query(...),
):
    """Получить полную аналитику канала: подписчики, ER, частота постов."""
    from app.services.channel_discovery import channel_discovery
    info = await channel_discovery.enrich_channel_info(account_id, username.lstrip("@"))
    if not info:
        raise HTTPException(404, "Channel not found or not accessible")
    return info


@discovery_router.post("/bulk-add")
async def bulk_add_channels(
    usernames: list[str],
    account_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Массово добавить каналы в БД с авто-обогащением данных.
    Передай список @username — сервис сам спарсит метрики.
    """
    from app.services.channel_discovery import channel_discovery
    from app.models.models import Channel
    from sqlalchemy import select

    added = 0
    errors = []

    for username in usernames[:50]:  # Лимит 50 за раз
        username = username.lstrip("@")
        try:
            existing = await db.scalar(select(Channel).where(Channel.username == username))
            if existing:
                continue

            info = await channel_discovery.enrich_channel_info(account_id, username)
            if not info:
                errors.append(username)
                continue

            channel = Channel(
                username=username,
                title=info.get("title"),
                tg_id=info.get("tg_id"),
                category=info.get("category"),
                description=info.get("description"),
                subscribers=info.get("subscribers"),
                avg_views=info.get("avg_views"),
                er_percent=info.get("er_percent"),
                posts_per_day=info.get("posts_per_day"),
                is_monitored=True,
            )
            db.add(channel)
            added += 1
            await asyncio.sleep(1)  # Rate limit

        except Exception as e:
            errors.append(f"{username}: {str(e)}")

    await db.commit()
    return {"added": added, "errors": errors}
