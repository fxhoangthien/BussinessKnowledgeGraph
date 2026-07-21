# Parish Excel Upload Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a real “Import Data” UI that uploads `giaodan.xlsx`, parses it fully in the browser, builds an in-memory parish knowledge graph with mandatory fuzzy `CHILD_OF` parent links (Cha/Mẹ, threshold 0.85), and refreshes dashboard sections using the imported data.

**Architecture:** The feature is implemented client-only in `enterprise-ai-dashboard` using a new React context (`ParishDataProvider`) to hold the import result, and a new modal (`ImportDataModal`) to run the Excel parsing pipeline. The existing mock components (`StatsCards`, `KnowledgeGraph`, `OntologyExplorer`, `DataSources`, `PipelineTimeline`) are wired to consume context and render from the imported graph subset.

**Tech Stack:** Next.js (React), TypeScript, `xlsx` (SheetJS) for browser Excel parsing, Framer Motion for UI transitions, Tailwind/shadcn styling already present in the project, Vitest for unit tests.

## Global Constraints
- Processing location: Browser only (SheetJS + in-memory graph)
- Persistence: None (RAM for current tab only; no localStorage/IndexedDB)
- UI updates after import: Stats + Knowledge Graph + Ontology Explorer + Data Sources + Pipeline
- AI Assistant: Remains mock (out of scope)
- Parent linking: Mandatory fuzzy match Cha/Mẹ → `GiaoDan`
- Fuzzy threshold: 0.85 (best single candidate; skip on tie or below threshold)
- Backend / FastAPI: Not used for this feature
- Wrong extension / unreadable file must show a clear error and leave prior state unchanged
- Missing `Mã GD` or `Họ Tên` must fail with a clear schema error and leave prior state unchanged

---

## Task 1: Wire dependencies for Excel parsing + tests

**Files:**
- Modify: `enterprise-ai-dashboard/package.json`
- Create: `enterprise-ai-dashboard/vitest.config.ts`
- (Optional) Create: `enterprise-ai-dashboard/src` is NOT required; keep files under existing `lib/` and `components/`.

**Interfaces:**
- Consumes: none yet
- Produces: ability to run `pnpm test` / `pnpm test -- --run` (Vitest) and build browser code with `xlsx`.

### Task 1: Dependency + test harness

- [ ] **Step 1: Add dependencies**

Run:

```bash
pnpm add xlsx
pnpm add -D vitest
```

Then update `package.json` scripts to include:

```json
{
  "scripts": {
    "test": "vitest run"
  }
}
```

Notes:
- Keep existing versions unless a dependency conflict appears.
- If `pnpm` blocks on ignored native build scripts (e.g. `sharp`), run `pnpm approve-builds sharp --global-dir .` once before installing further dependencies.

- [ ] **Step 2: Run tests (should fail initially)**

Run:
```bash
pnpm test
```

Expected: FAIL because no test files exist yet or because Vitest config is new.

- [ ] **Step 3: Create Vitest config**

Create `vitest.config.ts`:

```ts
import { defineConfig } from 'vitest/config'

export default defineConfig({
  test: {
    environment: 'node',
    include: ['**/*.{test,spec}.ts'],
  },
})
```

- [ ] **Step 4: Re-run tests**

Run:
```bash
pnpm test
```

Expected: FAIL until Task 2 adds real tests.

- [ ] **Step 5: Commit**

```bash
git add package.json vitest.config.ts
git commit -m "chore: add Excel parser dependency and vitest"
```

---

## Task 2: Define parish import data types

**Files:**
- Create: `enterprise-ai-dashboard/lib/parish/types.ts`

**Interfaces:**
- Consumes: none
- Produces:
  - `ParishNodeType`, `ParishEdgeType`
  - `ParishNode`, `ParishEdge`
  - `ImportResult`, `GraphView`

### Task 2: Types

- [ ] **Step 1: Add failing type-level test (compile-time)**

Create `enterprise-ai-dashboard/lib/parish/types.test.ts`:

```ts
import { expectTypeOf, test } from 'vitest'
import type { ParishNode, ParishNodeType } from './types'

test('ParishNode has expected shape', () => {
  expectTypeOf<ParishNode>().toEqualTypeOf<{
    id: string
    type: ParishNodeType
    label: string
    aliases?: string[]
    properties?: Record<string, unknown>
  }>()
})
```

Expected: FAIL to compile until `types.ts` exists.

- [ ] **Step 2: Run tests to verify failure**
```bash
pnpm test
```
Expected: FAIL.

- [ ] **Step 3: Implement `types.ts`**

Create `enterprise-ai-dashboard/lib/parish/types.ts`:

```ts
export type ParishNodeType = 'GiaoDan' | 'GiaoHo' | 'DiaDiem' | 'BiTich'

export type ParishEdgeType =
  | 'BELONGS_TO'
  | 'BORN_AT'
  | 'BAPTIZED_AT'
  | 'CONFIRMED_AT'
  | 'CHILD_OF'

export type ParishNode = {
  id: string // stable identity for in-memory graph
  type: ParishNodeType
  label: string
  aliases?: string[]
  properties?: Record<string, unknown>
}

export type ParishEdge = {
  type: ParishEdgeType
  fromId: string
  toId: string
  label?: string
  properties?: Record<string, unknown>
}

export type ParishStats = {
  giaoDanCount: number
  giaoHoCount: number
  diaDiemCount: number
  edgesCount: number
  parentLinks: number
  unmatchedFathers: number
  unmatchedMothers: number
}

export type GraphView = {
  nodes: ParishNode[]
  edges: ParishEdge[]
}

export type ParishOntologyNode = {
  id: string
  name: string
  children?: ParishOntologyNode[]
  properties?: string[]
}

export type ParishOntology = {
  tree: ParishOntologyNode[]
  selectedTypeOrEntityId?: string
}

export type ImportResult = {
  source: {
    name: string
    records: number
    status: 'Connected'
  }
  importedAt: string
  pipelineStatus: {
    upload: 'completed' | 'pending' | 'in-progress'
    extract: 'completed' | 'pending' | 'in-progress'
    entityRecognition: 'completed' | 'pending' | 'in-progress'
    ontologyMapping: 'completed' | 'pending' | 'in-progress'
    knowledgeGraph: 'completed' | 'pending' | 'in-progress'
  }
  nodes: ParishNode[]
  edges: ParishEdge[]
  stats: ParishStats
  graphView: GraphView
  ontology: ParishOntology
}
```

- [ ] **Step 4: Run tests**

```bash
pnpm test
```
Expected: PASS (for this compile-time test).

- [ ] **Step 5: Commit**
```bash
git add lib/parish/types.ts lib/parish/types.test.ts
git commit -m "feat(parish): add parish import graph types"
```

---

## Task 3: Implement normalization utilities

**Files:**
- Create: `enterprise-ai-dashboard/lib/parish/normalize.ts`
- Create: `enterprise-ai-dashboard/lib/parish/normalize.test.ts`

**Interfaces:**
- Exports:
  - `stripDiacritics(input: string): string`
  - `normalizeWhitespace(input: string): string`
  - `removePunctuation(input: string): string`
  - `normalizeParishName(input: string): string`
  - `normalizePlace(input: string): string`
  - `normalizeGiaodanParent(input: string): string` (Cha/Mẹ raw cleanup)

### Task 3: Normalization (diacritics + noise + saint-name handling)

- [ ] **Step 1: Write failing tests**

Create `lib/parish/normalize.test.ts`:

```ts
import { normalizeParishName } from './normalize'

test('normalizeParishName removes diacritics and punctuation', () => {
  expect(normalizeParishName('Carôlô Trần Khắc Minh')).toBe('carolo tran khac minh')
  expect(normalizeParishName('  (đưa) Maria  Nguyễn-Thị  Thái  ')).toBe('maria nguyen thi thai')
})

test('normalizeParishName collapses whitespace', () => {
  expect(normalizeParishName('Nguyễn   Văn   A')).toBe('nguyen van a')
})
```

- [ ] **Step 2: Run tests (should fail)**
```bash
pnpm test
```
Expected: FAIL because `normalize.ts` is missing.

- [ ] **Step 3: Implement `normalize.ts`**

Create `lib/parish/normalize.ts`:

```ts
function stripDiacritics(input: string): string {
  return input
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
}

function normalizeWhitespace(input: string): string {
  return input.replace(/\s+/g, ' ').trim()
}

function removePunctuation(input: string): string {
  // Keep letters/numbers and spaces only; remove punctuation/symbols.
  return input.replace(/[^\p{L}\p{N}\s]/gu, ' ')
}

const KNOWN_NOISE = ['dua', '(dua)'] // small MVP set

export function normalizeParishName(input: string): string {
  const raw = String(input ?? '')
  const lower = raw.toLowerCase()
  const noNoise = KNOWN_NOISE.reduce((acc, n) => acc.replace(new RegExp(n, 'g'), ' '), lower)
  const noDiacritics = stripDiacritics(noNoise)
  const noPunct = removePunctuation(noDiacritics)
  return normalizeWhitespace(noPunct)
}

export function normalizePlace(input: string): string {
  return normalizeParishName(input) // treat places similarly for now
}

export function normalizeGiaodanParent(input: string): string {
  // Cha/Mẹ fields often include annotations like "(đưa)"
  return normalizeParishName(input)
}

export { stripDiacritics, normalizeWhitespace, removePunctuation }
```

- [ ] **Step 4: Run tests**
```bash
pnpm test
```
Expected: PASS.

- [ ] **Step 5: Commit**
```bash
git add lib/parish/normalize.ts lib/parish/normalize.test.ts
git commit -m "feat(parish): add name/place normalization"
```

---

## Task 4: Implement fuzzy Cha/Mẹ matching (threshold 0.85)

**Files:**
- Create: `enterprise-ai-dashboard/lib/parish/fuzzy.ts`
- Create: `enterprise-ai-dashboard/lib/parish/fuzzy.test.ts`

**Interfaces:**
- Exports:
  - `tokenize(normalized: string): string[]`
  - `jaccardScore(aTokens: string[], bTokens: string[]): number`
  - `fuzzyParentMatch(parentRaw: string, candidates: Array<{ id: string; label: string }>, threshold: number): { matchedId?: string; score: number; }`

### Task 4: Fuzzy matching

- [ ] **Step 1: Write failing tests**

Create `lib/parish/fuzzy.test.ts`:

```ts
import { fuzzyParentMatch } from './fuzzy'

test('accept match when score >= 0.85', () => {
  const candidates = [{ id: 'gd1', label: 'tran van hieu' }]
  const res = fuzzyParentMatch('Trần Văn Hiếu', candidates, 0.85)
  expect(res.matchedId).toBe('gd1')
  expect(res.score).toBeGreaterThanOrEqual(0.85)
})

test('reject match when below threshold', () => {
  const candidates = [{ id: 'gd1', label: 'tran van hieu' }]
  const res = fuzzyParentMatch('nguyen thi thai', candidates, 0.85)
  expect(res.matchedId).toBeUndefined()
  expect(res.score).toBeLessThan(0.85)
})
```

- [ ] **Step 2: Run tests (should fail)**
```bash
pnpm test
```
Expected: FAIL because `fuzzy.ts` is missing.

- [ ] **Step 3: Implement `fuzzy.ts`**

Create `lib/parish/fuzzy.ts`:

```ts
import { normalizeParishName, normalizeGiaodanParent } from './normalize'

function tokenize(normalized: string): string[] {
  return normalized.split(' ').filter(Boolean)
}

function jaccardScore(aTokens: string[], bTokens: string[]): number {
  if (aTokens.length === 0 && bTokens.length === 0) return 0
  const a = new Set(aTokens)
  const b = new Set(bTokens)
  let intersection = 0
  for (const t of a) if (b.has(t)) intersection += 1
  const union = new Set([...a, ...b]).size
  return union === 0 ? 0 : intersection / union
}

export function fuzzyParentMatch(
  parentRaw: string,
  candidates: Array<{ id: string; label: string }>,
  threshold: number,
): { matchedId?: string; score: number } {
  const parentNorm = normalizeGiaodanParent(parentRaw)
  if (!parentNorm) return { score: 0 }

  const parentTokens = tokenize(parentNorm)

  let best: { id: string; score: number } | undefined
  let runnerUpScore = -1

  for (const c of candidates) {
    const candNorm = normalizeParishName(c.label)
    const candTokens = tokenize(candNorm)
    const score = jaccardScore(parentTokens, candTokens)
    if (!best || score > best.score) {
      runnerUpScore = best?.score ?? -1
      best = { id: c.id, score }
    } else if (score > runnerUpScore) {
      runnerUpScore = score
    }
  }

  // MVP rule: accept only if best is above threshold and not ambiguous (runner-up close).
  if (!best) return { score: 0 }
  const ambiguous = runnerUpScore >= best.score - 0.02
  if (best.score < threshold || ambiguous) return { score: best.score }
  return { matchedId: best.id, score: best.score }
}
```

- [ ] **Step 4: Run tests**
```bash
pnpm test
```
Expected: PASS.

- [ ] **Step 5: Commit**
```bash
git add lib/parish/fuzzy.ts lib/parish/fuzzy.test.ts
git commit -m "feat(parish): add fuzzy parent match with threshold"
```

---

## Task 5: Implement client-side Excel import → ImportResult

**Files:**
- Create: `enterprise-ai-dashboard/lib/parish/import-excel.ts`
- Create: `enterprise-ai-dashboard/lib/parish/import-excel.test.ts`

**Interfaces:**
- Exports:
  - `importGiaodanExcel(file: File, opts?: { fuzzyThreshold?: number }): Promise<ImportResult>`
  - `buildImportResultFromAoa(aoa: unknown[][], sourceName: string, opts?: { fuzzyThreshold?: number }): ImportResult`
  - `isRowDeleted(row: Record<string, unknown>, deletedColumn: string): boolean`

### Task 5: SheetJS parse + graph build + fuzzy `CHILD_OF`

- [ ] **Step 1: Write failing tests (pure mapper first)**

Create `lib/parish/import-excel.test.ts` that tests `buildImportResultFromAoa` with a tiny synthetic 2D array:

```ts
import { buildImportResultFromAoa } from './import-excel'

test('buildImportResultFromAoa creates GiaoDan nodes and CHILD_OF when fuzzy matches >= 0.85', () => {
  const aoa = [
    ['Mã GD', 'Giáo Họ', 'Họ Tên', 'Tên Thánh', 'Tên Cha', 'Tên Mẹ', 'Đã Xóa'],
    ['20', 'Giáo Họ A', 'Trần Văn Hiến', 'Phêrô', 'Carôlô Trần Khắc Minh', '', ''],
    ['21', 'Giáo Họ A', 'Trần Khắc Minh', '', '','', ''],
  ]

  const res = buildImportResultFromAoa(aoa, 'giaodan.xlsx', { fuzzyThreshold: 0.85 })
  expect(res.nodes.some(n => n.type === 'GiaoDan')).toBe(true)
  const hasChild = res.edges.some(e => e.type === 'CHILD_OF')
  expect(hasChild).toBe(true)
  expect(res.stats.parentLinks).toBeGreaterThanOrEqual(1)
})
```

- [ ] **Step 2: Run tests (should fail)**
```bash
pnpm test
```

- [ ] **Step 3: Implement `import-excel.ts`**

Create `lib/parish/import-excel.ts`:

```ts
import * as XLSX from 'xlsx'
import type { ImportResult, ParishNode, ParishEdge, ParishNodeType, ParishEdgeType } from './types'
import { normalizeParishName, normalizeGiaodanParent, normalizePlace } from './normalize'
import { fuzzyParentMatch } from './fuzzy'

type RowObj = Record<string, string>

const REQUIRED_HEADERS = ['Mã GD', 'Họ Tên'] as const
const DELETED_HEADER = 'Đã Xóa'

function toStr(x: unknown): string {
  if (x === null || x === undefined) return ''
  return String(x).trim()
}

function normalizeHeader(h: string): string {
  return toStr(h).replace(/\s+/g, ' ').trim()
}

export function isRowDeleted(row: RowObj, deletedColumn: string): boolean {
  const val = (row[deletedColumn] ?? '').toLowerCase()
  return val === 'x' || val === '1' || val === 'true'
}

function nodeIdFor(type: ParishNodeType, key: string): string {
  return `${type}:${key}`
}

export function buildImportResultFromAoa(
  aoa: unknown[][],
  sourceName: string,
  opts?: { fuzzyThreshold?: number },
): ImportResult {
  const fuzzyThreshold = opts?.fuzzyThreshold ?? 0.85
  if (aoa.length < 2) {
    throw new Error('Workbook has no data rows')
  }

  const headerRow = aoa[0].map(h => normalizeHeader(toStr(h)))
  const headerIndex = new Map<string, number>()
  headerRow.forEach((h, idx) => headerIndex.set(h, idx))

  for (const req of REQUIRED_HEADERS) {
    if (!headerIndex.has(req)) {
      throw new Error(`Missing required column: ${req}`)
    }
  }

  const deletedColPresent = headerIndex.has(DELETED_HEADER)
  const deletedColName = DELETED_HEADER

  const rows: RowObj[] = []
  for (let r = 1; r < aoa.length; r += 1) {
    const rowArr = aoa[r]
    if (!rowArr) continue
    const obj: RowObj = {}
    for (let c = 0; c < headerRow.length; c += 1) {
      const key = headerRow[c]
      obj[key] = toStr(rowArr[c])
    }
    if (deletedColPresent && isRowDeleted(obj, deletedColName)) continue
    rows.push(obj)
  }

  const giaoDanById = new Map<string, ParishNode>()
  const giaoHoByKey = new Map<string, ParishNode>()
  const diaDiemByKey = new Map<string, ParishNode>()

  // Parent match candidates must be based on all GiaoDan labels.
  const giaoDanCandidates: Array<{ id: string; label: string }> = []

  const edges: ParishEdge[] = []

  const fatherRawList: Array<{ child: string; fatherRaw: string }> = []
  const motherRawList: Array<{ child: string; motherRaw: string }> = []

  for (const row of rows) {
    const maGD = row['Mã GD']
    const hoTen = row['Họ Tên']
    if (!maGD || !hoTen) continue

    const giaoDanId = nodeIdFor('GiaoDan', maGD)
    const giaoDanLabel = `${row['Tên Thánh'] ? row['Tên Thánh'] + ' ' : ''}${hoTen}`.trim()

    if (!giaoDanById.has(giaoDanId)) {
      const giaoDanNode: ParishNode = {
        id: giaoDanId,
        type: 'GiaoDan',
        label: giaoDanLabel,
        aliases: [hoTen].filter(Boolean),
        properties: {
          maGD,
          'Họ Tên': hoTen,
          'Tên Thánh': row['Tên Thánh'] || '',
          phai: row['Phái'] || '',
          ngaySinh: row['Ngày Sinh'] || '',
          noiSinh: row['Nơi Sinh'] || '',
          diaChi: row['Địa Chỉ'] || '',
          daLapGiaDinh: row['Đã Lập Gia Đình'] || '',
          quaDoi: row['Qua Đời'] || '',
        },
      }
      giaoDanById.set(giaoDanId, giaoDanNode)
      giaoDanCandidates.push({ id: giaoDanId, label: hoTen })
    }

    const giaoHoRaw = row['Giáo Họ'] || ''
    if (giaoHoRaw) {
      const key = normalizeParishName(giaoHoRaw)
      const giaoHoId = nodeIdFor('GiaoHo', key)
      if (!giaoHoByKey.has(giaoHoId)) {
        giaoHoByKey.set(giaoHoId, { id: giaoHoId, type: 'GiaoHo', label: giaoHoRaw, properties: {} })
      }
      edges.push({ type: 'BELONGS_TO', fromId: giaoDanId, toId: giaoHoByKey.get(giaoHoId)!.id })
    }

    const noiSinh = row['Nơi Sinh'] || ''
    if (noiSinh) {
      const key = normalizePlace(noiSinh)
      const id = nodeIdFor('DiaDiem', key)
      if (!diaDiemByKey.has(id)) {
        diaDiemByKey.set(id, { id, type: 'DiaDiem', label: noiSinh, properties: {} })
      }
      edges.push({ type: 'BORN_AT', fromId: giaoDanId, toId: id })
    }

    // Baptism/Confirmation place edges (if columns exist)
    const noiRuaToi = row['Nơi Rửa Tội'] || ''
    if (noiRuaToi) {
      const key = normalizePlace(noiRuaToi)
      const id = nodeIdFor('DiaDiem', key)
      if (!diaDiemByKey.has(id)) diaDiemByKey.set(id, { id, type: 'DiaDiem', label: noiRuaToi, properties: {} })
      edges.push({ type: 'BAPTIZED_AT', fromId: giaoDanId, toId: id })
    }

    const noiThemSuc = row['Nơi Thêm Sức'] || ''
    if (noiThemSuc) {
      const key = normalizePlace(noiThemSuc)
      const id = nodeIdFor('DiaDiem', key)
      if (!diaDiemByKey.has(id)) diaDiemByKey.set(id, { id, type: 'DiaDiem', label: noiThemSuc, properties: {} })
      edges.push({ type: 'CONFIRMED_AT', fromId: giaoDanId, toId: id })
    }

    // Mandatory fuzzy parent links: we will resolve after creating all candidates.
    const fatherRaw = row['Tên Cha'] || ''
    if (fatherRaw) fatherRawList.push({ child: giaoDanId, fatherRaw })

    const motherRaw = row['Tên Mẹ'] || ''
    if (motherRaw) motherRawList.push({ child: giaoDanId, motherRaw })
  }

  let parentLinks = 0
  let unmatchedFathers = 0
  let unmatchedMothers = 0

  // Resolve father edges
  for (const { child, fatherRaw } of fatherRawList) {
    const best = fuzzyParentMatch(fatherRaw, giaoDanCandidates, fuzzyThreshold)
    if (best.matchedId && best.matchedId !== child) {
      edges.push({ type: 'CHILD_OF', fromId: child, toId: best.matchedId, label: 'father' })
      parentLinks += 1
    } else {
      unmatchedFathers += 1
    }
  }

  // Resolve mother edges
  for (const { child, motherRaw } of motherRawList) {
    const best = fuzzyParentMatch(motherRaw, giaoDanCandidates, fuzzyThreshold)
    if (best.matchedId && best.matchedId !== child) {
      edges.push({ type: 'CHILD_OF', fromId: child, toId: best.matchedId, label: 'mother' })
      parentLinks += 1
    } else {
      unmatchedMothers += 1
    }
  }

  const nodes: ParishNode[] = [...giaoDanById.values(), ...giaoHoByKey.values(), ...diaDiemByKey.values()]
  const edgesCount = edges.length

  const graphViewNodes = nodes
    .filter(n => n.type === 'GiaoDan')
    .slice(0, 120)
    .concat(nodes.filter(n => n.type !== 'GiaoDan').slice(0, 20))

  const graphViewNodeIds = new Set(graphViewNodes.map(n => n.id))
  const graphViewEdges = edges.filter(e => graphViewNodeIds.has(e.fromId) && graphViewNodeIds.has(e.toId))

  const stats = {
    giaoDanCount: giaoDanById.size,
    giaoHoCount: giaoHoByKey.size,
    diaDiemCount: diaDiemByKey.size,
    edgesCount,
    parentLinks,
    unmatchedFathers,
    unmatchedMothers,
  }

  const ontology = {
    tree: [
      { id: 'business', name: 'Business', children: [
        { id: 'gd', name: 'GiaoDan', properties: ['Mã GD', 'Họ Tên', 'Tên Thánh'] },
        { id: 'gh', name: 'GiaoHo', properties: ['Tên giáo họ'] },
        { id: 'dd', name: 'DiaDiem', properties: ['Nơi sinh/rửa tội/thêm sức'] },
        { id: 'bt', name: 'BiTich', properties: ['Rửa Tội', 'XTRL', 'Thêm Sức'] },
      ]},
    ],
  }

  return {
    source: { name: sourceName, records: rows.length, status: 'Connected' },
    importedAt: new Date().toISOString(),
    pipelineStatus: {
      upload: 'completed',
      extract: 'completed',
      entityRecognition: 'completed',
      ontologyMapping: 'completed',
      knowledgeGraph: 'completed',
    },
    nodes,
    edges,
    stats,
    graphView: { nodes: graphViewNodes, edges: graphViewEdges },
    ontology,
  }
}

export async function importGiaodanExcel(
  file: File,
  opts?: { fuzzyThreshold?: number },
): Promise<ImportResult> {
  const buf = await file.arrayBuffer()
  const wb = XLSX.read(buf, { type: 'array' })
  const firstSheetName = wb.SheetNames[0]
  const sheet = wb.Sheets[firstSheetName]
  // AoA: array-of-arrays
  const aoa = XLSX.utils.sheet_to_json(sheet, { header: 1 }) as unknown[][]
  return buildImportResultFromAoa(aoa, file.name, opts)
}
```

Important MVP note:
- Graph view is limited to ~120 `GiaoDan` nodes + small number of other nodes to avoid SVG overload.
- `CHILD_OF` edge labels distinguish father/mother via `label` property; UI uses color for highlighting.

- [ ] **Step 4: Run tests**
```bash
pnpm test
```
Expected: PASS.

- [ ] **Step 5: Commit**
```bash
git add lib/parish/import-excel.ts lib/parish/import-excel.test.ts
git commit -m "feat(parish): import giaodan.xlsx and build parish graph"
```

---

## Task 6: Implement ParishDataProvider context

**Files:**
- Create: `enterprise-ai-dashboard/components/parish-data-provider.tsx`

**Interfaces:**
- Exports:
  - `ParishDataProvider`
  - `useParishData()`

### Task 6: Context state for import result + modal control

- [ ] **Step 1: Write failing test for context hook**

Because React context testing needs a DOM/test library, we keep tests out of MVP and rely on type-check + manual smoke tests.
Create no test file in this task.

- [ ] **Step 2: Implement `parish-data-provider.tsx`**

Create `components/parish-data-provider.tsx`:

```tsx
'use client'

import { createContext, useContext, useMemo, useState } from 'react'
import type { ImportResult } from '@/lib/parish/types'
import { importGiaodanExcel } from '@/lib/parish/import-excel'

type PipelineStep = ImportResult['pipelineStatus']

type ParishDataContextValue = {
  importResult: ImportResult | null
  importError: string | null
  isImporting: boolean
  importProgress: PipelineStep['upload'] | 'pending' | 'in-progress'
  openImportModal: () => void
  closeImportModal: () => void
  modalOpen: boolean
  runImportFromFile: (file: File) => Promise<void>
}

const ParishDataContext = createContext<ParishDataContextValue | undefined>(undefined)

export function ParishDataProvider({ children }: { children: React.ReactNode }) {
  const [importResult, setImportResult] = useState<ImportResult | null>(null)
  const [importError, setImportError] = useState<string | null>(null)
  const [isImporting, setIsImporting] = useState(false)
  const [modalOpen, setModalOpen] = useState(false)

  const value = useMemo((): ParishDataContextValue => {
    return {
      importResult,
      importError,
      isImporting,
      importProgress: 'pending',
      modalOpen,
      openImportModal: () => setModalOpen(true),
      closeImportModal: () => setModalOpen(false),
      runImportFromFile: async (file: File) => {
        setIsImporting(true)
        setImportError(null)
        try {
          const res = await importGiaodanExcel(file, { fuzzyThreshold: 0.85 })
          setImportResult(res)
          setModalOpen(false)
        } catch (e) {
          setImportError(e instanceof Error ? e.message : 'Import failed')
        } finally {
          setIsImporting(false)
        }
      },
    }
  }, [importError, importResult, isImporting, modalOpen])

  return <ParishDataContext.Provider value={value}>{children}</ParishDataContext.Provider>
}

export function useParishData() {
  const ctx = useContext(ParishDataContext)
  if (!ctx) throw new Error('useParishData must be used within ParishDataProvider')
  return ctx
}
```

- [ ] **Step 3: Run TypeScript check**
```bash
pnpm build
```

Expected: PASS (types compile).

- [ ] **Step 4: Commit**
```bash
git add components/parish-data-provider.tsx
git commit -m "feat(parish): add ParishDataProvider context"
```

---

## Task 7: Implement ImportDataModal and wire TopBar + Hero

**Files:**
- Create: `enterprise-ai-dashboard/components/import-data-modal.tsx`
- Modify: `enterprise-ai-dashboard/components/top-bar.tsx`
- Modify: `enterprise-ai-dashboard/components/hero-section.tsx`
- Modify: `enterprise-ai-dashboard/app/page.tsx` (wrap with provider + include modal)

**Interfaces:**
- Consumes: `useParishData()` context hook
- Produces: modal opens on Import click, and after successful import it closes and refreshes sections.

### Task 7: Upload UI

- [ ] **Step 1: Implement modal component**

Create `components/import-data-modal.tsx`:

```tsx
'use client'

import { useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Upload } from 'lucide-react'
import { useParishData } from './parish-data-provider'

export function ImportDataModal() {
  const { modalOpen, closeImportModal, runImportFromFile, isImporting, importError } = useParishData()
  const inputRef = useRef<HTMLInputElement | null>(null)
  const [fileName, setFileName] = useState<string | null>(null)

  const onPick = async (file: File) => {
    setFileName(file.name)
    await runImportFromFile(file)
  }

  return (
    <AnimatePresence>
      {modalOpen && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/50 p-4">
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 10 }}
            transition={{ duration: 0.2 }}
            className="w-full max-w-xl rounded-xl border border-border bg-card/70 backdrop-blur-xl p-6"
          >
            <div className="flex items-center gap-3 mb-3">
              <Upload className="w-6 h-6 text-primary" />
              <h3 className="text-lg font-semibold text-foreground">Import Excel</h3>
            </div>

            <input
              ref={inputRef}
              type="file"
              accept=".xlsx,.xls"
              className="block w-full text-sm text-muted-foreground"
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) void onPick(f)
              }}
              disabled={isImporting}
            />

            {fileName && (
              <p className="text-xs text-muted-foreground mt-3">
                Selected: {fileName}
              </p>
            )}

            {importError && (
              <p className="text-sm mt-3 text-destructive">
                {importError}
              </p>
            )}

            <div className="mt-5 flex justify-end gap-2">
              <button
                className="px-4 py-2 rounded-lg border border-border text-sm hover:bg-card/60 transition-colors"
                onClick={() => closeImportModal()}
                disabled={isImporting}
              >
                Close
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
```

- [ ] **Step 2: Wire Import button**

Update `components/top-bar.tsx`:
```ts
import { useParishData } from './parish-data-provider'
// inside component: const { openImportModal } = useParishData()
// on Import Data button click: openImportModal()
```

Update `components/hero-section.tsx` similarly: on Import Data button click: `openImportModal()`.

- [ ] **Step 3: Wrap provider in `app/page.tsx`**

Modify `app/page.tsx`:

```tsx
import { ParishDataProvider } from '@/components/parish-data-provider'
import { ImportDataModal } from '@/components/import-data-modal'

export default function Dashboard() {
  return (
    <ParishDataProvider>
      <div className="min-h-screen bg-background">
        <Sidebar />
        <TopBar />
        <ImportDataModal />
        ...
      </div>
    </ParishDataProvider>
  )
}
```

- [ ] **Step 4: Manual smoke test**

Run:
```bash
node_modules/.bin/next
```

Manual:
1. Click “Import Data”
2. Select `giaodan.xlsx`
3. Modal closes after import (or error shown)

- [ ] **Step 5: Commit**
```bash
git add components/import-data-modal.tsx components/top-bar.tsx components/hero-section.tsx app/page.tsx
git commit -m "feat(parish): add Excel upload modal and wiring"
```

---

## Task 8: Update dashboard sections to render imported parish data

**Files (modify):**
- `enterprise-ai-dashboard/components/stats-cards.tsx`
- `enterprise-ai-dashboard/components/knowledge-graph.tsx`
- `enterprise-ai-dashboard/components/ontology-explorer.tsx`
- `enterprise-ai-dashboard/components/data-sources.tsx`
- `enterprise-ai-dashboard/components/pipeline-timeline.tsx`

**Interfaces:**
- All updated sections consume `useParishData()`:
  - `importResult` (null means show existing mocks)

### Task 8a: StatsCards

- [ ] Replace the hardcoded `stats` array with a computed one:
  - If `importResult !== null`, use:
    - Entities → `giaoDanCount`
    - Relationships → `edgesCount`
    - Ontology Classes → `giaoHoCount + diaDiemCount` (MVP mapping)
  - Keep others as empty/estimated placeholders only if needed (no PII changes).

### Task 8b: KnowledgeGraph

- [ ] Replace `nodes/links` constants with `importResult.graphView`.
- [ ] Maintain animated node radius behavior.
- [ ] Create an id→node map and draw edges for `graphView.edges`.
- [ ] Implement highlight:
  - For MVP, highlight nodes when clicked by toggling local state inside KnowledgeGraph and optionally calling back to provider (optional).

### Task 8c: OntologyExplorer

- [ ] Replace `ontologyTree` constant with `importResult.ontology.tree`.
- [ ] When a user clicks a node type/entity label:
  - For MVP, filter/highlight `KnowledgeGraph` by type only (e.g., `GiaoDan`, `GiaoHo`, `DiaDiem`).

### Task 8d: DataSources

- [ ] Replace static card list:
  - Keep non-Excel sources as-is (optional)
  - Set Excel card `status='Connected'` and `records=importResult.source.records`.

### Task 8e: PipelineTimeline

- [ ] Make steps dynamic:
  - Before import: show current static mock.
  - After import: set all steps to `completed` and set “Current Status” text from `importResult.pipelineStatus`.

- [ ] **Step 5: Manual end-to-end test**
  1. Import `giaodan.xlsx`
  2. Confirm stats update from `importResult.stats`
  3. Confirm `CHILD_OF` edges appear (at least some)
  4. Click ontology nodes → highlight on graph (MVP type-level)

- [ ] **Step 6: Commit**
```bash
git add components/stats-cards.tsx components/knowledge-graph.tsx components/ontology-explorer.tsx components/data-sources.tsx components/pipeline-timeline.tsx
git commit -m "feat(parish): render dashboard from imported graph data"
```

---

## Task 9: Final quality gates (no code)

- Manual checklist:
  - [ ] Header validation works: removing `Mã GD` / `Họ Tên` shows schema error and keeps prior state
  - [ ] `Đã Xóa` filtered correctly when marked with `X`
  - [ ] Fuzzy parent linking: when father/mother matches >= 0.85, create `CHILD_OF`
  - [ ] Tie/ambiguity handling: when runner-up close, skip edge
  - [ ] Graph view doesn’t exceed ~150 nodes (performance)
  - [ ] No persistence: refresh clears imported data (RAM-only as spec)

