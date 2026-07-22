import asyncio
import json
from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.schemas.chat import ChatResponse
from app.services.chat_service import ChatService
from app.services.graph import GraphService
from app.services.llm import GeminiLLM
from app.services.retriever import HybridRetriever
from rag.core import ModuleChunk, TfidfIndex


def _graph(tmp_path: Path) -> GraphService:
    graph_dir = tmp_path / "graph"
    graph_dir.mkdir()
    nodes = [
        {
            "id": "MOD-HR01",
            "type": "Module",
            "label": "HR01 — Tuyển dụng",
            "properties": {"code": "HR01", "name": "Tuyển dụng"},
        },
        {
            "id": "MOD-HR02",
            "type": "Module",
            "label": "HR02 — Tiền lương",
            "properties": {"code": "HR02", "name": "Tiền lương"},
        },
        {
            "id": "LAW-BLLD",
            "type": "Law",
            "label": "Bộ Luật Lao Động 2019",
            "properties": {
                "aliases": [
                    "BLLĐ 2019",
                    "BLLĐ 45/2019",
                    "Luật Lao Động 2019",
                    "Bộ Luật Lao Động",
                ]
            },
        },
        {
            "id": "FW-OKR",
            "type": "Framework",
            "label": "OKR",
            "properties": {"aliases": ["OKR", "Objectives and Key Results"]},
        },
        {
            "id": "STD-IFRS15",
            "type": "Standard",
            "label": "IFRS 15 — Revenue from Contracts with Customers",
            "properties": {
                "aliases": ["IFRS 15", "IFRS15", "Revenue Recognition IFRS"]
            },
        },
        {
            "id": "AAA-NEIGHBOR",
            "type": "Company",
            "label": "Neighbor Company",
            "properties": {"aliases": []},
        },
    ]
    edges = [
        {"from": "MOD-HR01", "to": "MOD-HR02", "relation": "prerequisite_of"},
        {"from": "MOD-HR02", "to": "LAW-BLLD", "relation": "regulated_by"},
        {"from": "FW-OKR", "to": "MOD-HR01", "relation": "used_in"},
        {"from": "MOD-HR02", "to": "STD-IFRS15", "relation": "implements"},
        {"from": "STD-IFRS15", "to": "AAA-NEIGHBOR", "relation": "exemplified_by"},
    ]
    (graph_dir / "nodes.json").write_text(
        json.dumps(nodes, ensure_ascii=False), encoding="utf-8"
    )
    (graph_dir / "edges.json").write_text(
        json.dumps(edges, ensure_ascii=False), encoding="utf-8"
    )
    return GraphService.load(graph_dir)


def _index() -> TfidfIndex:
    return TfidfIndex.build(
        [
            ModuleChunk(
                module_code="HR01",
                module_name="Tuyển dụng",
                domain="HR",
                section="Quản trị hiệu suất",
                source_path="docs/hr01/README.md",
                content="OKR giúp liên kết mục tiêu và kết quả then chốt.",
                related_entity_ids=["FW-OKR"],
            ),
            ModuleChunk(
                module_code="HR02",
                module_name="Tiền lương",
                domain="HR",
                section="Khung pháp lý",
                source_path="docs/hr02/README.md",
                content="Tiền lương tuân thủ Bộ Luật Lao Động và IFRS 15.",
                related_entity_ids=["LAW-BLLD", "STD-IFRS15"],
            ),
            ModuleChunk(
                module_code="HR02",
                module_name="Tiền lương",
                domain="HR",
                section="Phụ cấp",
                source_path="docs/hr02/README.md",
                content="Phụ cấp và thưởng theo quy định nội bộ.",
                related_entity_ids=[],
            ),
            ModuleChunk(
                module_code="HR02",
                module_name="Tiền lương",
                domain="HR",
                section="BHXH",
                source_path="docs/hr02/README.md",
                content="Bảo hiểm xã hội và phúc lợi bắt buộc.",
                related_entity_ids=[],
            ),
            ModuleChunk(
                module_code="HR02",
                module_name="Tiền lương",
                domain="HR",
                section="Thưởng",
                source_path="docs/hr02/README.md",
                content="Thưởng KPI và thưởng lễ tết.",
                related_entity_ids=[],
            ),
        ]
    )


@pytest.mark.parametrize(
    ("question", "expected_intent"),
    [
        ("HR02 dạy những gì?", "module_explain"),
        ("BLLĐ thay đổi ảnh hưởng module nào?", "law_impact"),
        ("OKR được dạy ở đâu?", "entity_lookup"),
        ("Lộ trình từ HR01 đến HR02?", "learning_path"),
        ("Cách liên kết mục tiêu và kết quả?", "open_qa"),
    ],
)
def test_hybrid_retriever_routes_supported_intents(
    tmp_path: Path, question: str, expected_intent: str
) -> None:
    retriever = HybridRetriever(_graph(tmp_path), _index(), max_context_chunks=8)

    result = retriever.search(question, top_k=3)

    assert result.intent == expected_intent
    assert result.citations
    assert len(result.context) <= 12_000


def test_retriever_entity_cards_use_exact_matched_entity(tmp_path: Path) -> None:
    retriever = HybridRetriever(_graph(tmp_path), _index(), max_context_chunks=8)

    result = retriever.search("IFRS 15 được dạy ở đâu?", top_k=3)

    entity_ids = {entity.id for entity in result.entities}
    assert "STD-IFRS15" in entity_ids
    assert next(entity for entity in result.entities if entity.id == "STD-IFRS15").label.startswith(
        "IFRS 15"
    )


def test_retriever_respects_max_context_chunks(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    index = _index()
    retriever = HybridRetriever(graph, index, max_context_chunks=2)

    result = retriever.search("HR02 tiền lương phụ cấp BHXH thưởng", top_k=10)

    assert len(result.citations) <= 2
    assert len(result.entities) <= 2
    relation_lines = [
        line
        for line in result.context.splitlines()
        if line.startswith("- ") and "—" in line and "→" in line
    ]
    assert len(relation_lines) <= 2


def test_retriever_prioritizes_detected_entities_within_bound(tmp_path: Path) -> None:
    retriever = HybridRetriever(_graph(tmp_path), _index(), max_context_chunks=2)

    result = retriever.search("IFRS 15 được dạy ở đâu?", top_k=5)

    assert len(result.entities) <= 2
    assert result.entities[0].id == "STD-IFRS15"


def test_learning_path_evidence_is_path_only_and_bounded(tmp_path: Path) -> None:
    graph_dir = tmp_path / "path-graph"
    graph_dir.mkdir()
    nodes = [
        {
            "id": "MOD-F01",
            "type": "Module",
            "label": "F01 — Kinh tế",
            "properties": {"code": "F01", "name": "Kinh tế"},
        },
        {
            "id": "MOD-HR01",
            "type": "Module",
            "label": "HR01 — Tuyển dụng",
            "properties": {"code": "HR01", "name": "Tuyển dụng"},
        },
        {
            "id": "MOD-HR02",
            "type": "Module",
            "label": "HR02 — Tiền lương",
            "properties": {"code": "HR02", "name": "Tiền lương"},
        },
        {
            "id": "MOD-EXTRA",
            "type": "Module",
            "label": "EX01 — Extra",
            "properties": {"code": "EX01", "name": "Extra"},
        },
        {
            "id": "FW-NOISE",
            "type": "Framework",
            "label": "Noise Framework",
            "properties": {"aliases": ["Noise"]},
        },
        {
            "id": "LAW-NOISE",
            "type": "Law",
            "label": "Noise Law",
            "properties": {"aliases": []},
        },
    ]
    edges = [
        {"from": "MOD-F01", "to": "MOD-HR01", "relation": "prerequisite_of"},
        {"from": "MOD-HR01", "to": "MOD-HR02", "relation": "prerequisite_of"},
        {"from": "MOD-F01", "to": "MOD-EXTRA", "relation": "relates_to"},
        {"from": "FW-NOISE", "to": "MOD-HR01", "relation": "used_in"},
        {"from": "MOD-HR02", "to": "LAW-NOISE", "relation": "regulated_by"},
    ]
    (graph_dir / "nodes.json").write_text(
        json.dumps(nodes, ensure_ascii=False), encoding="utf-8"
    )
    (graph_dir / "edges.json").write_text(
        json.dumps(edges, ensure_ascii=False), encoding="utf-8"
    )
    graph = GraphService.load(graph_dir)
    path_context = graph.path_context("F01", "HR02")
    retriever = HybridRetriever(graph, _index(), max_context_chunks=3)

    result = retriever.search("Lộ trình từ F01 đến HR02", top_k=5)

    assert result.intent == "learning_path"
    assert {entity.id for entity in path_context.entities} == {
        "MOD-F01",
        "MOD-HR01",
        "MOD-HR02",
    }
    assert "FW-NOISE" not in {entity.id for entity in path_context.entities}
    assert "LAW-NOISE" not in {entity.id for entity in path_context.entities}
    assert "MOD-EXTRA" not in {entity.id for entity in path_context.entities}
    assert {(r.from_id, r.to_id, r.type) for r in path_context.relations} == {
        ("MOD-F01", "MOD-HR01", "prerequisite_of"),
        ("MOD-HR01", "MOD-HR02", "prerequisite_of"),
    }
    assert len(result.entities) <= 3
    assert {entity.id for entity in result.entities} <= {
        "MOD-F01",
        "MOD-HR01",
        "MOD-HR02",
    }
    assert "FW-NOISE" not in {entity.id for entity in result.entities}
    assert len(result.relations) <= 3
    for relation in result.relations:
        assert {relation.from_id, relation.to_id} <= {
            "MOD-F01",
            "MOD-HR01",
            "MOD-HR02",
        }


def _settings(tmp_path: Path, api_key: str) -> Settings:
    return Settings(
        app_root=tmp_path,
        repo_root=tmp_path,
        docs_dir=tmp_path,
        schema_dir=tmp_path,
        graph_dir=tmp_path,
        index_dir=tmp_path,
        gemini_api_key=api_key,
        gemini_model="gemini-test",
    )


def test_chat_service_uses_grounded_gemini_answer(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "key=valid-gemini-key" in str(request.url)
        assert "CHỈ dùng ngữ cảnh" in request.content.decode()
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": "Câu trả lời Gemini [HR02]."}]}}
                ]
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    llm = GeminiLLM(_settings(tmp_path, "valid-gemini-key"), client=client)
    service = ChatService(
        HybridRetriever(_graph(tmp_path), _index(), max_context_chunks=8), llm
    )

    async def run() -> ChatResponse:
        response = await service.answer("HR02 dạy những gì?", top_k=2)
        await client.aclose()
        return response

    response = asyncio.run(run())

    assert response.answer == "Câu trả lời Gemini [HR02]."
    assert response.llm_backend == "gemini"
    assert response.fallback_note is None


def test_chat_service_falls_back_on_truncated_gemini_answer(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {"parts": [{"text": "Câu trả lời bị cắt giữa chừng."}]},
                        "finishReason": "MAX_TOKENS",
                    }
                ]
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    llm = GeminiLLM(_settings(tmp_path, "valid-gemini-key"), client=client)
    service = ChatService(
        HybridRetriever(_graph(tmp_path), _index(), max_context_chunks=8), llm
    )

    async def run() -> ChatResponse:
        response = await service.answer("HR02 dạy những gì?", top_k=2)
        await client.aclose()
        return response

    response = asyncio.run(run())

    assert response.llm_backend == "extractive"
    assert "Khung pháp lý" in response.answer or "handbook" in response.answer.lower()
    assert response.fallback_note is not None


def test_chat_service_falls_back_on_gemini_quota_error(tmp_path: Path) -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(429, json={"error": {"message": "quota"}})
        )
    )
    llm = GeminiLLM(_settings(tmp_path, "valid-gemini-key"), client=client)
    service = ChatService(
        HybridRetriever(_graph(tmp_path), _index(), max_context_chunks=8), llm
    )

    async def run() -> ChatResponse:
        response = await service.answer("BLLĐ ảnh hưởng module nào?", top_k=2)
        await client.aclose()
        return response

    response = asyncio.run(run())

    assert response.llm_backend == "extractive"
    assert "Khung pháp lý" in response.answer
    assert response.fallback_note is not None
    assert response.entities
