class QdrantMemoryV2:
    def __init__(self, client, collection_name="style_memory"):
        self.client = client
        self.collection = collection_name

    async def add_style_sample(self, chat_id: int, role: str, text: str):
        if role != "user":
            return

        self.client.upsert(
            collection_name=self.collection,
            points=[{
                "id": hash(f"{chat_id}:{text}"),
                "vector": [0.0] * 384,  # временно
                "payload": {
                    "chat_id": chat_id,
                    "text": text
                }
            }]
        )

    async def search_style(self, chat_id: int):
        result = self.client.search(
            collection_name=self.collection,
            query_vector=[0.0] * 384,
            limit=3,
            with_payload=True
        )

        texts = [
            point.payload["text"]
            for point in result
            if point.payload.get("chat_id") == chat_id
        ]

        return "\n".join(texts)
