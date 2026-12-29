import { useEffect, useState } from 'react'
import { useParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import { Database, Lock } from 'lucide-react'

import { api } from '../api'
import type { DatasetDetail } from '../api'
import { Empty, ErrorMessage } from '../components/ui'
import { message } from '../utils'

export default function DatasetMetadata({
  workspaceId,
}: {
  workspaceId: string
}) {

  const { datasetId } = useParams()

  const key = `${workspaceId}:${datasetId}`

  const [state, setState] = useState<{
    key: string
    dataset: DatasetDetail | null
    error: string
  } | null>(null)

  useEffect(() => {

    if (!datasetId) return

    const controller = new AbortController()

    api.dataset(
      workspaceId,
      datasetId,
      controller.signal,
    )

      .then(dataset => {
        if (!controller.signal.aborted) {
          setState({
            key,
            dataset,
            error: '',
          })
        }
      })

      .catch(error => {
        if (!controller.signal.aborted) {
          setState({
            key,
            dataset: null,
            error: message(error),
          })
        }
      })

    return () => controller.abort()

  }, [workspaceId, datasetId, key])

  const current = state?.key === key ? state : null

  if (current?.error) {
    return <ErrorMessage error={current.error} />
  }

  const dataset = current?.dataset

  if (!dataset) {
    return <Empty>Loading dataset information...</Empty>
  }

  return (
    <div className="team-page">

      <Link to="/datasets" className="access-back">
        ← Back to datasets
      </Link>

      <div className="team-heading">

        <div>
          <h1>{dataset.name}</h1>
          <p>Dataset information</p>
        </div>

        <span className="access-role-chip">
          Read only
        </span>

      </div>

      <section className="panel">

        <h2>
          <Database size={20} /> Dataset metadata
        </h2>

        <dl className="access-metadata">

          <div>
            <dt>Source system</dt>
            <dd>{dataset.source_system}</dd>
          </div>

          <div>
            <dt>Source file</dt>
            <dd>{dataset.source_filename}</dd>
          </div>

          <div>
            <dt>Record count</dt>
            <dd>{dataset.row_count}</dd>
          </div>

          <div>
            <dt>Imported</dt>
            <dd>
              {new Date(dataset.imported_at).toLocaleString()}
            </dd>
          </div>

        </dl>

      </section>

      <section className="panel">

        <h2>Dataset columns</h2>

        <div className="access-column-list">
          {dataset.columns.map(column => (
            <span key={column}>{column}</span>
          ))}
        </div>

      </section>

      <section className="panel access-notice">

        <Lock size={22} />

        <div>
          <h3>Record access restricted</h3>
          <p>
            Your workspace role permits viewing dataset
            information, but not individual records.
          </p>
        </div>

      </section>

    </div>
  )
}
