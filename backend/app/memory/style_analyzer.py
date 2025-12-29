"""
Модуль для анализа стиля общения.

Анализирует пары сообщений (contact → owner) и сохраняет описание стиля в Qdrant.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Message
from app.llm.client import LLMClient
from app.memory.qdrant_client import QdrantMemory

logger = logging.getLogger(__name__)

# Простой промпт для анализа стиля
STYLE_ANALYSIS_PROMPT = """Кратко опиши стиль ответа человека:
- длина
- формальность
- эмоции
- использует ли эмодзи

Сообщение контакта: {contact_message}
Ответ владельца: {owner_message}

Опиши стиль ответа владельца в 2-3 предложениях."""


class StyleAnalyzer:
    """
    Анализатор стиля общения.

    Находит пары сообщений (contact → owner) и анализирует стиль ответа.
    """

    def __init__(self, llm_client: LLMClient, qdrant_memory: QdrantMemory):
        """
        Инициализация анализатора.

        Args:
            llm_client: Клиент для работы с LLM
            qdrant_memory: Клиент для работы с Qdrant
        """
        self.llm_client = llm_client
        self.qdrant_memory = qdrant_memory

    async def analyze_chat_style(self, session: AsyncSession, chat_id: str) -> int:
        """
        Проанализировать стиль общения в конкретном чате.

        Args:
            session: Сессия БД
            chat_id: ID чата

        Returns:
            Количество проанализированных пар
        """
        logger.info(f"Начинаю анализ стиля для chat_id: {chat_id}")

        # Получаем все сообщения из чата, отсортированные по времени
        result = await session.execute(
            select(Message)
            .where(Message.chat_id == chat_id, Message.platform == "telegram")
            .order_by(Message.timestamp)
        )
        messages = result.scalars().all()

        if len(messages) < 2:
            logger.info(f"Недостаточно сообщений для анализа (chat_id: {chat_id})")
            return 0

        analyzed_pairs = 0
        previous_contact_message: Message | None = None

        for message in messages:
            # Ищем пары: contact → owner
            if message.sender_type == "contact":
                previous_contact_message = message
            elif message.sender_type == "owner" and previous_contact_message:
                # Нашли пару: есть сообщение от contact и ответ от owner
                try:
                    # Анализируем стиль через LLM
                    prompt = STYLE_ANALYSIS_PROMPT.format(
                        contact_message=previous_contact_message.message_text[:500],
                        owner_message=message.message_text[:500],
                    )

                    style_description = await self.llm_client.generate(
                        prompt=prompt,
                        temperature=0.3,  # Низкая температура для более детерминированного анализа
                    )

                    # Простой вектор (в реальности нужен embedding модель)
                    # Для простоты используем хеш от описания как псевдо-вектор
                    # В реальности нужно использовать sentence-transformers или OpenAI embeddings
                    simple_vector = self._simple_vector_from_text(style_description)

                    # Сохраняем в Qdrant
                    await self.qdrant_memory.save_style(
                        chat_id=chat_id,
                        style_description=style_description,
                        vector=simple_vector,
                    )

                    analyzed_pairs += 1
                    logger.debug(
                        f"Проанализирована пара для chat_id {chat_id}: {style_description[:100]}"
                    )

                except Exception as e:
                    logger.error(f"Ошибка при анализе пары сообщений: {e}")
                    continue

                # Сбрасываем предыдущее сообщение после обработки пары
                previous_contact_message = None

        logger.info(
            f"Завершен анализ стиля для chat_id {chat_id}: проанализировано {analyzed_pairs} пар"
        )
        return analyzed_pairs

    def _simple_vector_from_text(self, text: str) -> list[float]:
        """
        Создать простой вектор из текста.

        ВНИМАНИЕ: Это упрощенная версия для демонстрации.
        В реальности нужно использовать embedding модель (sentence-transformers, OpenAI embeddings).

        Args:
            text: Текст для векторизации

        Returns:
            Список чисел (вектор)
        """
        # Простая векторизация на основе хеша
        # В реальности нужно использовать embedding модель
        import hashlib

        hash_obj = hashlib.md5(text.encode())
        hash_hex = hash_obj.hexdigest()

        # Создаем вектор из 384 элементов (размер для all-MiniLM-L6-v2)
        vector = []
        for i in range(0, 384, 8):
            chunk = hash_hex[i % len(hash_hex) : (i % len(hash_hex)) + 8]
            value = int(chunk, 16) / (16**8)  # Нормализуем к [0, 1]
            vector.append(value)

        # Дополняем до 384 элементов
        while len(vector) < 384:
            vector.append(0.0)

        return vector[:384]


async def analyze_all_chats(session: AsyncSession) -> dict[str, int]:
    """
    Проанализировать стиль во всех чатах.

    Args:
        session: Сессия БД

    Returns:
        Словарь с количеством проанализированных пар по каждому чату
    """
    from app.llm.client import get_llm_client
    from app.memory.qdrant_client import get_qdrant_memory

    llm_client = get_llm_client()
    qdrant_memory = get_qdrant_memory()

    # Инициализируем коллекцию в Qdrant
    await qdrant_memory.initialize_collection()

    analyzer = StyleAnalyzer(llm_client, qdrant_memory)

    # Получаем список уникальных chat_id
    result = await session.execute(
        select(Message.chat_id)
        .where(Message.platform == "telegram")
        .distinct()
    )
    chat_ids = [row[0] for row in result.all()]

    results: dict[str, int] = {}
    for chat_id in chat_ids:
        try:
            count = await analyzer.analyze_chat_style(session, chat_id)
            results[chat_id] = count
        except Exception as e:
            logger.error(f"Ошибка при анализе chat_id {chat_id}: {e}")
            continue

    return results

