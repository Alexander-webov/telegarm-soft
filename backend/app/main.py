from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from contextlib import asynccontextmanager
from loguru import logger

from app.core.config import settings
from app.core.database import init_db, get_db
from app.services.tracker_service import tracker_service
from app.api import accounts, channels, campaigns, analytics, tracker, funnels, proxies
from app.api.offers_cpa import offers_router, cpa_router, discovery_router
from app.api.realtime import router as realtime_router
from app.api.warmup_api import router as warmup_router
from sqlalchemy.ext.asyncio import AsyncSession


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 TGArb starting up...")
    await init_db()
    # Создаём таблицы для офферов
    from app.models.offers import Offer  # noqa — регистрируем модель
    await init_db()
    yield
    logger.info("👋 TGArb shutting down...")


app = FastAPI(
    title="TGArb API",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Роутеры ────────────────────────────────────────────
app.include_router(accounts.router,    prefix="/api/accounts",          tags=["Accounts"])
app.include_router(channels.router,    prefix="/api/channels",          tags=["Channels"])
app.include_router(campaigns.router,   prefix="/api/campaigns",         tags=["Campaigns"])
app.include_router(analytics.router,   prefix="/api/analytics",         tags=["Analytics"])
app.include_router(tracker.router,     prefix="/api/tracker",           tags=["Tracker"])
app.include_router(funnels.router,     prefix="/api/funnels",           tags=["Funnels"])
app.include_router(proxies.router,     prefix="/api/proxies",           tags=["Proxies"])
app.include_router(offers_router,      prefix="/api/offers",            tags=["Offers"])
app.include_router(cpa_router,         prefix="/api/cpa",               tags=["CPA Networks"])
app.include_router(discovery_router,   prefix="/api/channels/discover", tags=["Channel Discovery"])
app.include_router(realtime_router,    prefix="/api",                   tags=["Realtime"])
app.include_router(warmup_router,      prefix="/api/warmup",            tags=["Warmup"])


# ─── Трекер редиректов ──────────────────────────────────
@app.get("/r/{slug}")
async def redirect_track(
    slug: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Обработка кликов по UTM-ссылкам."""
    url = await tracker_service.handle_click(db, slug, request)
    if not url:
        raise HTTPException(404, "Link not found")
    return RedirectResponse(url=url, status_code=302)


@app.get("/postback")
async def postback(
    sub_id: str,
    event: str = "lead",
    payout: float = 0,
    db: AsyncSession = Depends(get_db),
):
    """S2S постбэк от CPA-сетей. Пример: /postback?sub_id=ABC123&event=lead&payout=15.5"""
    ok = await tracker_service.handle_postback(db, slug=sub_id, event_type=event, payout=payout)
    if ok:
        from app.core.ws_manager import ws_manager
        await ws_manager.send_conversion(sub_id, event, payout)
    return {"status": "ok" if ok else "not_found"}


@app.get("/health")
async def health():
    return {"status": "ok", "service": "TGArb"}
