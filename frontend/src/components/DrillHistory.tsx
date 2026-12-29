import { PermissionGate } from '../access/RequirePermission'
import { useEffect, useState } from 'react'
import { Download, CircleAlert } from 'lucide-react'
import { api } from '../api'
import type { Simulation, SimulationSummary, EvidenceDecision } from '../api'
import { Status, ErrorMessage, Empty } from './ui'
import { message, formatDate, availability } from '../utils'

function DrillDetails({
  workspaceId,
  graphId,
  run,
}: {
  workspaceId: string
  graphId: string
  run: SimulationSummary
}) {

  const [data, setData] =
    useState<Simulation | null>(null)

  const [decisions, setDecisions] =
    useState<EvidenceDecision[]>([])

  const [error, setError] = useState('')

  useEffect(() => {

    const controller = new AbortController()

    async function load() {

      try {

        if (
          run.engine_version.startsWith(
            'evidence-linked'
          )
        ) {
          const saved =
            await api.evidenceSimulation(
              workspaceId,
              graphId,
              run.id,
              controller.signal,
            )

          if (!controller.signal.aborted) {
            setData(saved.simulation)
            setDecisions(saved.decisions)
          }

        } else {

          const saved = await api.simulation(
            workspaceId,
            graphId,
            run.id,
            controller.signal,
          )

          if (!controller.signal.aborted) {
            setData(saved)
          }
        }

      } catch (error) {

        if (!controller.signal.aborted) {
          setError(message(error))
        }
      }
    }

    void load()

    return () => controller.abort()

  }, [workspaceId, graphId, run.id, run.engine_version])

  if (error) {
    return <ErrorMessage error={error} />
  }

  if (!data) {
    return <Empty>Loading simulation...</Empty>
  }

  const critical =
    data.result.critical_processes

  const disrupted =
    critical.available_to_unavailable.length

  return (
    <div className="drill-details">

      <div className="section-heading">

        <div>
          <h3>{data.name}</h3>
          <p>{formatDate(data.created_at)}</p>
        </div>

        <PermissionGate permission="report:download"><a
          className="button secondary"
          href={api.reportUrl(
            workspaceId,
            graphId,
            data.id,
          )}
          download
        >
          <Download size={16} />
          Download report
        </a></PermissionGate>

      </div>

      <div className="impact-grid">

        {[
          {
            name: 'Baseline availability',
            counts: critical.baseline,
          },
          {
            name: 'During disruption',
            counts: critical.scenario,
          },
        ].map(({ name, counts }) => (

          <div className="impact-card" key={name}>

            <span>{name}</span>

            <strong>{availability(counts)}</strong>

            <div className="availability-bar">

              {counts.total > 0 && (
                <>
                  <div
                    className="available-segment"
                    style={{
                      width: `${counts.available / counts.total * 100}%`,
                    }}
                  />

                  <div
                    className="unavailable-segment"
                    style={{
                      width: `${counts.unavailable / counts.total * 100}%`,
                    }}
                  />

                  <div
                    className="unknown-segment"
                    style={{
                      width: `${counts.unknown / counts.total * 100}%`,
                    }}
                  />
                </>
              )}

            </div>

            <small>
              {counts.available} available ·
              {' '}{counts.unavailable} unavailable ·
              {' '}{counts.unknown} unknown
            </small>

          </div>

        ))}

      </div>

      {disrupted > 0 && (
        <div className="impact-alert">
          <CircleAlert size={20} />
          <span>
            {disrupted} critical process
            {disrupted === 1 ? '' : 'es'}
            {' '}became unavailable in this simulation.
          </span>
        </div>
      )}

      <h4>Dependency impact</h4>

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

            {data.result.nodes.map(node => (
              <tr key={node.node_id}>

                <td>
                  <strong>{node.label}</strong>

                  {node.critical && (
                    <small className="critical-label">
                      Critical process
                    </small>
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
                    : node.transition !== 'unchanged'
                      ? 'Cascading impact'
                      : 'Unchanged'}
                </td>

              </tr>
            ))}

          </tbody>
        </table>
      </div>

      {decisions.length > 0 && (
        <div className="evidence-section">

          <h4>Recovery evidence</h4>

          {decisions.map(decision => (
            <article
              className="evidence-row"
              key={decision.node_id}
            >

              <div>
                <strong>{decision.node_id}</strong>
                <p>{decision.reason}</p>
              </div>

              <Status value={decision.effective_state} />

            </article>
          ))}

        </div>
      )}

      <p className="limitation">
        {data.result.assumption}
      </p>

    </div>
  )
}


export default function DrillHistory({
  workspaceId,
  graphId,
}: {
  workspaceId: string
  graphId: string
}) {

  const [runs, setRuns] =
    useState<SimulationSummary[] | null>(null)

  const [selectedId, setSelectedId] =
    useState('')

  const [error, setError] = useState('')

  useEffect(() => {

    const controller = new AbortController()

    api.simulations(
      workspaceId,
      graphId,
      controller.signal,
    )
      .then(items => {

        if (!controller.signal.aborted) {
          setRuns(items)
          setSelectedId(items[0]?.id ?? '')
        }

      })
      .catch(error => {
        if (!controller.signal.aborted) {
          setError(message(error))
        }
      })

    return () => controller.abort()

  }, [workspaceId, graphId])

  if (error) {
    return <ErrorMessage error={error} />
  }

  if (!runs) {
    return <Empty>Loading drill history...</Empty>
  }

  if (!runs.length) {
    return <Empty>No simulation runs for this graph.</Empty>
  }

  const selected = runs.find(
    run => run.id === selectedId
  )

  return (
    <>

      <label className="field-label">
        Select simulation

        <select
          value={selectedId}
          onChange={event =>
            setSelectedId(event.target.value)
          }
        >
          {runs.map(run => (
            <option key={run.id} value={run.id}>
              {run.name}
            </option>
          ))}
        </select>

      </label>

      {selected && (
        <DrillDetails
          key={selected.id}
          workspaceId={workspaceId}
          graphId={graphId}
          run={selected}
        />
      )}

    </>
  )
}


