from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4_000)
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("message")
    @classmethod
    def normalize_message(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("message must not be blank")
        return normalized


class Citation(BaseModel):
    module_code: str
    module_name: str
    section: str
    source_path: str
    score: float = Field(ge=0.0)
    snippet: str


class EntityCard(BaseModel):
    id: str
    type: str
    label: str
    aliases: list[str] = Field(default_factory=list)
    properties: dict[str, object] = Field(default_factory=dict)


class RelationCard(BaseModel):
    type: str
    from_id: str
    to_id: str
    label: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    entities: list[EntityCard] = Field(default_factory=list)
    relations: list[RelationCard] = Field(default_factory=list)
    source_title: str = "Business OS Handbook"
    retrieval_backend: Literal["hybrid_graph_tfidf"] = "hybrid_graph_tfidf"
    llm_backend: Literal["gemini", "extractive"]
    fallback_note: str | None = None
    intent: str = "open_qa"


class HealthResponse(BaseModel):
    ready: bool
    graph_loaded: bool
    index_ready: bool
    llm_backend: Literal["gemini", "extractive"]
    node_count: int = 0
    edge_count: int = 0
    chunk_count: int = 0
    hints: list[str] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: str
    detail: str


class GraphNodeView(BaseModel):
    id: str
    type: str
    label: str
    aliases: list[str] = Field(default_factory=list)


class GraphEdgeView(BaseModel):
    from_id: str
    to_id: str
    relation: str


class GraphSliceResponse(BaseModel):
    mode: Literal["subgraph", "full"]
    nodes: list[GraphNodeView] = Field(default_factory=list)
    edges: list[GraphEdgeView] = Field(default_factory=list)
    truncated: bool = False
    node_count: int = 0
    edge_count: int = 0


class ModuleSummary(BaseModel):
    code: str
    name: str
    domain: str = ""
    status: str = ""
    source_path: str = ""


class ModuleSection(BaseModel):
    section: str
    source_path: str


class ModuleDetailResponse(BaseModel):
    code: str
    name: str
    domain: str = ""
    status: str = ""
    source_path: str = ""
    sections: list[ModuleSection] = Field(default_factory=list)


class ModuleListResponse(BaseModel):
    modules: list[ModuleSummary] = Field(default_factory=list)
    count: int = 0
