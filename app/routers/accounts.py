from fastapi import APIRouter
from app.deps import DB, User

router = APIRouter()

@router.get("")
async def list_accounts(db: DB, _: User):
    return {"status": "accounts_ready", "items": []}

@router.post("")
async def add_account(db: DB, _: User):
    return {"status": "added"}

@router.delete("/{account_id}")
async def delete_account(account_id: int, db: DB, _: User):
    return {"status": "deleted", "id": account_id}