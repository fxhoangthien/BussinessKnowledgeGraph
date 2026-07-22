# Demo Evidence Panel — Design Spec

## Goal

Add a split demo UI so stakeholders can see **why** the Business Ontology chatbot answers correctly: chat on the left, a right-hand panel with **Evidence** for the latest answer plus tabs to explore the **Graph** and **Modules** knowledge base.

## Product decisions (approved)

| Decision | Choice |
|----------|--------|
| Layout | Left chat (~55%) / right demo panel (~45%) |
| Panel tabs | Evidence · Graph · Modules |
| Approach | Extend existing static UI + FastAPI (UI-only split); no separate Next.js app |
| Graph viz | Vanilla SVG force-layout (no CDN) |
| Graph default | Subgraph of current answer; button to expand to full graph |
| Chat bubbles | Keep answer; shrink inline evidence to a short “see right panel” cue |
| Chat API | `POST /api/v1/chat` schema unchanged |
| Out of scope v1 | Neo4j, streaming, multi-turn, auth, CDN graph libraries |

## Architecture

```text
                    ┌─────────────────────────────┐
  User question ──► │ POST /api/v1/chat (unchanged)│
                    └──────────────┬──────────────┘
                                   │ ChatResponse
                                   ▼
              static/index.html (split layout)
              ┌──────────────┬────────────────────┐
              │ Chat (left)  │ Demo panel (right) │
              │ answer + cue │ Evidence tab       │◄── response fields
              │              │ Graph tab          │◄── GET /api/v1/graph
              │              │ Modules tab        │◄── GET /api/v1/modules
              └──────────────┴────────────────────┘
```

Reuse `GraphService` / index metadata already loaded at app lifespan. New read-only endpoints expose graph slices and module lists for the panel; they do not change retrieval or LLM behavior.

## UI

### Split shell

- Desktop (≥960px): two columns; chat left, panel right.
- Mobile (<960px): stack vertically — chat on top, panel below; tab bar sticky within the panel.
- Preserve existing editorial tokens (paper / navy / gold); avoid introducing a second visual system.

### Evidence tab

Populated from the latest successful `ChatResponse`:

- Intent, `retrieval_backend`, `llm_backend`, optional `fallback_note`
- Entity cards (id, type, label, aliases)
- Relation chips / list (`type`, from → to, label)
- Citations: module code/name, section, score, snippet, `source_path`

Empty state (no question yet): short placeholder explaining that asking a question fills evidence and seeds the graph subgraph.

On chat error: show a short error in Evidence; Graph / Modules remain usable if `/health` reports graph/index ready.

### Graph tab

1. After each successful chat: render **subgraph** from response `entities` + `relations`.
2. If seed is thin (< 3 nodes), expand with **1-hop neighbors** via `GET /api/v1/graph?mode=subgraph&seed_ids=…&depth=1`.
3. Node click: highlight neighbors + detail card (id, type, label, aliases).
4. Control **“Mở rộng toàn đồ thị”** → `mode=full` with optional type filters and a hard node cap (default max **120** nodes) so the UI stays responsive (~225 nodes / ~1775 edges total).
5. Control **“Quay về subgraph câu hỏi”** when in full mode.
6. Edge labels use relation types (`regulated_by`, `prerequisite_of`, `implements`, …).
7. Empty subgraph: message + fall back to entity cards from the response.

### Modules tab

- Searchable list of complete modules (`GET /api/v1/modules?q=&limit=`).
- Click module → detail (`GET /api/v1/modules/{code}`): metadata + section list from the TF-IDF index when available; show `source_path`.
- Badge **“đang dùng làm nguồn”** when the module appears in the latest response citations.

### Chat column changes

- Keep Markdown answer rendering.
- Move full entity / relation / citation blocks out of the bubble into the Evidence tab (or keep a one-line summary + “Chi tiết ở panel phải”).
- Composer and loading/error message patterns stay as today.

## API

### Existing (unchanged contract)

- `GET /api/v1/health`
- `POST /api/v1/chat` → `ChatResponse` (Evidence source of truth for the latest turn)
- `GET /api/v1/entities/{entity_id}`

### New

#### `GET /api/v1/graph`

Query params:

| Param | Notes |
|-------|--------|
| `mode` | `subgraph` (default) or `full` |
| `seed_ids` | Comma-separated node ids (required for useful subgraph; ignored or optional for full) |
| `depth` | Neighbor expansion depth for subgraph; default `1`; max `2` |
| `types` | Optional comma-separated node types filter (e.g. `Module,Law`) |
| `limit` | Max nodes returned; default `120`; hard max `300` |

Response shape (Pydantic):

```json
{
  "mode": "subgraph",
  "nodes": [{ "id": "…", "type": "…", "label": "…", "aliases": [] }],
  "edges": [{ "from_id": "…", "to_id": "…", "relation": "…" }],
  "truncated": false,
  "node_count": 12,
  "edge_count": 20
}
```

`truncated: true` when the result was capped by `limit`. Missing graph → **503** with the same JSON error style as chat.

#### `GET /api/v1/modules`

| Param | Notes |
|-------|--------|
| `q` | Optional case-insensitive filter on code/name |
| `limit` | Default `50`; max `200` |

Returns list of `{ code, name, domain, status, source_path }` for complete modules only.

#### `GET /api/v1/modules/{code}`

Detail for one complete module: metadata + `sections: [{ section, source_path }]` derived from indexed chunks (dedupe by section). Unknown / incomplete → **404**.

## Data flow (demo turn)

1. User sends question from left composer.
2. UI calls `POST /api/v1/chat`, renders answer on the left, switches focus to Evidence (or keeps current tab if user pinned Graph/Modules — default: jump to Evidence on new answer).
3. UI builds Graph subgraph request from response entity ids (plus relation endpoints), draws SVG.
4. Modules tab independently loads list once (cache in page memory); refreshes “đang dùng làm nguồn” badges from latest citations.

## Error handling

| Case | Behavior |
|------|----------|
| Graph/index unavailable | Health hints; chat 503; Graph/Modules endpoints 503 |
| Subgraph empty | Placeholder + entity cards from chat response |
| Full graph over limit | Return first `limit` nodes (stable order: prefer seed neighborhood, then by type/id); set `truncated` |
| Module not found | 404 JSON `{ error, detail }` |
| Network failure in UI | Inline error in active tab; do not clear last good Evidence unless replaced by a new successful chat |

## Testing

- API unit/integration: subgraph seeds + depth, full + types + limit/`truncated`, modules search, module detail 200/404, 503 when graph missing.
- UI contract tests (`tests/test_static_ui.py`): split layout markers, three tabs, references to `/api/v1/graph` and `/api/v1/modules`, evidence panel hooks.
- No browser e2e / screenshot suite required for v1.

## Success criteria

A presenter can ask a Vietnamese handbook question, point to the right panel, and within one glance show: **which entities/relations were used**, **which module sections were cited**, and **a live mini-graph** that can expand to the broader ontology.
