import json
from datetime import datetime
from redis.asyncio import Redis

from app.llm.client import get_llm_client
from app.memory.qdrant_client import QdrantMemory

PROMPT = """
Стиль владельца:
{style}

История диалога:
{history}

Новое сообщение:
{message}

Ответь кратко и естественно.
"""


class SimpleAgent:
    def __init__(self, qdrant: QdrantMemory, redis: Redis):
        self.llm = get_llm_client()
        self.qdrant = qdrant
        self.redis = redis

    async def _history(self, chat_id: str) -> str:
        try:
            msgs = await self.redis.lrange(f"chat:{chat_id}:messages", -10, -1)
            if not msgs:
                return "История отсутствует"
            data = [json.loads(m) for m in msgs]
            return "\n".join(f"{d['sender_type']}: {d['message_text']}" for d in data)
        except Exception as e:
            # Если Redis недоступен, возвращаем пустую историю
            return "История недоступна"

    async def generate_response(self, chat_id: str, message: str) -> str:
        # Получаем стиль из Qdrant, если доступен
        style = "Вежливо"  # Значение по умолчанию
        try:
            style_result = await self.qdrant.get_style(chat_id, [0.0] * 384)
            if style_result:
                style = style_result
        except Exception:
            # Если Qdrant недоступен, используем значение по умолчанию
            pass
        
        prompt = PROMPT.format(
            style=style,
            history=await self._history(chat_id),
            message=message,
        )
        return await self.llm.generate(prompt, "Ты Telegram AI ассистент")

    async def save_message(self, chat_id: str, text: str, sender: str):
        try:
            await self.redis.rpush(
                f"chat:{chat_id}:messages",
                json.dumps({
                    "sender_type": sender,
                    "message_text": text,
                    "timestamp": datetime.utcnow().isoformat(),
                })
            )
            await self.redis.ltrim(f"chat:{chat_id}:messages", -100, -1)
        except Exception:
            # Если Redis недоступен, просто игнорируем ошибку
            # Сообщение уже сохранено в БД через API
            pass
