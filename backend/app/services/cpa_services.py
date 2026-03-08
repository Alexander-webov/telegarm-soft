"""
LeadGid + Alfaleads интеграции.

LeadGid:  https://leadgid.com/api/docs
Alfaleads: https://alfaleads.com/api

Обе сети используют схожий REST API.
"""
import httpx
from loguru import logger
from typing import Optional
from datetime import date, timedelta
from app.core.config import settings


class LeadGidService:
    """LeadGid / партнёрская сеть."""

    BASE_URL = "https://api.leadgid.ru/api"

    async def get_offers(self) -> list[dict]:
        if not settings.LEADGID_API_KEY:
            return self._mock_offers("leadgid")

        async with httpx.AsyncClient(timeout=15) as client:
            try:
                resp = await client.get(
                    f"{self.BASE_URL}/offers",
                    headers={"Authorization": f"Bearer {settings.LEADGID_API_KEY}"},
                    params={"status": "active", "limit": 100},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return [self._normalize(o) for o in data.get("data", [])]
            except Exception as e:
                logger.error(f"LeadGid offers error: {e}")
        return self._mock_offers("leadgid")

    async def get_stats(self, date_from: Optional[date] = None, date_to: Optional[date] = None) -> dict:
        if not settings.LEADGID_API_KEY:
            return {"clicks": 0, "leads": 0, "revenue": 0.0, "cr": 0.0}

        date_from = date_from or (date.today() - timedelta(days=7))
        date_to = date_to or date.today()

        async with httpx.AsyncClient(timeout=15) as client:
            try:
                resp = await client.get(
                    f"{self.BASE_URL}/statistics",
                    headers={"Authorization": f"Bearer {settings.LEADGID_API_KEY}"},
                    params={
                        "date_from": date_from.isoformat(),
                        "date_to": date_to.isoformat(),
                    }
                )
                if resp.status_code == 200:
                    return self._aggregate(resp.json().get("data", []))
            except Exception as e:
                logger.error(f"LeadGid stats error: {e}")
        return {"clicks": 0, "leads": 0, "revenue": 0.0, "cr": 0.0}

    def _normalize(self, raw: dict) -> dict:
        return {
            "id": str(raw.get("id", "")),
            "name": raw.get("name", ""),
            "description": (raw.get("description", "") or "")[:200],
            "category": raw.get("vertical", ""),
            "payout": float(raw.get("payout", 0) or 0),
            "currency": raw.get("currency", "USD"),
            "payout_type": raw.get("payout_type", "CPA"),
            "status": "active",
            "network": "leadgid",
            "geo": raw.get("geo", []),
            "preview_url": raw.get("preview_url", ""),
        }

    def _aggregate(self, rows: list) -> dict:
        clicks = sum(r.get("clicks", 0) for r in rows)
        leads = sum(r.get("leads", 0) for r in rows)
        revenue = sum(float(r.get("revenue", 0) or 0) for r in rows)
        return {
            "clicks": clicks,
            "leads": leads,
            "revenue": round(revenue, 2),
            "cr": round(leads / clicks * 100, 2) if clicks > 0 else 0,
        }

    def _mock_offers(self, network: str) -> list[dict]:
        return [
            {"id": f"{network}_1", "name": "CryptoTab Browser RU", "category": "Crypto",
             "payout": 2.5, "currency": "USD", "payout_type": "CPI",
             "status": "active", "network": network, "description": "Установка крипто-браузера"},
            {"id": f"{network}_2", "name": "Mostbet Casino — FTD", "category": "Gambling",
             "payout": 50.0, "currency": "USD", "payout_type": "CPA",
             "status": "active", "network": network, "description": "Первый депозит в казино"},
            {"id": f"{network}_3", "name": "MEXC Exchange — Registration", "category": "Crypto",
             "payout": 18.0, "currency": "USD", "payout_type": "CPL",
             "status": "active", "network": network, "description": "Регистрация на бирже MEXC"},
        ]


class AlfaleadsService:
    """Alfaleads партнёрская сеть."""

    BASE_URL = "https://api.alfaleads.net/v1"

    async def get_offers(self) -> list[dict]:
        if not settings.ALFALEADS_API_KEY:
            return LeadGidService()._mock_offers("alfaleads")

        async with httpx.AsyncClient(timeout=15) as client:
            try:
                resp = await client.get(
                    f"{self.BASE_URL}/offers",
                    params={"api_key": settings.ALFALEADS_API_KEY, "status": "active"},
                )
                if resp.status_code == 200:
                    return [self._normalize(o) for o in resp.json().get("offers", [])]
            except Exception as e:
                logger.error(f"Alfaleads offers error: {e}")
        return LeadGidService()._mock_offers("alfaleads")

    async def get_stats(self, date_from: Optional[date] = None, date_to: Optional[date] = None) -> dict:
        if not settings.ALFALEADS_API_KEY:
            return {"clicks": 0, "leads": 0, "revenue": 0.0, "cr": 0.0}

        date_from = date_from or (date.today() - timedelta(days=7))
        date_to = date_to or date.today()

        async with httpx.AsyncClient(timeout=15) as client:
            try:
                resp = await client.get(
                    f"{self.BASE_URL}/statistics",
                    params={
                        "api_key": settings.ALFALEADS_API_KEY,
                        "date_from": date_from.isoformat(),
                        "date_to": date_to.isoformat(),
                    }
                )
                if resp.status_code == 200:
                    d = resp.json()
                    return {
                        "clicks": d.get("clicks", 0),
                        "leads": d.get("leads", 0),
                        "revenue": round(float(d.get("revenue", 0)), 2),
                        "cr": round(float(d.get("cr", 0)), 2),
                    }
            except Exception as e:
                logger.error(f"Alfaleads stats error: {e}")
        return {"clicks": 0, "leads": 0, "revenue": 0.0, "cr": 0.0}

    def _normalize(self, raw: dict) -> dict:
        return {
            "id": str(raw.get("id", "")),
            "name": raw.get("title", raw.get("name", "")),
            "description": (raw.get("description", "") or "")[:200],
            "category": raw.get("category", ""),
            "payout": float(raw.get("payout", 0) or 0),
            "currency": raw.get("currency", "USD"),
            "payout_type": raw.get("type", "CPA"),
            "status": "active",
            "network": "alfaleads",
            "geo": raw.get("countries", []),
            "preview_url": raw.get("landing_url", ""),
        }


leadgid_service = LeadGidService()
alfaleads_service = AlfaleadsService()
