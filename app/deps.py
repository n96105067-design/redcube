from typing import Annotated
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

async def current_user(request: Request, token: Annotated[str | None, Depends(oauth2_scheme)]) -> str:
    raw = token or request.cookies.get("rc_token")
    if not raw:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "no token")
    data = decode_access_token(raw)
    if not data or not data.get("sub"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")
    return str(data["sub"])

DB = Annotated[AsyncSession, Depends(get_db)]
User = Annotated[str, Depends(current_user)]