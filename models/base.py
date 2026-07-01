"""AsyncEngine + AsyncSession 工厂"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from typing import AsyncGenerator

from config import settings


class Base(DeclarativeBase):
    pass


DATABASE_URL = settings.DATABASE_URL or "postgresql+asyncpg://kefu2:kefu2_secret_2024@localhost:5432/kefu2"

async_engine = create_async_engine(
    DATABASE_URL,
    echo=settings.DEBUG,
    pool_size=20,
    max_overflow=40,
    pool_pre_ping=True,
    pool_recycle=3600,
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI Depends 异步生成器"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
