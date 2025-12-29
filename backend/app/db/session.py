from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from app.config import settings


# PostgreSQL async engine
engine = create_async_engine(
    settings.database_url_async,
    echo=False,
)

# Async session maker
AsyncSessionMaker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db_session() -> AsyncSession:
    """Dependency for FastAPI to get database session."""
    async with AsyncSessionMaker() as session:
        yield session


async def get_redis_client() -> Redis:
    return Redis.from_url(
        settings.redis_url,
        decode_responses=True,
    )

