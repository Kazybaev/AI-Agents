import logging
import httpx
from app.config import settings

logger = logging.getLogger(__name__)

class DifyLLMClient:
    def __init__(self):
        self.base_url = settings.dify_base_url.rstrip("/")
        self.api_key = settings.dify_api_key
        
        if not self.api_key:
            logger.warning("DIFY_API_KEY не установлен. LLM может не работать.")
        
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        query_text = f"{system_prompt}\n{prompt}" if system_prompt else prompt

        payload = {
            "query": query_text,  # 🔥 ВЕСЬ ТЕКСТ ТУТ
            "user": "telegram-agent",
            "inputs": {
                "input": prompt[:48]  # ⚠️ КОРОТКО (<=48)
            }
        }

        if not self.api_key:
            raise ValueError("DIFY_API_KEY не установлен. Установите переменную окружения DIFY_API_KEY.")
        
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    f"{self.base_url}/chat-messages",
                    headers=self.headers,
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                result = (
                        data.get("answer")
                        or data.get("output_text")
                        or data.get("text")
                        or "…"
                )
                if not result or result == "…":
                    logger.warning(f"Dify API вернул пустой ответ. Response: {data}")
                return result
        except httpx.HTTPStatusError as e:
            logger.error(f"Dify API HTTP error {e.response.status_code}: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Dify API error: {e}")
            raise


def get_llm_client() -> DifyLLMClient:
    return DifyLLMClient()
