"""
Factory for creating embedding services.

Supports fallback: OpenAI → SentenceTransformer.
"""

from __future__ import annotations

import logging
from typing import Any

from app.config import settings
from app.embeddings.base import EmbeddingService
from app.embeddings.openai import OpenAIEmbedding
from app.embeddings.sentence_transformer import SentenceTransformerEmbedding

logger = logging.getLogger(__name__)


def get_embedding_service() -> EmbeddingService:
    """
    Get the embedding service instance.

    Fallback logic:
    1. Try OpenAI if API key is set
    2. Fallback to SentenceTransformer

    Returns:
        EmbeddingService instance
    """
    # Check if OpenAI is configured
    if settings.openai_api_key and settings.openai_api_key != "":
        try:
            logger.info("Using OpenAI embeddings")
            return OpenAIEmbedding()
        except Exception as e:
            logger.warning(f"Failed to initialize OpenAI embeddings: {e}. Falling back to SentenceTransformer")
            pass

    # Default: SentenceTransformer
    logger.info("Using SentenceTransformer embeddings (default)")
    return SentenceTransformerEmbedding()

