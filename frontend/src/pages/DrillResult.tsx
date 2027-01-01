import { PermissionGate } from '../access/RequirePermission'
import { useCallback } from 'react'
import { useParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import {
  ArrowLeft,
  Download,
  Play,
  BrainCircuit,
  AlertTriangle,
} from 'lucide-react'
import { api } from '../api'
import type { StatusCounts } from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Status } from '../components/ui'
import GraphCanvas from '../components/GraphCanvas'
import { formatDate } from '../utils'

function AvailabilityCard({
  label,
  counts,
}: {
  label: string
  counts: StatusCounts
}) {
  const percentage = counts.total
    ? Math.round(counts.available / counts.total * 100)
    : null

  return (
    <article className="impact-card">
      <span>{label}</span>
      <h2>{percentage === null ? 'N/A' : `${percentage}%`}</h2>

      <div className="availability-segments">
        {counts.total > 0 && (
          <>
            <span
              className="segment-available"
              style={{ width: `${counts.available / counts.total * 100}%` }}
            />
            <span
              className="segment-unavailable"
              style={{ width: `${counts.unavailable / counts.total * 100}%` }}
            />
            <span
              className="segment-unknown"
              style={{ width: `${counts.unknown / counts.total * 100}%` }}
            />
          </>
        )}
      </div>

      <small>
        {counts.available} available · {counts.unavailable} unavailable
        {' · '}{counts.unknown} unknown
      </small>
    </article>
  )
}

export default function DrillResult({
  workspaceId,
}: {
  workspaceId: string
}) {
  const { graphId = '', simulationId = '' } = useParams()

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const [graph, simulation] = await Promise.all([
        api.graph(workspaceId, graphId, signal),
        api.simulation(workspaceId, graphId, simulationId, signal),
      ])

      const evidence = simulation.engine_version.startsWith('evidence-linked')
        ? await api.evidenceSimulation(
            workspaceId, graphId, simulationId, signal,
          )
        : null

      return {
        graph,
        simulation: evidence?.simulation ?? simulation,
        evidence,
      }
    },
    [workspaceId, graphId, simulationId],
  )

  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Loading disruption result...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  const { graph, simulation, evidence } = data
  const result = simulation.result

  const critical = result.critical_processes

  const newlyUnavailable = critical.available_to_unavailable.length
  const newlyUnknown = critical.available_to_unknown.length

  const scenarioStates = Object.fromEntries(
    result.nodes.map((node) => [
      node.node_id,
      node.scenario.status,
    ]),
  )

  return (
    <>
      <Link
        to={`/drills?graph=${graphId}`}
        className="back-link"
      >
        <ArrowLeft size={17} /> Disruption drills
      </Link>

      <header className="page-header">
        <div>
          <h1>{simulation.name}</h1>
          <p>
            {graph.name} · {formatDate(simulation.created_at)}
          </p>
        </div>

        <div className="map-card-actions">

          <PermissionGate permission="ai:analyze">
            <Link
              className="button secondary"
              to={`/drills/${graphId}/${simulationId}/ai-analysis`}
            >
              <BrainCircuit size={17} /> AI analysis
            </Link>
          </PermissionGate>

          {evidence && (
            <Link
              className="button secondary"
              to={`/drills/${graphId}/${simulationId}/package`}
            >
              <Download size={17} /> Recovery package
            </Link>
          )}

          <PermissionGate permission="report:download"><a
            className="button secondary"
            href={api.reportUrl(workspaceId, graphId, simulationId)}
          >
            <Download size={17} /> Impact report
          </a></PermissionGate>

          <Link
            className="button primary"
            to={`/drills/new?graph=${graphId}`}
          >
            <Play size={17} /> New drill
          </Link>
        </div>
      </header>

      <section className="panel">
        <div className="section-heading">
          <h2>Critical process availability</h2>

          <span className="node-type-tag dataset">
            {evidence ? 'Evidence-linked drill' : 'Model-only drill'}
          </span>
        </div>

        <div className="impact-grid">
          <AvailabilityCard
            label="Before disruption"
            counts={critical.baseline}
          />
          <AvailabilityCard
            label="During disruption"
            counts={critical.scenario}
          />
        </div>

        <p className="graph-help">
          Percentage represents the number of modelled available
          critical processes divided by all configured critical processes.
          Unknown processes are not counted as available.
        </p>

        {newlyUnavailable > 0 && (
          <div className="risk-card">
            <div className="risk-heading">
              <AlertTriangle size={20} />
              <strong>
                {newlyUnavailable} critical process(es)
                became unavailable.
              </strong>
            </div>
          </div>
        )}

        {newlyUnknown > 0 && (
          <p className="limitation">
            {newlyUnknown} previously available critical process(es)
            became unknown during the scenario.
          </p>
        )}
      </section>

      <section className="panel graph-panel">
        <h2>Disruption impact map</h2>

        <div className="graph-legend">
          <span><i className="segment-available" />Available</span>
          <span><i className="segment-unavailable" />Unavailable</span>
          <span><i className="segment-unknown" />Unknown</span>
        </div>

        <GraphCanvas
          nodes={graph.nodes}
          requirements={graph.requirements}
          scenarioStates={scenarioStates}
        />
      </section>

      <section className="panel">
        <h2>Component impact analysis</h2>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Component</th>
                <th>Baseline</th>
                <th>Scenario</th>
                <th>Impact</th>
              </tr>
            </thead>

            <tbody>
              {result.nodes.map((node) => (
                <tr key={node.node_id}>
                  <td>
                    <strong>{node.label}</strong>
                    {node.critical && (
                      <div className="danger-text">
                        Critical process
                      </div>
                    )}
                  </td>

                  <td>
                    <Status value={node.baseline.status} />
                  </td>

                  <td>
                    <Status value={node.scenario.status} />
                  </td>

                  <td>
                    {node.forced_failure
                      ? 'Simulated failure'
                      : node.transition === 'unchanged'
                        ? 'Unchanged'
                        : node.transition.replaceAll('_', ' ')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {evidence && (
        <section className="panel">
          <h2>Applied recovery evidence</h2>

          <div className="verification-check-list">
            {evidence.decisions.map((decision) => (
              <article
                key={decision.node_id}
                className="graph-item"
              >
                <div className="section-heading">
                  <strong>
                    {graph.nodes.find(
                      (node) => node.id === decision.node_id,
                    )?.label ?? decision.node_id}
                  </strong>

                  <Status value={decision.effective_state} />
                </div>

                <p>{decision.reason}</p>

                {decision.verification_status && (
                  <span>
                    Verification: <Status value={decision.verification_status} />
                  </span>
                )}

                {decision.verification_evaluated_at && (
                  <small>
                    Evaluated {formatDate(decision.verification_evaluated_at)}
                  </small>
                )}

                {decision.policy_id && decision.recovery_run_id && (
                  <Link
                    className="back-link"
                    to={`/policies/${decision.policy_id}/runs/${decision.recovery_run_id}`}
                  >
                    Inspect recovery verification result
                  </Link>
                )}
              </article>
            ))}
          </div>
        </section>
      )}

      <section className="panel">
        <h2>Simulation assumptions</h2>

        <p className="graph-help">
          Engine version: {simulation.engine_version}
        </p>

        <p className="limitation">{result.assumption}</p>
      </section>
    </>
  )
}
