from __future__ import annotations

from app.schemas.chat import ChatResponse
from app.services.llm import GeminiError, GeminiLLM
from app.services.retriever import HybridRetriever, RetrievalResult


class ChatService:
    def __init__(
        self, retriever: HybridRetriever, llm: GeminiLLM | None = None
    ) -> None:
        self.retriever = retriever
        self.llm = llm

    @staticmethod
    def _extractive_answer(result: RetrievalResult) -> str:
        parts: list[str] = []
        if result.intent == "module_explain" and result.citations:
            primary = result.citations[0].module_code
            parts.append(
                f"Module **{primary}** — các nội dung chính (trích từ handbook):"
            )
            for index, citation in enumerate(result.citations[:6], start=1):
                parts.append(
                    f"{index}. **{citation.section}** — {citation.snippet} "
                    f"[{citation.module_code} · {citation.section}]"
                )
        elif result.citations:
            parts.append("Nội dung từ handbook:")
            parts.extend(
                (
                    f"- **{citation.module_code} · {citation.section}**: "
                    f"{citation.snippet}"
                )
                for citation in result.citations[:6]
            )
        if result.relations:
            parts.append("Quan hệ ontology liên quan:")
            parts.extend(f"- {relation.label}" for relation in result.relations[:5])
        if not parts:
            return (
                "Không tìm thấy đủ bằng chứng trong các module hoàn chỉnh và đồ thị "
                "hiện có để trả lời câu hỏi này."
            )
        return "\n\n".join(parts)

    async def answer(self, message: str, top_k: int) -> ChatResponse:
        result = self.retriever.search(message, top_k)
        answer: str
        backend = "extractive"
        fallback_note: str | None = None
        if self.llm is not None and self.llm.settings.gemini_enabled:
            try:
                answer = await self.llm.generate(message, result.context, result.intent)
                backend = "gemini"
            except GeminiError:
                answer = self._extractive_answer(result)
                fallback_note = (
                    "Gemini tạm thời không khả dụng hoặc câu trả lời bị cắt; "
                    "đang hiển thị trích xuất trực tiếp từ các đoạn handbook."
                )
        else:
            answer = self._extractive_answer(result)
            fallback_note = (
                "Chưa cấu hình Gemini hợp lệ; đang dùng câu trả lời trích xuất."
            )
        return ChatResponse(
            answer=answer,
            citations=result.citations,
            entities=result.entities,
            relations=result.relations,
            llm_backend=backend,
            fallback_note=fallback_note,
            intent=result.intent,
        )
