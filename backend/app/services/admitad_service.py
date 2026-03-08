"""
Admitad API интеграция.
Docs: https://developers.admitad.com/en/doc/

Что умеет:
- Получать список офферов (campaigns) из аккаунта
- Генерировать трекинговые ссылки
- Получать статистику: клики, лиды, выплаты
- Принимать постбэки (обрабатываются в tracker_service)
"""
import httpx
from loguru import logger
from typing import Optional
from datetime import date, timedelta
from app.core.config import settings


ADMITAD_BASE = "https://api.admitad.com"


class AdmitadService:

    def __init__(self):
        self._token: Optional[str] = None

    async def _get_token(self) -> Optional[str]:
        """OAuth2 токен через client_credentials."""
        if not settings.ADMITAD_TOKEN:
            return None
        # Если токен уже получен и не истёк — возвращаем
        if self._token:
            return self._token

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{ADMITAD_BASE}/token/",
                data={
                    "grant_type": "client_credentials",
                    "client_id": settings.ADMITAD_PUBLISHER_ID,
                    "client_secret": settings.ADMITAD_TOKEN,
                    "scope": "advcampaigns statistics manage_advcampaigns",
                }
            )
            if resp.status_code == 200:
                self._token = resp.json().get("access_token")
                return self._token
            else:
                logger.error(f"Admitad auth failed: {resp.text}")
                return None

    async def _headers(self) -> dict:
        token = await self._get_token()
        return {"Authorization": f"Bearer {token}"} if token else {}

    async def get_offers(self, limit: int = 50, offset: int = 0) -> list[dict]:
        """Получить список доступных офферов."""
        headers = await self._headers()
        if not headers:
            return self._mock_offers()  # В режиме разработки — мок

        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{ADMITAD_BASE}/advcampaigns/",
                headers=headers,
                params={
                    "limit": limit,
                    "offset": offset,
                    "status": "active",
                }
            )
            if resp.status_code == 200:
                data = resp.json()
                return [self._normalize_offer(o) for o in data.get("results", [])]
            else:
                logger.error(f"Admitad get_offers error: {resp.text}")
                return self._mock_offers()

    async def get_stats(
        self,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> dict:
        """Статистика за период."""
        headers = await self._headers()
        if not headers:
            return self._mock_stats()

        date_from = date_from or (date.today() - timedelta(days=7))
        date_to = date_to or date.today()

        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{ADMITAD_BASE}/statistics/actions/",
                headers=headers,
                params={
                    "date_start": date_from.strftime("%d.%m.%Y"),
                    "date_end": date_to.strftime("%d.%m.%Y"),
                    "limit": 500,
                }
            )
            if resp.status_code == 200:
                data = resp.json()
                return self._aggregate_stats(data.get("results", []))
            else:
                logger.error(f"Admitad stats error: {resp.text}")
                return self._mock_stats()

    async def build_tracking_link(self, offer_id: str, sub_id: str) -> str:
        """Сгенерировать трекинговую ссылку оффера."""
        headers = await self._headers()
        if not headers:
            return f"https://ad.admitad.com/g/{offer_id}/?ulp=&subid={sub_id}"

        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{ADMITAD_BASE}/advcampaigns/{offer_id}/",
                headers=headers,
            )
            if resp.status_code == 200:
                campaign = resp.json()
                base_url = campaign.get("gotolink", "")
                return f"{base_url}?subid={sub_id}" if base_url else ""
        return ""

    def _normalize_offer(self, raw: dict) -> dict:
        return {
            "id": str(raw.get("id", "")),
            "name": raw.get("name", ""),
            "description": raw.get("description", "")[:200] if raw.get("description") else "",
            "category": raw.get("categories", [{}])[0].get("name", "") if raw.get("categories") else "",
            "payout_type": "CPA",
            "payout": raw.get("ecpc", 0),
            "currency": "USD",
            "status": "active",
            "network": "admitad",
            "logo": raw.get("logo", ""),
            "site_url": raw.get("site_url", ""),
        }

    def _aggregate_stats(self, actions: list) -> dict:
        clicks = sum(a.get("clicks", 0) for a in actions)
        leads = sum(1 for a in actions if a.get("status") in ("approved", "pending"))
        revenue = sum(float(a.get("payment", 0)) for a in actions if a.get("payment"))
        return {
            "clicks": clicks,
            "leads": leads,
            "revenue": round(revenue, 2),
            "cr": round(leads / clicks * 100, 2) if clicks > 0 else 0,
        }

    def _mock_offers(self) -> list[dict]:
        """Демо-данные для разработки без ключей."""
        return [
            {"id": "demo_1", "name": "1xBet — Беттинг RU", "category": "Gambling",
             "payout": 35.0, "currency": "USD", "payout_type": "CPA",
             "status": "active", "network": "admitad", "description": "Топовый беттинг оффер для РУ аудитории"},
            {"id": "demo_2", "name": "Binance — Крипто регистрация", "category": "Crypto",
             "payout": 25.0, "currency": "USD", "payout_type": "CPA",
             "status": "active", "network": "admitad", "description": "Регистрация + KYC на бирже"},
            {"id": "demo_3", "name": "ByBit — Деривативы", "category": "Crypto",
             "payout": 40.0, "currency": "USD", "payout_type": "CPA",
             "status": "active", "network": "admitad", "description": "Крупнейшая деривативная биржа"},
        ]

    def _mock_stats(self) -> dict:
        return {"clicks": 0, "leads": 0, "revenue": 0.0, "cr": 0.0}


admitad_service = AdmitadService()
