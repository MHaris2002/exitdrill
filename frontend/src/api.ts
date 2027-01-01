
export type WorkspaceRole =
  | 'owner'
  | 'administrator'
  | 'analyst'
  | 'viewer'

export type AssignableRole = Exclude<WorkspaceRole, 'owner'>

export type Permission =
  | 'ai:analyze'
  | 'workspace:read'
  | 'records:read'
  | 'configuration:write'
  | 'drill:execute'
  | 'report:download'
  | 'package:export'
  | 'members:manage'
  | 'audit:read'

export type AuditOutcome =
  | 'success'
  | 'denied'
  | 'failed'

export interface WorkspaceAuditEvent {
  id: string
  workspace_id: string
  actor_user_id: string
  actor_name: string | null
  actor_role: string
  action: string
  resource_type: string
  target_id: string | null
  outcome: AuditOutcome
  status_code: number
  occurred_at: string
}

export interface AccountSecurityEvent {
  id: string
  actor_user_id: string
  action: string
  outcome: AuditOutcome
  status_code: number
  occurred_at: string
}

export interface ActivityPage<T> {
  total: number
  limit: number
  offset: number
  items: T[]
}

export interface AuditQuery {
  limit: number
  offset: number
  action?: string
  outcome?: AuditOutcome | ''
}

export interface WorkspaceAccess {
  workspace_id: string
  user_id: string
  role: WorkspaceRole
  permissions: Permission[]
}

export interface WorkspaceMember {
  user_id: string
  email: string
  display_name: string
  is_active: boolean
  role: WorkspaceRole
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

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
  baseline_states?: Record<string, Availability>;
  result: {
    nodes: NodeImpact[]
    all_nodes: ImpactSummary
    critical_processes: ImpactSummary
    assumption: string
  }
}

export interface EvidenceDecision {
  policy_id?: string | null
  recovery_run_id?: string | null
  verification_evaluated_at?: string | null

  node_id: string
  dataset_id: string | null
  verification_status: string | null
  effective_state: Availability
  reason: string
}

export interface EvidenceSimulation {
  requested_baseline_states?: Record<string, Availability>;
  simulation: Simulation
  decisions: EvidenceDecision[]
}

async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {

  const method = (
    options?.method ?? 'GET'
  ).toUpperCase()

  const headers = new Headers(options?.headers)

  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    headers.set('X-ExitDrill-Request', '1')
  }

  const response = await fetch(path, {
    ...options,
    headers,
    credentials: 'same-origin',
  })

  const body = await response.json().catch(
    () => null
  )

  if (!response.ok) {
    throw new ApiError(
      response.status,
      typeof body?.detail === 'string'
        ? body.detail
        : `API request failed (${response.status})`
    )
  }

  if (response.status === 204) {
    return undefined as T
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

  generateAIAnalysis(
    workspaceId: string,
    graphId: string,
    simulationId: string,
    signal?: AbortSignal,
  ) {
    return request<AIAnalysisResponse>(
      `${graphPath(workspaceId, graphId)}/simulations/${simulationId}/ai-analysis`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          confirm: true,
        }),
        signal,
      },
    )
  },


  workspaceAuditEvents(
    workspaceId: string,
    query: AuditQuery,
    signal?: AbortSignal,
  ) {
    const params = new URLSearchParams({
      limit: String(query.limit),
      offset: String(query.offset),
    })

    if (query.action) {
      params.set('action', query.action)
    }

    if (query.outcome) {
      params.set('outcome', query.outcome)
    }

    return request<ActivityPage<WorkspaceAuditEvent>>(
      `${workspacePath(workspaceId)}/audit-events?${params}`,
      { signal, cache: 'no-store' },
    )
  },

  accountSecurityEvents(
    limit: number,
    offset: number,
    signal?: AbortSignal,
  ) {
    const params = new URLSearchParams({
      limit: String(limit),
      offset: String(offset),
    })

    return request<ActivityPage<AccountSecurityEvent>>(
      `/api/v1/auth/security-events?${params}`,
      { signal, cache: 'no-store' },
    )
  },


  workspaceAccess(workspaceId: string, signal?: AbortSignal) {
    return request<WorkspaceAccess>(
      `${workspacePath(workspaceId)}/access`,
      { signal },
    )
  },

  workspaceMembers(workspaceId: string, signal?: AbortSignal) {
    return request<WorkspaceMember[]>(
      `${workspacePath(workspaceId)}/memberships`,
      { signal },
    )
  },

  addMember(
    workspaceId: string,
    email: string,
    role: AssignableRole,
  ) {
    return request<WorkspaceMember>(
      `${workspacePath(workspaceId)}/memberships`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, role }),
      },
    )
  },

  updateMember(
    workspaceId: string,
    userId: string,
    role: AssignableRole,
  ) {
    return request<WorkspaceMember>(
      `${workspacePath(workspaceId)}/memberships/${userId}`,
      {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role }),
      },
    )
  },

  removeMember(workspaceId: string, userId: string) {
    return request<void>(
      `${workspacePath(workspaceId)}/memberships/${userId}`,
      { method: 'DELETE' },
    )
  },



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


  recoveryPolicy(workspaceId: string, policyId: string, signal?: AbortSignal) {
    return request<PolicyDetail>(
      `${workspacePath(workspaceId)}/recovery-policies/${policyId}`,
      { signal }
    )
  },

  createRecoveryPolicy(workspaceId: string, name: string, config: PolicyConfig) {
    return request<PolicyDetail>(
      `${workspacePath(workspaceId)}/recovery-policies`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, config }),
      }
    )
  },

  recoveryRuns(workspaceId: string, policyId: string, signal?: AbortSignal) {
    return request<RecoveryRunSummary[]>(
      `${workspacePath(workspaceId)}/recovery-policies/${policyId}/runs?limit=100`,
      { signal }
    )
  },

  executeRecovery(workspaceId: string, policyId: string, datasetId: string) {
    return request<RecoveryRunDetail>(
      `${workspacePath(workspaceId)}/recovery-policies/${policyId}/runs`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dataset_id: datasetId }),
      }
    )
  },

  recoveryRun(
    workspaceId: string,
    policyId: string,
    runId: string,
    signal?: AbortSignal
  ) {
    return request<RecoveryRunDetail>(
      `${workspacePath(workspaceId)}/recovery-policies/${policyId}/runs/${runId}`,
      { signal }
    )
  },


  createSimulation(
    workspaceId: string,
    graphId: string,
    scenario: SimulationCreate
  ) {
    return request<Simulation>(
      `${graphPath(workspaceId, graphId)}/simulations`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(scenario),
      }
    )
  },

  createEvidenceSimulation(
    workspaceId: string,
    graphId: string,
    scenario: EvidenceSimulationCreate
  ) {
    return request<EvidenceSimulation>(
      `${graphPath(workspaceId, graphId)}/evidence-simulations`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(scenario),
      }
    )
  },


  async recoveryPackage(
    workspaceId: string,
    graphId: string,
    simulationId: string,
    datasetIds: string[],
    confirmed: boolean
  ): Promise<Blob> {
    const response = await fetch(
      `${graphPath(workspaceId, graphId)}/evidence-simulations/${simulationId}/package`,
      {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-ExitDrill-Request': '1',
        },
        body: JSON.stringify({
          dataset_ids: datasetIds,
          confirm_sensitive_export: confirmed,
        }),
      }
    )

    if (!response.ok) {
      const body = await response.json().catch(() => null)

      throw new Error(
        typeof body?.detail === 'string'
          ? body.detail
          : `Recovery package generation failed (${response.status})`
      )
    }

    const contentType = response.headers
      .get('content-type')
      ?.split(';')[0]
      .trim()

    if (contentType !== 'application/zip') {
      throw new Error('The server did not return a ZIP response.')
    }

    const archive = await response.blob()

    if (!archive.size) {
      throw new Error('The server returned an empty archive.')
    }

    return archive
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


export type VerificationStatus = 'pass' | 'fail' | 'unknown'

export interface RelationshipRule {
  id: string
  mode: 'reference_integrity' | 'expected_coverage'
  local_columns: string[]
  reference_dataset_id: string
  reference_columns: string[]
}

export interface PolicyConfig {
  key_columns: string[]
  required_columns: string[]
  required_values: string[]
  minimum_rows: number
  relationships: RelationshipRule[]
  max_snapshot_age_minutes: number | null
}

export interface PolicyDetail extends RecoveryPolicy {
  config: PolicyConfig
}

export interface RecoveryRunSummary {
  id: string
  policy_id: string
  dataset_id: string
  engine_version: string
  overall_status: VerificationStatus
  evaluated_at: string
}

export interface RecoveryCheck {
  check_id: string
  status: VerificationStatus
  detail: string
  checked_count: number | null
  issue_count: number | null
  sample_row_numbers: number[]
  sample_dataset_id: string | null
}

export interface RecoveryEvidence {
  dataset_id: string
  role: 'candidate' | 'reference'
  checksum: string
  source_system: string
  row_count: number
  snapshot_at: string | null
  imported_at: string
}

export interface RecoveryRunDetail extends RecoveryRunSummary {
  policy_snapshot: PolicyConfig
  evidence: RecoveryEvidence[]
  result: {
    dataset_id: string
    evaluated_at: string
    overall_status: VerificationStatus
    passed_checks: number
    failed_checks: number
    unknown_checks: number
    checks: RecoveryCheck[]
    limitation: string
  }
}


export interface SimulationCreate {
  name: string
  failed_node_ids: string[]
  baseline_states: Record<string, Availability>
}

export interface EvidenceLink {
  node_id: string
  policy_id: string
  run_id: string
}

export interface EvidenceSimulationCreate extends SimulationCreate {
  evidence_links: EvidenceLink[]
  max_evidence_age_minutes: number
}


export interface AIEvidenceFact {
  fact_id: string
  statement: string
}

export interface AIStatement {
  text: string
  evidence_ids: string[]
}

export interface AIRecommendation {
  priority: 'high' | 'medium' | 'low'
  action: string
  evidence_ids: string[]
}

export interface AIAnalysisResponse {
  simulation_id: string
  graph_id: string
  model: string
  generated_at: string
  evidence_mode: 'model-only' | 'evidence-linked'
  facts: AIEvidenceFact[]
  component_aliases: Record<string, string>
  analysis: {
    summary: AIStatement
    findings: AIStatement[]
    recommendations: AIRecommendation[]
  }
  limitation: string
}
