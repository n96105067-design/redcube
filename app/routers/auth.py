from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel
from app.config import get_settings
from app.deps import DB
from app.models import LogEntry, LogLevel
from app.security import create_access_token

router = APIRouter()

class LoginIn(BaseModel):
    username: str
    password: str

@router.post("/login")
async def login(payload: LoginIn, db: DB, response: Response):
    s = get_settings()
    # ВРЕМЕННАЯ ПРОВЕРКА (в обход бага passlib)
    if payload.username != "admin" or payload.password != "secret":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad credentials")
    
    token = create_access_token(subject=payload.username, extra={"role": "admin"})
    response.set_cookie(
        "rc_token", token,
        httponly=True, samesite="lax", secure=s.app_env == "production",
        max_age=12 * 3600, path="/"
    )
    db.add(LogEntry(level=LogLevel.INFO, source="auth", message="admin login"))
    await db.commit()
    return {"ok": True, "token": token}