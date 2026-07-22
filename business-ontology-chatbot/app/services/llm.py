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

    @staticmethod
    def _build_prompt(question: str, context: str, intent: str = "open_qa") -> str:
        intent_hint = {
            "module_explain": (
                "Liệt kê 4–6 ý chính module dạy (bullet), mỗi ý 1–2 câu, "
                "kèm trích dẫn [MÃ · Mục]."
            ),
            "law_impact": (
                "Liệt kê module bị ảnh hưởng và lý do ngắn, kèm trích dẫn."
            ),
            "entity_lookup": (
                "Nêu module/section liên quan thực thể, kèm trích dẫn."
            ),
            "learning_path": (
                "Mô tả lộ trình học theo thứ tự module, kèm trích dẫn."
            ),
            "open_qa": (
                "Trả lời đầy đủ theo bullet hoặc đoạn ngắn, kèm trích dẫn."
            ),
        }.get(intent, "Trả lời đầy đủ, có cấu trúc, kèm trích dẫn.")

        return (
            "Bạn là trợ lý Business OS Handbook. CHỈ dùng ngữ cảnh bên dưới; "
            "không bịa luật, framework hay quan hệ. Trả lời tiếng Việt, rõ ràng, "
            "đủ ý (không cắt giữa câu). "
            f"{intent_hint}\n"
            "Dẫn nguồn theo dạng [MÃ MODULE · Tên mục]. "
            "Nếu ngữ cảnh không đủ, nói rõ phần nào thiếu.\n\n"
            f"CÂU HỎI:\n{question}\n\nNGỮ CẢNH:\n{context}"
        )

    @staticmethod
    def _extract_answer(data: dict) -> tuple[str, str | None]:
        candidates = data.get("candidates") or []
        if not candidates:
            raise GeminiError("Gemini returned no candidates")
        candidate = candidates[0]
        parts = candidate.get("content", {}).get("parts") or []
        texts = [str(part.get("text", "")).strip() for part in parts if part.get("text")]
        answer = "\n\n".join(text for text in texts if text).strip()
        finish_reason = str(candidate.get("finishReason", ""))
        return answer, finish_reason or None

    async def generate(
        self, question: str, context: str, intent: str = "open_qa"
    ) -> str:
        if not self.settings.gemini_enabled:
            raise GeminiError("Gemini is disabled or the API key is invalid")
        prompt = self._build_prompt(question, context, intent)
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent"
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                # Thinking models may consume much of the output budget on reasoning;
                # use a high cap so the visible answer is not truncated mid-sentence.
                "maxOutputTokens": 8192,
            },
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
            answer, finish_reason = self._extract_answer(data)
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise GeminiError("Gemini request failed") from exc
        if not answer:
            raise GeminiError("Gemini returned an empty answer")
        if finish_reason == "MAX_TOKENS":
            raise GeminiError("Gemini answer was truncated")
        return answer
