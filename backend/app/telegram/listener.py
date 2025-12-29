import asyncio
import logging
from telethon import TelegramClient, events

from app.config import settings
from app.agents.simple_agent import SimpleAgent
from app.memory.qdrant_client import get_qdrant_memory
from app.db.session import get_redis_client

logging.basicConfig(level=logging.INFO)


async def main():
    client = TelegramClient(
        settings.telegram_session_name,
        int(settings.telegram_api_id),
        settings.telegram_api_hash,
    )

    await client.start()

    redis = await get_redis_client()
    qdrant = get_qdrant_memory()
    await qdrant.initialize_collection()

    agent = SimpleAgent(qdrant, redis)

    @client.on(events.NewMessage(incoming=True))
    async def handler(event):
        if event.out:
            return

        chat_id = str(event.chat_id)
        text = event.text or ""

        await agent.save_message(chat_id, text, "contact")
        reply = await agent.generate_response(chat_id, text)
        await agent.save_message(chat_id, reply, "owner")

        await event.respond(reply)

    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
