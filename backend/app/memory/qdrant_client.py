import logging
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import VectorParams, Distance, Filter, FieldCondition, MatchValue, PointStruct
from app.config import settings

logger = logging.getLogger(__name__)

COLLECTION_NAME = "style_memory"


class QdrantMemory:
    def __init__(self):
        self.client = AsyncQdrantClient(url=settings.qdrant_url)

    async def initialize_collection(self):
        try:
            collections = await self.client.get_collections()
            names = [c.name for c in collections.collections]

            if COLLECTION_NAME not in names:
                await self.client.create_collection(
                    collection_name=COLLECTION_NAME,
                    vectors_config=VectorParams(
                        size=384,
                        distance=Distance.COSINE,
                    ),
                )
                logger.info(f"Создана коллекция Qdrant: {COLLECTION_NAME}")
            else:
                logger.debug(f"Коллекция Qdrant уже существует: {COLLECTION_NAME}")
        except Exception as e:
            logger.error(f"Ошибка при инициализации коллекции Qdrant: {e}")
            raise

    async def get_style(self, chat_id: str, vector: list[float]) -> str | None:
        try:
            result = await self.client.search(
                collection_name=COLLECTION_NAME,
                query_vector=vector,
                query_filter=Filter(
                    must=[
                        FieldCondition(
                            key="chat_id",
                            match=MatchValue(value=chat_id),
                        )
                    ]
                ),
                limit=1,
            )
            if result:
                style = result[0].payload.get("style_description")
                if style:
                    logger.debug(f"Найден стиль для chat_id={chat_id}")
                return style
        except Exception as e:
            logger.warning(f"Ошибка при получении стиля из Qdrant для chat_id={chat_id}: {e}")
        return None


def get_qdrant_memory() -> QdrantMemory:
    return QdrantMemory()
