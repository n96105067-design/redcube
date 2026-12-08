import asyncio
import os
os.environ['TMPDIR'] = '/tmp'
import zipfile
import tempfile
from fastapi import APIRouter, HTTPException, BackgroundTasks, UploadFile, File, Body
from pydantic import BaseModel
from sqlalchemy import select, delete, update
from telethon import TelegramClient
from telethon.sessions import StringSession
from app.deps import DB, User
from app.models import Account, AccountStatus, Check, CheckStatus
from app.security import encrypt_session
from app.services.runner import run_single_account, process_queue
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
        {"id": a.id, "phone": a.phone, "status": a.status.value, "balance": a.balance, "is_premium": a.is_premium} 
        for a in accounts
    ]

@router.post("/set-collector/{account_id}")
async def set_collector(account_id: int, db: DB, _: User):
    # Сбрасываем старый статус кассира (если был)
    await db.execute(update(Account).where(Account.status == AccountStatus.COLLECTOR).values(status=AccountStatus.NEW))
    # Назначаем нового
    acc = await db.get(Account, account_id)
    if acc:
        acc.status = AccountStatus.COLLECTOR
        await db.commit()
    return {"ok": True}

@router.post("/reset-all")
async def reset_all_accounts(db: DB, _: User):
    await db.execute(update(Account).values(status=AccountStatus.NEW))
    await db.commit()
    return {"ok": True, "message": "Все статусы сброшены"}

@router.delete("/delete-all")
async def delete_all_accounts(db: DB, _: User):
    await db.execute(delete(Account))
    await db.commit()
    return {"ok": True, "message": "Все аккаунты удалены"}

@router.post("/run-all")
async def run_all_accounts(background_tasks: BackgroundTasks, db: DB, _: User, bot_name: str = Body("redcube", embed=True), is_premium: bool = Body(False, embed=True)):
    result = await db.execute(select(Account).where(
        Account.status.in_([AccountStatus.NEW, AccountStatus.ERROR]),
        Account.is_premium == is_premium
    ))
    accounts = result.scalars().all()
    
    if not accounts:
        return {"ok": False, "message": "Нет новых аккаунтов в этой категории"}

    accounts_data = [(acc.id, acc.session_enc) for acc in accounts]
    background_tasks.add_task(process_queue, accounts_data, bot_name)
    return {"ok": True, "message": f"Запущено {len(accounts)} шт на бота {bot_name}"}

@router.post("/collect")
async def collect_checks(background_tasks: BackgroundTasks, db: DB, _: User, payload: dict = Body(...)):
    from app.scenarios.collector import run_collector
    from app.services.tg_client import get_tg_client
    
    account_id = payload.get("account_id")
    checks_text = payload.get("checks_text", "")
    
    if not account_id or not checks_text:
        raise HTTPException(status_code=400, detail="Нет аккаунта или чеков")
        
    acc = await db.get(Account, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Аккаунт не найден")
        
    # Сохраняем чеки в файл, чтобы они не потерялись
    with open("checks.txt", "w", encoding="utf-8") as f:
        f.write(checks_text)
        
    try:
        client = get_tg_client(acc.session_enc)
        background_tasks.add_task(run_collector, acc.id, client, db, checks_text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка клиента: {e}")
    
    return {"ok": True, "message": f"Сборщик запущен. Чеки сохранены в файл."}

@router.post("/{account_id}/premium")
async def toggle_premium(account_id: int, db: DB, _: User):
    acc = await db.get(Account, account_id)
    if not acc: raise HTTPException(status_code=404)
    acc.is_premium = not acc.is_premium
    await db.commit()
    return {"ok": True}

@router.post("/{account_id}/run")
async def run_account(account_id: int, background_tasks: BackgroundTasks, db: DB, _: User, bot_name: str = Body("redcube", embed=True)):
    acc = await db.get(Account, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Аккаунт не найден")
    background_tasks.add_task(run_single_account, acc.id, acc.session_enc, bot_name)
    return {"ok": True, "message": f"Сценарий {bot_name} запущен"}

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
        text = content.decode('utf-8')
        lines = text.strip().split('\n')
        for line in lines:
            line = line.strip()
            if not line: continue
            try:
                if ':' not in line: continue
                phone, session_str = line.split(':', 1)
                phone = phone.strip()
                session_str = session_str.strip().replace(' ', '').replace('\n', '')
                
                existing = await db.execute(select(Account).where(Account.phone == phone))
                if existing.scalar_one_or_none(): continue 
                
                enc_session = encrypt_session(session_str)
                new_acc = Account(phone=phone, session_enc=enc_session, status=AccountStatus.NEW)
                db.add(new_acc)
                added += 1
            except Exception as e:
                print(f"Ошибка TXT: {e}", flush=True)
                errors += 1
                
    elif filename.endswith('.zip'):
        with tempfile.TemporaryDirectory() as tmpdir:
            zip_path = os.path.join(tmpdir, "upload.zip")
            with open(zip_path, "wb") as f:
                f.write(content)
            
            # Принудительная распаковка с обработкой ошибок
            try:
                with zipfile.ZipFile(zip_path, 'r') as z:
                    z.extractall(tmpdir)
                print(f"✅ Архив успешно распакован. Файлов внутри: {len(os.listdir(tmpdir))}", flush=True)
            except zipfile.BadZipFile as e:
                print(f"❌ ОШИБКА ZIP (BadZipFile): {e}", flush=True)
                print("Пробую найти файлы .session напрямую (без распаковки)...", flush=True)
                # Если это не ZIP, возможно, это сразу файл .session, переименованный в .zip
                # Пробуем обработать сам файл
                session_files = [zip_path]
            except Exception as e:
                print(f"❌ ОШИБКА ZIP (Другая): {e}", flush=True)
                raise HTTPException(status_code=400, detail=f"Ошибка ZIP: {e}")

            # Ищем файлы .session
            session_files = glob.glob(os.path.join(tmpdir, "**/*.session"), recursive=True)
            
            # Если в архиве не было .session, пробуем поискать внутри папки
            if not session_files:
                for root, dirs, files in os.walk(tmpdir):
                    for f in files:
                        if f.endswith('.session'):
                            session_files.append(os.path.join(root, f))
                            
            print(f"Найдено файлов .session: {len(session_files)}", flush=True)

            for file_path in session_files:
                try:
                    # Если это был просто файл .session (а не ZIP), 
                    # копируем его во временную папку с расширением .session
                    if file_path == zip_path:
                        real_path = os.path.join(tmpdir, "temp.session")
                        with open(real_path, "wb") as f_out:
                            f_out.write(content)
                    else:
                        real_path = file_path
                        
                    client_name = os.path.join("/tmp", os.path.basename(real_path)).replace('.session', '')
                    client = TelegramClient(client_name, s.tg_api_id, s.tg_api_hash, timeout=10)
                    await client.connect()
                    
                    if await client.is_user_authorized():
                        me = await client.get_me()
                        phone = f"+{me.phone}" if me.phone else "unknown"
                        session_str = StringSession.save(client.session)
                        existing = await db.execute(select(Account).where(Account.phone == phone))
                        if not existing.scalar_one_or_none():
                            enc_session = encrypt_session(session_str)
                            db.add(Account(phone=phone, session_enc=enc_session, status=AccountStatus.NEW))
                            added += 1
                            print(f"✅ Добавлен: {phone}", flush=True)
                        else:
                            print(f"⚠️ Уже есть: {phone}", flush=True)
                    else:
                        print(f"❌ Сессия мертва: {os.path.basename(real_path)}", flush=True)
                        errors += 1
                        
                    await client.disconnect()
                    await asyncio.sleep(1)
                except Exception as e: 
                    print(f"❌ Ошибка файла {os.path.basename(file_path)}: {e}", flush=True)
                    errors += 1
    else:
        raise HTTPException(status_code=400, detail="Только .txt или .zip")

    await db.commit()
    return {"ok": True, "added": added, "errors": errors}