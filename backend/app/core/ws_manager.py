"""
WebSocket менеджер для реал-тайм обновлений в UI.

События:
  - campaign_progress  — прогресс рассылки
  - new_post           — новый пост из мониторинга
  - account_status     — смена статуса аккаунта
  - warmup_progress    — прогресс прогрева
  - conversion         — новая конверсия (постбэк)
  - system_alert       — системные уведомления
"""
import asyncio
import json
from datetime import datetime
from typing import Any
from fastapi import WebSocket
from loguru import logger


class ConnectionManager:
    def __init__(self):
        self._connections: list[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        async with self._lock:
            self._connections.append(ws)
        logger.info(f"WS connected. Total: {len(self._connections)}")

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            self._connections = [c for c in self._connections if c != ws]
        logger.info(f"WS disconnected. Total: {len(self._connections)}")

    async def broadcast(self, event: str, data: Any):
        """Отправить событие всем подключённым клиентам."""
        if not self._connections:
            return
        payload = json.dumps({
            "event": event,
            "data": data,
            "ts": datetime.utcnow().isoformat(),
        }, ensure_ascii=False, default=str)

        dead = []
        async with self._lock:
            connections = list(self._connections)

        for ws in connections:
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)

        for ws in dead:
            await self.disconnect(ws)

    async def send_campaign_progress(self, campaign_id: int, sent: int, total: int, failed: int):
        await self.broadcast("campaign_progress", {
            "campaign_id": campaign_id,
            "sent": sent,
            "total": total,
            "failed": failed,
            "pct": round(sent / max(total, 1) * 100, 1),
        })

    async def send_new_post(self, channel: str, text: str, views: int, keywords: list):
        await self.broadcast("new_post", {
            "channel": channel,
            "text": text[:200],
            "views": views,
            "keywords": keywords,
        })

    async def send_account_status(self, account_id: int, phone: str, status: str, reason: str = ""):
        await self.broadcast("account_status", {
            "account_id": account_id,
            "phone": phone,
            "status": status,
            "reason": reason,
        })

    async def send_warmup_progress(self, account_id: int, phone: str, day: int, actions: int):
        await self.broadcast("warmup_progress", {
            "account_id": account_id,
            "phone": phone,
            "day": day,
            "actions": actions,
            "is_ready": day >= 5,
        })

    async def send_conversion(self, slug: str, event_type: str, payout: float):
        await self.broadcast("conversion", {
            "slug": slug,
            "event_type": event_type,
            "payout": payout,
        })

    async def send_alert(self, level: str, message: str):
        """level: info | warning | error"""
        await self.broadcast("system_alert", {
            "level": level,
            "message": message,
        })


# Глобальный синглтон
ws_manager = ConnectionManager()
