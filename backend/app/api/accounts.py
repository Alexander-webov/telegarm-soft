"""accounts.py"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
import shutil, os
from app.core.database import get_db
from app.models.models import TelegramAccount, AccountStatus
from app.core.config import settings

router = APIRouter()

class AccountCreate(BaseModel):
    phone: str
    proxy_id: Optional[int] = None
    daily_limit: int = 50
    delay_min: int = 20
    delay_max: int = 60

@router.get("/")
async def list_accounts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(TelegramAccount).order_by(TelegramAccount.id))
    accs = result.scalars().all()
    return [
        {
            "id": a.id, "phone": a.phone, "username": a.username,
            "status": a.status, "sent_today": a.sent_today,
            "daily_limit": a.daily_limit, "is_warmed": a.is_warmed,
            "proxy_id": a.proxy_id, "last_active": a.last_active,
        }
        for a in accs
    ]

@router.post("/")
async def create_account(data: AccountCreate, db: AsyncSession = Depends(get_db)):
    acc = TelegramAccount(**data.model_dump())
    db.add(acc)
    await db.commit()
    await db.refresh(acc)
    return {"id": acc.id, "phone": acc.phone}

@router.post("/{account_id}/upload-session")
async def upload_session(account_id: int, file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    """Загрузить .session файл для аккаунта."""
    acc = await db.get(TelegramAccount, account_id)
    if not acc:
        raise HTTPException(404, "Account not found")
    
    os.makedirs(settings.SESSIONS_DIR, exist_ok=True)
    filename = f"account_{account_id}.session"
    path = os.path.join(settings.SESSIONS_DIR, filename)
    
    with open(path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    
    acc.session_file = filename
    acc.status = AccountStatus.active
    await db.commit()
    return {"status": "uploaded", "session_file": filename}

@router.post("/{account_id}/connect")
async def connect_account(account_id: int):
    """Инициализировать клиент для аккаунта."""
    from app.services.telegram_service import account_pool
    await account_pool.get_client(account_id)
    return {"status": "connecting"}

@router.delete("/{account_id}")
async def delete_account(account_id: int, db: AsyncSession = Depends(get_db)):
    acc = await db.get(TelegramAccount, account_id)
    if not acc:
        raise HTTPException(404, "Not found")
    await db.delete(acc)
    await db.commit()
    return {"status": "deleted"}
