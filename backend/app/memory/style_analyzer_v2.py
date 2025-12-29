"""
Style Analyzer V2 - Production-ready.

Analyzes communication style with structured JSON format.
Supports per-chat and global aggregation.
Stores in PostgreSQL (source of truth) and Qdrant (semantic search).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Message, StyleProfile
from app.embeddings.factory import get_embedding_service
from app.llm.client import LLMClient
from app.memory.qdrant_client import QdrantMemoryV2

logger = logging.getLogger(__name__)

# Structured prompt for style analysis
STYLE_ANALYSIS_PROMPT = """Analyze the communication style of the owner's response.

Contact message: {contact_message}
Owner response: {owner_message}

Provide a JSON response with the following structure:
{{
  "tone": "friendly|formal|casual|professional|warm|neutral",
  "formality": "formal|informal|semi-formal",
  "avg_length": <number of words>,
  "emoji_usage": "high|medium|low|none",
  "punctuation_style": "heavy|light|minimal",
  "response_speed_indicator": "immediate|quick|normal|delayed",
  "key_phrases": ["phrase1", "phrase2"],
  "communication_pattern": "brief|detailed|balanced"
}}

Return ONLY valid JSON, no additional text."""


class StyleAnalyzerV2:
    """
    Production-ready style analyzer.

    Features:
    - Structured JSON output
    - Per-chat and global aggregation
    - PostgreSQL as source of truth
    - Qdrant for semantic search
    - Versioning and idempotency
    """

    def __init__(
        self,
        llm_client: LLMClient,
        qdrant_memory: QdrantMemoryV2,
        embedding_service: Any,
    ):
        """
        Initialize the analyzer.

        Args:
            llm_client: LLM client for style analysis
            qdrant_memory: Qdrant client for semantic storage
            embedding_service: Embedding service for vectorization
        """
        self.llm_client = llm_client
        self.qdrant_memory = qdrant_memory
        self.embedding_service = embedding_service

    async def analyze_pair(
        self, contact_message: Message, owner_message: Message
    ) -> dict[str, Any] | None:
        """
        Analyze a single pair of messages (contact → owner).

        Args:
            contact_message: Message from contact
            owner_message: Response from owner

        Returns:
            Structured style data or None if analysis fails
        """
        try:
            prompt = STYLE_ANALYSIS_PROMPT.format(
                contact_message=contact_message.message_text[:500],
                owner_message=owner_message.message_text[:500],
            )

            # Get LLM response
            response_text = await self.llm_client.generate(
                prompt=prompt,
                system_prompt="You are a communication style analyzer. Return only valid JSON.",
                temperature=0.2,  # Low temperature for consistency
            )

            # Parse JSON response
            try:
                style_data = json.loads(response_text.strip())
            except json.JSONDecodeError:
                # Try to extract JSON from response
                import re
                json_match = re.search(r"\{.*\}", response_text, re.DOTALL)
                if json_match:
                    style_data = json.loads(json_match.group())
                else:
                    logger.error(f"Failed to parse JSON from LLM response: {response_text[:200]}")
                    return None

            # Validate and normalize structure
            style_data = self._normalize_style_data(style_data)
            
            # Add metadata
            style_data["version"] = "1.0"
            style_data["analyzed_at"] = datetime.now().isoformat()
            style_data["examples"] = [
                {
                    "contact": contact_message.message_text[:100],
                    "owner": owner_message.message_text[:100],
                }
            ]

            return style_data

        except Exception as e:
            logger.error(f"Error analyzing message pair: {e}")
            return None

    def _normalize_style_data(self, data: dict[str, Any]) -> dict[str, Any]:
        """
        Normalize and validate style data structure.

        Args:
            data: Raw style data from LLM

        Returns:
            Normalized style data
        """
        # Default values
        normalized = {
            "tone": data.get("tone", "neutral"),
            "formality": data.get("formality", "informal"),
            "avg_length": int(data.get("avg_length", 10)),
            "emoji_usage": data.get("emoji_usage", "low"),
            "punctuation_style": data.get("punctuation_style", "light"),
            "response_speed_indicator": data.get("response_speed_indicator", "normal"),
            "key_phrases": data.get("key_phrases", []),
            "communication_pattern": data.get("communication_pattern", "balanced"),
        }

        return normalized

    async def aggregate_chat_style(
        self, session: AsyncSession, chat_id: str
    ) -> dict[str, Any] | None:
        """
        Aggregate style for a specific chat.

        Args:
            session: Database session
            chat_id: Chat ID

        Returns:
            Aggregated style profile or None
        """
        logger.info(f"Aggregating style for chat_id: {chat_id}")

        # Get all owner messages in this chat
        result = await session.execute(
            select(Message)
            .where(
                Message.chat_id == chat_id,
                Message.platform == "telegram",
                Message.sender_type == "owner",
            )
            .order_by(Message.timestamp)
        )
        owner_messages = result.scalars().all()

        if len(owner_messages) < 3:
            logger.info(f"Not enough messages for aggregation (chat_id: {chat_id})")
            return None

        # Analyze pairs and collect style data
        style_samples: list[dict[str, Any]] = []
        
        # Get contact messages for context
        contact_result = await session.execute(
            select(Message)
            .where(
                Message.chat_id == chat_id,
                Message.platform == "telegram",
                Message.sender_type == "contact",
            )
            .order_by(Message.timestamp)
        )
        contact_messages = {msg.timestamp: msg for msg in contact_result.scalars().all()}

        # Analyze pairs (simplified: take every Nth message to avoid too many API calls)
        sample_size = min(10, len(owner_messages))
        step = len(owner_messages) // sample_size

        for i in range(0, len(owner_messages), step):
            owner_msg = owner_messages[i]
            # Find nearest contact message before this
            contact_msg = None
            for contact_ts, contact_msg_obj in sorted(contact_messages.items()):
                if contact_ts < owner_msg.timestamp:
                    contact_msg = contact_msg_obj
                else:
                    break

            if contact_msg:
                style_data = await self.analyze_pair(contact_msg, owner_msg)
                if style_data:
                    style_samples.append(style_data)

        if not style_samples:
            return None

        # Aggregate style data
        aggregated = self._aggregate_styles(style_samples)
        aggregated["chat_id"] = chat_id
        aggregated["sample_count"] = len(style_samples)

        return aggregated

    def _aggregate_styles(self, samples: list[dict[str, Any]]) -> dict[str, Any]:
        """
        Aggregate multiple style samples into one profile.

        Args:
            samples: List of style data samples

        Returns:
            Aggregated style profile
        """
        if not samples:
            return {}

        # Aggregate numeric values
        avg_lengths = [s.get("avg_length", 10) for s in samples]
        avg_length = int(sum(avg_lengths) / len(avg_lengths)) if avg_lengths else 10

        # Aggregate categorical values (most common)
        tones = [s.get("tone", "neutral") for s in samples]
        most_common_tone = max(set(tones), key=tones.count) if tones else "neutral"

        formalities = [s.get("formality", "informal") for s in samples]
        most_common_formality = max(set(formalities), key=formalities.count) if formalities else "informal"

        emoji_usages = [s.get("emoji_usage", "low") for s in samples]
        most_common_emoji = max(set(emoji_usages), key=emoji_usages.count) if emoji_usages else "low"

        # Collect all key phrases
        all_phrases = []
        for s in samples:
            all_phrases.extend(s.get("key_phrases", []))
        unique_phrases = list(set(all_phrases))[:10]  # Top 10 unique phrases

        return {
            "version": "1.0",
            "tone": most_common_tone,
            "formality": most_common_formality,
            "avg_length": avg_length,
            "emoji_usage": most_common_emoji,
            "punctuation_style": samples[0].get("punctuation_style", "light"),
            "key_phrases": unique_phrases,
            "communication_pattern": samples[0].get("communication_pattern", "balanced"),
            "updated_at": datetime.now().isoformat(),
        }

    async def save_style_profile(
        self,
        session: AsyncSession,
        chat_id: str | None,
        style_data: dict[str, Any],
        is_global: bool = False,
    ) -> StyleProfile:
        """
        Save style profile to PostgreSQL and Qdrant.

        Args:
            session: Database session
            chat_id: Chat ID (None for global)
            style_data: Style data to save
            is_global: Whether this is a global profile

        Returns:
            Saved StyleProfile
        """
        # Save to PostgreSQL
        style_json = json.dumps(style_data, ensure_ascii=False)

        # Check if profile exists
        query = select(StyleProfile).where(
            StyleProfile.chat_id == chat_id,
            StyleProfile.is_global == is_global,
        )
        result = await session.execute(query)
        existing = result.scalar_one_or_none()

        if existing:
            existing.style_data = style_json
            # Обновляем updated_at вручную при изменении
            existing.updated_at = datetime.now()
            profile = existing
        else:
            profile = StyleProfile(
                chat_id=chat_id,
                is_global=is_global,
                style_data=style_json,
                version="1.0",
                # updated_at будет установлен автоматически через server_default
            )
            session.add(profile)

        await session.commit()

        # Save to Qdrant for semantic search
        await self._save_to_qdrant(chat_id, style_data, is_global)

        logger.info(f"Saved style profile: chat_id={chat_id}, is_global={is_global}")
        return profile

    async def _save_to_qdrant(
        self, chat_id: str | None, style_data: dict[str, Any], is_global: bool
    ) -> None:
        """
        Save style profile to Qdrant for semantic search.

        Args:
            chat_id: Chat ID
            style_data: Style data
            is_global: Whether this is global
        """
        try:
            # Create text representation for embedding
            style_text = f"Tone: {style_data.get('tone')}, Formality: {style_data.get('formality')}, Pattern: {style_data.get('communication_pattern')}"
            
            # Generate embedding
            vector = await self.embedding_service.encode_single(style_text)

            # Save to Qdrant
            await self.qdrant_memory.save_style_profile(
                chat_id=chat_id or "global",
                style_data=style_data,
                vector=vector,
                is_global=is_global,
            )
        except Exception as e:
            logger.error(f"Error saving to Qdrant: {e}")
            # Don't fail if Qdrant is unavailable

