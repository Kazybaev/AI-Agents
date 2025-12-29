class MemoryManager:
    def __init__(self, redis_memory, qdrant_memory, postgres_memory):
        self.redis = redis_memory
        self.qdrant = qdrant_memory
        self.postgres = postgres_memory

    async def get_context(self, chat_id: int) -> str:
        """
        Собираем контекст для LLM
        """

        recent_messages = await self.redis.get_last_messages(chat_id)
        style_memory = await self.qdrant.search_style(chat_id)

        context_parts = []

        if style_memory:
            context_parts.append(f"Стиль общения пользователя:\n{style_memory}")

        if recent_messages:
            history = "\n".join(recent_messages)
            context_parts.append(f"Последние сообщения:\n{history}")

        return "\n\n".join(context_parts)

    async def save_message(self, chat_id: int, role: str, text: str):
        """
        Сохраняем сообщение ВЕЗДЕ
        """
        await self.redis.add_message(chat_id, role, text)
        await self.qdrant.add_style_sample(chat_id, role, text)
        await self.postgres.save_message(chat_id, role, text)
