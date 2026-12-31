import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from 'react'

import { useParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import { useLoad } from '../hooks/useLoad'

import {
  ArrowLeft,
  BrainCircuit,
  ShieldCheck,
  AlertTriangle,
  LoaderCircle,
  Sparkles,
} from 'lucide-react'

import {
  api,
  type AIAnalysisResponse,
} from '../api'

import './AIAnalysisPage.css'


type AnalysisState =
  | { status: 'idle' }
  | { status: 'running' }
  | { status: 'error'; message: string }
  | { status: 'success'; data: AIAnalysisResponse }


function EvidenceReferences({
  ids,
  onSelect,
}: {
  ids: string[]
  onSelect: (id: string) => void
}) {

  return (
    <div className="ed-ai-references">

      {ids.map(id => (

        <button
          key={id}
          type="button"
          className="ed-ai-reference"
          onClick={() => onSelect(id)}
          aria-label={`Inspect evidence ${id}`}
        >
          {id}
        </button>

      ))}

    </div>
  )
}


function AnalysisWorkspace({
  workspaceId,
  graphId,
  simulationId,
}: {
  workspaceId: string
  graphId: string
  simulationId: string
}) {

  const [state, setState] = useState<AnalysisState>({
    status: 'idle',
  })

  const [confirmed, setConfirmed] = useState(false)

  const [selectedFact, setSelectedFact] =
    useState<string | null>(null)

  const activeRequest =
    useRef<AbortController | null>(null)

  const running = state.status === 'running'

  const simulationLoader = useCallback(
    (signal: AbortSignal) =>
      api.simulation(
        workspaceId,
        graphId,
        simulationId,
        signal,
      ),
    [workspaceId, graphId, simulationId],
  )

  const {
    data: simulation,
    loading: simulationLoading,
    error: simulationError,
  } = useLoad(simulationLoader)

  const componentLabels = new Map(
    simulation?.result.nodes.map(
      node => [node.node_id, node.label] as const,
    ) ?? [],
  )


  useEffect(() => {

    return () => {
      activeRequest.current?.abort()
      activeRequest.current = null
    }

  }, [])

  async function runAnalysis() {

    if (
      !confirmed ||
      !simulation ||
      activeRequest.current
    ) return

    const controller = new AbortController()

    activeRequest.current = controller

    setSelectedFact(null)

    setState({
      status: 'running',
    })

    try {

      const result = await api.generateAIAnalysis(
        workspaceId,
        graphId,
        simulationId,
        controller.signal,
      )

      if (controller.signal.aborted) return

      setSelectedFact(
        result.facts[0]?.fact_id ?? null,
      )

      setState({
        status: 'success',
        data: result,
      })

    } catch (error) {

      if (controller.signal.aborted) return

      setState({
        status: 'error',
        message: error instanceof Error
          ? error.message
          : 'Unable to generate AI analysis.',
      })

    } finally {

      if (activeRequest.current === controller) {
        activeRequest.current = null
      }

    }
  }

  function inspectEvidence(id: string) {

    setSelectedFact(id)

    document.getElementById(
      `ed-ai-evidence-${id}`,
    )?.scrollIntoView({
      behavior: 'smooth',
      block: 'nearest',
    })
  }

  const result = state.status === 'success'
    ? state.data
    : null

  const priorityRank = {
    high: 0,
    medium: 1,
    low: 2,
  }

  const recommendations = result
    ? [...result.analysis.recommendations].sort(
        (a, b) =>
          priorityRank[a.priority] -
          priorityRank[b.priority],
      )
    : []

  return (

    <section
      className="ed-ai-page"
      aria-busy={running}
    >

      <Link
        className="ed-ai-back"
        to={`/drills/${graphId}/${simulationId}`}
      >
        <ArrowLeft size={17} />
        Back to disruption result
      </Link>

      <header className="ed-ai-heading">

        <div>

          <h1>AI resilience analyst</h1>

          {simulation && (
            <p><strong>{simulation.name}</strong></p>
          )}

          {simulationLoading && (
            <p role="status">Loading saved simulation...</p>
          )}

          <p>
            Review modelled disruption evidence and
            identify potential continuity improvements.
          </p>

        </div>

        <span className="ed-ai-local-badge">
          <ShieldCheck size={16} />
          Local inference
        </span>

      </header>

      {simulationError && (
        <section className="ed-ai-error" role="alert">
          <AlertTriangle size={20} />
          <p>{simulationError}</p>
        </section>
      )}

      <section className="ed-ai-card">

        <div className="ed-ai-engine">

          <div className="ed-ai-engine-icon">
            <BrainCircuit size={28} />
          </div>

          <div>
            <h2>Qwen3 8B</h2>

            <p>
              Evidence-grounded analysis powered by Ollama.
            </p>
          </div>

        </div>

        <div className="ed-ai-notice">

          <AlertTriangle size={20} />

          <p>
            AI-generated findings may be inaccurate.
            Review the original simulation evidence before
            acting on any recommendation. This analysis
            does not verify live operational recovery.
          </p>

        </div>

        <label className="ed-ai-confirm">

          <input
            type="checkbox"
            checked={confirmed}
            disabled={running}
            onChange={event =>
              setConfirmed(event.target.checked)
            }
          />

          <span>
            I understand that the analysis is advisory
            and requires human review.
          </span>

        </label>

        <button
          type="button"
          className="ed-ai-primary"
          disabled={!confirmed || running || !simulation}
          onClick={runAnalysis}
        >

          {running
            ? <LoaderCircle
                size={19}
                className="ed-ai-spinner"
              />
            : <Sparkles size={19} />
          }

          {running
            ? 'Generating analysis...'
            : result
              ? 'Regenerate analysis'
              : 'Generate AI analysis'
          }

        </button>

      </section>

      {running && (

        <section
          className="ed-ai-card ed-ai-loading"
          role="status"
        >

          <LoaderCircle
            size={36}
            className="ed-ai-spinner"
          />

          <h2>Analysing simulation evidence</h2>

          <p>
            Your local model is generating findings and
            recommendations. This may take a little while.
          </p>

        </section>

      )}

      {state.status === 'error' && (

        <section
          className="ed-ai-error"
          role="alert"
        >

          <AlertTriangle size={20} />

          <div>

            <h3>Analysis unavailable</h3>

            <p>{state.message}</p>

            <p>
              Check that local AI is enabled and Ollama
              is running, or review your workspace
              permissions.
            </p>

          </div>

        </section>

      )}

      {result && (

        <>

          <section className="ed-ai-metadata">

            <div className="ed-ai-card">

              <span>Analysis mode</span>

              <strong>
                {result.evidence_mode === 'evidence-linked'
                  ? 'Evidence-linked'
                  : 'Model-only'}
              </strong>

            </div>

            <div className="ed-ai-card">

              <span>Simulation facts</span>

              <strong>{result.facts.length}</strong>

            </div>

            <div className="ed-ai-card">

              <span>AI recommendations</span>

              <strong>
                {result.analysis.recommendations.length}
              </strong>

            </div>

          </section>

          <section className="ed-ai-card">

            <h2>AI executive summary</h2>

            <p className="ed-ai-generated-date">

              {result.model} · {
                new Date(
                  result.generated_at,
                ).toLocaleString('en-GB')
              }

            </p>

            <p>{result.analysis.summary.text}</p>

            <EvidenceReferences
              ids={result.analysis.summary.evidence_ids}
              onSelect={inspectEvidence}
            />

          </section>

          <div className="ed-ai-columns">

            <div className="ed-ai-content">

              <section className="ed-ai-card">

                <h2>AI findings</h2>

                {result.analysis.findings.map(
                  (finding, index) => (

                    <article
                      key={index}
                      className="ed-ai-finding"
                    >

                      <p>{finding.text}</p>

                      <EvidenceReferences
                        ids={finding.evidence_ids}
                        onSelect={inspectEvidence}
                      />

                    </article>

                  ),
                )}

              </section>

              <section className="ed-ai-card">

                <h2>Recommended actions</h2>

                <p className="ed-ai-muted">
                  Priorities are suggested by the AI,
                  not calculated risk ratings.
                </p>

                {recommendations.map(
                  (recommendation, index) => (

                    <article
                      key={index}
                      className="ed-ai-recommendation"
                    >

                      <span
                        className={
                          `ed-ai-priority ed-ai-${recommendation.priority}`
                        }
                      >

                        {recommendation.priority} priority

                      </span>

                      <p>{recommendation.action}</p>

                      <EvidenceReferences
                        ids={recommendation.evidence_ids}
                        onSelect={inspectEvidence}
                      />

                    </article>

                  ),
                )}

              </section>

            </div>

            <aside className="ed-ai-evidence-column">

              <section className="ed-ai-card">

                <h2>Simulation evidence</h2>

                <p className="ed-ai-muted">
                  Deterministic source facts used for
                  the AI analysis.
                </p>

                {result.facts.map(fact => (

                  <article
                    key={fact.fact_id}
                    id={`ed-ai-evidence-${fact.fact_id}`}
                    className={
                      `ed-ai-fact ${
                        selectedFact === fact.fact_id
                          ? 'ed-ai-fact-selected'
                          : ''
                      }`
                    }
                  >

                    <span className="ed-ai-fact-id">
                      {fact.fact_id}
                    </span>

                    <p>{fact.statement}</p>

                  </article>

                ))}

              </section>

              <section className="ed-ai-card">

                <h2>Component references</h2>

                <p className="ed-ai-muted">
                  Anonymous AI references mapped to saved component names.
                </p>

                {Object.entries(
                  result.component_aliases,
                ).map(([alias, nodeId]) => (

                  <div
                    className="ed-ai-component"
                    key={alias}
                  >

                    <strong>{alias}</strong>
                    <span>{componentLabels.get(nodeId) ?? nodeId}</span>

                  </div>

                ))}

              </section>

            </aside>

          </div>

          <div className="ed-ai-notice">

            <AlertTriangle size={20} />

            <p>{result.limitation}</p>

          </div>

        </>

      )}

    </section>
  )
}


export default function AIAnalysisPage({
  workspaceId,
}: {
  workspaceId: string
}) {

  const { graphId, simulationId } = useParams<{
    graphId: string
    simulationId: string
  }>()

  if (!graphId || !simulationId) {

    return (
      <section className="ed-ai-card">

        <h2>Simulation not specified</h2>

        <Link to="/drills">
          Return to disruption drills
        </Link>

      </section>
    )
  }

  return (
    <AnalysisWorkspace
      key={JSON.stringify([
        workspaceId,
        graphId,
        simulationId,
      ])}
      workspaceId={workspaceId}
      graphId={graphId}
      simulationId={simulationId}
    />
  )
}