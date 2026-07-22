# Business Ontology Chatbot — Design Spec

## Goal

Build a Vietnamese Hybrid GraphRAG chatbot for the Business OS Handbook that answers from the project ontology (`schema/`) and complete module Markdown (`docs/`), with an editorial UI matching the Qui Nhơn chatbot pattern (chat + entity/relation cards + module citations).

## Product decisions (approved)

| Decision | Choice |
|----------|--------|
| Runtime | FastAPI / Python, reading generated graph JSON + Markdown RAG |
| Retrieval | Hybrid Graph + TF-IDF (local, lightweight) |
| UI | Editorial chat + entity/relation cards + module/section sources |
| LLM | Gemini primary → extractive fallback |
| Content scope | Complete modules only + all schema entity registries |
| Graph store | In-memory JSON property graph (no Neo4j v1) |

## Architecture

```text
docs/**/README.md (status=complete)
schema/ontology.json + schema/entities/*.json
        │
        ▼
  tools/build-graph.mjs  (existing Node builder; run once / on content change)
        │
        ▼
  graph/nodes.json + edges.json + stats.json
        │
        ├──────────────────────┐
        ▼                      ▼
  GraphService            IndexService (TF-IDF)
  (alias, neighbors,      (section-chunk Markdown
   paths, law impact)      with module metadata)
        │                      │
        └──────────┬───────────┘
                   ▼
            ChatOrchestrator
   intent → graph hits → text hits → merge context → Gemini
                   │
                   ▼
         FastAPI + static editorial UI
```

New app lives at `business-ontology-chatbot/` and reuses patterns from `quinhon-history-rag/` (lifespan, Pydantic chat schema, Gemini LLM service, editorial static UI) without coupling to the Qui Nhơn PDF corpus.

## Ontology contract

Consume existing `schema/ontology.json` as the source of truth:

**Entity types:** Module, Framework, Concept, Standard, Law, Company  
**Relation types:** prerequisite_of, relates_to, implements, regulated_by, used_in, defines, exemplified_by, supersedes  

v1 graph population comes from:

1. Generated `graph/nodes.json` / `edges.json` (modules + relations emitted by `build-graph.mjs`).
2. Entity registries: `frameworks.json`, `laws.json`, `standards.json`, `companies.json`.

Concept / `defines` may be sparse until a Concept registry exists; the chatbot must degrade gracefully (answer from Module text + available entities).

## Data pipeline

### 1. Graph build (existing)

```bash
node tools/build-graph.mjs
```

Prerequisite before first chat-server start. App health endpoint reports whether graph files are present and node/edge counts.

### 2. Module text index (new Python script)

- Scan `docs/**/README.md`.
- Keep only modules whose frontmatter/status is complete (or equivalent non-placeholder content heuristic if status missing).
- Chunk by Markdown headings (`##` / `###`), not fixed character windows alone.
- Store metadata on each chunk: `module_code`, `module_name`, `domain`, `section`, `source_path`, optional related entity IDs found via alias scan.
- Persist TF-IDF index under `business-ontology-chatbot/data/index/`.

### 3. Alias index

Build an in-memory alias map from graph nodes + registry `aliases` so queries like `"BLLĐ"`, `"NĐ 13"`, `"Vinamilk"`, `"OKR"` resolve to canonical IDs.

## Query orchestration

Supported intents (v1):

| Intent | Behavior |
|--------|----------|
| `module_explain` | Graph neighbors + top module sections |
| `law_impact` | Modules regulated by law + related sections |
| `entity_lookup` | Framework/Standard/Company card + modules that use it |
| `learning_path` | Shortest path between two modules when detectable |
| `open_qa` | TF-IDF primary + optional graph entities mentioned in hits |

Flow:

1. Detect entities via alias match and lightweight rules (module codes `HR02`, law/framework keywords).
2. Run structured graph queries for matched entities.
3. Run TF-IDF over the question (and entity labels) for section evidence.
4. Merge into a bounded context (top graph facts + top text chunks).
5. Call Gemini with a Vietnamese system prompt that requires citing module codes/sections and forbids inventing laws/frameworks not in context.
6. On Gemini 429/error → extractive answer from chunks + graph facts.

## API

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/health` | Index ready, graph loaded, LLM backend, counts |
| `POST` | `/api/v1/chat` | Hybrid answer |
| `GET` | `/api/v1/entities/{id}` | Entity card payload for UI |

### Chat request / response (Pydantic v2)

```json
{
  "message": "Luật Đất Đai 2024 thay đổi thì tôi cần update gì?",
  "top_k": 5
}
```

```json
{
  "answer": "...",
  "citations": [
    {
      "module_code": "LW03",
      "module_name": "...",
      "section": "Phạm vi áp dụng",
      "source_path": "docs/08-law/...",
      "score": 0.42,
      "snippet": "..."
    }
  ],
  "entities": [
    {
      "id": "LAW-...",
      "type": "Law",
      "label": "Luật Đất Đai 2024",
      "aliases": ["..."]
    }
  ],
  "relations": [
    {
      "type": "regulated_by",
      "from_id": "LW03",
      "to_id": "LAW-...",
      "label": "Module ← regulated_by ← Law"
    }
  ],
  "source_title": "Business OS Handbook",
  "retrieval_backend": "hybrid_graph_tfidf",
  "llm_backend": "gemini"
}
```

## UI

Single-page `static/index.html` adapted from the editorial Qui Nhơn UI:

- Warm paper / navy / gold palette, serif masthead, sans body.
- Chat bubbles + safe Markdown rendering + loading state.
- Below each answer: **entity cards** (type + label), **relation chips**, **citation badges** (`Module · Section`).
- Accessible input label and responsive ≤640px layout.
- No frontend framework or CDN dependency.

## Configuration

- `config.yaml`: paths to repo `docs/`, `schema/`, `graph/`, index dir, `top_k`, Gemini model.
- `.env`: `GEMINI_API_KEY`, optional `GEMINI_MODEL`, `LLM_BACKEND`.
- Reject placeholder API keys; fall back to extractive.

## Error handling & quality gates

- Startup: load graph if present; if missing, health returns not-ready with rebuild hint (`node tools/build-graph.mjs`).
- Startup: load TF-IDF if present; else hint `python scripts/index_modules.py --reset`.
- Chat returns JSON errors (502/503), never bare 500 plain text.
- Gemini failures → extractive + user-visible note.
- Pre-index validation script (lightweight): missing graph files, zero complete modules, dangling edge endpoints when detectable.

## Out of scope (v1)

- Neo4j / interactive graph canvas.
- Concept registry generation.
- Chat history / multi-turn sessions.
- Streaming responses.
- Neural embeddings / Chroma.
- Auth, rate limits, multi-tenant.

## Verification

1. Build graph with Node tool; index complete modules with Python script.
2. Health shows graph + index loaded and `llm_backend=gemini` (or extractive without key).
3. Example questions:
   - Module: `HR02 dạy những gì?`
   - Law impact: `BLLĐ thay đổi ảnh hưởng module nào?`
   - Entity: `SCOR được dạy ở đâu?`
   - Company: `Vinamilk xuất hiện trong case nào?`
   - Open QA on a complete finance/ops section.
4. UI shows Markdown, entity cards, relation chips, and module citations.
5. Static UI contract tests + basic FastAPI TestClient chat/health tests.

## File layout (new)

```text
business-ontology-chatbot/
├── app/                 # FastAPI main, routers, services, schemas, config
├── rag/                 # Chunking, TF-IDF, graph loader helpers
├── scripts/             # index_modules.py, validate_graph.py
├── static/index.html    # Editorial UI
├── tests/
├── data/                # generated index (gitignored)
├── config.yaml
├── .env.example
├── requirements.txt
└── docs/superpowers/    # this spec + later plan
```
