from __future__ import annotations

import re
from dataclasses import dataclass

from app.schemas.chat import Citation, EntityCard, RelationCard
from app.services.graph import GraphContext, GraphNode, GraphService
from rag.core import SearchHit, TfidfIndex


@dataclass(frozen=True, slots=True)
class RetrievalResult:
    intent: str
    context: str
    citations: list[Citation]
    entities: list[EntityCard]
    relations: list[RelationCard]


class HybridRetriever:
    """Merge structured graph evidence with section-level TF-IDF evidence."""

    _MAX_CONTEXT_CHARS = 12_000

    def __init__(
        self,
        graph: GraphService,
        index: TfidfIndex,
        max_context_chunks: int = 8,
    ) -> None:
        if max_context_chunks < 1:
            raise ValueError("max_context_chunks must be >= 1")
        self.graph = graph
        self.index = index
        self.max_context_chunks = max_context_chunks

    @staticmethod
    def _detect_intent(question: str, entities: list[GraphNode]) -> str:
        lowered = question.casefold()
        modules = [entity for entity in entities if entity.type == "Module"]
        non_modules = [entity for entity in entities if entity.type != "Module"]
        if len(modules) >= 2 and any(
            marker in lowered for marker in ("lộ trình", "đường đi", "từ ", "đến ")
        ):
            return "learning_path"
        if any(entity.type == "Law" for entity in non_modules) and any(
            marker in lowered
            for marker in ("ảnh hưởng", "thay đổi", "cập nhật", "update", "module nào")
        ):
            return "law_impact"
        if non_modules and any(
            marker in lowered
            for marker in ("ở đâu", "là gì", "được dạy", "xuất hiện", "case nào")
        ):
            return "entity_lookup"
        if modules:
            return "module_explain"
        return "open_qa"

    @staticmethod
    def _merge_graph_contexts(contexts: list[GraphContext]) -> GraphContext:
        entities = {
            entity.id: entity for context in contexts for entity in context.entities
        }
        relations = {
            (relation.from_id, relation.type, relation.to_id): relation
            for context in contexts
            for relation in context.relations
        }
        module_codes = (
            set().union(*(context.module_codes for context in contexts))
            if contexts
            else set()
        )
        return GraphContext(
            entities=list(entities.values()),
            relations=list(relations.values()),
            module_codes=module_codes,
        )

    def _graph_context(
        self, intent: str, entities: list[GraphNode]
    ) -> GraphContext:
        modules = [entity for entity in entities if entity.type == "Module"]
        if intent == "learning_path" and len(modules) >= 2:
            start_code = str(modules[0].properties.get("code", modules[0].id))
            end_code = str(modules[1].properties.get("code", modules[1].id))
            return self.graph.path_context(start_code, end_code)
        contexts = [
            self.graph.module_context(
                str(entity.properties.get("code", entity.id))
            )
            if entity.type == "Module"
            else self.graph.entity_context(entity.id)
            for entity in entities
        ]
        return self._merge_graph_contexts(contexts)

    @staticmethod
    def _citation(hit: SearchHit) -> Citation:
        snippet = re.sub(r"\s+", " ", hit.chunk.content).strip()
        if len(snippet) > 420:
            snippet = f"{snippet[:417].rstrip()}..."
        return Citation(
            module_code=hit.chunk.module_code,
            module_name=hit.chunk.module_name,
            section=hit.chunk.section,
            source_path=hit.chunk.source_path,
            score=hit.score,
            snippet=snippet,
        )

    def _bound_entities(
        self,
        detected: list[GraphNode],
        graph_entities: list[EntityCard],
        text_entity_ids: list[str],
        preferred_ids: list[str] | None = None,
    ) -> list[EntityCard]:
        """Prefer query hits, then graph neighbors, then text-derived cards."""

        ordered: list[EntityCard] = []
        seen: set[str] = set()

        def append_card(card: EntityCard | None) -> None:
            if card is None or card.id in seen:
                return
            ordered.append(card)
            seen.add(card.id)

        for node in detected:
            append_card(self.graph.entity_card(node.id))
        for entity_id in preferred_ids or []:
            append_card(self.graph.entity_card(entity_id))
        for entity in graph_entities:
            append_card(entity)
        for entity_id in text_entity_ids:
            append_card(self.graph.entity_card(entity_id))
        return ordered[: self.max_context_chunks]

    def search(self, question: str, top_k: int) -> RetrievalResult:
        detected_entities = self.graph.resolve_entities(question)
        intent = self._detect_intent(question, detected_entities)
        graph_context = self._graph_context(intent, detected_entities)
        labels = " ".join(entity.label for entity in detected_entities)
        expanded_query = f"{question} {labels}".strip()
        module_filter = graph_context.module_codes or None
        bounded_top_k = max(1, min(top_k, self.max_context_chunks))
        hits = self.index.search(expanded_query, bounded_top_k, module_filter)
        if not hits and module_filter is not None:
            hits = self.index.search(expanded_query, bounded_top_k)

        text_entity_ids = [
            entity_id
            for hit in hits
            for entity_id in hit.chunk.related_entity_ids
        ]
        bounded_relations = graph_context.relations[: self.max_context_chunks]
        preferred_ids = [
            entity_id
            for relation in bounded_relations
            for entity_id in (relation.from_id, relation.to_id)
        ]
        entities = self._bound_entities(
            detected_entities,
            graph_context.entities,
            text_entity_ids,
            preferred_ids=preferred_ids,
        )
        citations = [self._citation(hit) for hit in hits[: self.max_context_chunks]]
        graph_lines = [f"- {relation.label}" for relation in bounded_relations]
        text_lines = [
            (
                f"- [{citation.module_code} · {citation.section}] "
                f"{citation.snippet}"
            )
            for citation in citations
        ]
        context = (
            "SỰ KIỆN ĐỒ THỊ:\n"
            + ("\n".join(graph_lines) if graph_lines else "- Không có.")
            + "\n\nTRÍCH ĐOẠN MODULE:\n"
            + ("\n".join(text_lines) if text_lines else "- Không có.")
        )[: self._MAX_CONTEXT_CHARS]
        return RetrievalResult(
            intent=intent,
            context=context,
            citations=citations,
            entities=entities,
            relations=bounded_relations,
        )
