import { useCallback } from 'react'
import { Link } from 'react-router'
import { Network, ArrowRight } from 'lucide-react'

import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { formatDate } from '../utils'
import { Empty, ErrorMessage } from '../components/ui'


export default function Dependencies({
  workspaceId,
}: {
  workspaceId: string
}) {

  const load = useCallback(
    (signal: AbortSignal) =>
      api.graphs(workspaceId, signal),
    [workspaceId],
  )

  const { data, error, loading } = useLoad(load)

  if (error) return <ErrorMessage error={error} />

  return (
    <>

      <div className="page-heading">
        <h1>Dependency maps</h1>
        <p>Explore saved operational dependency models.</p>
      </div>

      {loading ? (
        <Empty>Loading dependency maps...</Empty>
      ) : !data?.length ? (
        <Empty>No dependency maps available.</Empty>
      ) : (

        <div className="resource-grid">

          {data.map(graph => (

            <article
              className="dataset-card"
              key={graph.id}
            >

              <div className="metric-icon">
                <Network size={22} />
              </div>

              <h3>{graph.name}</h3>

              <small>
                Created {formatDate(graph.created_at)}
              </small>

              <Link
                className="button secondary"
                to={`/drills?graph=${graph.id}`}
              >
                View drill history
                <ArrowRight size={16} />
              </Link>

            </article>

          ))}

        </div>

      )}

    </>
  )
}
