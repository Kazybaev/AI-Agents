"""
OpenAI embedding service.

Optional implementation using OpenAI embeddings API.
"""

from __future__ import annotations

import logging
from typing import Any

from openai import AsyncOpenAI

from app.config import settings
from app.embeddings.base import EmbeddingService

logger = logging.getLogger(__name__)

# OpenAI embedding model: text-embedding-3-small (1536 dimensions)
DEFAULT_MODEL = "text-embedding-3-small"
DEFAULT_DIMENSION = 1536


class OpenAIEmbedding(EmbeddingService):
    """
    Embedding service using OpenAI API.

    Requires OPENAI_API_KEY to be set.
    """

    def __init__(self, model_name: str = DEFAULT_MODEL):
        """
        Initialize the embedding service.

        Args:
            model_name: Name of the OpenAI embedding model
        """
        self.model_name = model_name
        self._dimension = DEFAULT_DIMENSION
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

    @property
    def dimension(self) -> int:
        """Return the dimension of embeddings."""
        return self._dimension

    async def encode(self, texts: list[str]) -> list[list[float]]:
        """
        Encode a batch of texts into embeddings.

        Args:
            texts: List of texts to encode

        Returns:
            List of embedding vectors
        """
        if not texts:
            return []

        try:
            response = await self.client.embeddings.create(
                model=self.model_name,
                input=texts,
            )

            return [item.embedding for item in response.data]

        except Exception as e:
            logger.error(f"Error encoding texts with OpenAI: {e}")
            raise

    async def encode_single(self, text: str) -> list[float]:
        """
        Encode a single text into an embedding.

        Args:
            text: Text to encode

        Returns:
            Embedding vector
        """
        result = await self.encode([text])
        return result[0] if result else []

