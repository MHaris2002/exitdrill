import {
  useCallback,
  useState,
} from 'react'

import { useParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'

import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'

import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { formatDate } from '../utils'

import {
  Empty,
  ErrorMessage,
} from '../components/ui'


function RecordPreview({
  workspaceId,
  datasetId,
  columns,
}: {
  workspaceId: string
  datasetId: string
  columns: string[]
}) {

  const [offset, setOffset] = useState(0)

  const pageSize = 20

  const load = useCallback(
    (signal: AbortSignal) =>
      api.datasetRecords(
        workspaceId,
        datasetId,
        offset,
        pageSize,
        signal,
      ),
    [workspaceId, datasetId, offset],
  )

  const { data, error, loading } = useLoad(load)

  return (
    <section className="panel">

      <h2>Dataset records</h2>

      {error && <ErrorMessage error={error} />}

      {loading && <Empty>Loading records...</Empty>}

      {data && (

        <>

          <div className="table-wrap">

            <table>

              <thead>
                <tr>
                  <th>Row</th>

                  {columns.map(column => (
                    <th key={column}>{column}</th>
                  ))}

                </tr>
              </thead>

              <tbody>

                {data.records.map(record => (

                  <tr key={record.row_number}>

                    <td>{record.row_number}</td>

                    {columns.map(column => (

                      <td key={column}>

                        {record.data[column] == null ||
                        record.data[column].trim() === ''
                          ? (
                            <span className="status amber">
                              Missing
                            </span>
                          )
                          : record.data[column]}

                      </td>

                    ))}

                  </tr>

                ))}

              </tbody>

            </table>

          </div>

          <div className="pagination">

            <span>
              {data.total === 0
                ? 'No records'
                : `${data.offset + 1}–${
                    data.offset + data.records.length
                  } of ${data.total} records`}
            </span>

            <div className="form-actions">

              <button
                className="button secondary"
                disabled={offset === 0}
                onClick={() =>
                  setOffset(current =>
                    Math.max(0, current - pageSize)
                  )
                }
              >
                <ChevronLeft size={16} />
                Previous
              </button>

              <button
                className="button secondary"
                disabled={
                  offset + pageSize >= data.total
                }
                onClick={() =>
                  setOffset(current =>
                    current + pageSize
                  )
                }
              >
                Next
                <ChevronRight size={16} />
              </button>

            </div>

          </div>

        </>

      )}

    </section>
  )
}


export default function DatasetDetail({
  workspaceId,
}: {
  workspaceId: string
}) {

  const { datasetId = '' } = useParams()

  const load = useCallback(
    (signal: AbortSignal) =>
      api.dataset(
        workspaceId,
        datasetId,
        signal,
      ),
    [workspaceId, datasetId],
  )

  const { data, error, loading } = useLoad(load)

  if (error) return <ErrorMessage error={error} />

  if (loading || !data) {
    return <Empty>Loading dataset...</Empty>
  }

  return (
    <>

      <Link to="/datasets" className="back-link">
        <ArrowLeft size={16} /> All datasets
      </Link>

      <div className="page-heading">

        <h1>{data.name}</h1>

        <p>
          {data.source_system} · {data.source_filename}
        </p>

      </div>

      <section className="panel">

        <h2>Dataset information</h2>

        <div className="detail-grid">

          <div>
            <small>Total records</small>
            <strong>{data.row_count}</strong>
          </div>

          <div>
            <small>Columns</small>
            <strong>{data.columns.length}</strong>
          </div>

          <div>
            <small>File size</small>
            <strong>
              {(data.size_bytes / 1024).toFixed(1)} KB
            </strong>
          </div>

          <div>
            <small>Imported</small>
            <strong>{formatDate(data.imported_at)}</strong>
          </div>

          <div>
            <small>Declared snapshot</small>
            <strong>
              {data.snapshot_at
                ? formatDate(data.snapshot_at)
                : 'Unknown'}
            </strong>
          </div>

        </div>

        <h4>Source file SHA-256 checksum</h4>

        <code className="checksum">
          {data.checksum}
        </code>

        <h4>Available columns</h4>

        <div className="column-tags">

          {data.columns.map(column => (
            <span key={column}>{column}</span>
          ))}

        </div>

      </section>

      <RecordPreview
        key={data.id}
        workspaceId={workspaceId}
        datasetId={data.id}
        columns={data.columns}
      />

    </>
  )
}
