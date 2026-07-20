# Parish Excel Upload (Client-Side) — Design Spec

## Goal

Enable the Enterprise AI Dashboard **Import Data** flow to upload a parishioner Excel file (schema of `giaodan.xlsx`) entirely in the browser, build an in-memory knowledge graph with mandatory fuzzy parent links, and refresh Stats, Knowledge Graph, Ontology Explorer, Data Sources, and Pipeline Timeline from that data.

## Product decisions (approved)

| Decision | Choice |
|----------|--------|
| Processing location | Browser only (SheetJS + in-memory graph) |
| Persistence | None (RAM for current tab only; no localStorage/IndexedDB) |
| UI updates after import | Stats + Knowledge Graph + Ontology Explorer + Data Sources + Pipeline |
| AI Assistant | Remains mock (out of scope) |
| Parent linking | Mandatory fuzzy match Cha/Mẹ → `GiaoDan` |
| Fuzzy threshold | **0.85** (best single candidate; skip on tie or below threshold) |
| Backend / FastAPI | Not used for this feature |

## Success criteria

1. User clicks **Import Data** (TopBar or Hero), selects `.xlsx` / `.xls`.
2. Pipeline UI advances through: Upload → Extract → Entity Recognition → Ontology Mapping → Knowledge Graph → Done.
3. Valid giáo dân workbook updates dashboard sections with real counts and a graph subset.
4. `CHILD_OF` edges are created when normalized parent name matches a giáo dân node at score ≥ 0.85.
5. Invalid file/schema leaves prior state unchanged and shows a clear error.

## Out of scope

- Real AI chat over parish graph
- Server upload, Neo4j, or FastAPI import API
- Persisting PII on disk/browser storage
- Fuzzy linking beyond Cha/Mẹ (e.g. đỡ đầu)
- Non-Excel sources (PostgreSQL, SharePoint, etc.)
- Rendering all ~5k nodes on the SVG/canvas graph

## Architecture

```text
[Import Data button]
        │
        ▼
[ImportDataModal] ── file input (.xlsx/.xls)
        │
        ▼
[import-excel.ts]  SheetJS parse → rows
        │
        ├── validate headers (Mã GD, Họ Tên required)
        ├── filter Đã Xóa
        ├── create GiaoDan / GiaoHo / DiaDiem nodes
        ├── sacrament / location edges
        └── fuzzy Cha/Mẹ → CHILD_OF (threshold 0.85)
        │
        ▼
[ParishDataProvider]  ImportResult in React Context
        │
        ├── StatsCards
        ├── KnowledgeGraph (subset view)
        ├── OntologyExplorer
        ├── DataSources (Excel Connected)
        └── PipelineTimeline (Completed)
```

## Data model

### Expected Excel columns (minimum)

Required: `Mã GD`, `Họ Tên`.

Used when present: `Giáo Họ`, `Tên Thánh`, `Phái`, `Ngày Sinh`, `Nơi Sinh`, `Tên Cha`, `Tên Mẹ`, baptism/XTRL/confirmation fields, `Địa Chỉ`, `Qua Đời`, `Đã Lập Gia Đình`, `Thuộc Giáo Xứ`, `Đã Xóa`, and other columns stored as node properties without blocking import.

### Graph types

| Node type | Identity | Source |
|-----------|----------|--------|
| `GiaoDan` | `Mã GD` | Each non-deleted row |
| `GiaoHo` | Normalized giáo họ name | Distinct `Giáo Họ` |
| `DiaDiem` | Normalized place string | Nơi sinh / nơi bí tích (non-empty) |
| `BiTich` | Fixed labels | Ontology classes only in MVP (Rửa Tội, XTRL, Thêm Sức); location edges above cover sacramental places |

| Edge type | From → To | Rule |
|-----------|-----------|------|
| `BELONGS_TO` | GiaoDan → GiaoHo | When `Giáo Họ` present |
| `BORN_AT` | GiaoDan → DiaDiem | When `Nơi Sinh` present |
| `BAPTIZED_AT` | GiaoDan → DiaDiem | When `Nơi Rửa Tội` present |
| `CONFIRMED_AT` | GiaoDan → DiaDiem | When `Nơi Thêm Sức` present |
| `CHILD_OF` | GiaoDan → GiaoDan | Fuzzy match on `Tên Cha` / `Tên Mẹ` |

### ImportResult (context value)

- `stats`: counts for giáo dân, giáo họ, địa điểm, total edges, `parent_links`, `unmatched_fathers`, `unmatched_mothers`
- `nodes` / `edges`: full in-memory graph
- `graphView`: subset of ~100–150 nodes for visualization (prefer nodes with `CHILD_OF` and popular giáo họ)
- `ontology`: tree for explorer (root → GiaoDan, GiaoHo, DiaDiem, BiTich + relation list including `CHILD_OF`)
- `source`: `{ name: fileName, records, status: 'Connected' }`
- `pipelineStatus`: all steps `Completed` after success
- `importedAt`: ISO timestamp

Before first successful import, consumers use existing mock/demo fallbacks.

## Fuzzy Cha / Mẹ algorithm

1. **Normalize** text: lowercase; strip Vietnamese diacritics; remove punctuation; collapse whitespace; strip known noise tokens such as `(đưa)`.
2. **Saint-name handling**: if the string starts with a known thánh name and the remainder is long enough, also index/match on the remainder (họ tên without thánh).
3. **Index**: after all `GiaoDan` nodes exist, build `normalizedKey → nodeId[]` from `Họ Tên` and `Tên Thánh + Họ Tên` variants.
4. **Score**: exact normalized match = 1.0; otherwise token Jaccard (and/or simple partial ratio) against candidates sharing a token or bucket.
5. **Accept** only if best score ≥ **0.85** and no runner-up within a small epsilon (avoid ambiguous ties).
6. Emit `CHILD_OF` for father and/or mother independently; count unmatched when the parent string is non-empty but no edge is created.
7. Do not create edges to self.

## UI behavior

### Triggers

- TopBar **Import Data** and Hero **Import Data** open the same `ImportDataModal`.

### Modal

- File picker restricted to spreadsheet MIME/extensions.
- Step list mirrors pipeline stages; advances as import phases complete.
- On success: summary (rows, nodes, edges, parent_links, unmatched parents) + Close.
- On failure: error message; do not replace context data.

### Section wiring

| Section | Behavior after import |
|---------|------------------------|
| StatsCards | Real counts from `stats` (map to existing card slots where sensible; parish-oriented labels preferred over generic enterprise mock) |
| KnowledgeGraph | Render `graphView`; style `CHILD_OF` edges distinctly (e.g. emerald) |
| OntologyExplorer | Show parish ontology; clicking a type (`GiaoDan`, `GiaoHo`, `DiaDiem`) highlights matching nodes in KnowledgeGraph |
| DataSources | Show Excel card Connected with record count from import; other mock sources may remain or be de-emphasized |
| PipelineTimeline | Mark stages Completed |

### Privacy

- Spreadsheet contents never leave the browser for this feature.
- Do not write parish PII to `localStorage`, cookies, or repo artifacts from the app.
- Document that demo users should not commit `giaodan.xlsx` to public remotes.

## Error handling

| Case | Response |
|------|----------|
| Wrong extension / unreadable file | Error in modal; state unchanged |
| Missing `Mã GD` or `Họ Tên` | Schema error; state unchanged |
| Zero usable rows after delete filter | Error; state unchanged |
| Parse exception | Generic parse error with detail message |

## Testing

- Unit tests for `normalize` (diacritics, saint prefix, noise).
- Unit tests for fuzzy: accept ≥ 0.85, reject below, reject ties, no self-link.
- Fixture workbook (few synthetic rows, no real PII) exercised by `import-excel` asserting node/edge counts and at least one `CHILD_OF`.

## Technology

- Next.js + React (existing dashboard)
- SheetJS (`xlsx`) in the browser
- Framer Motion (existing) for modal/pipeline transitions
- No new backend dependencies

## File layout (planned)

```text
enterprise-ai-dashboard/
  lib/parish/types.ts
  lib/parish/normalize.ts
  lib/parish/fuzzy.ts
  lib/parish/import-excel.ts
  components/parish-data-provider.tsx
  components/import-data-modal.tsx
  components/top-bar.tsx          # wire open modal
  components/hero-section.tsx     # wire open modal
  components/stats-cards.tsx      # consume context
  components/knowledge-graph.tsx  # consume graphView
  components/ontology-explorer.tsx
  components/data-sources.tsx
  components/pipeline-timeline.tsx
  app/page.tsx                    # wrap provider
```
