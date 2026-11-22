import asyncio
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy import select
from app.deps import DB, User
from app.models import Account, AccountStatus
from app.security import encrypt_session
from app.services.runner import run_scenario

router = APIRouter()

class AccountIn(BaseModel):
    phone: str
    session_string: str

@router.get("")
async def list_accounts(db: DB, _: User):
    result = await db.execute(select(Account).order_by(Account.id.desc()))
    accounts = result.scalars().all()
    return [
        {"id": a.id, "phone": a.phone, "status": a.status.value, "created_at": str(a.created_at)} 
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

# НОВЫЙ РОУТ ДЛЯ ЗАПУСКА
@router.post("/{account_id}/run")
async def run_account(account_id: int, background_tasks: BackgroundTasks, db: DB, _: User):
    result = await db.execute(select(Account).where(Account.id == account_id))
    acc = result.scalar_one_or_none()
    
    if not acc:
        raise HTTPException(status_code=404, detail="Аккаунт не найден")
        
    # Запускаем в фоне, чтобы не вешать браузер
    background_tasks.add_task(run_scenario, acc.id, acc.session_enc)
    
    return {"ok": True, "message": "Сценарий запущен в фоне"}
    
@router.post("/run-all")
async def run_all_accounts(background_tasks: BackgroundTasks, db: DB, _: User):
    result = await db.execute(select(Account).where(Account.status.in_([AccountStatus.NEW, AccountStatus.ERROR])))
    accounts = result.scalars().all()
    
    if not accounts:
        return {"ok": False, "message": "Нет новых или упавших аккаунтов"}

    for acc in accounts:
        # Ставим в очередь только новые и упавшие
        background_tasks.add_task(run_scenario, acc.id, acc.session_enc)
        # Небольшая пауза между запусками, чтобы не забанили
        await asyncio.sleep(2)
        
    return {"ok": True, "message": f"Запущено аккаунтов: {len(accounts)}"}
@router.delete("/{account_id}")
async def delete_account(account_id: int, db: DB, _: User):
    from app.models import Account
    from sqlalchemy import delete
    
    await db.execute(delete(Account).where(Account.id == account_id))
    await db.commit()
    return {"ok": True, "message": "Аккаунт удален"}