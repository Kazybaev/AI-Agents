class AgentV2:
    def __init__(self, llm_client, memory_manager):
        self.llm = llm_client
        self.memory = memory_manager

    async def generate_response(self, chat_id: int, user_text: str):
        await self.memory.save_message(chat_id, "user", user_text)

        context = await self.memory.get_context(chat_id)

        prompt = f"""
Ты Telegram AI ассистент.
Отвечай естественно и кратко.

Контекст:
{context}

Сообщение пользователя:
{user_text}
"""

        response = await self.llm.generate(prompt)

        await self.memory.save_message(chat_id, "assistant", response)

        return response
