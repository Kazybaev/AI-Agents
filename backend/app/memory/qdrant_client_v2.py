"""
Qdrant Client V2 - Production-ready.

Supports versioned collections, proper metadata schema, real embeddings.
"""

from __future__ import annotations

import logging
from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    Filter,
    FieldCondition,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.config import settings
from app.embeddings.factory import get_embedding_service

logger = logging.getLogger(__name__)

# Versioned collection names
STYLE_COLLECTION = "style_memory_v1"
SUMMARY_COLLECTION = "summaries_v1"


class QdrantMemoryV2:
    """
    Production-ready Qdrant client.

    Features:
    - Versioned collections
    - Real float32 vectors
    - Proper metadata schema
    - Multiple collection support
    """

    def __init__(self, embedding_service: Any = None):
        """
        Initialize Qdrant client.

        Args:
            embedding_service: Embedding service (auto-detected if None)
        """
        self.client = AsyncQdrantClient(url=settings.qdrant_url)
        self.embedding_service = embedding_service or get_embedding_service()
        self.vector_dim = self.embedding_service.dimension

    async def initialize_collections(self) -> None:
        """Initialize all required collections."""
        await self._ensure_collection(STYLE_COLLECTION)
        await self._ensure_collection(SUMMARY_COLLECTION)

    async def _ensure_collection(self, collection_name: str) -> None:
        """
        Ensure collection exists with correct configuration.

        Args:
            collection_name: Name of the collection
        """
        try:
            collections = await self.client.get_collections()
            collection_names = [col.name for col in collections.collections]

            if collection_name not in collection_names:
                await self.client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(
                        size=self.vector_dim,
                        distance=Distance.COSINE,
                    ),
                )
                logger.info(f"Created collection: {collection_name} (dim={self.vector_dim})")
            else:
                logger.debug(f"Collection exists: {collection_name}")
        except Exception as e:
            logger.error(f"Error ensuring collection {collection_name}: {e}")
            raise

    async def save_style_profile(
        self,
        chat_id: str,
        style_data: dict[str, Any],
        vector: list[float],
        is_global: bool = False,
    ) -> None:
        """
        Save style profile to Qdrant.

        Args:
            chat_id: Chat ID or "global"
            style_data: Style data dictionary
            vector: Embedding vector
            is_global: Whether this is a global profile
        """
        try:
            point = PointStruct(
                id=hash(f"{chat_id}_{is_global}"),
                vector=vector,
                payload={
                    "chat_id": chat_id,
                    "is_global": is_global,
                    "style_data": style_data,
                    "version": style_data.get("version", "1.0"),
                },
            )

            await self.client.upsert(
                collection_name=STYLE_COLLECTION,
                points=[point],
            )
            logger.debug(f"Saved style profile to Qdrant: chat_id={chat_id}")
        except Exception as e:
            logger.error(f"Error saving style profile to Qdrant: {e}")
            raise

    async def get_style_profile(
        self, chat_id: str, query_vector: list[float] | None = None
    ) -> dict[str, Any] | None:
        """
        Get style profile from Qdrant.

        Args:
            chat_id: Chat ID
            query_vector: Query vector (optional, uses zero vector if None)

        Returns:
            Style data or None
        """
        try:
            if query_vector is None:
                query_vector = [0.0] * self.vector_dim

            query_filter = Filter(
                must=[
                    FieldCondition(
                        key="chat_id",
                        match=MatchValue(value=chat_id),
                    )
                ]
            )

            results = await self.client.search(
                collection_name=STYLE_COLLECTION,
                query_vector=query_vector,
                query_filter=query_filter,
                limit=1,
            )

            if results and len(results) > 0:
                return results[0].payload.get("style_data")
            return None
        except Exception as e:
            logger.error(f"Error getting style profile from Qdrant: {e}")
            return None

    async def search_similar_styles(
        self, query_vector: list[float], limit: int = 5
    ) -> list[dict[str, Any]]:
        """
        Search for similar styles.

        Args:
            query_vector: Query vector
            limit: Maximum number of results

        Returns:
            List of style profiles
        """
        try:
            results = await self.client.search(
                collection_name=STYLE_COLLECTION,
                query_vector=query_vector,
                limit=limit,
            )

            return [
                {
                    "style_data": r.payload.get("style_data"),
                    "score": r.score,
                    "chat_id": r.payload.get("chat_id"),
                }
                for r in results
            ]
        except Exception as e:
            logger.error(f"Error searching similar styles: {e}")
            return []


def get_qdrant_memory_v2() -> QdrantMemoryV2:
    """Factory function for QdrantMemoryV2."""
    return QdrantMemoryV2()

