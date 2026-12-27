import { useCallback } from 'react'

import { useSearchParams } from 'react-router'

import { api } from '../api'
import { useLoad } from '../hooks/useLoad'

import {
  Empty,
  ErrorMessage,
} from '../components/ui'

import DrillHistory from '../components/DrillHistory'


export default function Drills({
  workspaceId,
}: {
  workspaceId: string
}) {

  const [params, setParams] = useSearchParams()

  const load = useCallback(
    (signal: AbortSignal) =>
      api.graphs(workspaceId, signal),
    [workspaceId],
  )

  const { data, error, loading } = useLoad(load)

  if (error) return <ErrorMessage error={error} />

  if (loading) {
    return <Empty>Loading dependency maps...</Empty>
  }

  const graphs = data ?? []

  const requested = params.get('graph')

  const graph =
    graphs.find(item => item.id === requested)
    ?? graphs[0]

  return (
    <>

      <div className="page-heading">
        <h1>Disruption drills</h1>
        <p>Review historical business impact assessments.</p>
      </div>

      {graph ? (

        <section className="panel">

          <label className="field-label">

            Dependency map

            <select
              value={graph.id}
              onChange={event =>
                setParams({
                  graph: event.target.value,
                })
              }
            >

              {graphs.map(item => (
                <option
                  value={item.id}
                  key={item.id}
                >
                  {item.name}
                </option>
              ))}

            </select>

          </label>

          <DrillHistory
            key={graph.id}
            workspaceId={workspaceId}
            graphId={graph.id}
          />

        </section>

      ) : (
        <Empty>No dependency maps available.</Empty>
      )}

    </>
  )
}
