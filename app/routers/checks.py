from fastapi import APIRouter
from app.deps import DB, User

router = APIRouter()

@router.get("")
async def list_checks(db: DB, _: User):
    return {"status": "checks_ready", "items": []}