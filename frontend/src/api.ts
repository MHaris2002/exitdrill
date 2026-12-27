export type Availability =
  | 'available'
  | 'unavailable'
  | 'unknown'

export interface Workspace {
  id: string
  name: string
  created_at: string
}

export interface Dataset {
  id: string
  name: string
  source_system: string
  source_filename: string
  row_count: number
  snapshot_at: string | null
  imported_at: string
}

export interface DependencyGraph {
  id: string
  name: string
  created_at: string
}

export interface RecoveryPolicy {
  id: string
  name: string
  created_at: string
}

export interface SimulationSummary {
  id: string
  graph_id: string
  name: string
  engine_version: string
  failed_node_ids: string[]
  created_at: string
}

export interface StatusCounts {
  available: number
  unavailable: number
  unknown: number
  total: number
}

export interface ImpactSummary {
  baseline: StatusCounts
  scenario: StatusCounts
  available_to_unavailable: string[]
  available_to_unknown: string[]
  unknown_to_unavailable: string[]
  unchanged: string[]
}

export interface NodeImpact {
  node_id: string
  label: string
  kind: string
  critical: boolean
  forced_failure: boolean

  baseline: {
    status: Availability
  }

  scenario: {
    status: Availability
  }

  transition: string
}

export interface Simulation extends SimulationSummary {
  result: {
    nodes: NodeImpact[]
    all_nodes: ImpactSummary
    critical_processes: ImpactSummary
    assumption: string
  }
}

export interface EvidenceDecision {
  node_id: string
  dataset_id: string | null
  verification_status: string | null
  effective_state: Availability
  reason: string
}

export interface EvidenceSimulation {
  simulation: Simulation
  decisions: EvidenceDecision[]
}

async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {

  const response = await fetch(path, options)

  const body = await response.json().catch(
    () => null
  )

  if (!response.ok) {
    throw new Error(
      typeof body?.detail === 'string'
        ? body.detail
        : `API request failed (${response.status})`
    )
  }

  if (body === null) {
    throw new Error('Invalid API response')
  }

  return body as T
}

function workspacePath(workspaceId: string) {
  return `/api/v1/workspaces/${workspaceId}`
}

function graphPath(
  workspaceId: string,
  graphId: string,
) {
  return (
    `${workspacePath(workspaceId)}` +
    `/dependency-graphs/${graphId}`
  )
}

export const api = {

  workspaces(signal?: AbortSignal) {
    return request<Workspace[]>(
      '/api/v1/workspaces',
      { signal },
    )
  },

  createWorkspace(name: string) {
    return request<Workspace>(
      '/api/v1/workspaces',
      {
        method: 'POST',

        headers: {
          'Content-Type': 'application/json',
        },

        body: JSON.stringify({ name }),
      },
    )
  },

  datasets(
    workspaceId: string,
    signal?: AbortSignal,
  ) {
    return request<Dataset[]>(
      `${workspacePath(workspaceId)}/datasets?limit=100`,
      { signal },
    )
  },

  graphs(
    workspaceId: string,
    signal?: AbortSignal,
  ) {
    return request<DependencyGraph[]>(
      `${workspacePath(workspaceId)}/dependency-graphs?limit=100`,
      { signal },
    )
  },

  policies(
    workspaceId: string,
    signal?: AbortSignal,
  ) {
    return request<RecoveryPolicy[]>(
      `${workspacePath(workspaceId)}/recovery-policies?limit=100`,
      { signal },
    )
  },

  simulations(
    workspaceId: string,
    graphId: string,
    signal?: AbortSignal,
  ) {
    return request<SimulationSummary[]>(
      `${graphPath(workspaceId, graphId)}/simulations?limit=20`,
      { signal },
    )
  },

  simulation(
    workspaceId: string,
    graphId: string,
    simulationId: string,
    signal?: AbortSignal,
  ) {
    return request<Simulation>(
      `${graphPath(workspaceId, graphId)}/simulations/${simulationId}`,
      { signal },
    )
  },

  evidenceSimulation(
    workspaceId: string,
    graphId: string,
    simulationId: string,
    signal?: AbortSignal,
  ) {
    return request<EvidenceSimulation>(
      `${graphPath(workspaceId, graphId)}/evidence-simulations/${simulationId}`,
      { signal },
    )
  },


  dataset(
    workspaceId: string,
    datasetId: string,
    signal?: AbortSignal,
  ) {
    return request<DatasetDetail>(
      `${workspacePath(workspaceId)}/datasets/${datasetId}`,
      { signal },
    )
  },

  datasetRecords(
    workspaceId: string,
    datasetId: string,
    offset = 0,
    limit = 20,
    signal?: AbortSignal,
  ) {
    return request<DatasetRecordsPage>(
      `${workspacePath(workspaceId)}/datasets/${datasetId}/records?offset=${offset}&limit=${limit}`,
      { signal },
    )
  },

  uploadDataset(
    workspaceId: string,
    formData: FormData,
  ) {
    return request<DatasetDetail>(
      `${workspacePath(workspaceId)}/datasets`,
      {
        method: 'POST',
        body: formData,
      },
    )
  },


  graph(workspaceId: string, graphId: string, signal?: AbortSignal) {
    return request<GraphDetail>(
      graphPath(workspaceId, graphId), { signal }
    )
  },

  createGraph(workspaceId: string, graph: GraphCreate) {
    return request<GraphDetail>(
      `${workspacePath(workspaceId)}/dependency-graphs`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(graph),
      }
    )
  },

  graphAnalysis(workspaceId: string, graphId: string, signal?: AbortSignal) {
    return request<GraphAnalysis>(
      `${graphPath(workspaceId, graphId)}/analysis`, { signal }
    )
  },

  reportUrl(
    workspaceId: string,
    graphId: string,
    simulationId: string,
  ) {
    return (
      `${graphPath(workspaceId, graphId)}` +
      `/simulations/${simulationId}/report/download`
    )
  },
}


export interface DatasetDetail extends Dataset {
  columns: string[]
  original_columns: string[]
  checksum: string
  size_bytes: number
}

export interface DatasetRecord {
  row_number: number
  data: Record<string, string | null>
}

export interface DatasetRecordsPage {
  total: number
  offset: number
  limit: number
  records: DatasetRecord[]
}


export type NodeKind = 'system' | 'dataset' | 'process' | 'resource'

export interface GraphNodeSpec {
  id: string
  label: string
  kind: NodeKind
  critical: boolean
  dataset_id: string | null
}

export interface RequirementSpec {
  dependent_id: string
  group_id: string
  prerequisite_ids: string[]
}

export interface GraphCreate {
  name: string
  nodes: GraphNodeSpec[]
  requirements: RequirementSpec[]
}

export interface GraphDetail extends DependencyGraph {
  workspace_id: string
  nodes: GraphNodeSpec[]
  requirements: RequirementSpec[]
}

export interface GraphAnalysis {
  graph_id: string
  node_count: number
  requirement_group_count: number
  root_ids: string[]
  topological_order: string[]
  single_points_of_failure: {
    failed_node_id: string
    affected_nodes: string[]
    affected_critical_processes: string[]
  }[]
  assumption: string
}
