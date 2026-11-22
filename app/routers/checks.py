from fastapi import APIRouter
from sqlalchemy import select
from app.deps import DB, User
from app.models import Check

router = APIRouter()

@router.get("")
async def list_checks(db: DB, _: User):
    result = await db.execute(select(Check).order_by(Check.id.desc()))
    checks = result.scalars().all()
    return [
        {"id": c.id, "account_id": c.account_id, "amount": c.amount_usd, "link": c.link, "status": c.status.value} 
        for c in checks
    ]