import { useState } from 'react'

import type { FormEvent } from 'react'

import { useNavigate } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'

import {
  ArrowLeft,
  FileUp,
  Upload,
} from 'lucide-react'

import { api } from '../api'
import { message } from '../utils'
import { ErrorMessage } from '../components/ui'


export default function DatasetImport({
  workspaceId,
}: {
  workspaceId: string
}) {

  const navigate = useNavigate()

  const [file, setFile] = useState<File | null>(null)
  const [name, setName] = useState('')
  const [source, setSource] = useState('')
  const [snapshot, setSnapshot] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')


  async function submit(
    event: FormEvent<HTMLFormElement>
  ) {

    event.preventDefault()
    setError('')

    if (!file) {
      setError('Please choose a dataset file.')
      return
    }

    if (!/\.(csv|json|xlsx)$/i.test(file.name)) {
      setError('Supported formats: CSV, JSON and XLSX.')
      return
    }

    if (file.size > 5 * 1024 * 1024) {
      setError('The file must not exceed 5 MiB.')
      return
    }

    if (!name.trim() || !source.trim()) {
      setError('Enter a dataset name and source system.')
      return
    }

    const formData = new FormData()

    formData.append('file', file)
    formData.append('name', name.trim())
    formData.append('source_system', source.trim())

    setSaving(true)

    try {

      if (snapshot) {
        formData.append(
          'snapshot_at',
          new Date(snapshot).toISOString(),
        )
      }

      const dataset = await api.uploadDataset(
        workspaceId,
        formData,
      )

      navigate(`/datasets/${dataset.id}`)

    } catch (error) {

      setError(message(error))

    } finally {

      setSaving(false)
    }
  }


  return (
    <>

      <Link to="/datasets" className="back-link">
        <ArrowLeft size={16} /> All datasets
      </Link>

      <div className="page-heading">
        <h1>Import dataset</h1>
        <p>Add a snapshot from a business system.</p>
      </div>

      <form
        className="panel upload-panel"
        onSubmit={submit}
      >

        <h2>Source file</h2>

        <label className="file-picker">

          <FileUp size={35} />

          <strong>
            {file
              ? file.name
              : 'Select a dataset file'}
          </strong>

          <small>CSV, XLSX or JSON · Up to 5 MiB</small>

          <input
            type="file"
            accept=".csv,.json,.xlsx"
            disabled={saving}
            required

            onChange={event => {

              const selected =
                event.target.files?.[0] ?? null

              setFile(selected)

              if (selected) {
                setName(current =>
                  current || selected.name.replace(
                    /\.[^.]+$/,
                    '',
                  ).slice(0, 150)
                )
              }

            }}
          />

        </label>

        <label className="field-label">
          Dataset name

          <input
            required
            maxLength={150}
            value={name}
            onChange={event =>
              setName(event.target.value)
            }
            placeholder="Customers"
          />
        </label>

        <label className="field-label">
          Source system

          <input
            required
            maxLength={150}
            value={source}
            onChange={event =>
              setSource(event.target.value)
            }
            placeholder="CRM or accounting system"
          />
        </label>

        <label className="field-label">

          Snapshot date and time (optional)

          <input
            type="datetime-local"
            value={snapshot}
            onChange={event =>
              setSnapshot(event.target.value)
            }
          />

          <small>
            Enter when the source data was captured,
            using your device's local time.
            Leave blank if unknown.
          </small>

        </label>

        {error && <ErrorMessage error={error} />}

        <p className="limitation">
          Local development only. Upload synthetic data,
          not confidential business or customer records.
        </p>

        <div className="form-actions">

          <button
            className="button primary"
            type="submit"
            disabled={saving || !file}
          >
            <Upload size={17} />
            {saving ? 'Importing...' : 'Import dataset'}
          </button>

          <Link
            className="button secondary"
            to="/datasets"
          >
            Cancel
          </Link>

        </div>

      </form>

    </>
  )
}
