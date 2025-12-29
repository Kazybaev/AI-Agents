"""
Base interface for embedding services.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class EmbeddingService(ABC):
    """
    Base class for embedding services.

    All embedding implementations must provide:
    - async batch encoding
    - dimension information
    - fallback handling
    """

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Return the dimension of embeddings produced by this service."""
        pass

    @abstractmethod
    async def encode(self, texts: list[str]) -> list[list[float]]:
        """
        Encode a list of texts into embeddings.

        Args:
            texts: List of texts to encode

        Returns:
            List of embedding vectors (each is a list of floats)
        """
        pass

    @abstractmethod
    async def encode_single(self, text: str) -> list[float]:
        """
        Encode a single text into an embedding.

        Args:
            text: Text to encode

        Returns:
            Embedding vector (list of floats)
        """
        pass

