"""
WebSocket эндпоинт + ROI калькулятор API
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import Optional
from datetime import date, timedelta

from app.core.ws_manager import ws_manager
from app.core.database import get_db
from app.models.models import Campaign, SentMessage, TrackLink, Conversion, TelegramAccount
from app.models.offers import Offer

router = APIRouter()


# ══════════════════════════════════════════════════════════
#  WEBSOCKET
# ══════════════════════════════════════════════════════════

@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        # Отправляем начальный snapshot
        await ws.send_text('{"event":"connected","data":{"status":"ok"}}')
        while True:
            # Держим соединение, принимаем ping
            data = await ws.receive_text()
            if data == "ping":
                await ws.send_text('{"event":"pong","data":{}}')
    except WebSocketDisconnect:
        await ws_manager.disconnect(ws)


# ══════════════════════════════════════════════════════════
#  ROI CALCULATOR
# ══════════════════════════════════════════════════════════

class ROICalcInput(BaseModel):
    # Траты
    accounts_cost: float = 0      # стоимость аккаунтов
    proxies_cost: float = 0       # прокси в месяц
    ads_budget: float = 0         # бюджет на закупку постов
    server_cost: float = 30       # сервер

    # Трафик
    messages_sent: int = 1000
    delivery_rate: float = 0.85   # % доставки
    click_rate: float = 0.05      # CTR
    conversion_rate: float = 0.08 # CR в лид

    # Монетизация
    avg_payout: float = 25.0      # средняя выплата за лид
    currency: str = "USD"


class ROICalcResult(BaseModel):
    total_cost: float
    messages_delivered: int
    clicks: int
    leads: int
    revenue: float
    profit: float
    roi_pct: float
    epc: float        # доход с клика
    epm: float        # доход с 1000 сообщений
    cpl: float        # стоимость лида
    breakeven_leads: int
    is_profitable: bool


@router.post("/roi/calculate", response_model=ROICalcResult)
def calculate_roi(data: ROICalcInput):
    """Рассчитать ROI кампании по входным параметрам."""
    total_cost = (
        data.accounts_cost
        + data.proxies_cost
        + data.ads_budget
        + data.server_cost
    )

    delivered  = int(data.messages_sent * data.delivery_rate)
    clicks     = int(delivered * data.click_rate)
    leads      = int(clicks * data.conversion_rate)
    revenue    = leads * data.avg_payout
    profit     = revenue - total_cost
    roi_pct    = (profit / total_cost * 100) if total_cost > 0 else 0
    epc        = revenue / clicks if clicks > 0 else 0
    epm        = revenue / data.messages_sent * 1000 if data.messages_sent > 0 else 0
    cpl        = total_cost / leads if leads > 0 else 0
    breakeven  = int(total_cost / data.avg_payout) + 1 if data.avg_payout > 0 else 0

    return ROICalcResult(
        total_cost=round(total_cost, 2),
        messages_delivered=delivered,
        clicks=clicks,
        leads=leads,
        revenue=round(revenue, 2),
        profit=round(profit, 2),
        roi_pct=round(roi_pct, 1),
        epc=round(epc, 3),
        epm=round(epm, 2),
        cpl=round(cpl, 2),
        breakeven_leads=breakeven,
        is_profitable=profit > 0,
    )


@router.get("/roi/history")
async def roi_history(
    days: int = 30,
    db: AsyncSession = Depends(get_db),
):
    """Исторический ROI по дням (реальные данные из БД)."""
    from datetime import datetime

    result = []
    today = date.today()

    for i in range(days - 1, -1, -1):
        d = today - timedelta(days=i)
        d_start = datetime.combine(d, datetime.min.time())
        d_end   = datetime.combine(d, datetime.max.time())

        sent = await db.scalar(
            select(func.count(SentMessage.id))
            .where(SentMessage.sent_at.between(d_start, d_end),
                   SentMessage.is_delivered == True)
        ) or 0

        revenue = await db.scalar(
            select(func.sum(Conversion.payout))
            .where(Conversion.created_at.between(d_start, d_end),
                   Conversion.payout.isnot(None))
        ) or 0

        leads = await db.scalar(
            select(func.count(Conversion.id))
            .where(Conversion.created_at.between(d_start, d_end),
                   Conversion.event_type.in_(["lead", "sale"]))
        ) or 0

        result.append({
            "date": d.isoformat(),
            "day": d.strftime("%d.%m"),
            "sent": sent,
            "leads": leads,
            "revenue": float(revenue),
        })

    return result


# ══════════════════════════════════════════════════════════
#  WARMUP STATS (для дашборда)
# ══════════════════════════════════════════════════════════

@router.get("/warmup/stats")
async def warmup_stats(db: AsyncSession = Depends(get_db)):
    """Статистика прогрева всех аккаунтов."""
    from app.models.models import AccountStatus

    result = await db.execute(select(TelegramAccount))
    accounts = result.scalars().all()

    by_status = {}
    for acc in accounts:
        s = acc.status.value if hasattr(acc.status, 'value') else str(acc.status)
        by_status[s] = by_status.get(s, 0) + 1

    warming = [acc for acc in accounts if str(acc.status) in ("warming", "AccountStatus.warming")]
    active  = [acc for acc in accounts if str(acc.status) in ("active",  "AccountStatus.active")]

    return {
        "total": len(accounts),
        "active": len(active),
        "warming": len(warming),
        "by_status": by_status,
        "warmup_timeline": [
            {
                "id": acc.id,
                "phone": acc.phone,
                "username": acc.username,
                "day": acc.warmup_days,
                "status": str(acc.status),
                "is_warmed": acc.is_warmed,
                "sent_today": acc.sent_today,
                "daily_limit": acc.daily_limit,
            }
            for acc in sorted(accounts, key=lambda a: a.warmup_days, reverse=True)
        ],
    }
