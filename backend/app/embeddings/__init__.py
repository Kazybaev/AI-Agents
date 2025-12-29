"""
Embeddings package.

Provides real vector embeddings using sentence-transformers or OpenAI.
"""

from app.embeddings.factory import get_embedding_service

__all__ = ["get_embedding_service"]

