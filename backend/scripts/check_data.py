"""
Скрипт для проверки собранных данных (ЭТАП 2).

Проверяет:
- Количество сообщений в БД
- Разные chat_id
- Корректность sender_type

Запуск:
    cd backend
    python scripts/check_data.py
    или
    python -m scripts.check_data
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

# Добавляем путь к backend в sys.path для корректного импорта
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from sqlalchemy import func, select

from app.db.models import Message
from app.db.session import AsyncSessionMaker

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def check_data():
    """
    Проверить собранные данные.

    ЭТАП 2: Проверка результата
    """
    async with AsyncSessionMaker() as session:
        try:
            # 1. Проверка общего количества сообщений
            result = await session.execute(select(func.count(Message.id)))
            total_count = result.scalar()
            logger.info(f"\n=== ПРОВЕРКА ДАННЫХ ===")
            logger.info(f"Всего сообщений в БД: {total_count}")

            if total_count == 0:
                logger.warning("⚠️  В БД нет сообщений! Запустите collector сначала.")
                return

            if total_count < 100:
                logger.warning(f"⚠️  Мало сообщений ({total_count}). Ожидаются тысячи.")

            # 2. Проверка разных chat_id
            result = await session.execute(
                select(Message.chat_id, func.count(Message.id).label("count"))
                .group_by(Message.chat_id)
                .order_by(func.count(Message.id).desc())
            )
            chat_stats = result.all()

            logger.info(f"\nКоличество уникальных чатов: {len(chat_stats)}")
            logger.info("\nТоп-10 чатов по количеству сообщений:")
            for chat_id, count in chat_stats[:10]:
                logger.info(f"  Chat ID {chat_id}: {count} сообщений")

            if len(chat_stats) < 2:
                logger.warning("⚠️  Мало разных чатов. Ожидается несколько диалогов.")

            # 3. Проверка корректности sender_type
            result = await session.execute(
                select(Message.sender_type, func.count(Message.id).label("count"))
                .group_by(Message.sender_type)
            )
            sender_stats = result.all()

            logger.info("\nРаспределение по sender_type:")
            for sender_type, count in sender_stats:
                logger.info(f"  {sender_type}: {count} сообщений")

            # Проверяем, что есть оба типа
            sender_types = {st[0] for st in sender_stats}
            if "owner" not in sender_types:
                logger.warning("⚠️  Нет сообщений с sender_type='owner'")
            if "contact" not in sender_types:
                logger.warning("⚠️  Нет сообщений с sender_type='contact'")

            # 4. Примеры сообщений
            result = await session.execute(
                select(Message)
                .order_by(Message.timestamp.desc())
                .limit(5)
            )
            recent_messages = result.scalars().all()

            logger.info("\nПоследние 5 сообщений:")
            for msg in recent_messages:
                preview = msg.message_text[:50] + "..." if len(msg.message_text) > 50 else msg.message_text
                logger.info(
                    f"  [{msg.timestamp}] {msg.sender_type} ({msg.sender_name}): {preview}"
                )

            logger.info("\n✅ Проверка завершена")

        except Exception as e:
            logger.error(f"Ошибка при проверке данных: {e}")
            raise


if __name__ == "__main__":
    asyncio.run(check_data())

