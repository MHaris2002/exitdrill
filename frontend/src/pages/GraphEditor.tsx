import { useCallback, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import { ArrowLeft, Plus, Save, Trash2 } from 'lucide-react'
import { api } from '../api'
import type {
  GraphDetail,
  GraphNodeSpec,
  NodeKind,
  RequirementSpec,
} from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage } from '../components/ui'
import GraphCanvas from '../components/GraphCanvas'
import { message } from '../utils'

function GraphEditor({
  workspaceId,
  initial,
}: {
  workspaceId: string
  initial?: GraphDetail
}) {
  const navigate = useNavigate()
  const [name, setName] = useState(
    initial ? `${initial.name} (revision)`.slice(0, 150) : '',
  )
  const [nodes, setNodes] = useState<GraphNodeSpec[]>(
    initial?.nodes ?? [],
  )
  const [requirements, setRequirements] = useState<RequirementSpec[]>(
    initial?.requirements ?? [],
  )

  const [label, setLabel] = useState('')
  const [kind, setKind] = useState<NodeKind>('system')
  const [critical, setCritical] = useState(false)
  const [datasetId, setDatasetId] = useState('')
  const [dependent, setDependent] = useState('')
  const [groupId, setGroupId] = useState('')
  const [prerequisites, setPrerequisites] = useState<string[]>([])
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const loadDatasets = useCallback(
    (signal: AbortSignal) => api.datasets(workspaceId, signal),
    [workspaceId],
  )
  const datasets = useLoad(loadDatasets)

  function nodeLabel(id: string) {
    return nodes.find((node) => node.id === id)?.label ?? id
  }

  function addNode() {
    setError('')

    if (!label.trim()) {
      setError('Enter a component name.')
      return
    }

    if (nodes.length >= 1000) {
      setError('The map has reached its component limit.')
      return
    }

    const base = label.trim().toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '')
      .slice(0, 70) || 'component'

    let id = base
    let suffix = 2

    while (nodes.some((node) => node.id === id)) {
      id = `${base}-${suffix++}`
    }

    setNodes((current) => [
      ...current,
      {
        id,
        label: label.trim(),
        kind,
        critical: kind === 'process' && critical,
        dataset_id: kind === 'dataset' ? datasetId || null : null,
      },
    ])

    setLabel('')
    setCritical(false)
    setDatasetId('')
  }

  function removeNode(id: string) {
    if (!window.confirm(
      `Remove ${nodeLabel(id)} and its associated relationships?`,
    )) return

    setNodes((current) => current.filter((node) => node.id !== id))

    setRequirements((current) =>
      current
        .filter((group) => group.dependent_id !== id)
        .map((group) => ({
          ...group,
          prerequisite_ids: group.prerequisite_ids.filter(
            (source) => source !== id,
          ),
        }))
        .filter((group) => group.prerequisite_ids.length > 0),
    )

    if (dependent === id) setDependent('')
    setPrerequisites((current) => current.filter((source) => source !== id))
  }

  function addRequirement() {
    setError('')

    if (!dependent || !groupId.trim() || !prerequisites.length) {
      setError('Select a dependent component, group name and prerequisite.')
      return
    }

    if (requirements.some(
      (group) =>
        group.dependent_id === dependent &&
        group.group_id === groupId.trim(),
    )) {
      setError('This component already has a requirement group with that name.')
      return
    }

    setRequirements((current) => [
      ...current,
      {
        dependent_id: dependent,
        group_id: groupId.trim(),
        prerequisite_ids: prerequisites,
      },
    ])

    setGroupId('')
    setPrerequisites([])
  }

  async function saveGraph() {
    setError('')

    if (!name.trim() || !nodes.length) {
      setError('Enter a map name and add at least one component.')
      return
    }

    if (nodes.some((node) => !node.label.trim())) {
      setError('All components must have a name.')
      return
    }

    setSaving(true)

    try {
      const graph = await api.createGraph(workspaceId, {
        name: name.trim(),
        nodes: nodes.map((node) => ({
          ...node,
          label: node.label.trim(),
        })),
        requirements,
      })

      navigate(`/dependencies/${graph.id}`)
    } catch (err) {
      setError(message(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <Link to="/dependencies" className="back-link">
        <ArrowLeft size={17} /> Dependency maps
      </Link>

      <header className="page-header">
        <div>
          <h1>{initial ? 'Create map revision' : 'Create dependency map'}</h1>
          <p>Model the systems and resources your business relies on.</p>
        </div>

        <button
          type="button"
          className="button primary"
          disabled={saving}
          onClick={saveGraph}
        >
          <Save size={18} />
          {saving ? 'Saving...' : 'Save map'}
        </button>
      </header>

      {error && <ErrorMessage error={error} />}

      <section className="panel">
        <label className="field-label">
          Map name
          <input
            value={name}
            maxLength={150}
            onChange={(event) => setName(event.target.value)}
            placeholder="e.g. Field Services Operations"
          />
        </label>
      </section>

      <section className="panel graph-panel">
        <div className="section-heading">
          <h2>Dependency canvas</h2>
          <span>{nodes.length} components · {requirements.length} groups</span>
        </div>
        <GraphCanvas nodes={nodes} requirements={requirements} />
      </section>

      <div className="graph-editor-grid">
        <section className="panel">
          <h2>Add component</h2>

          <fieldset disabled={saving} className="graph-fields">
            <label className="field-label">
              Component name
              <input
                value={label}
                maxLength={150}
                placeholder="e.g. CRM System"
                onChange={(event) => setLabel(event.target.value)}
              />
            </label>

            <label className="field-label">
              Component type
              <select
                value={kind}
                onChange={(event) => {
                  setKind(event.target.value as NodeKind)
                  setCritical(false)
                  setDatasetId('')
                }}
              >
                <option value="system">Software system</option>
                <option value="dataset">Dataset or backup</option>
                <option value="process">Business process</option>
                <option value="resource">Operational resource</option>
              </select>
            </label>

            {kind === 'process' && (
              <label className="graph-checkbox">
                <input
                  type="checkbox"
                  checked={critical}
                  onChange={(event) => setCritical(event.target.checked)}
                />
                Mark as a critical business process
              </label>
            )}

            {kind === 'dataset' && (
              <label className="field-label">
                Linked dataset
                {datasets.error && (
                  <ErrorMessage error={datasets.error} />
                )}
                <select
                  value={datasetId}
                  disabled={datasets.loading}
                  onChange={(event) => setDatasetId(event.target.value)}
                >
                  <option value="">No dataset linked</option>
                  {datasets.data?.map((dataset) => (
                    <option key={dataset.id} value={dataset.id}>
                      {dataset.name}
                    </option>
                  ))}
                </select>
              </label>
            )}

            <button type="button" className="button primary" onClick={addNode}>
              <Plus size={17} /> Add component
            </button>
          </fieldset>
        </section>

        <section className="panel">
          <h2>Add requirement group</h2>

          <fieldset disabled={saving} className="graph-fields">
            <label className="field-label">
              Dependent component
              <select
                value={dependent}
                onChange={(event) => {
                  setDependent(event.target.value)
                  setPrerequisites([])
                }}
              >
                <option value="">Select a component</option>
                {nodes.map((node) => (
                  <option key={node.id} value={node.id}>{node.label}</option>
                ))}
              </select>
            </label>

            <label className="field-label">
              Group name
              <input
                value={groupId}
                maxLength={100}
                placeholder="e.g. customer-data"
                onChange={(event) => setGroupId(event.target.value)}
              />
            </label>

            <div className="field-label">
              Alternative prerequisites
              <div className="prerequisite-picker">
                {!dependent && <p>Select the dependent component first.</p>}

                {dependent && nodes
                  .filter((node) => node.id !== dependent)
                  .map((node) => (
                    <label key={node.id} className="graph-checkbox">
                      <input
                        type="checkbox"
                        checked={prerequisites.includes(node.id)}
                        onChange={(event) =>
                          setPrerequisites((current) =>
                            event.target.checked
                              ? [...current, node.id]
                              : current.filter((id) => id !== node.id),
                          )
                        }
                      />
                      {node.label}
                    </label>
                  ))}
              </div>
            </div>

            <p className="graph-help">
              Select alternatives within one group (OR).
              Create separate groups for mandatory requirements (AND).
            </p>

            <button
              type="button"
              className="button primary"
              onClick={addRequirement}
            >
              <Plus size={17} /> Add requirement
            </button>
          </fieldset>
        </section>
      </div>

      <section className="panel">
        <h2>Components</h2>

        {!nodes.length && <p className="graph-help">No components added.</p>}

        <div className="graph-item-grid">
          {nodes.map((node) => (
            <article key={node.id} className="graph-item">
              <div className="section-heading">
                <span className={`node-type-tag ${node.kind}`}>
                  {node.kind}
                </span>
                <button
                  type="button"
                  aria-label={`Remove ${node.label}`}
                  className="icon-button danger-text"
                  disabled={saving}
                  onClick={() => removeNode(node.id)}
                >
                  <Trash2 size={17} />
                </button>
              </div>

              <input
                aria-label={`Name of ${node.id}`}
                maxLength={150}
                disabled={saving}
                value={node.label}
                onChange={(event) => setNodes((current) =>
                  current.map((item) =>
                    item.id === node.id
                      ? { ...item, label: event.target.value }
                      : item,
                  ),
                )}
              />

              {node.kind === 'dataset' && (
                <label className="field-label">
                  Linked dataset
                  <select
                    value={node.dataset_id ?? ''}
                    disabled={saving || datasets.loading}
                    onChange={(event) => setNodes((current) =>
                      current.map((item) =>
                        item.id === node.id
                          ? { ...item, dataset_id: event.target.value || null }
                          : item,
                      ),
                    )}
                  >
                    <option value="">No dataset linked</option>
                    {node.dataset_id && !datasets.data?.some(
                      (dataset) => dataset.id === node.dataset_id,
                    ) && (
                      <option value={node.dataset_id}>Existing linked dataset</option>
                    )}
                    {datasets.data?.map((dataset) => (
                      <option key={dataset.id} value={dataset.id}>
                        {dataset.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}

              {node.kind === 'process' && (
                <label className="graph-checkbox">
                  <input
                    type="checkbox"
                    checked={node.critical}
                    disabled={saving}
                    onChange={(event) => setNodes((current) =>
                      current.map((item) =>
                        item.id === node.id
                          ? { ...item, critical: event.target.checked }
                          : item,
                      ),
                    )}
                  />
                  Critical process
                </label>
              )}
            </article>
          ))}
        </div>
      </section>

      <section className="panel">
        <h2>Requirement groups</h2>

        {!requirements.length && (
          <p className="graph-help">No requirements configured.</p>
        )}

        <div className="graph-item-grid">
          {requirements.map((group) => (
            <article
              key={JSON.stringify([group.dependent_id, group.group_id])}
              className="graph-item"
            >
              <div className="section-heading">
                <strong>{group.group_id}</strong>
                <button
                  type="button"
                  className="icon-button danger-text"
                  aria-label={`Remove requirement ${group.group_id}`}
                  disabled={saving}
                  onClick={() => setRequirements((current) => current.filter(
                    (item) => item !== group,
                  ))}
                >
                  <Trash2 size={17} />
                </button>
              </div>

              <p>Required by: <strong>{nodeLabel(group.dependent_id)}</strong></p>
              <div className="column-tags">
                {group.prerequisite_ids.map((id) => (
                  <span key={id}>{nodeLabel(id)}</span>
                ))}
              </div>
              <small>
                {group.prerequisite_ids.length > 1
                  ? 'Any one alternative can satisfy this group.'
                  : 'This prerequisite is required.'}
              </small>
            </article>
          ))}
        </div>
      </section>

      <div className="form-actions">
        <Link className="button secondary" to="/dependencies">Cancel</Link>
        <button
          type="button"
          className="button primary"
          disabled={saving}
          onClick={saveGraph}
        >
          <Save size={17} /> {saving ? 'Saving...' : 'Save dependency map'}
        </button>
      </div>
    </>
  )
}

function RevisionEditor({
  workspaceId,
  graphId,
}: {
  workspaceId: string
  graphId: string
}) {
  const loader = useCallback(
    (signal: AbortSignal) => api.graph(workspaceId, graphId, signal),
    [workspaceId, graphId],
  )
  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Loading map...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  return <GraphEditor key={data.id} workspaceId={workspaceId} initial={data} />
}

export default function GraphEditorPage({
  workspaceId,
}: {
  workspaceId: string
}) {
  const { graphId } = useParams()

  return graphId
    ? <RevisionEditor workspaceId={workspaceId} graphId={graphId} />
    : <GraphEditor workspaceId={workspaceId} />
}
