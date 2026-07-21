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
