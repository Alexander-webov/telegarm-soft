"""
Менеджер Telegram аккаунтов через Telethon.
Управляет пулом сессий, прокси, лимитами.
"""
import asyncio
import os
import random
from pathlib import Path
from typing import Optional
from loguru import logger

from telethon import TelegramClient
from telethon.errors import (
    FloodWaitError, UserPrivacyRestrictedError, PeerFloodError,
    ChatWriteForbiddenError, UserBannedInChannelError, SessionExpiredError
)
from telethon.tl.types import InputPeerUser

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.models import TelegramAccount, AccountStatus
from sqlalchemy import select, update


class AccountPool:
    """Пул активных Telethon-клиентов."""

    def __init__(self):
        self._clients: dict[int, TelegramClient] = {}  # account_id -> client
        self._locks: dict[int, asyncio.Lock] = {}
        self._sessions_dir = Path(settings.SESSIONS_DIR)
        self._sessions_dir.mkdir(exist_ok=True)

    async def get_client(self, account_id: int) -> Optional[TelegramClient]:
        """Получить или создать клиент для аккаунта."""
        if account_id not in self._clients:
            await self._init_client(account_id)
        return self._clients.get(account_id)

    async def _init_client(self, account_id: int):
        async with AsyncSessionLocal() as db:
            acc = await db.get(TelegramAccount, account_id)
            if not acc or not acc.session_file:
                return

            session_path = self._sessions_dir / acc.session_file
            if not session_path.exists():
                logger.warning(f"Session file not found: {session_path}")
                return

            # Настройка прокси
            proxy = None
            if acc.proxy:
                proxy = {
                    'proxy_type': acc.proxy.proxy_type,
                    'addr': acc.proxy.host,
                    'port': acc.proxy.port,
                    'username': acc.proxy.username,
                    'password': acc.proxy.password,
                    'rdns': True
                }

            client = TelegramClient(
                str(session_path),
                settings.TG_API_ID,
                settings.TG_API_HASH,
                proxy=proxy,
                device_model="Samsung Galaxy S23",
                system_version="Android 13",
                app_version="10.3.2",
                lang_code="ru",
            )

            try:
                await client.connect()
                if await client.is_user_authorized():
                    self._clients[account_id] = client
                    self._locks[account_id] = asyncio.Lock()
                    logger.info(f"Account {acc.phone} connected ✓")
                else:
                    logger.warning(f"Account {acc.phone} not authorized")
                    await self._update_status(account_id, AccountStatus.offline)
            except Exception as e:
                logger.error(f"Failed to connect {acc.phone}: {e}")
                await self._update_status(account_id, AccountStatus.offline)

    async def _update_status(self, account_id: int, status: AccountStatus):
        async with AsyncSessionLocal() as db:
            await db.execute(
                update(TelegramAccount)
                .where(TelegramAccount.id == account_id)
                .values(status=status)
            )
            await db.commit()

    async def disconnect_all(self):
        for client in self._clients.values():
            await client.disconnect()
        self._clients.clear()


# Глобальный пул
account_pool = AccountPool()


class TelegramSender:
    """Отправка сообщений через пул аккаунтов."""

    def __init__(self, pool: AccountPool):
        self.pool = pool

    async def send_message(
        self,
        account_id: int,
        recipient_tg_id: int,
        text: str,
        media_path: Optional[str] = None,
    ) -> dict:
        """
        Отправить сообщение одному пользователю.
        Возвращает: {'success': bool, 'error': str|None}
        """
        client = await self.pool.get_client(account_id)
        if not client:
            return {'success': False, 'error': 'Client not available'}

        lock = self.pool._locks.get(account_id)
        if lock is None:
            return {'success': False, 'error': 'No lock found'}

        async with lock:
            try:
                entity = await client.get_input_entity(recipient_tg_id)

                if media_path and os.path.exists(media_path):
                    await client.send_file(entity, media_path, caption=text)
                else:
                    await client.send_message(entity, text)

                # Рандомная задержка антибан
                delay = random.uniform(20, 60)
                await asyncio.sleep(delay)

                return {'success': True, 'error': None}

            except FloodWaitError as e:
                logger.warning(f"FloodWait {e.seconds}s on account {account_id}")
                await asyncio.sleep(e.seconds)
                await self.pool._update_status(account_id, AccountStatus.limited)
                return {'success': False, 'error': f'FloodWait {e.seconds}s'}

            except PeerFloodError:
                logger.error(f"PeerFlood on account {account_id} — слишком много запросов")
                await self.pool._update_status(account_id, AccountStatus.limited)
                return {'success': False, 'error': 'PeerFlood'}

            except UserPrivacyRestrictedError:
                return {'success': False, 'error': 'PrivacyRestricted'}

            except (SessionExpiredError, ValueError) as e:
                await self.pool._update_status(account_id, AccountStatus.banned)
                return {'success': False, 'error': str(e)}

            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                return {'success': False, 'error': str(e)}

    async def get_available_account(self, db) -> Optional[TelegramAccount]:
        """Получить активный аккаунт, не превысивший дневной лимит."""
        result = await db.execute(
            select(TelegramAccount)
            .where(
                TelegramAccount.status == AccountStatus.active,
                TelegramAccount.sent_today < TelegramAccount.daily_limit
            )
            .order_by(TelegramAccount.sent_today)
        )
        return result.scalars().first()


class ChannelParser:
    """Парсинг каналов и участников через Telethon."""

    def __init__(self, pool: AccountPool):
        self.pool = pool

    async def parse_channel_info(self, account_id: int, username: str) -> dict:
        """Получить информацию о канале."""
        client = await self.pool.get_client(account_id)
        if not client:
            return {}

        try:
            entity = await client.get_entity(username)
            full = await client(
                __import__('telethon').tl.functions.channels.GetFullChannelRequest(entity)
            )
            return {
                'tg_id': entity.id,
                'title': entity.title,
                'username': entity.username,
                'subscribers': full.full_chat.participants_count,
                'description': full.full_chat.about,
            }
        except Exception as e:
            logger.error(f"Error parsing channel {username}: {e}")
            return {}

    async def parse_posts(
        self,
        account_id: int,
        username: str,
        limit: int = 100,
        keywords: list[str] | None = None
    ) -> list[dict]:
        """Спарсить последние посты канала."""
        client = await self.pool.get_client(account_id)
        if not client:
            return []

        posts = []
        try:
            async for message in client.iter_messages(username, limit=limit):
                if not message.text and not message.media:
                    continue

                matched = []
                if keywords and message.text:
                    matched = [k for k in keywords if k.lower() in message.text.lower()]

                post = {
                    'tg_message_id': message.id,
                    'text': message.text or '',
                    'views': getattr(message, 'views', 0),
                    'forwards': getattr(message, 'forwards', 0),
                    'has_media': message.media is not None,
                    'is_ad': bool(message.via_bot_id) or 'реклама' in (message.text or '').lower(),
                    'matched_keywords': matched,
                    'posted_at': message.date,
                }
                posts.append(post)

                await asyncio.sleep(0.1)  # не спамим API

        except FloodWaitError as e:
            logger.warning(f"FloodWait {e.seconds}s while parsing {username}")
            await asyncio.sleep(e.seconds)
        except Exception as e:
            logger.error(f"Error parsing posts {username}: {e}")

        return posts

    async def parse_members(
        self,
        account_id: int,
        username: str,
        limit: int = 5000,
    ) -> list[dict]:
        """Спарсить участников группы/канала."""
        client = await self.pool.get_client(account_id)
        if not client:
            return []

        members = []
        try:
            async for user in client.iter_participants(username, limit=limit):
                if user.bot:
                    continue
                members.append({
                    'tg_id': user.id,
                    'username': user.username,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'is_bot': user.bot,
                    'source_channel': username,
                })
                if len(members) % 500 == 0:
                    logger.info(f"Parsed {len(members)} members from {username}")
                    await asyncio.sleep(1)

        except Exception as e:
            logger.error(f"Error parsing members {username}: {e}")

        return members


# Синглтоны
sender = TelegramSender(account_pool)
parser = ChannelParser(account_pool)
