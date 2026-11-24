import asyncio
import os
import zipfile
import tempfile
from fastapi import APIRouter, HTTPException, BackgroundTasks, UploadFile, File
from pydantic import BaseModel
from sqlalchemy import select, delete
from telethon import TelegramClient
from telethon.sessions import StringSession
from app.deps import DB, User
from app.models import Account, AccountStatus
from app.security import encrypt_session
from app.services.runner import run_scenario
from app.config import get_settings

router = APIRouter()

class AccountIn(BaseModel):
    phone: str
    session_string: str

@router.get("")
async def list_accounts(db: DB, _: User):
    result = await db.execute(select(Account).order_by(Account.id.desc()))
    accounts = result.scalars().all()
    return [
        {"id": a.id, "phone": a.phone, "status": a.status.value, "balance": a.balance, "created_at": str(a.created_at)} 
        for a in accounts
    ]

@router.post("")
async def add_account(payload: AccountIn, db: DB, _: User):
    existing = await db.execute(select(Account).where(Account.phone == payload.phone))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Аккаунт уже существует")
    
    enc_session = encrypt_session(payload.session_string)
    new_acc = Account(
        phone=payload.phone, 
        session_enc=enc_session, 
        status=AccountStatus.NEW
    )
    db.add(new_acc)
    await db.commit()
    return {"ok": True, "message": "Аккаунт добавлен"}

@router.post("/{account_id}/run")
async def run_account(account_id: int, background_tasks: BackgroundTasks, db: DB, _: User):
    result = await db.execute(select(Account).where(Account.id == account_id))
    acc = result.scalar_one_or_none()
    
    if not acc:
        raise HTTPException(status_code=404, detail="Аккаунт не найден")
        
    background_tasks.add_task(run_scenario, acc.id, acc.session_enc)
    return {"ok": True, "message": "Сценарий запущен в фоне"}

@router.post("/run-all")
async def run_all_accounts(background_tasks: BackgroundTasks, db: DB, _: User):
    from app.services.runner import process_queue
    result = await db.execute(select(Account).where(Account.status.in_([AccountStatus.NEW, AccountStatus.ERROR])))
    accounts = result.scalars().all()
    
    if not accounts:
        return {"ok": False, "message": "Нет новых или упавших аккаунтов"}

    accounts_data = [(acc.id, acc.session_enc) for acc in accounts]
    background_tasks.add_task(process_queue, accounts_data)
    return {"ok": True, "message": f"Запущено в очередь: {len(accounts)} аккаунтов"}

@router.delete("/{account_id}")
async def delete_account(account_id: int, db: DB, _: User):
    await db.execute(delete(Account).where(Account.id == account_id))
    await db.commit()
    return {"ok": True, "message": "Аккаунт удален"}

@router.post("/import")
async def import_accounts(db: DB, _: User, file: UploadFile = File(...)):
    filename = (file.filename or "").lower()
    content = await file.read()
    
    added = 0
    errors = 0
    s = get_settings()
    
    if filename.endswith('.txt'):
        # Логика для TXT
        text = content.decode('utf-8')
        lines = text.strip().split('\n')
        for line in lines:
            line = line.strip()
            if not line: continue
            try:
                if ':' not in line:
                    errors += 1
                    continue
                phone, session_str = line.split(':', 1)
                phone = phone.strip()
                session_str = session_str.strip()
                
                existing = await db.execute(select(Account).where(Account.phone == phone))
                if existing.scalar_one_or_none(): continue 
                
                enc_session = encrypt_session(session_str)
                new_acc = Account(phone=phone, session_enc=enc_session, status=AccountStatus.NEW)
                db.add(new_acc)
                added += 1
            except Exception:
                errors += 1
                
    elif filename.endswith('.zip'):
        # Логика для ZIP с .session файлами
        with tempfile.TemporaryDirectory() as tmpdir:
            zip_path = os.path.join(tmpdir, "upload.zip")
            with open(zip_path, "wb") as f:
                f.write(content)
                
            try:
                with zipfile.ZipFile(zip_path, 'r') as z:
                    z.extractall(tmpdir)
            except Exception:
                raise HTTPException(status_code=400, detail="Битый ZIP архив")
                
            session_files = []
            for root, dirs, files in os.walk(tmpdir):
                for f in files:
                    if f.endswith('.session'):
                        session_files.append(os.path.join(root, f))
                        
            for session_path in session_files:
                try:
                    client_name = session_path.replace('.session', '')
                    client = TelegramClient(client_name, s.tg_api_id, s.tg_api_hash, timeout=10)
                    await client.connect()
                    
                    if not await client.is_user_authorized():
                        errors += 1
                        await client.disconnect()
                        continue
                        
                    me = await client.get_me()
                    phone = f"+{me.phone}" if me.phone else "unknown"
                    session_str = StringSession.save(client.session)
                    
                    existing = await db.execute(select(Account).where(Account.phone == phone))
                    if not existing.scalar_one_or_none():
                        enc_session = encrypt_session(session_str)
                        new_acc = Account(phone=phone, session_enc=enc_session, status=AccountStatus.NEW)
                        db.add(new_acc)
                        added += 1
                        
                    await client.disconnect()
                    await asyncio.sleep(1) # Пауза чтобы не спамить Telegram
                except Exception as e:
                    errors += 1
                    print(f"Ошибка ZIP: {e}")
                    
    else:
        raise HTTPException(status_code=400, detail="Неподдерживаемый формат. Только .txt или .zip")

    await db.commit()
    return {"ok": True, "added": added, "errors": errors}