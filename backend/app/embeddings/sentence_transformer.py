"""
Sentence Transformers embedding service.

Default implementation using sentence-transformers/all-MiniLM-L6-v2.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from sentence_transformers import SentenceTransformer

from app.embeddings.base import EmbeddingService

logger = logging.getLogger(__name__)

# Default model: all-MiniLM-L6-v2 (384 dimensions, fast, good quality)
DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class SentenceTransformerEmbedding(EmbeddingService):
    """
    Embedding service using sentence-transformers.

    Uses CPU by default. For GPU, set CUDA_VISIBLE_DEVICES.
    """

    def __init__(self, model_name: str = DEFAULT_MODEL):
        """
        Initialize the embedding service.

        Args:
            model_name: Name of the sentence-transformers model
        """
        self.model_name = model_name
        self._model: SentenceTransformer | None = None
        self._dimension = 384  # Default for all-MiniLM-L6-v2

    @property
    def dimension(self) -> int:
        """Return the dimension of embeddings."""
        return self._dimension

    def _get_model(self) -> SentenceTransformer:
        """
        Lazy load the model.

        Returns:
            Loaded SentenceTransformer model
        """
        if self._model is None:
            logger.info(f"Loading sentence-transformers model: {self.model_name}")
            self._model = SentenceTransformer(self.model_name)
            # Get actual dimension from model
            self._dimension = self._model.get_sentence_embedding_dimension()
            logger.info(f"Model loaded. Dimension: {self._dimension}")
        return self._model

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

        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        model = self._get_model()

        try:
            # Encode in thread pool (sentence-transformers is CPU-bound)
            embeddings = await loop.run_in_executor(
                None, model.encode, texts, {"normalize_embeddings": True}
            )

            # Convert numpy arrays to lists
            return [emb.tolist() for emb in embeddings]

        except Exception as e:
            logger.error(f"Error encoding texts: {e}")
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

