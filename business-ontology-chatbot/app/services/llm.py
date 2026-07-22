from __future__ import annotations

import httpx

from app.config import Settings


class GeminiError(RuntimeError):
    """Raised when Gemini cannot provide a usable grounded answer."""


class GeminiLLM:
    def __init__(
        self, settings: Settings, client: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._client = client

    async def generate(self, question: str, context: str) -> str:
        if not self.settings.gemini_enabled:
            raise GeminiError("Gemini is disabled or the API key is invalid")
        prompt = (
            "Bạn là trợ lý Business OS Handbook. Chỉ sử dụng ngữ cảnh được cung "
            "cấp; không bịa luật, framework hoặc quan hệ. Trả lời bằng tiếng Việt, "
            "ngắn gọn và dẫn nguồn theo dạng [MÃ MODULE · Mục]. Nếu ngữ cảnh không "
            "đủ, hãy nói rõ.\n\n"
            f"CÂU HỎI:\n{question}\n\nNGỮ CẢNH:\n{context}"
        )
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent"
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 1200},
        }
        try:
            if self._client is not None:
                response = await self._client.post(
                    url,
                    params={"key": self.settings.gemini_api_key},
                    json=payload,
                    timeout=self.settings.request_timeout_seconds,
                )
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        url,
                        params={"key": self.settings.gemini_api_key},
                        json=payload,
                        timeout=self.settings.request_timeout_seconds,
                    )
            response.raise_for_status()
            data = response.json()
            answer = str(
                data["candidates"][0]["content"]["parts"][0]["text"]
            ).strip()
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise GeminiError("Gemini request failed") from exc
        if not answer:
            raise GeminiError("Gemini returned an empty answer")
        return answer
