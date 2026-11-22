from fastapi import APIRouter
from sqlalchemy import select, func
from app.deps import DB, User
from app.models import Account, Check

router = APIRouter()

@router.get("")
async def get_dashboard(db: DB, _: User):
    total_accs = await db.scalar(select(func.count(Account.id)))
    checked_accs = await db.scalar(select(func.count(Account.id)).where(Account.status == "checked"))
    error_accs = await db.scalar(select(func.count(Account.id)).where(Account.status == "error"))
    total_checks = await db.scalar(select(func.count(Check.id)))
    
    return {
        "total_accounts": total_accs or 0,
        "processed": checked_accs or 0,
        "ok": checked_accs or 0,
        "error": error_accs or 0,
        "checks": total_checks or 0
    }