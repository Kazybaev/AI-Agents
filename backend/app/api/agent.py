"""
API endpoints для работы с агентом.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.simple_agent import SimpleAgent
from app.db.session import get_db_session, get_redis_client
from app.memory.qdrant_client import get_qdrant_memory

router = APIRouter(prefix="/api/agent", tags=["agent"])


class GenerateResponseRequest(BaseModel):
    """Запрос на генерацию ответа."""
    chat_id: str
    incoming_message: str


class GenerateResponseResponse(BaseModel):
    """Ответ с сгенерированным текстом."""
    response: str
    chat_id: str


@router.post("/generate", response_model=GenerateResponseResponse)
async def generate_response(
    request: GenerateResponseRequest,
    session: AsyncSession = Depends(get_db_session),
):
    """
    Генерировать ответ на входящее сообщение.

    НЕ отправляет ответ автоматически - только возвращает сгенерированный текст.
    """
    from datetime import datetime
    from app.db.models import Message

    # Инициализируем компоненты
    qdrant_memory = get_qdrant_memory()
    redis_client = await get_redis_client()
    
    # Инициализируем коллекцию Qdrant если еще не создана
    try:
        await qdrant_memory.initialize_collection()
    except Exception as e:
        # Коллекция может уже существовать, это нормально
        pass

    try:
        # ⚠️ SimpleAgent теперь принимает только qdrant_memory и redis_client
        agent = SimpleAgent(qdrant_memory, redis_client)

        # Генерируем ответ
        response_text = await agent.generate_response(
            chat_id=request.chat_id,
            incoming_message=request.incoming_message,
        )

        # Сохраняем сгенерированный ответ в БД
        db_message = Message(
            platform="telegram",
            chat_id=request.chat_id,
            sender_type="owner",
            sender_name="AI Agent",
            message_text=response_text,
            timestamp=datetime.now(),
        )
        session.add(db_message)
        await session.commit()

        # Сохраняем в Redis для истории
        await agent.save_message(
            chat_id=request.chat_id,
            message_text=response_text,
            sender_type="owner",
        )

        return GenerateResponseResponse(
            response=response_text,
            chat_id=request.chat_id,
        )

    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка при генерации ответа: {str(e)}")
    finally:
        # Закрываем Redis соединение если оно было создано
        if redis_client:
            try:
                await redis_client.aclose()
            except Exception:
                pass  # Игнорируем ошибки при закрытии
