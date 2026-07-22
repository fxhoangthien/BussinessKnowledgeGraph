from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    EntityCard,
    GraphSliceResponse,
    HealthResponse,
    ModuleDetailResponse,
    ModuleListResponse,
)
from app.services.chat_service import ChatService
from app.services.graph import GraphService
from rag.core import TfidfIndex


router = APIRouter(prefix="/api/v1")


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    graph: GraphService | None = getattr(request.app.state, "graph", None)
    index: TfidfIndex | None = getattr(request.app.state, "index", None)
    hints: list[str] = list(getattr(request.app.state, "startup_hints", []))
    return HealthResponse(
        ready=graph is not None and index is not None,
        graph_loaded=graph is not None,
        index_ready=index is not None,
        llm_backend=request.app.state.settings.llm_backend,
        node_count=graph.node_count if graph else 0,
        edge_count=graph.edge_count if graph else 0,
        chunk_count=index.chunk_count if index else 0,
        hints=hints,
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, request: Request) -> ChatResponse | JSONResponse:
    service: ChatService | None = getattr(request.app.state, "chat_service", None)
    if service is None:
        return JSONResponse(
            status_code=503,
            content={
                "error": "service_unavailable",
                "detail": "Graph or index is unavailable; check /api/v1/health.",
            },
        )
    return await service.answer(payload.message, payload.top_k)


@router.get("/entities/{entity_id}", response_model=EntityCard)
async def entity(entity_id: str, request: Request) -> EntityCard | JSONResponse:
    graph: GraphService | None = getattr(request.app.state, "graph", None)
    if graph is None:
        return JSONResponse(
            status_code=503,
            content={
                "error": "service_unavailable",
                "detail": "Graph is unavailable; check /api/v1/health.",
            },
        )
    card = graph.entity_card(entity_id)
    if card is None:
        return JSONResponse(
            status_code=404,
            content={"error": "not_found", "detail": f"Unknown entity: {entity_id}"},
        )
    return card


@router.get("/graph", response_model=GraphSliceResponse)
async def graph_slice(
    request: Request,
    mode: str = "subgraph",
    seed_ids: str = "",
    depth: int = 1,
    types: str = "",
    limit: int = 120,
) -> GraphSliceResponse | JSONResponse:
    graph: GraphService | None = getattr(request.app.state, "graph", None)
    if graph is None:
        return JSONResponse(
            status_code=503,
            content={
                "error": "service_unavailable",
                "detail": "Graph is unavailable; check /api/v1/health.",
            },
        )
    seeds = [part.strip() for part in seed_ids.split(",") if part.strip()]
    type_list = [part.strip() for part in types.split(",") if part.strip()]
    return graph.slice_graph(
        mode=mode,
        seed_ids=seeds,
        depth=depth,
        types=type_list or None,
        limit=limit,
    )


@router.get("/modules", response_model=ModuleListResponse)
async def list_modules(
    request: Request,
    q: str = "",
    limit: int = 50,
) -> ModuleListResponse | JSONResponse:
    index: TfidfIndex | None = getattr(request.app.state, "index", None)
    if index is None:
        return JSONResponse(
            status_code=503,
            content={
                "error": "service_unavailable",
                "detail": "Index is unavailable; check /api/v1/health.",
            },
        )
    return index.list_modules(q=q, limit=limit)


@router.get("/modules/{code}", response_model=ModuleDetailResponse)
async def module_detail(
    code: str, request: Request
) -> ModuleDetailResponse | JSONResponse:
    index: TfidfIndex | None = getattr(request.app.state, "index", None)
    if index is None:
        return JSONResponse(
            status_code=503,
            content={
                "error": "service_unavailable",
                "detail": "Index is unavailable; check /api/v1/health.",
            },
        )
    detail = index.module_detail(code)
    if detail is None:
        return JSONResponse(
            status_code=404,
            content={"error": "not_found", "detail": f"Unknown module: {code}"},
        )
    return detail
