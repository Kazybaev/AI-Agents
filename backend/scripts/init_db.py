"""
Скрипт для инициализации БД.
Создает все таблицы в PostgreSQL.
"""

from __future__ import annotations

import sys
import os
import asyncio
import logging

# Добавляем backend в путь для корректного импорта
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Загружаем переменные окружения из .env
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv не обязателен, можно использовать системные переменные

from sqlalchemy import text
from app.db.models import Base
from app.db.session import engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def init_db():
    """Создать все таблицы в БД."""
    try:
        logger.info("Подключаемся к базе данных...")
        async with engine.begin() as conn:
            logger.info("Создаём таблицы...")
            await conn.run_sync(Base.metadata.create_all)
            logger.info("Таблицы успешно созданы")

            # Проверяем, что таблицы созданы
            result = await conn.execute(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
            )
            tables = [row[0] for row in result]
            logger.info(f"Созданные таблицы: {', '.join(tables)}")

    except Exception as e:
        logger.error(f"Ошибка при инициализации БД: {e}")
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(init_db())
