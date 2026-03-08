"""
Celery воркеры:
- run_campaign     — запуск рассылки
- parse_channel    — парсинг постов канала
- parse_members    — парсинг участников
- reset_daily_limits — сброс счётчиков в полночь
- check_proxies    — проверка прокси
"""
import asyncio
from datetime import datetime
from loguru import logger

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

# ─── Celery App ──────────────────────────────────────────────
celery_app = Celery(
    "tgarb",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Europe/Moscow",
    enable_utc=True,
    task_routes={
        "app.workers.tasks.run_campaign": {"queue": "mailing"},
        "app.workers.tasks.parse_channel": {"queue": "parsing"},
        "app.workers.tasks.parse_members": {"queue": "parsing"},
        "app.workers.tasks.reset_daily_limits": {"queue": "default"},
        "app.workers.tasks.check_proxies": {"queue": "default"},
    },
    beat_schedule={
        # Сброс счётчиков в полночь
        "reset-daily-limits": {
            "task": "app.workers.tasks.reset_daily_limits",
            "schedule": crontab(hour=0, minute=0),
        },
        # Проверка прокси каждые 30 минут
        "check-proxies": {
            "task": "app.workers.tasks.check_proxies",
            "schedule": crontab(minute="*/30"),
        },
        # Умный прогрев аккаунтов каждые 2 часа
        "smart-warmup-accounts": {
            "task": "app.workers.warmup_v2.run_smart_warmup_cycle",
            "schedule": crontab(minute=0, hour="*/2"),
        },
    },
)


def run_async(coro):
    """Запустить async функцию в синхронном контексте Celery."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ══════════════════════════════════════════════════════════
#  РАССЫЛКА
# ══════════════════════════════════════════════════════════

@celery_app.task(bind=True, max_retries=3)
def run_campaign(self, campaign_id: int):
    """Запустить рассылку кампании."""
    return run_async(_run_campaign_async(campaign_id))


async def _run_campaign_async(campaign_id: int):
    from app.core.database import AsyncSessionLocal
    from app.models.models import Campaign, CampaignStatus, ParsedUser, SentMessage, TelegramAccount, AccountStatus
    from app.services.telegram_service import sender, account_pool
    from sqlalchemy import select, update, or_
    import random

    logger.info(f"Starting campaign {campaign_id}")

    async with AsyncSessionLocal() as db:
        campaign = await db.get(Campaign, campaign_id)
        if not campaign:
            logger.error(f"Campaign {campaign_id} not found")
            return

        # Обновляем статус
        campaign.status = CampaignStatus.running
        campaign.started_at = datetime.utcnow()
        await db.commit()

        # Получаем список получателей
        if campaign.target_user_ids:
            result = await db.execute(
                select(ParsedUser)
                .where(ParsedUser.tg_id.in_(campaign.target_user_ids))
                .where(ParsedUser.is_active == True)
            )
        elif campaign.target_channels:
            result = await db.execute(
                select(ParsedUser)
                .where(ParsedUser.source_channel.in_(campaign.target_channels))
                .where(ParsedUser.is_active == True)
            )
        else:
            result = await db.execute(
                select(ParsedUser).where(ParsedUser.is_active == True)
            )

        users = result.scalars().all()
        if campaign.max_recipients:
            users = users[:campaign.max_recipients]

        logger.info(f"Campaign {campaign_id}: {len(users)} recipients")

        # Получаем аккаунты-отправители
        if campaign.sender_account_ids:
            acc_result = await db.execute(
                select(TelegramAccount)
                .where(
                    TelegramAccount.id.in_(campaign.sender_account_ids),
                    TelegramAccount.status == AccountStatus.active
                )
            )
        else:
            acc_result = await db.execute(
                select(TelegramAccount)
                .where(TelegramAccount.status == AccountStatus.active)
            )

        accounts = acc_result.scalars().all()
        if not accounts:
            logger.error("No active accounts available")
            campaign.status = CampaignStatus.failed
            await db.commit()
            return

        # Инициализируем клиенты
        for acc in accounts:
            await account_pool.get_client(acc.id)

        # Ротация аккаунтов
        acc_index = 0
        sent = 0
        failed = 0

        for user in users:
            if not user.tg_id:
                continue

            # Выбираем аккаунт с ротацией
            acc = accounts[acc_index % len(accounts)]
            acc_index += 1

            # Проверяем лимит аккаунта
            if acc.sent_today >= acc.daily_limit:
                logger.warning(f"Account {acc.phone} reached daily limit, rotating...")
                # Пропускаем перегруженные аккаунты
                available = [a for a in accounts if a.sent_today < a.daily_limit]
                if not available:
                    logger.error("All accounts reached daily limit")
                    break
                acc = available[0]

            result = await sender.send_message(
                account_id=acc.id,
                recipient_tg_id=user.tg_id,
                text=campaign.message_text,
                media_path=campaign.message_media,
            )

            # Записываем результат
            msg = SentMessage(
                campaign_id=campaign_id,
                account_id=acc.id,
                recipient_id=user.id,
                recipient_tg_id=user.tg_id,
                is_delivered=result['success'],
                error_text=result.get('error'),
                sent_at=datetime.utcnow(),
            )
            db.add(msg)

            if result['success']:
                sent += 1
                campaign.sent_count = sent
                campaign.delivered_count = sent
                acc.sent_today += 1
            else:
                failed += 1
                campaign.failed_count = failed
                if result['error'] in ('PrivacyRestricted',):
                    user.is_active = False  # помечаем недоступного

            # Коммитим каждые 50 сообщений
            if (sent + failed) % 50 == 0:
                await db.commit()
                logger.info(f"Campaign {campaign_id}: {sent} sent, {failed} failed")
                from app.core.ws_manager import ws_manager
                total_recipients = len(users)
                await ws_manager.send_campaign_progress(campaign_id, sent, total_recipients, failed)

            # Задержка между сообщениями
            import random as rnd
            delay = campaign.delay_between + rnd.uniform(-5, 15)
            await asyncio.sleep(max(delay, 5))

        # Завершаем кампанию
        campaign.status = CampaignStatus.done
        campaign.finished_at = datetime.utcnow()
        await db.commit()

        logger.success(f"Campaign {campaign_id} done: {sent} sent, {failed} failed")
        return {'sent': sent, 'failed': failed}


# ══════════════════════════════════════════════════════════
#  ПАРСИНГ
# ══════════════════════════════════════════════════════════

@celery_app.task(bind=True)
def parse_channel(self, channel_id: int, account_id: int, limit: int = 100):
    """Спарсить посты канала."""
    return run_async(_parse_channel_async(channel_id, account_id, limit))


async def _parse_channel_async(channel_id: int, account_id: int, limit: int):
    from app.core.database import AsyncSessionLocal
    from app.models.models import Channel, Post, ChannelKeyword
    from app.services.telegram_service import parser
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        channel = await db.get(Channel, channel_id)
        if not channel:
            return

        # Получаем ключевые слова
        kw_result = await db.execute(
            select(ChannelKeyword).where(
                (ChannelKeyword.channel_id == channel_id) |
                (ChannelKeyword.is_global == True)
            )
        )
        keywords = [kw.keyword for kw in kw_result.scalars().all()]

        posts = await parser.parse_posts(
            account_id=account_id,
            username=channel.username,
            limit=limit,
            keywords=keywords,
        )

        new_count = 0
        for post_data in posts:
            # Проверяем, не спаршен ли уже
            existing = await db.execute(
                select(Post).where(
                    Post.channel_id == channel_id,
                    Post.tg_message_id == post_data['tg_message_id']
                )
            )
            if existing.scalars().first():
                continue

            post = Post(channel_id=channel_id, **post_data)
            db.add(post)
            new_count += 1

            # Обновляем счётчики ключевых слов
            for kw in keywords:
                if kw in (post_data.get('matched_keywords') or []):
                    kw_obj = await db.execute(
                        select(ChannelKeyword).where(
                            ChannelKeyword.keyword == kw,
                            (ChannelKeyword.channel_id == channel_id) |
                            (ChannelKeyword.is_global == True)
                        )
                    )
                    for k in kw_obj.scalars().all():
                        k.hit_count += 1

        channel.last_parsed = datetime.utcnow()
        await db.commit()

        logger.success(f"Parsed {new_count} new posts from {channel.username}")
        return {'new_posts': new_count}


@celery_app.task(bind=True)
def parse_members(self, channel_username: str, account_id: int, limit: int = 5000):
    """Спарсить участников канала/группы."""
    return run_async(_parse_members_async(channel_username, account_id, limit))


async def _parse_members_async(channel_username: str, account_id: int, limit: int):
    from app.core.database import AsyncSessionLocal
    from app.models.models import ParsedUser
    from app.services.telegram_service import parser
    from sqlalchemy import select

    members = await parser.parse_members(
        account_id=account_id,
        username=channel_username,
        limit=limit,
    )

    async with AsyncSessionLocal() as db:
        new_count = 0
        for m in members:
            if not m.get('tg_id'):
                continue

            existing = await db.execute(
                select(ParsedUser).where(ParsedUser.tg_id == m['tg_id'])
            )
            if existing.scalars().first():
                continue

            user = ParsedUser(**m)
            db.add(user)
            new_count += 1

            if new_count % 500 == 0:
                await db.commit()

        await db.commit()
        logger.success(f"Saved {new_count} new users from {channel_username}")
        return {'new_users': new_count}


# ══════════════════════════════════════════════════════════
#  СЛУЖЕБНЫЕ ЗАДАЧИ
# ══════════════════════════════════════════════════════════

@celery_app.task
def reset_daily_limits():
    """Сброс счётчиков sent_today в полночь."""
    return run_async(_reset_limits_async())


async def _reset_limits_async():
    from app.core.database import AsyncSessionLocal
    from app.models.models import TelegramAccount
    from sqlalchemy import update

    async with AsyncSessionLocal() as db:
        await db.execute(
            update(TelegramAccount).values(sent_today=0)
        )
        await db.commit()
    logger.info("Daily limits reset ✓")


@celery_app.task
def check_proxies():
    """Проверить доступность всех прокси."""
    return run_async(_check_proxies_async())


async def _check_proxies_async():
    from app.core.database import AsyncSessionLocal
    from app.models.models import Proxy
    from sqlalchemy import select
    import aiohttp
    import time

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Proxy))
        proxies = result.scalars().all()

        for proxy in proxies:
            try:
                start = time.time()
                connector = __import__('aiohttp_socks').ProxyConnector.from_url(proxy.url)
                async with aiohttp.ClientSession(connector=connector) as session:
                    async with session.get('https://api.telegram.org', timeout=aiohttp.ClientTimeout(total=10)) as resp:
                        ping = int((time.time() - start) * 1000)
                        proxy.ping_ms = ping
                        proxy.is_active = resp.status == 200
            except Exception:
                proxy.is_active = False
                proxy.ping_ms = None

            proxy.last_checked = datetime.utcnow()

        await db.commit()
    logger.info(f"Checked {len(proxies)} proxies")
