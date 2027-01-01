import { useCallback, useState } from 'react'
import { useSearchParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Database,
  GitBranch,
  ShieldCheck,
} from 'lucide-react'
import {
  api,
  type GraphDetail,
  type SimulationSummary,
} from '../api'
import { Empty, ErrorMessage, Metric, Status } from '../components/ui'
import { useLoad } from '../hooks/useLoad'
import { formatDate } from '../utils'

interface Props {
  workspaceId: string
}

function EvidenceReview({
  workspaceId,
  graph,
  drill,
}: {
  workspaceId: string
  graph: GraphDetail
  drill: SimulationSummary
}) {
  const loader = useCallback(
    (signal: AbortSignal) =>
      api.evidenceSimulation(
        workspaceId,
        graph.id,
        drill.id,
        signal,
      ),
    [workspaceId, graph.id, drill.id],
  )

  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Loading recovery evidence...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  const decisions = new Map(
    data.decisions.map(decision => [
      decision.node_id,
      decision,
    ]),
  )

  const datasetNodes = graph.nodes.filter(
    node => node.kind === 'dataset',
  )

  const findings = datasetNodes.map(node => {
    const decision = decisions.get(node.id)

    return {
      node,
      decision,
      state: decision?.effective_state ?? 'unknown',
    }
  })

  const available = findings.filter(
    item => item.state === 'available',
  ).length

  const unavailable = findings.filter(
    item => item.state === 'unavailable',
  ).length

  const unknown = findings.filter(
    item => item.state === 'unknown',
  ).length

  const recorded = findings.filter(
    item => Boolean(item.decision?.recovery_run_id),
  ).length

  return (
    <>
      <section className="panel">
        <div className="section-heading">
          <h2>Historical recovery evidence</h2>
          <Link
            className="button secondary"
            to={`/drills/${graph.id}/${drill.id}`}
          >
            View drill <ArrowRight size={16} />
          </Link>
        </div>

        <p className="insight-muted">
          {drill.name} · {formatDate(drill.created_at)}
        </p>

        <div className="insight-summary-grid">
          <div className="insight-stat">
            <span>Dataset nodes with recorded verification</span>
            <strong>{recorded} / {datasetNodes.length}</strong>
          </div>

          <div className="insight-stat insight-good">
            <span>Modelled available</span>
            <strong>{available}</strong>
          </div>

          <div className="insight-stat insight-bad">
            <span>Modelled unavailable</span>
            <strong>{unavailable}</strong>
          </div>

          <div className="insight-stat insight-unknown">
            <span>Unknown</span>
            <strong>{unknown}</strong>
          </div>
        </div>

        {findings.length === 0 ? (
          <Empty>No dataset nodes are configured in this map.</Empty>
        ) : (
          <div className="insight-finding-list">
            {findings.map(({ node, decision, state }) => (
              <article className="insight-finding" key={node.id}>
                <div className="insight-finding-header">
                  <strong>{node.label}</strong>
                  <Status value={state} />
                </div>

                <p>
                  {decision?.reason ??
                    'No recovery evidence was recorded for this component.'}
                </p>

                {decision?.policy_id &&
                  decision?.recovery_run_id && (
                    <Link
                      className="back-link"
                      to={`/policies/${decision.policy_id}/runs/${decision.recovery_run_id}`}
                    >
                      Inspect recovery verification
                    </Link>
                  )}
              </article>
            ))}
          </div>
        )}

        <p className="limitation">
          These states describe a historical simulation.
          They do not establish current backup availability
          or independently verified recovery.
        </p>
      </section>

      <section className="panel">
        <h2>Evidence-based recommended actions</h2>

        <div className="insight-finding-list">
          {findings.filter(item => item.state !== 'available')
            .length === 0 && (
            <Empty>
              No unavailable or unknown dataset states were
              identified in this selected drill.
            </Empty>
          )}

          {findings
            .filter(item => item.state !== 'available')
            .map(({ node, state }) => (
              <article className="insight-action" key={node.id}>
                <AlertTriangle size={21} />

                <div>
                  <h3>{node.label}</h3>

                  {state === 'unavailable' ? (
                    <p>
                      Investigate the failed or unavailable
                      recovery evidence. Correct the underlying
                      issue, import an updated dataset and
                      execute a new recovery verification.
                    </p>
                  ) : (
                    <p>
                      Obtain matching, sufficiently recent
                      recovery evidence before relying on
                      this dataset as a fallback.
                    </p>
                  )}

                  <Link className="back-link" to="/policies">
                    Open recovery policies
                  </Link>
                </div>
              </article>
            ))}
        </div>
      </section>
    </>
  )
}

function GraphInsights({
  workspaceId,
  graphId,
}: {
  workspaceId: string
  graphId: string
}) {
  const [selectedDrill, setSelectedDrill] = useState('')

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const [graph, analysis, simulations] = await Promise.all([
        api.graph(workspaceId, graphId, signal),
        api.graphAnalysis(workspaceId, graphId, signal),
        api.simulations(workspaceId, graphId, signal),
      ])

      return { graph, analysis, simulations }
    },
    [workspaceId, graphId],
  )

  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Analysing dependency map...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  const { graph, analysis, simulations } = data

  const critical = graph.nodes.filter(
    node => node.kind === 'process' && node.critical,
  )

  const datasetNodes = graph.nodes.filter(
    node => node.kind === 'dataset',
  )

  const evidenceDrills = simulations.filter(
    run =>
      run.engine_version === 'evidence-linked-simulation-v1',
  )

  const currentDrill = evidenceDrills.find(
    drill => drill.id === selectedDrill,
  )

  const label = (id: string) =>
    graph.nodes.find(node => node.id === id)?.label ?? id

  return (
    <>
      <div className="metrics-grid four-metric-grid">
        <Metric
          label="Critical processes"
          value={critical.length}
          icon={<Activity />}
        />

        <Metric
          label="Single points of failure"
          value={analysis.single_points_of_failure.length}
          icon={<AlertTriangle />}
        />

        <Metric
          label="Dataset components"
          value={datasetNodes.length}
          icon={<Database />}
        />

        <Metric
          label="Recent evidence-linked drills"
          value={evidenceDrills.length}
          icon={<ShieldCheck />}
        />
      </div>

      <section className="panel">
        <div className="section-heading">
          <h2>Critical dependency vulnerabilities</h2>

          <Link
            className="button secondary"
            to={`/dependencies/${graph.id}`}
          >
            View dependency map
          </Link>
        </div>

        {analysis.single_points_of_failure.length === 0 ? (
          <Empty>
            No single points of failure were identified
            under the configured structural assumptions.
          </Empty>
        ) : (
          <div className="insight-finding-list">
            {analysis.single_points_of_failure.map(item => (
              <article
                className="insight-finding"
                key={item.failed_node_id}
              >
                <div className="insight-finding-header">
                  <strong>
                    {label(item.failed_node_id)}
                  </strong>

                  <span className="insight-risk-tag">
                    {item.affected_critical_processes.length}
                    {' critical processes affected'}
                  </span>
                </div>

                <p>
                  Potential cascading impact:
                  {' '}
                  {item.affected_nodes.map(label).join(', ')}
                </p>

                {item.affected_critical_processes.length > 0 && (
                  <p>
                    <strong>Affected critical processes:</strong>
                    {' '}
                    {item.affected_critical_processes
                      .map(label)
                      .join(', ')}
                  </p>
                )}

                <p className="insight-recommendation">
                  Recommended action: investigate an independently
                  viable alternative or recovery procedure, then
                  validate it in a new disruption drill.
                </p>
              </article>
            ))}
          </div>
        )}

        <p className="limitation">{analysis.assumption}</p>
      </section>

      <section className="panel">
        <h2>Assess recovery evidence</h2>

        {evidenceDrills.length === 0 ? (
          <Empty>
            No evidence-linked drills were found in the
            recent drill history.
          </Empty>
        ) : (
          <label className="field-label">
            Select a historical evidence-linked drill

            <select
              value={selectedDrill}
              onChange={event =>
                setSelectedDrill(event.target.value)}
            >
              <option value="">Select a drill</option>

              {evidenceDrills.map(drill => (
                <option key={drill.id} value={drill.id}>
                  {drill.name} — {formatDate(drill.created_at)}
                </option>
              ))}
            </select>
          </label>
        )}
      </section>

      {currentDrill && (
        <EvidenceReview
          key={currentDrill.id}
          workspaceId={workspaceId}
          graph={graph}
          drill={currentDrill}
        />
      )}
    </>
  )
}

export default function ResilienceInsights({
  workspaceId,
}: Props) {
  const [params, setParams] = useSearchParams()

  const loader = useCallback(
    (signal: AbortSignal) =>
      api.graphs(workspaceId, signal),
    [workspaceId],
  )

  const { data, loading, error } = useLoad(loader)

  const graph =
    data?.find(item => item.id === params.get('graph')) ??
    data?.[0]

  return (
    <>
      <Link className="back-link" to="/drills">
        ← Disruption drills
      </Link>

      <div className="page-header">
        <div>
          <h1>Resilience insights</h1>
          <p>
            Explore modelled operational vulnerabilities
            and recorded recovery evidence.
          </p>
        </div>

        {graph && (
          <Link
            className="button primary"
            to={`/drills/insights/compare?graph=${graph.id}`}
          >
            <BarChart3 size={18} /> Compare drills
          </Link>
        )}
      </div>

      {loading && <p>Loading dependency maps...</p>}
      {error && <ErrorMessage error={error} />}

      {data && !graph && (
        <Empty>Create a dependency map to begin.</Empty>
      )}

      {graph && (
        <>
          <section className="panel">
            <label className="field-label">
              <span>
                <GitBranch size={16} /> Business dependency map
              </span>

              <select
                value={graph.id}
                onChange={event =>
                  setParams({ graph: event.target.value })}
              >
                {data?.map(item => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            </label>
          </section>

          <GraphInsights
            key={graph.id}
            workspaceId={workspaceId}
            graphId={graph.id}
          />
        </>
      )}
    </>
  )
}
