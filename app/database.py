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

def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False, class_=AsyncSession)
    return _session_factory

async def get_db() -> AsyncSession:
    async with get_session_factory()() as session:
        yield session

async def init_db() -> None:
    from app import models
    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)