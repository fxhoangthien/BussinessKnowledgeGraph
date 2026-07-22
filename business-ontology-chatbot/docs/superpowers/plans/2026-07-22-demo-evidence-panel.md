# Demo Evidence Panel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a split demo UI (chat left, Evidence/Graph/Modules right) plus read-only graph and modules APIs so stakeholders can see what grounds each chatbot answer.

**Architecture:** Keep `POST /api/v1/chat` unchanged. Extend `GraphService` and `TfidfIndex` with slice/list helpers, expose them via new FastAPI routes, and refactor `static/index.html` into a two-column demo shell with a vanilla SVG force graph (no CDN).

**Tech Stack:** Python 3.10+, FastAPI, Pydantic v2, existing in-memory graph + TF-IDF index, vanilla HTML/CSS/JS.

## Global Constraints

- Production changes stay under `business-ontology-chatbot/` (except docs already living there).
- No Neo4j, no CDN, no frontend framework, no streaming/auth/multi-turn.
- `POST /api/v1/chat` request/response schema stays unchanged.
- Preserve editorial tokens (`--paper`, `--navy`, `--gold`) and Vietnamese UI copy.
- Graph full mode default node cap is **120** (hard max **300**); subgraph depth default **1**, max **2**.
- No git commit unless the user explicitly requests it (omit commit steps unless asked).

## File map

| File | Responsibility |
|------|----------------|
| `app/schemas/chat.py` | Add `GraphNodeView`, `GraphEdgeView`, `GraphSliceResponse`, `ModuleSummary`, `ModuleSection`, `ModuleDetailResponse`, `ModuleListResponse` |
| `app/services/graph.py` | Add `slice_graph(mode, seed_ids, depth, types, limit)` |
| `rag/core.py` | Add `TfidfIndex.list_modules(q, limit)` and `module_detail(code)` |
| `app/routers/chat.py` | Add `GET /graph`, `GET /modules`, `GET /modules/{code}` |
| `static/index.html` | Split layout + Evidence/Graph/Modules panel + SVG graph |
| `tests/test_graph.py` | Unit tests for `slice_graph` |
| `tests/test_index.py` | Unit tests for module list/detail |
| `tests/test_api.py` | Integration tests for new routes |
| `tests/test_static_ui.py` | Contract tests for split panel + API hooks |
| `README.md` | Document demo panel + new endpoints |

---

### Task 1: Response schemas for graph and modules

**Files:**
- Modify: `business-ontology-chatbot/app/schemas/chat.py`
- Test: `business-ontology-chatbot/tests/test_config_schemas.py` (append cases) or create `tests/test_demo_schemas.py` if that file is already crowded

**Interfaces:**
- Consumes: existing Pydantic patterns in `chat.py`
- Produces:
  - `GraphNodeView(id: str, type: str, label: str, aliases: list[str] = [])`
  - `GraphEdgeView(from_id: str, to_id: str, relation: str)`
  - `GraphSliceResponse(mode: Literal["subgraph","full"], nodes: list[GraphNodeView], edges: list[GraphEdgeView], truncated: bool, node_count: int, edge_count: int)`
  - `ModuleSummary(code: str, name: str, domain: str, status: str, source_path: str)`
  - `ModuleSection(section: str, source_path: str)`
  - `ModuleDetailResponse(code: str, name: str, domain: str, status: str, source_path: str, sections: list[ModuleSection])`
  - `ModuleListResponse(modules: list[ModuleSummary], count: int)`

- [ ] **Step 1: Write failing schema tests**

```python
from app.schemas.chat import GraphSliceResponse, ModuleDetailResponse, ModuleListResponse


def test_graph_slice_response_counts_match_lists() -> None:
    payload = GraphSliceResponse(
        mode="subgraph",
        nodes=[{"id": "A", "type": "Law", "label": "A", "aliases": []}],
        edges=[],
        truncated=False,
        node_count=1,
        edge_count=0,
    )
    assert payload.node_count == 1
    assert payload.nodes[0].id == "A"


def test_module_list_and_detail_shapes() -> None:
    listing = ModuleListResponse(
        modules=[
            {
                "code": "HR02",
                "name": "Tiền lương",
                "domain": "HR",
                "status": "complete",
                "source_path": "docs/hr/HR02/README.md",
            }
        ],
        count=1,
    )
    assert listing.count == 1
    detail = ModuleDetailResponse(
        code="HR02",
        name="Tiền lương",
        domain="HR",
        status="complete",
        source_path="docs/hr/HR02/README.md",
        sections=[{"section": "Khung pháp lý", "source_path": "docs/hr/HR02/README.md"}],
    )
    assert detail.sections[0].section == "Khung pháp lý"
```

- [ ] **Step 2: Run tests — expect import/attribute failures**

Run: `cd business-ontology-chatbot && .venv\Scripts\python.exe -m pytest tests/test_demo_schemas.py -v`  
(or the file you appended to)  
Expected: FAIL (`GraphSliceResponse` / `ModuleListResponse` not defined)

- [ ] **Step 3: Implement schemas in `app/schemas/chat.py`**

Append after `ErrorResponse`:

```python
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
```

- [ ] **Step 4: Run tests — expect PASS**

Run: same pytest command as Step 2  
Expected: PASS

---

### Task 2: `GraphService.slice_graph`

**Files:**
- Modify: `business-ontology-chatbot/app/services/graph.py`
- Modify: `business-ontology-chatbot/tests/test_graph.py`

**Interfaces:**
- Consumes: existing `GraphService.nodes`, `_adjacent_edges`, `_entity_card`
- Produces: `GraphService.slice_graph(mode: str, seed_ids: Sequence[str], depth: int = 1, types: Sequence[str] | None = None, limit: int = 120) -> GraphSliceResponse`

Behavior rules (must match tests):
1. `mode="subgraph"`: BFS from known seeds up to `depth` hops; include only edges whose both endpoints are in the selected node set.
2. Unknown seed ids are ignored (do not 404 at service layer).
3. `mode="full"`: start from all nodes (optionally filter by `types`); if `seed_ids` present, prefer keeping seed neighborhood when applying `limit`.
4. Clamp `depth` to `1..2`, `limit` to `1..300` (caller may also clamp; service should still be safe).
5. Set `truncated=True` when more nodes existed than returned.
6. Node views use aliases from properties; never expose raw `properties` blob in the slice response.
7. Stable ordering: selected node ids sorted; edges sorted by `(from_id, relation, to_id)`.

- [ ] **Step 1: Write failing tests in `tests/test_graph.py`**

Reuse `_write_graph` fixture already in the file. Append:

```python
from app.schemas.chat import GraphSliceResponse


def test_slice_graph_subgraph_includes_one_hop_neighbors(tmp_path: Path) -> None:
    _write_graph(tmp_path)
    graph = GraphService.load(tmp_path)
    result = graph.slice_graph(mode="subgraph", seed_ids=["MOD-HR02"], depth=1, limit=120)
    assert isinstance(result, GraphSliceResponse)
    ids = {node.id for node in result.nodes}
    assert "MOD-HR02" in ids
    assert "LAW-BLLD" in ids  # regulated_by neighbor
    assert "MOD-HR01" in ids  # prerequisite neighbor
    assert any(e.relation == "regulated_by" for e in result.edges)
    assert result.truncated is False
    assert result.node_count == len(result.nodes)


def test_slice_graph_full_respects_type_filter_and_limit(tmp_path: Path) -> None:
    _write_graph(tmp_path)
    graph = GraphService.load(tmp_path)
    result = graph.slice_graph(
        mode="full",
        seed_ids=[],
        types=["Module"],
        limit=1,
    )
    assert result.mode == "full"
    assert len(result.nodes) == 1
    assert result.nodes[0].type == "Module"
    assert result.truncated is True


def test_slice_graph_ignores_unknown_seeds(tmp_path: Path) -> None:
    _write_graph(tmp_path)
    graph = GraphService.load(tmp_path)
    result = graph.slice_graph(mode="subgraph", seed_ids=["MISSING"], depth=1)
    assert result.nodes == []
    assert result.edges == []
```

- [ ] **Step 2: Run tests — expect FAIL**

Run: `cd business-ontology-chatbot && .venv\Scripts\python.exe -m pytest tests/test_graph.py::test_slice_graph_subgraph_includes_one_hop_neighbors tests/test_graph.py::test_slice_graph_full_respects_type_filter_and_limit tests/test_graph.py::test_slice_graph_ignores_unknown_seeds -v`  
Expected: FAIL (`slice_graph` missing)

- [ ] **Step 3: Implement `slice_graph` on `GraphService`**

Add imports for `Sequence` and schema types, then:

```python
def slice_graph(
    self,
    mode: str,
    seed_ids: Sequence[str],
    depth: int = 1,
    types: Sequence[str] | None = None,
    limit: int = 120,
) -> GraphSliceResponse:
    from app.schemas.chat import GraphEdgeView, GraphNodeView, GraphSliceResponse

    resolved_mode = "full" if mode == "full" else "subgraph"
    depth = max(1, min(int(depth), 2))
    limit = max(1, min(int(limit), 300))
    type_filter = {t.strip() for t in (types or []) if t and t.strip()} or None

    def allowed(node_id: str) -> bool:
        node = self.nodes.get(node_id)
        if node is None:
            return False
        if type_filter is None:
            return True
        return node.type in type_filter

    selected: set[str] = set()
    if resolved_mode == "subgraph":
        seeds = [sid for sid in seed_ids if sid in self.nodes]
        frontier = set(seeds)
        selected.update(seeds)
        for _ in range(depth):
            nxt: set[str] = set()
            for node_id in frontier:
                for edge in self._adjacent_edges.get(node_id, []):
                    for endpoint in (edge.from_id, edge.to_id):
                        if endpoint in self.nodes and endpoint not in selected:
                            nxt.add(endpoint)
            selected.update(nxt)
            frontier = nxt
    else:
        selected = {node_id for node_id in self.nodes if allowed(node_id)}
        # Prefer seed neighborhood when truncating
        preferred: list[str] = []
        seen: set[str] = set()
        for sid in seed_ids:
            if sid in selected and sid not in seen:
                preferred.append(sid)
                seen.add(sid)
        for sid in list(preferred):
            for edge in self._adjacent_edges.get(sid, []):
                for endpoint in (edge.from_id, edge.to_id):
                    if endpoint in selected and endpoint not in seen:
                        preferred.append(endpoint)
                        seen.add(endpoint)
        remainder = sorted(selected - seen)
        ordered = preferred + remainder
        truncated = len(ordered) > limit
        ordered = ordered[:limit]
        selected = set(ordered)

    if resolved_mode == "subgraph":
        ordered_ids = sorted(selected)
        truncated = len(ordered_ids) > limit
        ordered_ids = ordered_ids[:limit]
        selected = set(ordered_ids)
    else:
        ordered_ids = sorted(selected)

    nodes = [
        GraphNodeView(
            id=node.id,
            type=node.type,
            label=node.label,
            aliases=(
                [str(a) for a in node.properties.get("aliases", [])]
                if isinstance(node.properties.get("aliases", []), list)
                else []
            ),
        )
        for node_id in ordered_ids
        for node in [self.nodes[node_id]]
    ]
    edge_views: list[GraphEdgeView] = []
    for edge in self.edges:
        if edge.from_id in selected and edge.to_id in selected:
            edge_views.append(
                GraphEdgeView(
                    from_id=edge.from_id,
                    to_id=edge.to_id,
                    relation=edge.relation,
                )
            )
    edge_views.sort(key=lambda e: (e.from_id, e.relation, e.to_id))
    return GraphSliceResponse(
        mode=resolved_mode,  # type: ignore[arg-type]
        nodes=nodes,
        edges=edge_views,
        truncated=truncated,
        node_count=len(nodes),
        edge_count=len(edge_views),
    )
```

Keep the implementation DRY with the file’s style; the snippet above is the required behavior contract — refine imports/`Literal` casting as needed so mypy/runtime stay clean.

- [ ] **Step 4: Run tests — expect PASS**

Run: same pytest selection as Step 2  
Expected: PASS  
Also run: `pytest tests/test_graph.py -v` to ensure no regressions.

---

### Task 3: Module list/detail on `TfidfIndex`

**Files:**
- Modify: `business-ontology-chatbot/rag/core.py`
- Modify: `business-ontology-chatbot/tests/test_index.py`

**Interfaces:**
- Consumes: `self.chunks: list[ModuleChunk]`
- Produces:
  - `TfidfIndex.list_modules(q: str = "", limit: int = 50) -> ModuleListResponse`
  - `TfidfIndex.module_detail(code: str) -> ModuleDetailResponse | None`

Rules:
1. Complete modules only (chunks already come from complete modules).
2. Group by `module_code`; `name`/`domain`/`source_path` from first chunk of that code.
3. `status` is always `"complete"` for indexed modules.
4. `q` filters casefold match on code or name.
5. `limit` clamped `1..200`; default 50.
6. Detail sections: unique `section` values in first-seen order; 404 handled at router when `None`.

- [ ] **Step 1: Write failing tests**

```python
def test_list_modules_filters_and_limits(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    _write_module(docs / "a" / "README.md", "HR01", "Tuyển dụng", "complete", "## A\n\nx")
    _write_module(docs / "b" / "README.md", "HR02", "Tiền lương", "complete", "## B\n\ny")
    index = TfidfIndex.build(list(build_chunks(docs)))
    listing = index.list_modules(q="hr02", limit=10)
    assert listing.count == 1
    assert listing.modules[0].code == "HR02"
    assert listing.modules[0].status == "complete"


def test_module_detail_dedupes_sections(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    _write_module(
        docs / "a" / "README.md",
        "HR02",
        "Tiền lương",
        "complete",
        "## Khung\n\na\n## Khung\n\nb\n## Lương\n\nc",
    )
    index = TfidfIndex.build(list(build_chunks(docs)))
    detail = index.module_detail("HR02")
    assert detail is not None
    sections = [s.section for s in detail.sections]
    assert sections.count("Khung") == 1
    assert "Lương" in sections
    assert index.module_detail("NOPE") is None
```

Adapt `_write_module` / `build_chunks` imports to match existing `test_index.py` helpers.

- [ ] **Step 2: Run tests — expect FAIL**

Run: `pytest tests/test_index.py::test_list_modules_filters_and_limits tests/test_index.py::test_module_detail_dedupes_sections -v`  
Expected: FAIL (`list_modules` missing)

- [ ] **Step 3: Implement helpers on `TfidfIndex`**

```python
def list_modules(self, q: str = "", limit: int = 50) -> "ModuleListResponse":
    from app.schemas.chat import ModuleListResponse, ModuleSummary

    limit = max(1, min(int(limit), 200))
    needle = q.strip().casefold()
    by_code: dict[str, ModuleSummary] = {}
    for chunk in self.chunks:
        if chunk.module_code in by_code:
            continue
        summary = ModuleSummary(
            code=chunk.module_code,
            name=chunk.module_name,
            domain=chunk.domain,
            status="complete",
            source_path=chunk.source_path,
        )
        if needle and needle not in summary.code.casefold() and needle not in summary.name.casefold():
            continue
        by_code[chunk.module_code] = summary
    modules = sorted(by_code.values(), key=lambda m: m.code)[:limit]
    return ModuleListResponse(modules=modules, count=len(modules))


def module_detail(self, code: str) -> "ModuleDetailResponse | None":
    from app.schemas.chat import ModuleDetailResponse, ModuleSection

    normalized = code.strip()
    chunks = [c for c in self.chunks if c.module_code.casefold() == normalized.casefold()]
    if not chunks:
        return None
    first = chunks[0]
    sections: list[ModuleSection] = []
    seen: set[str] = set()
    for chunk in chunks:
        if chunk.section in seen:
            continue
        seen.add(chunk.section)
        sections.append(ModuleSection(section=chunk.section, source_path=chunk.source_path))
    return ModuleDetailResponse(
        code=first.module_code,
        name=first.module_name,
        domain=first.domain,
        status="complete",
        source_path=first.source_path,
        sections=sections,
    )
```

Avoid circular imports at module top-level: keep schema imports inside methods (same pattern optional) **or** move schemas import at top if `rag.core` already cannot import `app` — prefer top-level `from app.schemas.chat import ...` only if tests already allow `rag` → `app` dependency. If circular import appears, define thin dataclasses in `rag/core.py` and map to Pydantic in the router instead. **Preferred for this codebase:** keep list/detail logic returning plain dicts/dataclasses in `rag/core.py` and construct Pydantic models in the router — if `from app.schemas.chat` inside `rag.core` fails, switch to:

```python
@dataclass(frozen=True, slots=True)
class ModuleSummaryData:
    code: str
    name: str
    domain: str
    status: str
    source_path: str
```

…and map in the router. Pick one approach in implementation and keep tests asserting on field values either way.

- [ ] **Step 4: Run tests — expect PASS**

Run: `pytest tests/test_index.py -v`  
Expected: PASS

---

### Task 4: Wire FastAPI routes

**Files:**
- Modify: `business-ontology-chatbot/app/routers/chat.py`
- Modify: `business-ontology-chatbot/tests/test_api.py`

**Interfaces:**
- Consumes: `request.app.state.graph`, `request.app.state.index`, `GraphService.slice_graph`, `TfidfIndex.list_modules` / `module_detail`
- Produces:
  - `GET /api/v1/graph?mode=&seed_ids=&depth=&types=&limit=`
  - `GET /api/v1/modules?q=&limit=`
  - `GET /api/v1/modules/{code}`

- [ ] **Step 1: Extend `_write_ready_data` and add failing API tests**

Update graph fixture to include a second node + edge so subgraph tests are meaningful. Append:

```python
def test_graph_and_modules_endpoints(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    _write_ready_data(settings)
    app = create_app(settings)
    with TestClient(app) as client:
        unavailable_without = None  # placeholder removed below
        graph = client.get("/api/v1/graph", params={"mode": "subgraph", "seed_ids": "MOD-HR02", "depth": 1})
        modules = client.get("/api/v1/modules", params={"q": "HR", "limit": 10})
        detail = client.get("/api/v1/modules/HR02")
        missing = client.get("/api/v1/modules/NOPE")
    assert graph.status_code == 200
    body = graph.json()
    assert body["mode"] == "subgraph"
    assert body["node_count"] == len(body["nodes"])
    assert modules.status_code == 200
    assert modules.json()["count"] >= 1
    assert detail.status_code == 200
    assert detail.json()["code"] == "HR02"
    assert missing.status_code == 404
    assert missing.json()["error"] == "not_found"


def test_graph_and_modules_503_when_unavailable(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path))
    with TestClient(app) as client:
        assert client.get("/api/v1/graph").status_code == 503
        assert client.get("/api/v1/modules").status_code == 503
```

- [ ] **Step 2: Run tests — expect FAIL (404 on new paths)**

Run: `pytest tests/test_api.py::test_graph_and_modules_endpoints tests/test_api.py::test_graph_and_modules_503_when_unavailable -v`  
Expected: FAIL

- [ ] **Step 3: Implement routes in `app/routers/chat.py`**

```python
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
```

Import the new schema types at the top of the router file.

- [ ] **Step 4: Run full API suite — expect PASS**

Run: `pytest tests/test_api.py -v`  
Expected: PASS

---

### Task 5: Update static UI contract tests (fail first)

**Files:**
- Modify: `business-ontology-chatbot/tests/test_static_ui.py`

**Interfaces:**
- Consumes: future `static/index.html` markup/JS names
- Produces: failing contract that drives Task 6

Required new assertions:
1. Split shell: `class="demo-layout"`, `class="demo-panel"`, tabs `Evidence` / `Graph` / `Modules` (Vietnamese labels OK: `Bằng chứng` / `Đồ thị` / `Modules` — pick one set and use consistently; **use:** `Bằng chứng`, `Đồ thị`, `Modules`).
2. `fetch('/api/v1/graph'` and `fetch('/api/v1/modules'` present.
3. `renderBotAnswer` no longer embeds full `renderEntities` / `renderRelations` / `renderCitations` blocks; instead includes a cue like `Chi tiết ở panel phải` and calls `updateEvidencePanel` (or equivalent named function).
4. Functions exist: `updateEvidencePanel`, `renderGraph`, `loadModules`.
5. Responsive rule includes `@media (max-width: 960px)`.
6. Still no CDN / external script src.
7. Existing escapeHtml / accessibility tests remain valid; update `ApiContractTests.test_bot_answer_renders_all_payload_sections` accordingly.

- [ ] **Step 1: Rewrite the affected contract tests**

Replace `test_bot_answer_renders_all_payload_sections` with:

```python
def test_bot_answer_defers_evidence_to_panel(self) -> None:
    bot = _extract_function("renderBotAnswer")
    self.assertIn("renderMarkdown(data.answer)", bot)
    self.assertIn("panel phải", bot)
    self.assertNotIn("renderEntities(data.entities)", bot)
    self.assertNotIn("renderCitations(data.citations)", bot)


def test_demo_panel_shell_and_apis(self) -> None:
    for token in (
        'class="demo-layout"',
        'class="demo-panel"',
        "Bằng chứng",
        "Đồ thị",
        "Modules",
        "fetch('/api/v1/graph'",
        "fetch('/api/v1/modules'",
        "function updateEvidencePanel(",
        "function renderGraph(",
        "function loadModules(",
        "@media (max-width: 960px)",
    ):
        self.assertIn(token, HTML)
```

Keep entity/citation escape tests but point them at `updateEvidencePanel` / shared render helpers that the panel uses (same `renderEntities` functions may move to panel rendering — if still present as helpers, keep escape tests; if renamed, update `_extract_function` targets).

- [ ] **Step 2: Run static UI tests — expect FAIL**

Run: `pytest tests/test_static_ui.py -v`  
Expected: FAIL on new tokens / deferred evidence

---

### Task 6: Implement split demo UI

**Files:**
- Modify: `business-ontology-chatbot/static/index.html`

**Interfaces:**
- Consumes: `POST /api/v1/chat`, `GET /api/v1/graph`, `GET /api/v1/modules`, `GET /api/v1/modules/{code}`
- Produces: working demo shell matching Task 5 contracts

- [ ] **Step 1: Restructure markup**

```html
<main class="page">
  <header class="masthead">…</header>
  <div class="demo-layout">
    <section class="chat-shell" aria-label="Cuộc trò chuyện">…</section>
    <aside class="demo-panel" aria-label="Nguồn trả lời">
      <div class="panel-tabs" role="tablist">
        <button type="button" role="tab" id="tab-evidence" aria-selected="true">Bằng chứng</button>
        <button type="button" role="tab" id="tab-graph" aria-selected="false">Đồ thị</button>
        <button type="button" role="tab" id="tab-modules" aria-selected="false">Modules</button>
      </div>
      <div id="panel-evidence" role="tabpanel">…placeholder…</div>
      <div id="panel-graph" role="tabpanel" hidden>
        <div class="graph-toolbar">
          <button type="button" id="btn-expand-graph">Mở rộng toàn đồ thị</button>
          <button type="button" id="btn-subgraph" hidden>Quay về subgraph câu hỏi</button>
        </div>
        <svg id="graph-canvas" …></svg>
        <div id="graph-detail"></div>
      </div>
      <div id="panel-modules" role="tabpanel" hidden>
        <input id="module-q" type="search" placeholder="Tìm module…" />
        <div id="module-list"></div>
        <div id="module-detail"></div>
      </div>
    </aside>
  </div>
</main>
```

CSS essentials:
- `.demo-layout { display:grid; grid-template-columns: 1.2fr 1fr; gap: 1rem; min-height: … }`
- `@media (max-width: 960px) { .demo-layout { grid-template-columns: 1fr; } }`
- Reuse existing card/chip styles inside the Evidence panel.

- [ ] **Step 2: Wire JS state and Evidence panel**

```javascript
let latestChat = null;
let graphMode = 'subgraph';
let lastSeedIds = [];

function updateEvidencePanel(data, errorText) {
  const root = document.getElementById('panel-evidence');
  if (errorText) {
    root.innerHTML = '<p class="panel-error">' + escapeHtml(errorText) + '</p>';
    return;
  }
  if (!data) {
    root.innerHTML = '<p class="panel-empty">Hỏi một câu để xem nguồn & đồ thị được dùng.</p>';
    return;
  }
  root.innerHTML =
    renderMeta(data) +
    renderEntities(data.entities) +
    renderRelations(data.relations) +
    renderCitations(data.citations);
}

function renderBotAnswer(data) {
  return (
    renderMarkdown(data.answer) +
    '<p class="evidence-cue">Chi tiết bằng chứng ở panel phải.</p>'
  );
}
```

On successful chat: set `latestChat`, call `updateEvidencePanel(data)`, select Evidence tab, seed graph from entity ids (+ relation endpoints), call `loadGraphSubgraph(seedIds)`.  
On chat error: `updateEvidencePanel(null, err.message)` — do not clear Graph/Modules caches.

- [ ] **Step 3: Implement Graph tab (vanilla SVG force layout)**

Minimal force loop (no library):
1. `GET /api/v1/graph?mode=subgraph&seed_ids=ID1,ID2&depth=1`
2. If `nodes.length < 3` and seeds exist, rely on server `depth=1` (already expands).
3. Place nodes with simple repulsive/attractive iterations (~80 ticks) then draw `<line>` + `<circle>` + `<text>`.
4. Click node → fill `#graph-detail` with escaped id/type/label/aliases; dim non-neighbors.
5. `#btn-expand-graph` → `mode=full&limit=120` (optional `types` later; v1 can omit type chips).
6. `#btn-subgraph` → reload last subgraph seeds.
7. Empty: show message + entity cards from `latestChat` if any.

- [ ] **Step 4: Implement Modules tab**

1. On first Modules tab open (or page load): `loadModules('')` → `GET /api/v1/modules?limit=50`.
2. Search input debounce ~200ms → reload with `q`.
3. Click row → `GET /api/v1/modules/{code}` into detail pane.
4. If `latestChat.citations` contains `module_code`, add badge text `đang dùng làm nguồn`.

Escape every dynamic string with `escapeHtml` / `formatScore` as today so `NoUnescapedInterpolationTests` still passes — extend the allowlist regex if new helper names are introduced (`updateEvidencePanel`, `renderGraph`, etc.).

- [ ] **Step 5: Run static UI tests — expect PASS**

Run: `pytest tests/test_static_ui.py -v`  
Expected: PASS

- [ ] **Step 6: Manual smoke (while server running)**

1. Open `http://127.0.0.1:8000/`
2. Ask `HR02 dạy những gì?`
3. Confirm left answer + right Evidence filled
4. Open Đồ thị → subgraph visible; expand full; return subgraph
5. Open Modules → search `HR` → open detail → badge if cited

---

### Task 7: README + full verification

**Files:**
- Modify: `business-ontology-chatbot/README.md`

- [ ] **Step 1: Document demo panel**

Add a short section after “Chạy server”:

```markdown
## Demo panel (bằng chứng / đồ thị / modules)

UI chia hai cột: chat trái, panel phải với tab **Bằng chứng**, **Đồ thị**, **Modules**.
Bằng chứng lấy từ `POST /api/v1/chat`. Đồ thị/modules dùng:

- `GET /api/v1/graph?mode=subgraph|full&seed_ids=&depth=&types=&limit=`
- `GET /api/v1/modules?q=&limit=`
- `GET /api/v1/modules/{code}`
```

- [ ] **Step 2: Run full suite**

Run: `cd business-ontology-chatbot && .venv\Scripts\python.exe -m pytest -v`  
Expected: all PASS

- [ ] **Step 3: Confirm health still ready**

Run: `curl.exe -s http://127.0.0.1:8000/api/v1/health`  
Expected: `"ready":true` (restart uvicorn if static reload did not pick API changes)

---

## Spec coverage checklist

| Spec requirement | Task |
|------------------|------|
| Split layout 55/45 + mobile stack | Task 6 |
| Tabs Evidence / Graph / Modules | Task 5–6 |
| Evidence from ChatResponse | Task 6 |
| Empty/error Evidence states | Task 6 |
| Subgraph default + expand full + return | Task 2, 4, 6 |
| Node click detail | Task 6 |
| Modules search + detail + citation badge | Task 3, 4, 6 |
| `GET /graph`, `/modules`, `/modules/{code}` | Task 1, 2, 3, 4 |
| Chat schema unchanged | Global + Task 4 (no chat schema edits) |
| No CDN / vanilla SVG | Task 5–6 |
| API + static contract tests | Tasks 1–5 |
| README | Task 7 |

## Self-review notes

- No TBD placeholders.
- `slice_graph` and module helpers named consistently across Tasks 2–4 and UI fetch URLs.
- Existing `renderEntities` helpers retained for the Evidence panel so escape tests stay meaningful.
- Commit steps omitted per Global Constraints / user git rules.
