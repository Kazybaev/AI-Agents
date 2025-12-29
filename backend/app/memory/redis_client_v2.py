"""
Redis Client V2 - Production-ready.

Features:
- Proper namespacing
- TTL management
- Graceful fallback
- Connection pooling
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any

from redis.asyncio import ConnectionPool, Redis

from app.config import settings

logger = logging.getLogger(__name__)

# Namespace prefixes
NS_CHAT_MESSAGES = "chat:{chat_id}:messages"
NS_CHAT_CONTEXT = "chat:{chat_id}:context"
NS_STYLE_CACHE = "style:{chat_id}"

# TTLs (in seconds)
TTL_MESSAGES = 3600 * 24  # 24 hours
TTL_CONTEXT = 3600  # 1 hour
TTL_STYLE = 3600 * 6  # 6 hours


class RedisMemoryV2:
    """
    Production-ready Redis client.

    Features:
    - Namespaced keys
    - Automatic TTL
    - Graceful fallback to DB
    - Connection pooling
    """

    def __init__(self):
        """Initialize Redis client with connection pool."""
        self.pool = ConnectionPool.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            max_connections=10,
        )
        self.client: Redis | None = None

    async def _get_client(self) -> Redis:
        """Get or create Redis client."""
        if self.client is None:
            self.client = Redis(connection_pool=self.pool)
        return self.client

    async def save_message(
        self, chat_id: str, message_data: dict[str, Any], ttl: int = TTL_MESSAGES
    ) -> None:
        """
        Save message to Redis.

        Args:
            chat_id: Chat ID
            message_data: Message data dictionary
            ttl: Time to live in seconds
        """
        try:
            client = await self._get_client()
            key = NS_CHAT_MESSAGES.format(chat_id=chat_id)
            
            message_json = json.dumps(message_data, ensure_ascii=False)
            await client.rpush(key, message_json)
            
            # Set TTL
            await client.expire(key, ttl)
            
            # Keep only last 100 messages
            await client.ltrim(key, -100, -1)
            
        except Exception as e:
            logger.warning(f"Redis save_message failed (fallback to DB): {e}")
            # Graceful fallback - don't raise

    async def get_recent_messages(
        self, chat_id: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        """
        Get recent messages from Redis.

        Args:
            chat_id: Chat ID
            limit: Maximum number of messages

        Returns:
            List of message dictionaries
        """
        try:
            client = await self._get_client()
            key = NS_CHAT_MESSAGES.format(chat_id=chat_id)
            
            messages_json = await client.lrange(key, -limit, -1)
            messages = [json.loads(msg) for msg in messages_json if msg]
            return messages
            
        except Exception as e:
            logger.warning(f"Redis get_recent_messages failed: {e}")
            return []  # Graceful fallback - return empty list

    async def cache_style(
        self, chat_id: str, style_data: dict[str, Any], ttl: int = TTL_STYLE
    ) -> None:
        """
        Cache style profile in Redis.

        Args:
            chat_id: Chat ID
            style_data: Style data dictionary
            ttl: Time to live in seconds
        """
        try:
            client = await self._get_client()
            key = NS_STYLE_CACHE.format(chat_id=chat_id)
            
            style_json = json.dumps(style_data, ensure_ascii=False)
            await client.setex(key, ttl, style_json)
            
        except Exception as e:
            logger.warning(f"Redis cache_style failed: {e}")
            # Graceful fallback

    async def get_cached_style(self, chat_id: str) -> dict[str, Any] | None:
        """
        Get cached style profile from Redis.

        Args:
            chat_id: Chat ID

        Returns:
            Style data or None
        """
        try:
            client = await self._get_client()
            key = NS_STYLE_CACHE.format(chat_id=chat_id)
            
            style_json = await client.get(key)
            if style_json:
                return json.loads(style_json)
            return None
            
        except Exception as e:
            logger.warning(f"Redis get_cached_style failed: {e}")
            return None  # Graceful fallback

    async def close(self) -> None:
        """Close Redis connection."""
        if self.client:
            await self.client.aclose()
            self.client = None


def get_redis_memory_v2() -> RedisMemoryV2:
    """Factory function for RedisMemoryV2."""
    return RedisMemoryV2()

