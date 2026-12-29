import { useCallback } from 'react'
import { AccessLink as Link } from '../access/AccessLink'

import {
  Database,
  Network,
  ShieldCheck,
  ArrowRight,
  Activity,
} from 'lucide-react'

import { api } from '../api'
import { useLoad } from '../hooks/useLoad'

import {
  Metric,
  Empty,
  ErrorMessage,
} from '../components/ui'

import {
  formatDate,
  availability,
} from '../utils'


export default function Overview({
  workspaceId,
}: {
  workspaceId: string
}) {

  const load = useCallback(
    async (signal: AbortSignal) => {

      const [datasets, graphs, policies] =
        await Promise.all([
          api.datasets(workspaceId, signal),
          api.graphs(workspaceId, signal),
          api.policies(workspaceId, signal),
        ])

      const graph = graphs[0]

      const runs = graph
        ? await api.simulations(
            workspaceId,
            graph.id,
            signal,
          )
        : []

      const latest = graph && runs[0]
        ? await api.simulation(
            workspaceId,
            graph.id,
            runs[0].id,
            signal,
          )
        : null

      return {
        datasets,
        graphs,
        policies,
        graph,
        latest,
      }

    }, [workspaceId]
  )

  const { data, error, loading } = useLoad(load)

  if (error) return <ErrorMessage error={error} />

  if (loading || !data) {
    return <Empty>Loading business overview...</Empty>
  }

  const critical =
    data.latest?.result.critical_processes

  return (
    <>

      <div className="page-heading">
        <h1>Operational resilience</h1>
        <p>
          Understand your business dependencies
          and assess recovery readiness.
        </p>
      </div>

      <div className="metrics-grid">

        <Link className="metric-link" to="/datasets">
          <Metric
            label="Imported datasets"
            value={data.datasets.length}
            icon={<Database size={21} />}
          />
        </Link>

        <Link
          className="metric-link"
          to="/dependencies"
        >
          <Metric
            label="Dependency maps"
            value={data.graphs.length}
            icon={<Network size={21} />}
          />
        </Link>

        <Link className="metric-link" to="/policies">
          <Metric
            label="Recovery policies"
            value={data.policies.length}
            icon={<ShieldCheck size={21} />}
          />
        </Link>

      </div>

      <section className="panel">

        <div className="page-header">
          <h2>Latest drill for newest dependency map</h2>

          <Link className="button secondary" to="/drills">
            Drill history <ArrowRight size={16} />
          </Link>
        </div>

        {data.latest && critical ? (

          <>

            <h3>{data.latest.name}</h3>

            <p className="muted">
              {formatDate(data.latest.created_at)}
            </p>

            <div className="impact-grid">

              <div className="impact-card">

                <span>Critical process availability before</span>

                <strong>
                  {availability(critical.baseline)}
                </strong>

              </div>

              <div className="impact-card">

                <span>Critical process availability during</span>

                <strong className={
                  critical.scenario.unavailable > 0
                    ? 'danger-text'
                    : ''
                }>
                  {availability(critical.scenario)}
                </strong>

              </div>

            </div>

            <Link
              className="button primary"
              to={`/drills?graph=${data.graph?.id}`}
            >
              <Activity size={16} />
              View disruption analysis
            </Link>

            <p className="limitation">
              {data.latest.result.assumption}
            </p>

          </>

        ) : (
          <Empty>No drill results available.</Empty>
        )}

      </section>

      <section className="panel">

        <div className="page-header">

          <h2>Recent datasets</h2>

          <Link
            className="button secondary"
            to="/datasets"
          >
            View datasets <ArrowRight size={16} />
          </Link>

        </div>

        {data.datasets.slice(0, 3).map(dataset => (

          <Link
            className="resource-row"
            to={`/datasets/${dataset.id}`}
            key={dataset.id}
          >

            <Database size={20} />

            <div>
              <strong>{dataset.name}</strong>
              <small>{dataset.source_system}</small>
            </div>

            <span className="resource-count">
              {dataset.row_count} records
            </span>

            <ArrowRight size={16} />

          </Link>

        ))}

        {data.datasets.length === 0 && (
          <Empty>No datasets imported yet.</Empty>
        )}

      </section>

    </>
  )
}
