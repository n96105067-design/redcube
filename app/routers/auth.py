from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel
from app.deps import DB
from app.models import LogEntry, LogLevel
from app.security import create_access_token

router = APIRouter()

class LoginIn(BaseModel):
    username: str
    password: str

@router.post("/login")
async def login(payload: LoginIn, db: DB, response: Response):
    # Железобетонный пароль
    if payload.username == "admin" and payload.password == "admin":
        token = create_access_token(subject=payload.username)
        response.set_cookie(
            "rc_token", token,
            httponly=True, samesite="lax", max_age=12 * 3600, path="/"
        )
        return {"ok": True}
        
    raise HTTPException(status_code=401, detail="Неверный логин или пароль")