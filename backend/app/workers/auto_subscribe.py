"""
Авто-подписка на каналы по нише во время прогрева.

Логика:
  - День 1-2: подписываемся на 2-3 публичных канала своей ниши
  - День 3+: дополнительно вступаем в открытые чаты ниши
  - Ограничение: не более 5 подписок в день (антибан)
  - Каналы берём из нашей БД или из встроенного словаря по нишам
"""
import asyncio
import random
from loguru import logger
from telethon.errors import FloodWaitError, ChannelsTooMuchError, UserAlreadyParticipantError

# ── Каналы по нишам для прогрева ──────────────────────────
NICHE_CHANNELS = {
    "crypto": [
        "bitcoin", "ethereum", "binance_russian", "cryptonewsru",
        "whalewatch", "coindesk", "cointelegraph_ru", "cryptomarket_ru",
    ],
    "gambling": [
        "casino_ru_news", "stavki_online", "betinside_ru",
        "casinoguru_ru", "slots_ru",
    ],
    "arbitrage": [
        "arbmania", "traffic_arb", "cpa_network_ru",
        "affiliate_marketing_ru", "arbitrazh_traffic",
    ],
    "finance": [
        "rbc_economics", "investing_ru", "tinkoff_invest",
        "banki_ru", "moex_official",
    ],
    "nutra": [
        "zdorovye_ru", "nutrition_club_ru", "fitnessmarathon_ru",
    ],
    "general": [
        "durov", "telegram", "tginfo", "breakingmash", "rbc_news",
    ],
}

# Максимум подписок в день (антибан)
MAX_SUBSCRIPTIONS_PER_DAY = 5
MAX_SUBSCRIPTIONS_TOTAL = 200  # TG лимит


async def auto_subscribe_niche(
    client,
    account_id: int,
    niche: str = "general",
    max_today: int = MAX_SUBSCRIPTIONS_PER_DAY,
) -> dict:
    """
    Подписаться на каналы по нише.
    Возвращает: {'subscribed': int, 'already': int, 'errors': int}
    """
    from app.core.database import AsyncSessionLocal
    from app.models.models import TelegramAccount
    from sqlalchemy import update

    channels = NICHE_CHANNELS.get(niche, NICHE_CHANNELS["general"])
    # Всегда добавляем общие каналы
    if niche != "general":
        channels = channels + NICHE_CHANNELS["general"][:2]

    # Перемешиваем и берём не больше лимита
    random.shuffle(channels)
    to_subscribe = channels[:max_today]

    subscribed = 0
    already = 0
    errors = 0

    for username in to_subscribe:
        try:
            await client.get_dialogs()  # обновляем список диалогов
            entity = await client.get_entity(username)

            # Проверяем что ещё не подписаны
            try:
                from telethon.tl.functions.channels import JoinChannelRequest
                await client(JoinChannelRequest(entity))
                subscribed += 1
                logger.debug(f"Subscribed to @{username}")
                # Реалистичная пауза между подписками
                await asyncio.sleep(random.uniform(8, 25))

            except UserAlreadyParticipantError:
                already += 1

        except ChannelsTooMuchError:
            logger.warning(f"Account {account_id}: too many channels limit reached")
            break
        except FloodWaitError as e:
            logger.warning(f"FloodWait {e.seconds}s during subscribe")
            await asyncio.sleep(min(e.seconds, 60))
            errors += 1
        except Exception as e:
            logger.debug(f"Subscribe @{username} error: {e}")
            errors += 1
            await asyncio.sleep(5)

    logger.info(
        f"Auto-subscribe acc {account_id} niche={niche}: "
        f"subscribed={subscribed} already={already} errors={errors}"
    )
    return {"subscribed": subscribed, "already": already, "errors": errors}


async def get_account_niche(account_id: int) -> str:
    """
    Определить нишу аккаунта по кампаниям в которых он участвует.
    Если нет — вернуть 'general'.
    """
    from app.core.database import AsyncSessionLocal
    from app.models.models import Campaign
    from sqlalchemy import select

    try:
        async with AsyncSessionLocal() as db:
            # Смотрим на офферы/UTM в кампаниях этого аккаунта
            result = await db.execute(
                select(Campaign).where(
                    Campaign.sender_account_ids.contains([account_id])
                ).limit(3)
            )
            campaigns = result.scalars().all()

            for camp in campaigns:
                url = (camp.offer_url or "").lower()
                if any(k in url for k in ["crypto", "btc", "eth", "binance", "usdt"]):
                    return "crypto"
                if any(k in url for k in ["bet", "casino", "slots", "ставки"]):
                    return "gambling"
                if any(k in url for k in ["arb", "cpa", "affiliate"]):
                    return "arbitrage"
    except Exception:
        pass

    return "general"
