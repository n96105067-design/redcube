from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from app.config import get_settings

class Base(DeclarativeBase):
    pass

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None

def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        s = get_settings()
        kw: dict = {"echo": False, "future": True}
        if s.database_url.startswith("sqlite"):
            kw["connect_args"] = {"check_same_thread": False}
        _engine = create_async_engine(s.database_url, **kw)
    return _engine

def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        s = get_settings()
        
        url = s.database_url
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
            
        kw: dict = {"echo": False, "future": True}
        if url.startswith("sqlite"):
            kw["connect_args"] = {"check_same_thread": False}
            
        _engine = create_async_engine(url, **kw)
    return _engine