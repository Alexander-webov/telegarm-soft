"""
Поиск и разведка каналов по нишам.

Источники:
1. Telegram поиск через Telethon (глобальный поиск)
2. Tgstat-подобный анализ (парсинг публичных каталогов)
3. Поиск похожих каналов через форвардинг постов
"""
import asyncio
import httpx
from loguru import logger
from typing import Optional
from app.core.config import settings


SEARCH_CATEGORIES = {
    "crypto": ["крипта", "bitcoin", "ethereum", "btc", "eth", "usdt", "defi", "nft", "web3", "binance"],
    "gambling": ["казино", "беттинг", "ставки", "1xbet", "mostbet", "casino", "slots"],
    "arbitrage": ["арбитраж", "трафик", "лиды", "cpa", "affiliate", "партнёрка"],
    "finance": ["инвестиции", "заработок", "пассивный доход", "форекс", "трейдинг"],
    "adult": ["18+", "адалт", "onlyfans"],
    "nutra": ["похудение", "здоровье", "бады", "витамины"],
}


class ChannelDiscovery:
    """Поиск каналов через Telethon global search."""

    async def search_channels(
        self,
        account_id: int,
        query: str,
        limit: int = 20,
    ) -> list[dict]:
        """
        Поиск каналов в Telegram по запросу.
        Использует contacts.Search и channels.GetChannels.
        """
        from app.services.telegram_service import account_pool
        from telethon.tl.functions.contacts import SearchRequest
        from telethon.tl.types import Channel as TLChannel

        client = await account_pool.get_client(account_id)
        if not client:
            return []

        results = []
        try:
            search = await client(SearchRequest(q=query, limit=limit))
            for chat in search.chats:
                if not isinstance(chat, TLChannel):
                    continue
                results.append({
                    "username": chat.username or "",
                    "title": chat.title or "",
                    "tg_id": chat.id,
                    "subscribers": getattr(chat, "participants_count", None),
                    "is_broadcast": getattr(chat, "broadcast", False),
                    "category": self._guess_category(chat.title or ""),
                })
                await asyncio.sleep(0.1)
        except Exception as e:
            logger.error(f"Channel search error for '{query}': {e}")

        return results

    async def search_by_category(
        self,
        account_id: int,
        category: str,
        limit_per_keyword: int = 10,
    ) -> list[dict]:
        """Поиск каналов по всем ключевым словам категории."""
        keywords = SEARCH_CATEGORIES.get(category, [category])
        all_results = {}

        for kw in keywords:
            found = await self.search_channels(account_id, kw, limit=limit_per_keyword)
            for ch in found:
                if ch["username"] and ch["username"] not in all_results:
                    all_results[ch["username"]] = ch
            await asyncio.sleep(2)  # Пауза между запросами

        return list(all_results.values())

    async def get_similar_channels(
        self,
        account_id: int,
        channel_username: str,
    ) -> list[dict]:
        """
        Найти похожие каналы через анализ форвардов.
        Смотрим откуда форвардят посты этого канала.
        """
        from app.services.telegram_service import account_pool

        client = await account_pool.get_client(account_id)
        if not client:
            return []

        similar = {}
        try:
            async for message in client.iter_messages(channel_username, limit=50):
                if message.forward and message.forward.chat_id:
                    fwd_chat = message.forward.chat
                    if fwd_chat and hasattr(fwd_chat, "username") and fwd_chat.username:
                        username = fwd_chat.username
                        if username not in similar:
                            similar[username] = {
                                "username": username,
                                "title": getattr(fwd_chat, "title", ""),
                                "tg_id": fwd_chat.id,
                                "subscribers": getattr(fwd_chat, "participants_count", None),
                                "source": "forward_analysis",
                            }
        except Exception as e:
            logger.error(f"Similar channels error: {e}")

        return list(similar.values())

    async def enrich_channel_info(self, account_id: int, username: str) -> dict:
        """Получить полную инфу о канале + расчёт ER."""
        from app.services.telegram_service import account_pool, parser
        from telethon.tl.functions.channels import GetFullChannelRequest

        client = await account_pool.get_client(account_id)
        if not client:
            return {}

        try:
            entity = await client.get_entity(username)
            full = await client(GetFullChannelRequest(entity))

            subscribers = full.full_chat.participants_count or 0

            # Берём последние 20 постов для расчёта ER
            posts = await parser.parse_posts(account_id, username, limit=20)
            avg_views = 0
            avg_reactions = 0
            if posts:
                avg_views = sum(p.get("views", 0) or 0 for p in posts) // len(posts)
                avg_reactions = sum(p.get("reactions", 0) or 0 for p in posts) // len(posts)

            er = round(avg_views / subscribers * 100, 2) if subscribers > 0 else 0

            # Определяем % рекламных постов (конкуренты анализ)
            ad_posts = sum(1 for p in posts if p.get("is_ad", False))
            ad_ratio = round(ad_posts / len(posts) * 100, 1) if posts else 0

            return {
                "tg_id": entity.id,
                "title": entity.title,
                "username": entity.username,
                "subscribers": subscribers,
                "description": full.full_chat.about,
                "avg_views": avg_views,
                "avg_reactions": avg_reactions,
                "er_percent": er,
                "posts_per_day": self._estimate_posts_per_day(posts),
                "ad_ratio": ad_ratio,
                "category": self._guess_category(full.full_chat.about or entity.title or ""),
            }
        except Exception as e:
            logger.error(f"Enrich channel {username} error: {e}")
            return {}

    def _estimate_posts_per_day(self, posts: list) -> float:
        """Оценить частоту постинга по последним постам."""
        if len(posts) < 2:
            return 0
        try:
            from datetime import timezone
            import datetime

            dates = sorted([
                p["posted_at"] if hasattr(p["posted_at"], "date")
                else p["posted_at"]
                for p in posts if p.get("posted_at")
            ])
            if len(dates) < 2:
                return 0

            first, last = dates[0], dates[-1]
            if hasattr(first, "tzinfo") and first.tzinfo is None:
                import datetime as dt
                first = first.replace(tzinfo=dt.timezone.utc)
                last = last.replace(tzinfo=dt.timezone.utc)

            days = max((last - first).days, 1)
            return round(len(posts) / days, 1)
        except Exception:
            return 0

    def _guess_category(self, text: str) -> str:
        text_lower = text.lower()
        for category, keywords in SEARCH_CATEGORIES.items():
            if any(kw in text_lower for kw in keywords):
                return category
        return "other"


channel_discovery = ChannelDiscovery()
