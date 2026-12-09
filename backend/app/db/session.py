import ssl
from typing import AsyncGenerator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    pass


async_url, need_ssl = settings.async_database_url_and_ssl
engine_kwargs: dict = {"echo": False, "future": True}

if settings.is_postgres:
    engine_kwargs["pool_size"] = 10
    engine_kwargs["max_overflow"] = 20
    engine_kwargs["pool_recycle"] = 60
    engine_kwargs["pool_pre_ping"] = False
    connect_args: dict = {"statement_cache_size": 0}
    if need_ssl:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        connect_args["ssl"] = ctx
    engine_kwargs["connect_args"] = connect_args
else:
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_async_engine(async_url, **engine_kwargs)

def _attach_sqlite_pragmas(target_engine) -> None:
    @event.listens_for(target_engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA busy_timeout=10000")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


if not settings.is_postgres:
    _attach_sqlite_pragmas(engine)


AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


def activate_sqlite_fallback() -> str:
    """
    Chuyển nóng toàn bộ Engine + AsyncSessionLocal sang SQLite nội bộ nếu DATABASE_URL PostgreSQL
    trên Cloud bị sai mật khẩu hoặc chưa thay [YOUR-DATABASE-PASSWORD], đảm bảo phần mềm luôn chạy 100%.
    """
    global engine
    import tempfile
    from pathlib import Path

    fallback_file = (Path(tempfile.gettempdir()) / "mda_cloud_fallback.db").resolve()
    fallback_url = f"sqlite+aiosqlite:///{fallback_file.as_posix()}"
    settings.DATABASE_URL = fallback_url

    new_engine = create_async_engine(
        fallback_url,
        echo=False,
        future=True,
        connect_args={"check_same_thread": False},
    )
    _attach_sqlite_pragmas(new_engine)
    engine = new_engine
    AsyncSessionLocal.configure(bind=new_engine)
    return fallback_url


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
