from fastapi import APIRouter
from app.deps import DB, User

router = APIRouter()

@router.get("")
async def get_dashboard(db: DB, _: User):
    return {"status": "dashboard_ready", "accounts": 0, "checks": 0}