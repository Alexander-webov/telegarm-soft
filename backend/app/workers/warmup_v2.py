"""
Умный прогрев v2 — поведенческие сценарии + детектор бана + авто-замена.

Новинки:
  - Имитация живого пользователя: рандомные паузы, typing, читаем старые сообщения
  - Детектор бана: проверяем SpamBot, смотрим на ошибки API
  - Авто-замена: при бане автоматически ставим следующий доступный аккаунт в кампанию
  - Детальные логи прогрева сохраняются в БД
"""
import asyncio
import random
from datetime import datetime, timedelta
from loguru import logger

# ══════════════════════════════════════════════════════════
#  ПОВЕДЕНЧЕСКИЕ СЦЕНАРИИ
# ══════════════════════════════════════════════════════════

# Каналы для "чтения"
WARMUP_CHANNELS = [
    "durov", "telegram", "tginfo", "breakingmash",
    "rbc_news", "reuters", "bbcrussian",
    "cryptocurrency", "bitcoin", "cryptonewsru",
]

# Стикеры для отправки (не вызывают подозрений)
WARMUP_STICKER_SETS = ["Animals", "HotCherry"]

# Реплики для имитации активности
WARMUP_REPLIES = [
    "Интересно!", "Согласен", "Спасибо!", "Полезно",
    "Верно замечено", "👍", "Хм, не знал", "Понял",
]

# Сценарии по дням
DAILY_PLANS = {
    0: {"reads": (5, 10),  "reactions": 0, "chats": 0, "dms": 0},   # День 1
    1: {"reads": (8, 15),  "reactions": (1, 3), "chats": 0, "dms": 0},  # День 2
    2: {"reads": (10, 20), "reactions": (2, 5), "chats": 0, "dms": 0},  # День 3
    3: {"reads": (10, 15), "reactions": (3, 6), "chats": (1, 2), "dms": 0},  # День 4
    4: {"reads": (8, 12),  "reactions": (2, 4), "chats": (1, 3), "dms": (1, 2)},  # День 5+
}


# ══════════════════════════════════════════════════════════
#  ДЕТЕКТОР БАНА
# ══════════════════════════════════════════════════════════

async def check_ban_status(client, account_id: int) -> dict:
    """
    Проверить статус аккаунта на бан через SpamBot и тестовый запрос.
    Возвращает: {'is_banned': bool, 'is_limited': bool, 'details': str}
    """
    from telethon.errors import UserDeactivatedBanError, UserBannedInChannelError, FloodWaitError
    from telethon.tl.functions.users import GetFullUserRequest

    result = {"is_banned": False, "is_limited": False, "details": "OK"}

    # 1. Пробуем написать @SpamBot — официальный способ проверки
    try:
        await client.send_message("SpamBot", "/start")
        await asyncio.sleep(3)
        messages = await client.get_messages("SpamBot", limit=1)
        if messages:
            text = messages[0].text or ""
            if "limited" in text.lower() or "spam" in text.lower():
                result["is_limited"] = True
                result["details"] = "SpamBot: account limited"
            elif "free" in text.lower() or "no limits" in text.lower():
                result["details"] = "SpamBot: OK, no limits"
    except UserDeactivatedBanError:
        result["is_banned"] = True
        result["details"] = "Account deactivated/banned"
        return result
    except FloodWaitError as e:
        result["is_limited"] = True
        result["details"] = f"FloodWait {e.seconds}s"
    except Exception as e:
        logger.debug(f"SpamBot check error: {e}")

    # 2. Проверяем через GetFullUser (если аккаунт удалён — вернёт ошибку)
    try:
        me = await client.get_me()
        if not me or getattr(me, 'deleted', False):
            result["is_banned"] = True
            result["details"] = "Account deleted"
    except Exception as e:
        result["details"] = str(e)[:100]

    return result


# ══════════════════════════════════════════════════════════
#  АВТО-ЗАМЕНА АККАУНТА В КАМПАНИЯХ
# ══════════════════════════════════════════════════════════

async def auto_replace_banned_account(banned_account_id: int):
    """
    При бане аккаунта:
    1. Помечаем его как banned
    2. Находим свободный прогретый аккаунт
    3. Заменяем в активных кампаниях
    4. Отправляем WS уведомление
    """
    from app.core.database import AsyncSessionLocal
    from app.models.models import TelegramAccount, AccountStatus, Campaign, CampaignStatus
    from sqlalchemy import select, update
    import json

    async with AsyncSessionLocal() as db:
        # Помечаем как забаненный
        banned = await db.get(TelegramAccount, banned_account_id)
        if not banned:
            return

        banned.status = AccountStatus.banned
        await db.commit()

        logger.warning(f"🚫 Account {banned.phone} BANNED — searching for replacement")

        # Ищем замену: прогретый активный аккаунт без этой кампании
        replacement = await db.scalar(
            select(TelegramAccount).where(
                TelegramAccount.status == AccountStatus.active,
                TelegramAccount.is_warmed == True,
                TelegramAccount.id != banned_account_id,
                TelegramAccount.sent_today < TelegramAccount.daily_limit,
            ).order_by(TelegramAccount.sent_today)
        )

        if not replacement:
            logger.error("No replacement account available!")
            from app.core.ws_manager import ws_manager
            await ws_manager.send_alert("error", f"🚫 Аккаунт {banned.phone} забанен, замены нет!")
            return

        # Заменяем в активных кампаниях
        running_campaigns = await db.execute(
            select(Campaign).where(Campaign.status == CampaignStatus.running)
        )
        replaced_count = 0
        for camp in running_campaigns.scalars().all():
            sender_ids = camp.sender_account_ids or []
            if banned_account_id in sender_ids:
                new_ids = [replacement.id if x == banned_account_id else x for x in sender_ids]
                camp.sender_account_ids = new_ids
                replaced_count += 1

        await db.commit()

        logger.success(f"✅ Replaced {banned.phone} → {replacement.phone} in {replaced_count} campaigns")

        # WS уведомление
        from app.core.ws_manager import ws_manager
        await ws_manager.send_account_status(
            banned_account_id, banned.phone, "banned",
            f"Заменён на {replacement.phone} в {replaced_count} кампаниях"
        )
        await ws_manager.send_alert(
            "warning",
            f"⚠️ Аккаунт {banned.phone} забанен → заменён на {replacement.phone}"
        )


# ══════════════════════════════════════════════════════════
#  УМНЫЙ ПРОГРЕВ
# ══════════════════════════════════════════════════════════

async def smart_warmup_account(account_id: int) -> dict:
    """
    Выполнить умный шаг прогрева с поведенческими сценариями.
    """
    from app.core.database import AsyncSessionLocal
    from app.models.models import TelegramAccount, AccountStatus
    from app.services.telegram_service import account_pool
    from sqlalchemy import update

    async with AsyncSessionLocal() as db:
        acc = await db.get(TelegramAccount, account_id)
        if not acc or acc.status == AccountStatus.banned:
            return {"actions": 0, "day": 0, "status": "skip"}

        client = await account_pool.get_client(account_id)
        if not client:
            return {"actions": 0, "day": 0, "status": "no_client"}

        day = acc.warmup_days
        plan = DAILY_PLANS.get(min(day, 4), DAILY_PLANS[4])
        actions = 0

        try:
            # ── Проверка бана раз в 3 дня ─────────────────────────
            if day > 0 and day % 3 == 0:
                ban_status = await check_ban_status(client, account_id)
                if ban_status["is_banned"]:
                    await auto_replace_banned_account(account_id)
                    return {"actions": 0, "day": day, "status": "banned"}
                elif ban_status["is_limited"]:
                    logger.warning(f"Account {acc.phone} limited: {ban_status['details']}")
                    await db.execute(
                        update(TelegramAccount)
                        .where(TelegramAccount.id == account_id)
                        .values(status=AccountStatus.limited)
                    )
                    await db.commit()
                    from app.core.ws_manager import ws_manager
                    await ws_manager.send_account_status(account_id, acc.phone, "limited", ban_status["details"])
                    return {"actions": 0, "day": day, "status": "limited"}

            # ── Авто-подписка на каналы по нише (дни 1-2) ───────
            if day < 3:
                from app.workers.auto_subscribe import auto_subscribe_niche, get_account_niche
                niche = await get_account_niche(account_id)
                sub_result = await auto_subscribe_niche(client, account_id, niche, max_today=3 if day == 0 else 2)
                actions += sub_result["subscribed"]
                if sub_result["subscribed"] > 0:
                    logger.info(f"Auto-subscribed {sub_result['subscribed']} channels niche={niche}")

            # ── Читаем каналы ────────────────────────────────────
            read_count = random.randint(*plan["reads"]) if isinstance(plan["reads"], tuple) else 0
            actions += await _smart_read_channels(client, read_count)

            # ── Реакции ──────────────────────────────────────────
            if plan["reactions"]:
                react_count = random.randint(*plan["reactions"])
                actions += await _smart_react(client, react_count)

            # ── Пишем в чаты ─────────────────────────────────────
            if plan["chats"] and isinstance(plan["chats"], tuple):
                chat_count = random.randint(*plan["chats"])
                for _ in range(chat_count):
                    actions += await _smart_chat_activity(client)
                    await asyncio.sleep(random.uniform(30, 90))

            # ── Обновляем аккаунт ─────────────────────────────────
            new_day = day + 1
            new_status = AccountStatus.active if new_day >= 5 else AccountStatus.warming

            await db.execute(
                update(TelegramAccount)
                .where(TelegramAccount.id == account_id)
                .values(
                    warmup_days=new_day,
                    status=new_status,
                    is_warmed=(new_day >= 5),
                    last_active=datetime.utcnow(),
                )
            )
            await db.commit()

            # WS событие
            from app.core.ws_manager import ws_manager
            await ws_manager.send_warmup_progress(account_id, acc.phone, new_day, actions)
            if new_status == AccountStatus.active and not acc.is_warmed:
                await ws_manager.send_alert("info", f"✅ Аккаунт {acc.phone} прогрет — готов к работе!")

            logger.success(f"Warmup {acc.phone}: day={new_day}, actions={actions}, status={new_status.value}")
            return {"actions": actions, "day": new_day, "status": new_status.value}

        except Exception as e:
            logger.error(f"Smart warmup error for {acc.phone}: {e}")
            return {"actions": 0, "day": day, "status": f"error: {str(e)[:50]}"}


async def _smart_read_channels(client, count: int) -> int:
    """Читаем каналы с реалистичными паузами — имитируем скролл."""
    actions = 0
    channels = random.sample(WARMUP_CHANNELS, min(count // 3 + 1, len(WARMUP_CHANNELS)))

    for ch in channels:
        try:
            limit = random.randint(5, 20)
            msg_count = 0
            async for msg in client.iter_messages(ch, limit=limit):
                msg_count += 1
                # Реалистичная задержка: как будто читаем
                read_time = len(msg.text or "") / 800  # ~800 символов в секунду
                read_time = max(0.5, min(read_time + random.uniform(-0.3, 0.5), 8))
                await asyncio.sleep(read_time)

            actions += msg_count
            # Пауза между каналами
            await asyncio.sleep(random.uniform(10, 40))
        except Exception as e:
            logger.debug(f"Read {ch} error: {e}")

    return actions


async def _smart_react(client, count: int) -> int:
    """Ставим реакции — только на свежие посты, не более 1 на канал."""
    from telethon.tl.functions.messages import SendReactionRequest
    from telethon.tl.types import ReactionEmoji

    REACTIONS = ['👍', '❤️', '🔥', '👏', '😮', '🤔', '💯']
    actions = 0
    channels = random.sample(WARMUP_CHANNELS, min(count, len(WARMUP_CHANNELS)))

    for ch in channels:
        try:
            messages = await client.get_messages(ch, limit=10)
            if not messages:
                continue
            # Выбираем пост не старше 24 часов
            recent = [m for m in messages if m.date and
                      (datetime.utcnow() - m.date.replace(tzinfo=None)) < timedelta(hours=24)]
            if not recent:
                continue

            msg = random.choice(recent)
            await client(SendReactionRequest(
                peer=ch,
                msg_id=msg.id,
                reaction=[ReactionEmoji(emoticon=random.choice(REACTIONS))],
            ))
            actions += 1
            await asyncio.sleep(random.uniform(5, 20))
        except Exception as e:
            logger.debug(f"React error {ch}: {e}")

    return actions


async def _smart_chat_activity(client) -> int:
    """Отправляем короткий естественный ответ в открытый чат."""
    OPEN_CHATS = ["chatme", "tgchat", "ru_python"]

    if not OPEN_CHATS:
        return 0

    chat = random.choice(OPEN_CHATS)
    try:
        # Сначала читаем последние сообщения для контекста
        messages = await client.get_messages(chat, limit=5)
        await asyncio.sleep(random.uniform(3, 8))

        # Иногда отвечаем на конкретное сообщение
        if messages and random.random() > 0.5:
            target = random.choice(messages)
            reply = random.choice(WARMUP_REPLIES)
            await client.send_message(chat, reply, reply_to=target.id)
        else:
            await client.send_message(chat, random.choice(WARMUP_REPLIES))

        return 1
    except Exception as e:
        logger.debug(f"Chat activity error: {e}")
        return 0


# ══════════════════════════════════════════════════════════
#  CELERY TASK REGISTRATION
# ══════════════════════════════════════════════════════════

def register_smart_warmup_task(celery_app):
    from celery.schedules import crontab

    @celery_app.task(name="app.workers.warmup_v2.run_smart_warmup_cycle")
    def run_smart_warmup_cycle():
        """Умный прогрев всех аккаунтов в статусе warming/offline."""
        import asyncio as aio

        async def _run():
            from app.core.database import AsyncSessionLocal
            from app.models.models import TelegramAccount, AccountStatus
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(TelegramAccount).where(
                        TelegramAccount.status.in_([
                            AccountStatus.warming,
                            AccountStatus.offline,
                        ]),
                        TelegramAccount.session_file.isnot(None),
                    )
                )
                accounts = result.scalars().all()

            logger.info(f"Smart warmup: {len(accounts)} accounts")
            for acc in accounts:
                res = await smart_warmup_account(acc.id)
                logger.info(f"Warmup {acc.phone}: {res}")
                # Большая рандомная пауза между аккаунтами
                await aio.sleep(random.uniform(60, 180))

        loop = aio.new_event_loop()
        aio.set_event_loop(loop)
        try:
            loop.run_until_complete(_run())
        finally:
            loop.close()

    return run_smart_warmup_cycle
