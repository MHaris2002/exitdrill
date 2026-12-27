import { useCallback } from 'react'
import { ShieldCheck } from 'lucide-react'

import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { formatDate } from '../utils'
import { Empty, ErrorMessage } from '../components/ui'


export default function Policies({
  workspaceId,
}: {
  workspaceId: string
}) {

  const load = useCallback(
    (signal: AbortSignal) =>
      api.policies(workspaceId, signal),
    [workspaceId],
  )

  const { data, error, loading } = useLoad(load)

  if (error) return <ErrorMessage error={error} />

  return (
    <>

      <div className="page-heading">
        <h1>Recovery policies</h1>
        <p>Business-defined recovery requirements.</p>
      </div>

      {loading ? (
        <Empty>Loading policies...</Empty>
      ) : !data?.length ? (
        <Empty>No recovery policies configured.</Empty>
      ) : (

        <div className="resource-grid">

          {data.map(policy => (

            <article
              className="dataset-card"
              key={policy.id}
            >

              <div className="metric-icon">
                <ShieldCheck size={22} />
              </div>

              <h3>{policy.name}</h3>

              <small>
                Created {formatDate(policy.created_at)}
              </small>

            </article>

          ))}

        </div>

      )}

    </>
  )
}
