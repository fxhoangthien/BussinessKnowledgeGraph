# Business Ontology Chatbot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local FastAPI Hybrid GraphRAG chatbot over the Business OS ontology and completed handbook modules.

**Architecture:** The existing Node builder produces a JSON property graph. A new Python app loads that graph, builds a section-aware TF-IDF index over complete modules, performs rule-based graph intent/entity resolution, merges graph and text evidence, and uses Gemini with an extractive fallback. A dependency-free editorial UI renders answers, entity cards, relation chips, and module citations.

**Tech Stack:** Python 3.10+, FastAPI, Pydantic v2, scikit-learn, joblib, PyYAML, HTTPX, vanilla HTML/CSS/JavaScript.

## Global Constraints

- New production code stays under `business-ontology-chatbot/`.
- Existing `schema/`, `docs/`, `graph/`, and Node tools are read-only inputs.
- Only complete/non-placeholder modules enter the text index.
- No Neo4j, Chroma, frontend framework, CDN dependency, streaming, auth, or chat history in v1.
- All generated answers must be grounded in graph facts or indexed module sections.
- No git commit unless the user explicitly requests it.

---

### Task 1: Project scaffold and typed configuration

**Files:** Create `.env.example`, `.gitignore`, `requirements.txt`, `config.yaml`, package `__init__.py` files, `app/config.py`, and `app/schemas/chat.py`.

**Produces:** Cached `Settings`; Pydantic `ChatRequest`, `ChatResponse`, `Citation`, `EntityCard`, `RelationCard`, and `HealthResponse`.

- [ ] Write schema/config tests for path resolution, placeholder keys, and request bounds.
- [ ] Run tests and confirm failure before implementation.
- [ ] Implement typed configuration and schemas.
- [ ] Run tests and confirm pass.

### Task 2: Section-aware module index

**Files:** Create `rag/core.py`, `scripts/index_modules.py`, `tests/test_index.py`.

**Produces:** `ModuleChunk`, `parse_module()`, `build_chunks()`, and persisted `TfidfIndex` with `search(query, top_k, module_codes=None)`.

- [ ] Test frontmatter parsing, pending-module exclusion, heading chunks, metadata, and TF-IDF search.
- [ ] Implement parser and index persistence.
- [ ] Run index tests.
- [ ] Build `data/index/` from complete modules.

### Task 3: Graph loader and structured queries

**Files:** Create `app/services/graph.py`, `scripts/validate_graph.py`, `tests/test_graph.py`.

**Produces:** `GraphService.load()`, `resolve_entities()`, `module_context()`, `entity_context()`, `shortest_path()`, and `validate()`.

- [ ] Test aliases, module lookup, law impact, entity/module relations, path detection, and dangling edges.
- [ ] Implement in-memory node/edge indexes and safe graph payload models.
- [ ] Run graph tests.
- [ ] Build and validate root graph JSON.

### Task 4: Hybrid orchestration and Gemini fallback

**Files:** Create `app/services/retriever.py`, `app/services/llm.py`, `app/services/chat_service.py`, `tests/test_chat_service.py`.

**Produces:** `HybridRetriever.search()`, intent detection, bounded graph/text context, grounded Gemini generation, and extractive fallback.

- [ ] Test module, law, entity, learning-path, and open-QA routing.
- [ ] Test Gemini success and HTTP/quota fallback without network calls.
- [ ] Implement hybrid evidence merging and response card/citation assembly.
- [ ] Run service tests.

### Task 5: FastAPI app and JSON error handling

**Files:** Create `app/main.py`, `app/routers/chat.py`, `tests/test_api.py`.

**Produces:** `GET /`, `GET /api/v1/health`, `POST /api/v1/chat`, and `GET /api/v1/entities/{entity_id}`.

- [ ] Test health readiness, chat validation/503 behavior, entity 404, and static page.
- [ ] Implement lifespan loading and centralized JSON-safe errors.
- [ ] Run API tests.

### Task 6: Editorial ontology UI

**Files:** Create `static/index.html`, `tests/test_static_ui.py`.

**Produces:** Responsive chat with safe Markdown, entity cards, relation chips, module/section citations, accessible controls, loading and errors.

- [ ] Write static contract tests for API payload rendering and escaping order.
- [ ] Implement the UI by adapting the verified Qui Nhơn editorial patterns.
- [ ] Run static UI tests.

### Task 7: Integration and documentation

**Files:** Create `README.md`; update `.gitignore` only if generated artifacts require it.

- [ ] Document install, graph build, index build, server start, API examples, and Gemini configuration.
- [ ] Run complete unit suite.
- [ ] Run graph build, index build, validation, API health, representative hybrid chat smoke tests, and live static-page check.
- [ ] Check lints on all edited Python/HTML files and record any known limitations.
