class RedisMemoryV2:
    def __init__(self, redis_client, limit: int = 10):
        self.redis = redis_client
        self.limit = limit

    async def add_message(self, chat_id: int, role: str, text: str):
        key = f"chat:{chat_id}:history"
        await self.redis.rpush(key, f"{role}: {text}")
        await self.redis.ltrim(key, -self.limit, -1)

    async def get_last_messages(self, chat_id: int):
        key = f"chat:{chat_id}:history"
        messages = await self.redis.lrange(key, 0, -1)
        return [m.decode() for m in messages]
