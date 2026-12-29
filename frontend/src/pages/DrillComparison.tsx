import { useCallback, useState } from 'react'
import { useSearchParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import { AlertTriangle, BarChart3 } from 'lucide-react'
import { api, type GraphDetail } from '../api'
import { Empty, ErrorMessage, Status } from '../components/ui'
import { useLoad } from '../hooks/useLoad'
import { compareDrills } from '../domain/resilience'
import { formatDate } from '../utils'

function PercentageCard({
  label,
  percentage,
  count,
  total,
}: {
  label: string
  percentage: number | null
  count: number
  total: number
}) {
  return (
    <div className="comparison-stat">
      <span>{label}</span>

      <strong>
        {percentage === null
          ? 'N/A'
          : `${Number(percentage.toFixed(1))}%`}
      </strong>

      <div className="comparison-track">
        <div
          className="comparison-fill"
          style={{ width: `${percentage ?? 0}%` }}
        />
      </div>

      <small>
        {count} of {total} critical processes available
      </small>
    </div>
  )
}

function ComparisonResult({
  workspaceId,
  graph,
  modelId,
  evidenceId,
}: {
  workspaceId: string
  graph: GraphDetail
  modelId: string
  evidenceId: string
}) {
  const loader = useCallback(
    async (signal: AbortSignal) => {
      const [model, evidence] = await Promise.all([
        api.simulation(
          workspaceId, graph.id, modelId, signal,
        ),
        api.evidenceSimulation(
          workspaceId, graph.id, evidenceId, signal,
        ),
      ])

      return { model, evidence }
    },
    [workspaceId, graph.id, modelId, evidenceId],
  )

  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Comparing recorded drills...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  const comparison = compareDrills(
    graph,
    data.model,
    data.evidence,
  )

  if (!comparison.comparable) {
    return (
      <section className="panel">
        <div className="comparison-warning">
          <AlertTriangle size={24} />

          <div>
            <h3>Drills cannot be directly compared</h3>
            <p>{comparison.reason}</p>
          </div>
        </div>

        <p>
          Select drills using the same dependency map,
          simulated failures and non-dataset baseline assumptions.
        </p>
      </section>
    )
  }

  const reduced = comparison.processes.filter(
    process =>
      process.model === 'available' &&
      process.evidence !== 'available',
  )

  const gap = comparison.availabilityGap

  return (
    <>
      <section className="panel">
        <h2>Critical process availability during disruption</h2>

        <div className="comparison-grid">
          <PercentageCard
            label="Model-only drill"
            percentage={comparison.modelPercentage}
            count={comparison.modelAvailable}
            total={comparison.total}
          />

          <PercentageCard
            label="Evidence-linked drill"
            percentage={comparison.evidencePercentage}
            count={comparison.evidenceAvailable}
            total={comparison.total}
          />
        </div>

        <div className="comparison-gap">
          <span className="insight-muted">
            Model-only minus evidence-linked availability
          </span>

          <strong className={
            gap !== null && gap > 0
              ? 'comparison-negative'
              : ''
          }>
            {gap === null
              ? 'N/A'
              : `${Number(gap.toFixed(1))} percentage points`}
          </strong>

          <p>
            {gap === null
              ? 'No critical processes are configured.'
              : gap > 0
                ? 'The model-only drill reports higher availability than the evidence-linked drill.'
                : gap < 0
                  ? 'The evidence-linked drill reports higher availability than the model-only drill.'
                  : 'Both drills report the same aggregate critical process availability.'}
          </p>
        </div>

        <div className="insight-link-row">
          <Link
            className="button secondary"
            to={`/drills/${graph.id}/${modelId}`}
          >
            View model-only drill
          </Link>

          <Link
            className="button secondary"
            to={`/drills/${graph.id}/${evidenceId}`}
          >
            View evidence-linked drill
          </Link>
        </div>
      </section>

      <section className="panel">
        <h2>Critical process comparison</h2>

        {comparison.processes.length === 0 ? (
          <Empty>No critical processes to compare.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Business process</th>
                  <th>Model-only</th>
                  <th>Evidence-linked</th>
                  <th>Difference</th>
                </tr>
              </thead>

              <tbody>
                {comparison.processes.map(process => (
                  <tr key={process.id}>
                    <td>{process.label}</td>
                    <td><Status value={process.model} /></td>
                    <td><Status value={process.evidence} /></td>
                    <td>
                      {process.model === process.evidence
                        ? 'Unchanged'
                        : `${process.model} → ${process.evidence}`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="panel">
        <h2>Business findings</h2>

        {reduced.length === 0 ? (
          <Empty>
            No critical process changed from available to
            unavailable or unknown between these drills.
          </Empty>
        ) : (
          <div className="insight-finding-list">
            {reduced.map(process => (
              <article className="insight-action" key={process.id}>
                <AlertTriangle size={22} />

                <div>
                  <h3>{process.label}</h3>

                  <p>
                    This process was available in the model-only
                    drill but {process.evidence} in the
                    evidence-linked drill.
                    Investigate the recorded recovery evidence
                    and dependency requirements before relying
                    on the model-only result.
                  </p>
                </div>
              </article>
            ))}
          </div>
        )}

        <p className="limitation">
          This comparison describes historical modelled
          scenarios, not measured production availability.
          Unknown processes are not counted as available.
          Matching assumptions improve comparability but
          do not independently prove operational recovery.
        </p>
      </section>
    </>
  )
}

function DrillSelector({
  workspaceId,
  graphId,
}: {
  workspaceId: string
  graphId: string
}) {
  const [modelId, setModelId] = useState('')
  const [evidenceId, setEvidenceId] = useState('')

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const [graph, simulations] = await Promise.all([
        api.graph(workspaceId, graphId, signal),
        api.simulations(workspaceId, graphId, signal),
      ])

      return { graph, simulations }
    },
    [workspaceId, graphId],
  )

  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Loading available drills...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  const modelRuns = data.simulations.filter(
    drill =>
      drill.engine_version === 'dependency-simulation-v1',
  )

  const evidenceRuns = data.simulations.filter(
    drill =>
      drill.engine_version === 'evidence-linked-simulation-v1',
  )

  return (
    <>
      <section className="panel">
        <h2>Select drills to compare</h2>

        <p className="insight-muted">
          Select one of each simulation type from the
          recent drill history.
        </p>

        <div className="comparison-grid">
          <label className="field-label">
            Model-only drill

            <select
              value={modelId}
              onChange={event =>
                setModelId(event.target.value)}
            >
              <option value="">Select model-only drill</option>

              {modelRuns.map(drill => (
                <option key={drill.id} value={drill.id}>
                  {drill.name} — {formatDate(drill.created_at)}
                </option>
              ))}
            </select>
          </label>

          <label className="field-label">
            Evidence-linked drill

            <select
              value={evidenceId}
              onChange={event =>
                setEvidenceId(event.target.value)}
            >
              <option value="">Select evidence-linked drill</option>

              {evidenceRuns.map(drill => (
                <option key={drill.id} value={drill.id}>
                  {drill.name} — {formatDate(drill.created_at)}
                </option>
              ))}
            </select>
          </label>
        </div>

        {(!modelRuns.length || !evidenceRuns.length) && (
          <Empty>
            This map requires both a model-only drill and
            an evidence-linked drill to make a comparison.
          </Empty>
        )}
      </section>

      {modelId && evidenceId && (
        <ComparisonResult
          key={`${modelId}:${evidenceId}`}
          workspaceId={workspaceId}
          graph={data.graph}
          modelId={modelId}
          evidenceId={evidenceId}
        />
      )}
    </>
  )
}

export default function DrillComparison({
  workspaceId,
}: {
  workspaceId: string
}) {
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
      <Link
        className="back-link"
        to={`/drills/insights${graph ? `?graph=${graph.id}` : ''}`}
      >
        ← Resilience insights
      </Link>

      <div className="page-header">
        <div>
          <h1>Compare disruption drills</h1>
          <p>
            Evaluate the difference between assumed and
            evidence-linked operational availability.
          </p>
        </div>
      </div>

      <section className="panel">
        <div className="insight-intro">
          <BarChart3 size={26} />
          <div>
            <h2>Recovery assumption comparison</h2>
            <p>
              Comparisons require matching scenarios and
              non-dataset availability assumptions.
            </p>
          </div>
        </div>
      </section>

      {loading && <p>Loading dependency maps...</p>}
      {error && <ErrorMessage error={error} />}

      {data && !graph && (
        <Empty>No dependency maps are available.</Empty>
      )}

      {graph && (
        <>
          <section className="panel">
            <label className="field-label">
              Business dependency map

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

          <DrillSelector
            key={graph.id}
            workspaceId={workspaceId}
            graphId={graph.id}
          />
        </>
      )}
    </>
  )
}
