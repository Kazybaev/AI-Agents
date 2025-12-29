"""
Скрипт для анализа стиля общения во всех чатах.

Запуск:
    cd backend
    python -m app.memory.analyze_style
"""

from __future__ import annotations

import asyncio
import logging

from app.db.session import AsyncSessionMaker
from app.memory.style_analyzer import analyze_all_chats

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    """Точка входа для анализа стиля."""
    async with AsyncSessionMaker() as session:
        try:
            results = await analyze_all_chats(session)

            logger.info("\n=== Результаты анализа стиля ===")
            total_pairs = 0
            for chat_id, count in results.items():
                logger.info(f"Chat ID {chat_id}: проанализировано {count} пар")
                total_pairs += count

            logger.info(f"\nВсего проанализировано пар: {total_pairs}")

        except Exception as e:
            logger.error(f"Ошибка при анализе стиля: {e}")
            raise


if __name__ == "__main__":
    asyncio.run(main())

