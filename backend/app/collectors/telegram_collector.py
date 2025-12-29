"""
Telegram Chat Collector.

Собирает всю историю сообщений из Telegram через Telethon.
Работает с личными чатами, группами и супергруппами.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from telethon import TelegramClient
from telethon.tl.types import (
    Channel,
    Chat,
    User,
)

from app.config import settings
from app.db.models import Message
from app.db.session import AsyncSessionMaker

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class TelegramCollector:
    """
    Collector для сбора сообщений из Telegram.

    Логика:
    1. Подключение к Telegram
    2. Получение списка диалогов
    3. Для каждого диалога - сбор всей истории сообщений
    4. Сохранение в PostgreSQL
    """

    def __init__(self):
        """Инициализация collector."""
        self.client: TelegramClient | None = None
        self.session_name = settings.telegram_session_name

    async def connect(self) -> None:
        """
        Подключение к Telegram.

        Требует TELEGRAM_API_ID и TELEGRAM_API_HASH в переменных окружения.
        При первом запуске потребуется авторизация (код из SMS).
        """
        if not settings.telegram_api_id or not settings.telegram_api_hash:
            raise ValueError(
                "TELEGRAM_API_ID и TELEGRAM_API_HASH должны быть установлены в переменных окружения"
            )

        self.client = TelegramClient(
            self.session_name,
            int(settings.telegram_api_id),
            settings.telegram_api_hash,
        )

        await self.client.start()
        logger.info("Подключено к Telegram")

    async def disconnect(self) -> None:
        """Отключение от Telegram."""
        if self.client:
            await self.client.disconnect()
            logger.info("Отключено от Telegram")

    def _get_sender_name(self, message: Any) -> str:
        """
        Получить имя отправителя сообщения.

        Args:
            message: Объект сообщения из Telethon

        Returns:
            Имя отправителя
        """
        if message.sender:
            if isinstance(message.sender, User):
                return message.sender.first_name or message.sender.username or "Unknown"
            elif isinstance(message.sender, Chat):
                return message.sender.title or "Unknown"
            elif isinstance(message.sender, Channel):
                return message.sender.title or "Unknown"
        return "Unknown"

    def _get_chat_id(self, dialog: Any) -> str:
        """
        Получить ID чата из диалога.

        Args:
            dialog: Объект диалога из Telethon

        Returns:
            Строковое представление chat_id
        """
        if dialog.entity:
            return str(dialog.entity.id)
        return str(dialog.id)

    async def _is_message_exists(
        self, session: AsyncSession, chat_id: str, message_text: str, timestamp: datetime
    ) -> bool:
        """
        Проверить, существует ли сообщение в БД.

        Args:
            session: Сессия БД
            chat_id: ID чата
            message_text: Текст сообщения
            timestamp: Время сообщения

        Returns:
            True если сообщение уже существует
        """
        # Используем комбинацию chat_id, timestamp и начало текста
        # для проверки дубликатов (так как у нас нет message_id в таблице)
        message_preview = message_text[:100]  # Первые 100 символов для проверки
        result = await session.execute(
            select(Message).where(
                Message.chat_id == chat_id,
                Message.timestamp == timestamp,
                Message.message_text.like(f"{message_preview}%"),
            )
        )
        return result.scalar_one_or_none() is not None

    async def _save_messages_batch(
        self, session: AsyncSession, messages: list[Message]
    ) -> None:
        """
        Сохранить батч сообщений в БД.

        Args:
            session: Сессия БД
            messages: Список сообщений для сохранения
        """
        if not messages:
            return

        session.add_all(messages)
        await session.commit()
        logger.info(f"Сохранено {len(messages)} сообщений")

    async def collect_dialog(self, dialog: Any) -> int:
        """
        Собрать все сообщения из одного диалога.

        Args:
            dialog: Объект диалога из Telethon

        Returns:
            Количество собранных сообщений
        """
        if not self.client:
            raise RuntimeError("Клиент не подключен")

        chat_id = self._get_chat_id(dialog)
        dialog_name = dialog.name or chat_id

        # Пропускаем каналы (только чтение)
        if isinstance(dialog.entity, Channel) and dialog.entity.broadcast:
            logger.info(f"Пропущен канал: {dialog_name}")
            return 0

        logger.info(f"Начинаю сбор диалога: {dialog_name} (chat_id: {chat_id})")

        collected_count = 0
        batch: list[Message] = []
        batch_size = 100

        async with AsyncSessionMaker() as session:
            try:
                async for message in self.client.iter_messages(dialog.entity, reverse=True):
                    # Пропускаем пустые сообщения
                    if not message.text or not message.text.strip():
                        continue

                    # Определяем тип отправителя
                    sender_type = "owner" if message.out else "contact"
                    sender_name = self._get_sender_name(message)

                    # Проверяем, не существует ли уже это сообщение
                    message_timestamp = message.date.replace(tzinfo=None) if message.date else datetime.now()
                    exists = await self._is_message_exists(
                        session, chat_id, message.text, message_timestamp
                    )

                    if exists:
                        continue

                    # Создаем объект сообщения
                    db_message = Message(
                        platform="telegram",
                        chat_id=chat_id,
                        sender_type=sender_type,
                        sender_name=sender_name,
                        message_text=message.text,
                        timestamp=message_timestamp,
                    )

                    batch.append(db_message)
                    collected_count += 1

                    # Сохраняем батч
                    if len(batch) >= batch_size:
                        await self._save_messages_batch(session, batch)
                        batch = []

                    # Логируем прогресс каждые 100 сообщений
                    if collected_count % 100 == 0:
                        logger.info(
                            f"Диалог {dialog_name}: собрано {collected_count} сообщений"
                        )

                # Сохраняем оставшиеся сообщения
                if batch:
                    await self._save_messages_batch(session, batch)

                logger.info(
                    f"Завершен сбор диалога {dialog_name}: всего {collected_count} сообщений"
                )

            except Exception as e:
                logger.error(f"Ошибка при сборе диалога {dialog_name}: {e}")
                await session.rollback()
                raise

        return collected_count

    async def collect_all(self) -> dict[str, int]:
        """
        Собрать все сообщения из всех диалогов.

        Returns:
            Словарь с количеством сообщений по каждому диалогу
        """
        if not self.client:
            raise RuntimeError("Клиент не подключен")

        logger.info("Начинаю сбор всех диалогов...")

        results: dict[str, int] = {}
        total_messages = 0

        async for dialog in self.client.iter_dialogs():
            try:
                count = await self.collect_dialog(dialog)
                dialog_name = dialog.name or self._get_chat_id(dialog)
                results[dialog_name] = count
                total_messages += count
            except Exception as e:
                logger.error(f"Ошибка при обработке диалога {dialog.name}: {e}")
                continue

        logger.info(f"Сбор завершен. Всего собрано {total_messages} сообщений")
        return results


async def main():
    """
    Точка входа для запуска collector как standalone скрипта.

    Использование:
        python -m app.collectors.telegram_collector
    """
    collector = TelegramCollector()

    try:
        await collector.connect()
        results = await collector.collect_all()

        logger.info("\n=== Результаты сбора ===")
        for dialog_name, count in results.items():
            logger.info(f"{dialog_name}: {count} сообщений")

    except Exception as e:
        logger.error(f"Критическая ошибка: {e}")
        raise
    finally:
        await collector.disconnect()


if __name__ == "__main__":
    asyncio.run(main())

