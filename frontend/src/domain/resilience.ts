import type {
  Availability,
  EvidenceSimulation,
  GraphDetail,
  Simulation,
} from '../api'

export interface ComparedProcess {
  id: string
  label: string
  model: Availability
  evidence: Availability
}

type Comparison =
  | {
      comparable: false
      reason: string
    }
  | {
      comparable: true
      processes: ComparedProcess[]
      modelAvailable: number
      evidenceAvailable: number
      total: number
      modelPercentage: number | null
      evidencePercentage: number | null
      availabilityGap: number | null
    }

function sortedIds(ids: string[]) {
  return JSON.stringify([...new Set(ids)].sort())
}

function validState(value: unknown): value is Availability {
  return (
    value === 'available' ||
    value === 'unavailable' ||
    value === 'unknown'
  )
}

export function compareDrills(
  graph: GraphDetail,
  model: Simulation,
  evidence: EvidenceSimulation,
): Comparison {
  const linked = evidence.simulation

  const reject = (reason: string): Comparison => ({
    comparable: false,
    reason,
  })

  if (
    model.graph_id !== graph.id ||
    linked.graph_id !== graph.id
  ) {
    return reject('Both drills must use the same dependency map.')
  }

  if (
    model.engine_version !== 'dependency-simulation-v1' ||
    linked.engine_version !== 'evidence-linked-simulation-v1'
  ) {
    return reject('The selected simulation types are incompatible.')
  }

  if (
    sortedIds(model.failed_node_ids) !==
    sortedIds(linked.failed_node_ids)
  ) {
    return reject('The drills simulate different component failures.')
  }

  const modelStates = model.baseline_states
  const evidenceStates = evidence.requested_baseline_states

  if (!modelStates || !evidenceStates) {
    return reject('Recorded baseline assumptions are missing.')
  }

  const knownIds = new Set(graph.nodes.map(node => node.id))

  for (const states of [modelStates, evidenceStates]) {
    for (const [id, state] of Object.entries(states)) {
      if (!knownIds.has(id) || !validState(state)) {
        return reject('A recorded baseline assumption is invalid.')
      }
    }
  }

  for (const node of graph.nodes) {
    if (
      node.kind !== 'dataset' &&
      modelStates[node.id] !== evidenceStates[node.id]
    ) {
      return reject(
        `Baseline assumptions differ for ${node.label}.`
      )
    }
  }

  const modelNodes = new Map(
    model.result.nodes.map(node => [node.node_id, node]),
  )

  const evidenceNodes = new Map(
    linked.result.nodes.map(node => [node.node_id, node]),
  )

  const processes: ComparedProcess[] = []

  for (const node of graph.nodes) {
    if (node.kind !== 'process' || !node.critical) {
      continue
    }

    const left = modelNodes.get(node.id)?.scenario.status
    const right = evidenceNodes.get(node.id)?.scenario.status

    if (!validState(left) || !validState(right)) {
      return reject(
        `A simulation result is missing for ${node.label}.`
      )
    }

    processes.push({
      id: node.id,
      label: node.label,
      model: left,
      evidence: right,
    })
  }

  const total = processes.length

  const modelAvailable = processes.filter(
    process => process.model === 'available',
  ).length

  const evidenceAvailable = processes.filter(
    process => process.evidence === 'available',
  ).length

  const modelPercentage = total
    ? (modelAvailable / total) * 100
    : null

  const evidencePercentage = total
    ? (evidenceAvailable / total) * 100
    : null

  return {
    comparable: true,
    processes,
    modelAvailable,
    evidenceAvailable,
    total,
    modelPercentage,
    evidencePercentage,
    availabilityGap:
      modelPercentage === null || evidencePercentage === null
        ? null
        : modelPercentage - evidencePercentage,
  }
}
