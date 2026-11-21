from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from app.deps import DB, User
from app.models import Account, AccountStatus
from app.security import encrypt_session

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
        raise HTTPException(status_code=400, detail="Аккаунт с таким номером уже существует")
    
    # Шифруем строку сессии перед сохранением
    enc_session = encrypt_session(payload.session_string)
    new_acc = Account(
        phone=payload.phone, 
        session_enc=enc_session, 
        status=AccountStatus.NEW
    )
    db.add(new_acc)
    await db.commit()
    return {"ok": True, "message": "Аккаунт добавлен"}