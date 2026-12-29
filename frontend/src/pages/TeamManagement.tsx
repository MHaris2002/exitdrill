import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'

import {
  Users,
  UserPlus,
  ShieldCheck,
  Search,
  RefreshCw,
  Pencil,
  Trash2,
} from 'lucide-react'

import { api } from '../api'

import type {
  AssignableRole,
  WorkspaceMember,
} from '../api'

import {
  roleLabels,
  roleDescriptions,
} from '../access/accessPolicy'

import { useAccess } from '../access/AccessContext'
import { Empty, ErrorMessage } from '../components/ui'
import { message } from '../utils'


type Editor =
  | { kind: 'add' }
  | { kind: 'edit'; member: WorkspaceMember }
  | { kind: 'remove'; member: WorkspaceMember }


function MemberDialog({
  title,
  busy,
  close,
  children,
}: {
  title: string
  busy: boolean
  close: () => void
  children: ReactNode
}) {

  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {

    const dialog = ref.current

    dialog?.showModal()

    return () => dialog?.close()

  }, [])

  return (
    <dialog
      ref={ref}
      className="team-dialog"
      aria-labelledby="member-dialog-title"
      onCancel={event => {
        event.preventDefault()
        if (!busy) close()
      }}
    >
      <h2 id="member-dialog-title">{title}</h2>
      {children}
    </dialog>
  )
}


export default function TeamManagement({
  workspaceId,
}: {
  workspaceId: string
}) {

  const access = useAccess()

  const [members, setMembers] =
    useState<WorkspaceMember[] | null>(null)

  const [revision, setRevision] = useState(0)
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')

  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')
  const [feedback, setFeedback] = useState('')

  const [editor, setEditor] = useState<Editor | null>(null)
  const [email, setEmail] = useState('')

  const [role, setRole] =
    useState<AssignableRole>('viewer')

  const [busy, setBusy] = useState(false)


  useEffect(() => {

    const controller = new AbortController()

    api.workspaceMembers(
      workspaceId,
      controller.signal,
    )

      .then(items => {
        if (!controller.signal.aborted) {
          setMembers(items)
          setLoadError('')
        }
      })

      .catch(error => {
        if (!controller.signal.aborted) {
          setLoadError(message(error))
        }
      })

    return () => controller.abort()

  }, [workspaceId, revision])


  function openEditor(next: Editor) {

    setActionError('')
    setFeedback('')
    setEmail('')

    if (
      next.kind === 'edit' &&
      next.member.role !== 'owner'
    ) {
      setRole(next.member.role)
    } else {
      setRole('viewer')
    }

    setEditor(next)
  }


  async function saveMember(
    event: FormEvent<HTMLFormElement>,
  ) {

    event.preventDefault()

    if (!editor || busy) return

    setBusy(true)
    setActionError('')

    try {

      if (editor.kind === 'add') {

        const member = await api.addMember(
          workspaceId,
          email.trim(),
          role,
        )

        setMembers(current => [
          ...(current ?? []),
          member,
        ])

        setFeedback('Workspace member added.')

      } else if (editor.kind === 'edit') {

        const member = await api.updateMember(
          workspaceId,
          editor.member.user_id,
          role,
        )

        setMembers(current =>
          (current ?? []).map(item =>
            item.user_id === member.user_id
              ? member
              : item
          )
        )

        setFeedback('Member permissions updated.')

      } else {

        await api.removeMember(
          workspaceId,
          editor.member.user_id,
        )

        setMembers(current =>
          (current ?? []).filter(item =>
            item.user_id !== editor.member.user_id
          )
        )

        setFeedback('Workspace access revoked.')

      }

      setEditor(null)

    } catch (error) {

      setActionError(message(error))

    } finally {

      setBusy(false)

    }

  }


  const query = search.trim().toLowerCase()

  const visible = (members ?? []).filter(member => {

    const matchesRole =
      filter === 'all' || member.role === filter

    const matchesQuery =
      member.display_name.toLowerCase().includes(query) ||
      member.email.toLowerCase().includes(query)

    return matchesRole && matchesQuery

  })


  return (
    <div className="team-page">

      <div className="team-heading">

        <div>
          <h1>Team management</h1>
          <p>Manage workspace members and access permissions.</p>
        </div>

        <button
          className="button primary"
          onClick={() => openEditor({ kind: 'add' })}
          disabled={!members || !!loadError}
        >
          <UserPlus size={18} />
          Add member
        </button>

      </div>

      <div className="team-metrics">

        <div className="panel team-metric">
          <Users size={22} />
          <span>Total members</span>
          <strong>{members?.length ?? '—'}</strong>
        </div>

        <div className="panel team-metric">
          <ShieldCheck size={22} />
          <span>Active accounts</span>
          <strong>
            {members?.filter(m => m.is_active).length ?? '—'}
          </strong>
        </div>

        <div className="panel team-metric">
          <ShieldCheck size={22} />
          <span>Administrators</span>
          <strong>
            {members?.filter(
              m => m.role === 'administrator'
            ).length ?? '—'}
          </strong>
        </div>

      </div>

      {feedback && (
        <div className="team-feedback" role="status">
          {feedback}
        </div>
      )}

      <section className="panel">

        <div className="team-heading">

          <h2>Workspace members</h2>

          <button
            className="button secondary"
            onClick={() => setRevision(value => value + 1)}
          >
            <RefreshCw size={16} /> Refresh
          </button>

        </div>

        <div className="team-filters">

          <label className="team-search">

            <Search size={18} />

            <input
              value={search}
              aria-label="Search workspace members"
              placeholder="Search by name or email"
              onChange={event => setSearch(event.target.value)}
            />

          </label>

          <label>

            <span className="team-filter-label">Role</span>

            <select
              aria-label="Filter members by role"
              value={filter}
              onChange={event => setFilter(event.target.value)}
            >
              <option value="all">All roles</option>
              <option value="owner">Owner</option>
              <option value="administrator">Administrator</option>
              <option value="analyst">Analyst</option>
              <option value="viewer">Viewer</option>
            </select>

          </label>

        </div>

        {loadError && <ErrorMessage error={loadError} />}

        {!members && !loadError && (
          <Empty>Loading workspace members...</Empty>
        )}

        {members && !loadError && visible.length === 0 && (
          <Empty>No members match your search.</Empty>
        )}

        {members && !loadError && visible.length > 0 && (

          <div className="team-member-list">

            {visible.map(member => (

              <article
                className="team-member"
                key={member.user_id}
              >

                <div
                  className="team-avatar"
                  aria-hidden="true"
                >
                  {member.display_name
                    .split(/\s+/)
                    .filter(Boolean)
                    .slice(0, 2)
                    .map(value => value[0].toUpperCase())
                    .join('') || '?'}
                </div>

                <div className="team-identity">

                  <strong>
                    {member.display_name}
                    {member.user_id === access?.user_id
                      ? ' (You)'
                      : ''}
                  </strong>

                  <span>{member.email}</span>

                  <small>
                    {member.is_active
                      ? 'Active account'
                      : 'Inactive account'}
                  </small>

                </div>

                <span
                  className="team-role"
                  data-role={member.role}
                >
                  {roleLabels[member.role] ?? member.role}
                </span>

                {member.role === 'owner' ? (

                  <span className="team-owner-label">
                    Protected
                  </span>

                ) : (

                  <div className="team-member-actions">

                    <button
                      className="button secondary"
                      aria-label={`Edit role for ${member.display_name}`}
                      onClick={() => openEditor({
                        kind: 'edit',
                        member,
                      })}
                      disabled={busy}
                    >
                      <Pencil size={15} />
                      Edit role
                    </button>

                    <button
                      className="team-remove-button"
                      aria-label={`Remove ${member.display_name}`}
                      onClick={() => openEditor({
                        kind: 'remove',
                        member,
                      })}
                      disabled={busy}
                    >
                      <Trash2 size={17} />
                    </button>

                  </div>

                )}

              </article>

            ))}

          </div>

        )}

      </section>

      <section className="panel">

        <h2>Workspace roles</h2>

        <div className="team-role-grid">

          {Object.entries(roleLabels).map(([key, label]) => (

            <article className="team-role-card" key={key}>

              <span className="team-role" data-role={key}>
                {label}
              </span>

              <p>
                {roleDescriptions[
                  key as keyof typeof roleDescriptions
                ]}
              </p>

            </article>

          ))}

        </div>

      </section>

      {editor && (

        <MemberDialog
          busy={busy}
          close={() => setEditor(null)}
          title={
            editor.kind === 'add'
              ? 'Add workspace member'
              : editor.kind === 'edit'
                ? 'Change member role'
                : 'Revoke workspace access'
          }
        >

          <form onSubmit={saveMember}>

            {editor.kind === 'add' && (

              <>

                <p>
                  Enter the email address of an existing
                  registered ExitDrill account.
                </p>

                <label className="field-label">
                  Email address

                  <input
                    type="email"
                    required
                    autoComplete="off"
                    value={email}
                    onChange={event => setEmail(event.target.value)}
                    disabled={busy}
                    placeholder="member@example.com"
                  />

                </label>

              </>

            )}

            {editor.kind === 'edit' && (
              <p>
                Change permissions for
                {' '}{editor.member.display_name}.
              </p>
            )}

            {editor.kind !== 'remove' && (

              <>

                <label className="field-label">
                  Workspace role

                  <select
                    value={role}
                    onChange={event =>
                      setRole(
                        event.target.value as AssignableRole
                      )
                    }
                    disabled={busy}
                  >
                    <option value="viewer">Viewer</option>
                    <option value="analyst">Analyst</option>
                    <option value="administrator">
                      Administrator
                    </option>
                  </select>

                </label>

                <div className="team-role-help">
                  {roleDescriptions[role]}
                </div>

              </>

            )}

            {editor.kind === 'remove' && (

              <div className="team-warning">

                <p>
                  Remove {editor.member.display_name}
                  {' '}from this workspace?
                </p>

                <p>
                  The account will remain registered,
                  but will no longer have access to
                  this workspace.
                </p>

              </div>

            )}

            {actionError && (
              <ErrorMessage error={actionError} />
            )}

            <div className="form-actions">

              <button
                type="button"
                className="button secondary"
                onClick={() => setEditor(null)}
                disabled={busy}
              >
                Cancel
              </button>

              <button
                type="submit"
                className={
                  editor.kind === 'remove'
                    ? 'button team-danger'
                    : 'button primary'
                }
                disabled={busy}
              >
                {busy
                  ? 'Saving...'
                  : editor.kind === 'remove'
                    ? 'Revoke access'
                    : editor.kind === 'add'
                      ? 'Add member'
                      : 'Save role'}
              </button>

            </div>

          </form>

        </MemberDialog>

      )}

    </div>
  )
}
