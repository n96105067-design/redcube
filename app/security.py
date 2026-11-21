from datetime import datetime, timedelta, timezone
from typing import Any
from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt
import bcrypt
from app.config import get_settings

ALGORITHM = "HS256"
ACCESS_TOKEN_TTL = timedelta(hours=12)

def hash_password(raw: str) -> str:
    return bcrypt.hashpw(raw.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(raw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(raw.encode('utf-8'), hashed.encode('utf-8'))
    except Exception:
        return False

def create_access_token(subject: str, extra: dict[str, Any] | None = None) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int((now + ACCESS_TOKEN_TTL).timestamp()),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, s.app_secret_key, algorithm=ALGORITHM)

def decode_access_token(token: str) -> dict[str, Any] | None:
    s = get_settings()
    try:
        return jwt.decode(token, s.app_secret_key, algorithms=[ALGORITHM])
    except JWTError:
        return None

def _fernet() -> Fernet:
    s = get_settings()
    if not s.session_enc_key:
        raise RuntimeError("SESSION_ENC_KEY is not set")
    return Fernet(s.session_enc_key.encode())

def encrypt_session(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()

def decrypt_session(cipher: str) -> str:
    try:
        return _fernet().decrypt(cipher.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("session cipher is invalid") from exc