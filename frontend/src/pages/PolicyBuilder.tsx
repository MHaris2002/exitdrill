import { useCallback, useState } from 'react'
import { useNavigate } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import { ArrowLeft, Plus, Save, Trash2 } from 'lucide-react'
import { api } from '../api'
import type { RelationshipRule, PolicyConfig } from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage } from '../components/ui'
import { message } from '../utils'

function columns(value: string) {
  return [...new Set(
    value.split(',').map((item) => item.trim()).filter(Boolean),
  )]
}

function ColumnField({
  label,
  value,
  onChange,
  suggestions,
  placeholder,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  suggestions: string[]
  placeholder: string
}) {
  return (
    <div className="policy-column-field">
      <label className="field-label">
        {label}
        <input
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder}
        />
      </label>

      {suggestions.length > 0 && (
        <details className="column-picker">
          <summary>Choose from dataset columns</summary>
          <div className="column-tags">
            {suggestions.map((column) => (
              <button
                type="button"
                key={column}
                className="column-choice"
                disabled={columns(value).includes(column)}
                onClick={() => onChange(
                  [...columns(value), column].join(', '),
                )}
              >
                {column}
              </button>
            ))}
          </div>
        </details>
      )}
    </div>
  )
}

export default function PolicyBuilder({
  workspaceId,
}: {
  workspaceId: string
}) {
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [guideId, setGuideId] = useState('')
  const [keys, setKeys] = useState('')
  const [required, setRequired] = useState('')
  const [values, setValues] = useState('')
  const [minimum, setMinimum] = useState('1')
  const [freshness, setFreshness] = useState('')
  const [relationships, setRelationships] = useState<RelationshipRule[]>([])

  const [ruleId, setRuleId] = useState('')
  const [ruleMode, setRuleMode] =
    useState<RelationshipRule['mode']>('reference_integrity')
  const [local, setLocal] = useState('')
  const [referenceId, setReferenceId] = useState('')
  const [reference, setReference] = useState('')

  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const loadDatasets = useCallback(
    (signal: AbortSignal) => api.datasets(workspaceId, signal),
    [workspaceId],
  )

  const loadGuide = useCallback(
    (signal: AbortSignal) => guideId
      ? api.dataset(workspaceId, guideId, signal)
      : Promise.resolve(null),
    [workspaceId, guideId],
  )

  const loadReference = useCallback(
    (signal: AbortSignal) => referenceId
      ? api.dataset(workspaceId, referenceId, signal)
      : Promise.resolve(null),
    [workspaceId, referenceId],
  )

  const datasets = useLoad(loadDatasets)
  const guide = useLoad(loadGuide)
  const referenceDataset = useLoad(loadReference)

  const suggestions = guide.data?.columns ?? []

  function addRelationship() {
    setError('')

    const localColumns = columns(local)
    const referenceColumns = columns(reference)

    if (!ruleId.trim() || !referenceId ||
        !localColumns.length ||
        localColumns.length !== referenceColumns.length) {
      setError('Enter a rule name and matching local and reference columns.')
      return
    }

    if (relationships.some((rule) => rule.id === ruleId.trim())) {
      setError('Relationship rule names must be unique.')
      return
    }

    const referenceIds = new Set([
      ...relationships.map((rule) => rule.reference_dataset_id),
      referenceId,
    ])

    if (referenceIds.size > 5) {
      setError('A policy can reference at most five datasets.')
      return
    }

    setRelationships((current) => [
      ...current,
      {
        id: ruleId.trim(),
        mode: ruleMode,
        local_columns: localColumns,
        reference_dataset_id: referenceId,
        reference_columns: referenceColumns,
      },
    ])

    setRuleId('')
    setLocal('')
    setReference('')
    setReferenceId('')
  }

  async function savePolicy() {
    setError('')

    const keyColumns = columns(keys)
    const requiredValues = columns(values)
    const minimumRows = Number(minimum)
    const snapshotAge = freshness.trim() ? Number(freshness) : null

    if (!name.trim() || !keyColumns.length) {
      setError('A policy name and at least one key column are required.')
      return
    }

    if (!Number.isInteger(minimumRows) ||
        minimumRows < 1 || minimumRows > 10000) {
      setError('Minimum records must be between 1 and 10,000.')
      return
    }

    if (snapshotAge !== null &&
        (!Number.isInteger(snapshotAge) ||
         snapshotAge < 1 || snapshotAge > 5256000)) {
      setError('Snapshot age must be a valid number of minutes.')
      return
    }

    const config: PolicyConfig = {
      key_columns: keyColumns,
      required_columns: [...new Set([
        ...columns(required),
        ...keyColumns,
        ...requiredValues,
        ...relationships.flatMap((rule) => rule.local_columns),
      ])],
      required_values: requiredValues,
      minimum_rows: minimumRows,
      relationships,
      max_snapshot_age_minutes: snapshotAge,
    }

    setSaving(true)

    try {
      const policy = await api.createRecoveryPolicy(
        workspaceId, name.trim(), config,
      )
      navigate(`/policies/${policy.id}`)
    } catch (err) {
      setError(message(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <Link to="/policies" className="back-link">
        <ArrowLeft size={17} /> Recovery policies
      </Link>

      <header className="page-header">
        <div>
          <h1>Create recovery policy</h1>
          <p>Define the conditions that recovered business data must satisfy.</p>
        </div>

        <button
          type="button"
          className="button primary"
          disabled={saving}
          onClick={savePolicy}
        >
          <Save size={17} /> {saving ? 'Saving...' : 'Save policy'}
        </button>
      </header>

      {error && <ErrorMessage error={error} />}

      <fieldset className="policy-form" disabled={saving}>
        <section className="panel">
          <h2>Policy configuration</h2>

          <div className="policy-field-grid">
            <label className="field-label">
              Policy name
              <input
                value={name}
                maxLength={150}
                onChange={(event) => setName(event.target.value)}
                placeholder="Customer Data Recovery Policy"
              />
            </label>

            <label className="field-label">
              Dataset schema guide (optional)
              <select
                value={guideId}
                onChange={(event) => setGuideId(event.target.value)}
              >
                <option value="">Enter column names manually</option>
                {datasets.data?.map((dataset) => (
                  <option key={dataset.id} value={dataset.id}>
                    {dataset.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {datasets.error && <ErrorMessage error={datasets.error} />}
          {guide.error && <ErrorMessage error={guide.error} />}

          <p className="graph-help">
            The guide helps you select column names. The saved policy
            can be applied to other compatible datasets.
          </p>
        </section>

        <section className="panel">
          <h2>Integrity and completeness</h2>

          <div className="policy-field-grid">
            <ColumnField
              label="Unique key columns"
              value={keys}
              onChange={setKeys}
              suggestions={suggestions}
              placeholder="customer_id"
            />

            <ColumnField
              label="Required columns"
              value={required}
              onChange={setRequired}
              suggestions={suggestions}
              placeholder="customer_id, customer_name, email"
            />

            <ColumnField
              label="Mandatory non-empty values"
              value={values}
              onChange={setValues}
              suggestions={suggestions}
              placeholder="customer_name, email"
            />

            <label className="field-label">
              Minimum number of records
              <input
                type="number"
                min="1"
                max="10000"
                value={minimum}
                onChange={(event) => setMinimum(event.target.value)}
              />
            </label>
          </div>

          <p className="graph-help">
            Separate multiple column names with commas. Key columns,
            mandatory values and relationship columns are also included
            in the required schema.
          </p>
        </section>

        <section className="panel">
          <h2>Snapshot freshness</h2>

          <label className="field-label">
            Maximum snapshot age in minutes
            <input
              type="number"
              min="1"
              max="5256000"
              value={freshness}
              onChange={(event) => setFreshness(event.target.value)}
              placeholder="1440 for 24 hours"
            />
          </label>

          <p className="graph-help">
            Leave empty to disable freshness checks.
            Missing snapshot timestamps cannot demonstrate freshness.
          </p>

          <div className="map-card-actions">
            <button
              type="button"
              className="button secondary"
              onClick={() => setFreshness('60')}
            >
              1 hour
            </button>
            <button
              type="button"
              className="button secondary"
              onClick={() => setFreshness('1440')}
            >
              24 hours
            </button>
            <button
              type="button"
              className="button secondary"
              onClick={() => setFreshness('10080')}
            >
              7 days
            </button>
            <button
              type="button"
              className="button secondary"
              onClick={() => setFreshness('')}
            >
              Disable
            </button>
          </div>
        </section>

        <section className="panel">
          <h2>Cross-dataset verification</h2>

          <p className="graph-help">
            Add optional rules to compare candidate data with a
            separately selected reference dataset.
          </p>

          <div className="policy-field-grid">
            <label className="field-label">
              Rule name
              <input
                value={ruleId}
                maxLength={100}
                onChange={(event) => setRuleId(event.target.value)}
                placeholder="customer-relationship"
              />
            </label>

            <label className="field-label">
              Relationship mode
              <select
                value={ruleMode}
                onChange={(event) => setRuleMode(
                  event.target.value as RelationshipRule['mode'],
                )}
              >
                <option value="reference_integrity">
                  Reference integrity
                </option>
                <option value="expected_coverage">
                  Expected coverage
                </option>
              </select>
            </label>

            <ColumnField
              label="Candidate columns"
              value={local}
              onChange={setLocal}
              suggestions={suggestions}
              placeholder="customer_id"
            />

            <label className="field-label">
              Reference dataset
              <select
                value={referenceId}
                onChange={(event) => {
                  setReferenceId(event.target.value)
                  setReference('')
                }}
              >
                <option value="">Select reference dataset</option>
                {datasets.data?.filter((dataset) => dataset.id !== guideId)
                  .map((dataset) => (
                    <option key={dataset.id} value={dataset.id}>
                      {dataset.name}
                    </option>
                  ))}
              </select>
            </label>

            <ColumnField
              label="Reference columns (matching order)"
              value={reference}
              onChange={setReference}
              suggestions={referenceDataset.data?.columns ?? []}
              placeholder="customer_id"
            />
          </div>

          {referenceDataset.error && (
            <ErrorMessage error={referenceDataset.error} />
          )}

          <p className="graph-help">
            {ruleMode === 'reference_integrity'
              ? 'Candidate identifiers must exist in the reference dataset.'
              : 'Expected identifiers from the reference must be covered by the candidate.'}
          </p>

          <button
            type="button"
            className="button secondary"
            onClick={addRelationship}
          >
            <Plus size={17} /> Add verification rule
          </button>

          <div className="graph-item-grid">
            {relationships.map((rule) => (
              <article key={rule.id} className="graph-item">
                <div className="section-heading">
                  <strong>{rule.id}</strong>
                  <button
                    type="button"
                    className="icon-button danger-text"
                    aria-label={`Remove ${rule.id}`}
                    onClick={() => setRelationships((current) =>
                      current.filter((item) => item.id !== rule.id),
                    )}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>

                <span>{rule.mode.replaceAll('_', ' ')}</span>
                <small>
                  {rule.local_columns.join(', ')}
                  {' → '}
                  {datasets.data?.find(
                    (dataset) => dataset.id === rule.reference_dataset_id,
                  )?.name ?? rule.reference_dataset_id}
                  {' · '}
                  {rule.reference_columns.join(', ')}
                </small>
              </article>
            ))}
          </div>
        </section>
      </fieldset>

      <div className="form-actions">
        <Link to="/policies" className="button secondary">Cancel</Link>
        <button
          type="button"
          className="button primary"
          disabled={saving}
          onClick={savePolicy}
        >
          <Save size={17} /> {saving ? 'Saving...' : 'Save recovery policy'}
        </button>
      </div>
    </>
  )
}
