"""
Автоматический прогрев аккаунтов.

Алгоритм прогрева:
  День 1-2: читаем публичные каналы (iter_messages), подписываемся
  День 3-4: ставим реакции, пишем в открытые чаты
  День 5-7: отправляем 1-2 ДМ в день, плавно наращиваем

Запускается как Celery Beat задача каждый час.
"""
import asyncio
import random
from datetime import datetime, timedelta
from loguru import logger
from app.core.config import settings

# Каналы для "чтения" при прогреве
WARMUP_CHANNELS = [
    "durov", "telegram", "tginfo",
    "cryptocurrency", "bitcoin",
    "breakingmash", "rbc_news",
]

# Открытые чаты для постинга
WARMUP_CHATS = [
    "chatme", "tgchat",
]

WARMUP_MESSAGES = [
    "Всем привет! Как дела?",
    "Интересная тема",
    "Согласен с этим",
    "Хороший контент",
    "Спасибо за информацию!",
    "Это очень полезно",
    "Отличный канал",
]


async def warmup_account(account_id: int) -> dict:
    """
    Выполнить шаг прогрева для одного аккаунта.
    Возвращает результат: {'actions': int, 'day': int}
    """
    from app.core.database import AsyncSessionLocal
    from app.models.models import TelegramAccount, AccountStatus
    from app.services.telegram_service import account_pool
    from sqlalchemy import update

    async with AsyncSessionLocal() as db:
        acc = await db.get(TelegramAccount, account_id)
        if not acc or acc.status == AccountStatus.banned:
            return {'actions': 0, 'day': 0}

        client = await account_pool.get_client(account_id)
        if not client:
            return {'actions': 0, 'day': 0}

        day = acc.warmup_days
        actions = 0

        try:
            if day < 2:
                # День 1-2: читаем каналы
                actions += await _read_channels(client)

            elif day < 4:
                # День 3-4: реакции + чтение
                actions += await _read_channels(client)
                actions += await _react_to_posts(client)

            else:
                # День 5+: лёгкая активность
                actions += await _read_channels(client)
                actions += await _react_to_posts(client)
                if random.random() > 0.7:  # 30% шанс написать в чат
                    actions += await _post_in_chat(client)

            # Обновляем данные аккаунта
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

            logger.info(f"Warmup acc {account_id}: day={new_day}, actions={actions}, status={new_status}")
            from app.core.ws_manager import ws_manager
            await ws_manager.send_warmup_progress(account_id, acc.phone, new_day, actions)
            if new_status == AccountStatus.active and not acc.is_warmed:
                await ws_manager.send_alert("info", f"✅ Аккаунт {acc.phone} прогрет и готов к работе!")
            return {'actions': actions, 'day': new_day}

        except Exception as e:
            logger.error(f"Warmup error for acc {account_id}: {e}")
            return {'actions': 0, 'day': day}


async def _read_channels(client) -> int:
    """Читаем несколько постов из каналов — имитируем живой аккаунт."""
    actions = 0
    channels = random.sample(WARMUP_CHANNELS, min(3, len(WARMUP_CHANNELS)))
    for ch in channels:
        try:
            count = 0
            async for _ in client.iter_messages(ch, limit=random.randint(5, 15)):
                count += 1
                await asyncio.sleep(random.uniform(1, 3))
            actions += count
            await asyncio.sleep(random.uniform(5, 15))
        except Exception as e:
            logger.debug(f"Read channel {ch} error: {e}")
    return actions


async def _react_to_posts(client) -> int:
    """Ставим реакции на посты."""
    actions = 0
    from telethon.tl.functions.messages import SendReactionRequest
    from telethon.tl.types import ReactionEmoji

    channels = random.sample(WARMUP_CHANNELS, min(2, len(WARMUP_CHANNELS)))
    reactions = ['👍', '❤️', '🔥', '👏', '😮']

    for ch in channels:
        try:
            messages = await client.get_messages(ch, limit=5)
            for msg in messages[:random.randint(1, 3)]:
                reaction = random.choice(reactions)
                await client(SendReactionRequest(
                    peer=ch,
                    msg_id=msg.id,
                    reaction=[ReactionEmoji(emoticon=reaction)],
                ))
                actions += 1
                await asyncio.sleep(random.uniform(3, 8))
        except Exception as e:
            logger.debug(f"React error on {ch}: {e}")

    return actions


async def _post_in_chat(client) -> int:
    """Отправляем сообщение в открытый чат."""
    from telethon.errors import ChatWriteForbiddenError, FloodWaitError

    if not WARMUP_CHATS:
        return 0

    chat = random.choice(WARMUP_CHATS)
    text = random.choice(WARMUP_MESSAGES)

    try:
        await client.send_message(chat, text)
        await asyncio.sleep(random.uniform(10, 30))
        return 1
    except (ChatWriteForbiddenError, FloodWaitError) as e:
        logger.debug(f"Chat post error: {e}")
        return 0
    except Exception as e:
        logger.debug(f"Chat post error: {e}")
        return 0


# ── Celery Task ───────────────────────────────────────────────

def register_warmup_task(celery_app):
    """Регистрирует задачу прогрева в Celery Beat."""

    @celery_app.task(name="app.workers.warmup.run_warmup_cycle")
    def run_warmup_cycle():
        """Прогреваем все аккаунты в статусе 'warming'."""
        import asyncio

        async def _run():
            from app.core.database import AsyncSessionLocal
            from app.models.models import TelegramAccount, AccountStatus
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(TelegramAccount).where(
                        TelegramAccount.status.in_([AccountStatus.warming, AccountStatus.offline]),
                        TelegramAccount.session_file.isnot(None),
                    )
                )
                accounts = result.scalars().all()

            logger.info(f"Warmup cycle: {len(accounts)} accounts to process")

            for acc in accounts:
                await warmup_account(acc.id)
                await asyncio.sleep(random.uniform(30, 90))  # пауза между аккаунтами

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(_run())
        finally:
            loop.close()

    return run_warmup_cycle
