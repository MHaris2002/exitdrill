import {
  useCallback,
  useState,
} from 'react'

import { AccessLink as Link } from '../access/AccessLink'

import {
  Database,
  Plus,
  Search,
  ArrowRight,
} from 'lucide-react'

import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { formatDate } from '../utils'

import {
  Empty,
  ErrorMessage,
} from '../components/ui'


export default function Datasets({
  workspaceId,
}: {
  workspaceId: string
}) {

  const [search, setSearch] = useState('')

  const load = useCallback(
    (signal: AbortSignal) =>
      api.datasets(workspaceId, signal),
    [workspaceId],
  )

  const { data, error, loading } = useLoad(load)

  if (error) return <ErrorMessage error={error} />

  const datasets = data ?? []

  const filtered = datasets.filter(dataset => {

    const query = search.trim().toLowerCase()

    return [
      dataset.name,
      dataset.source_system,
      dataset.source_filename,
    ].some(value =>
      value.toLowerCase().includes(query)
    )

  })

  return (
    <>

      <div className="page-header page-heading">

        <div>
          <h1>Datasets</h1>
          <p>Manage your imported business data.</p>
        </div>

        <Link
          className="button primary"
          to="/datasets/new"
        >
          <Plus size={18} />
          Import dataset
        </Link>

      </div>

      <div className="search-box">

        <Search size={19} />

        <input
          aria-label="Search datasets"
          placeholder="Search by name, source or filename..."
          value={search}
          onChange={event =>
            setSearch(event.target.value)
          }
        />

      </div>

      {loading ? (

        <Empty>Loading datasets...</Empty>

      ) : filtered.length === 0 ? (

        <Empty>
          {search
            ? 'No datasets match your search.'
            : 'Import your first dataset to get started.'}
        </Empty>

      ) : (

        <div className="resource-grid">

          {filtered.map(dataset => (

            <Link
              className="dataset-card"
              to={`/datasets/${dataset.id}`}
              key={dataset.id}
            >

              <div className="page-header">

                <div className="metric-icon">
                  <Database size={22} />
                </div>

                <ArrowRight size={18} />

              </div>

              <h3>{dataset.name}</h3>

              <p>{dataset.source_system}</p>

              <small>{dataset.source_filename}</small>

              <div className="dataset-meta">

                <div>
                  <small>Records</small>
                  <strong>{dataset.row_count}</strong>
                </div>

                <div>
                  <small>Format</small>
                  <strong>
                    {dataset.source_filename
                      .split('.')
                      .pop()
                      ?.toUpperCase()}
                  </strong>
                </div>

              </div>

              <small>
                Imported {formatDate(dataset.imported_at)}
              </small>

            </Link>

          ))}

        </div>

      )}

      {datasets.length >= 100 && (
        <p className="muted">
          Showing the first 100 imported datasets.
          Search applies to these loaded datasets.
        </p>
      )}

    </>
  )
}
