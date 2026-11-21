from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel
from app.config import get_settings
from app.deps import DB
from app.models import LogEntry, LogLevel
from app.security import create_access_token, verify_password

router = APIRouter()

class LoginIn(BaseModel):
    username: str
    password: str

@router.post("/login")
async def login(payload: LoginIn, db: DB, response: Response):
    s = get_settings()
    if payload.username != s.app_admin_user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad credentials")
    if not verify_password(payload.password, s.app_admin_hash):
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

@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("rc_token", path="/")
    return {"ok": True}