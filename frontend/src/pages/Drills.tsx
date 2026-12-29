import { useCallback } from 'react'
import { useSearchParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import { Activity, Plus, ArrowRight } from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Empty } from '../components/ui'
import { formatDate } from '../utils'

function DrillCatalogue({
  workspaceId,
  graphId,
}: {
  workspaceId: string
  graphId: string
}) {
  const loader = useCallback(
    (signal: AbortSignal) => api.simulations(
      workspaceId, graphId, signal,
    ),
    [workspaceId, graphId],
  )

  const { data, error, loading } = useLoad(loader)

  if (loading) return <p>Loading disruption drills...</p>
  if (error) return <ErrorMessage error={error} />

  return (
    <>
      {data?.length === 0 && (
        <Empty>No disruption drills recorded for this map.</Empty>
      )}

      <div className="resource-grid">
        {data?.map((simulation) => (
          <article className="panel map-card" key={simulation.id}>
            <div className="map-card-icon">
              <Activity size={24} />
            </div>

            <span className="node-type-tag dataset">
              {simulation.engine_version.startsWith('evidence-linked')
                ? 'Evidence-linked'
                : 'Model-only'}
            </span>

            <h2>{simulation.name}</h2>

            <span>{formatDate(simulation.created_at)}</span>

            <p className="graph-help">
              {simulation.failed_node_ids.length} simulated failure(s)
            </p>

            <Link
              className="button primary"
              to={`/drills/${graphId}/${simulation.id}`}
            >
              View impact analysis <ArrowRight size={16} />
            </Link>
          </article>
        ))}
      </div>
    </>
  )
}

export default function Drills({
  workspaceId,
}: {
  workspaceId: string
}) {
  const [params, setParams] = useSearchParams()

  const loader = useCallback(
    (signal: AbortSignal) => api.graphs(workspaceId, signal),
    [workspaceId],
  )

  const { data, loading, error } = useLoad(loader)

  const selected = data?.find(
    (graph) => graph.id === params.get('graph'),
  ) ?? data?.[0]

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Disruption drills</h1>
          <p>
            Simulate operational failures and inspect their business impact.
          </p>
        </div>

        {selected && (
          <Link
            className="button primary"
            to={`/drills/new?graph=${selected.id}`}
          >
            <Plus size={18} /> Create drill
          </Link>
        )}
      </header>

      <div className="package-catalogue-actions">
          <Link
            className="button primary"
            to="/drills/insights"
          >
            Resilience insights
          </Link>
        
        <Link
          className="button secondary"
          to={selected
            ? `/drills/packages?graph=${selected.id}`
            : '/drills/packages'}
        >
          Recovery packages
        </Link>
      </div>


      {loading && <p>Loading dependency maps...</p>}
      {error && <ErrorMessage error={error} />}

      {data?.length === 0 && (
        <Empty>
          A dependency map is required to create disruption drills.
          <Link to="/dependencies/new"> Create map</Link>
        </Empty>
      )}

      {selected && (
        <>
          <section className="panel">
            <label className="field-label">
              Business dependency map
              <select
                value={selected.id}
                onChange={(event) => setParams({
                  graph: event.target.value,
                })}
              >
                {data?.map((graph) => (
                  <option key={graph.id} value={graph.id}>
                    {graph.name}
                  </option>
                ))}
              </select>
            </label>
          </section>

          <DrillCatalogue
            key={selected.id}
            workspaceId={workspaceId}
            graphId={selected.id}
          />
        </>
      )}
    </>
  )
}
