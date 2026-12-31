import WorkspaceActivity from './pages/WorkspaceActivity'
import AccountSecurity from './pages/AccountSecurity'
import { isAccountSecurityPath } from './domain/activity'
import './activity.css'
import TeamManagement from './pages/TeamManagement'
import DatasetMetadata from './pages/DatasetMetadata'
import { AccessContext } from './access/AccessContext'
import { useWorkspaceAccess } from './access/useWorkspaceAccess'
import { RequirePermission } from './access/RequirePermission'
import { hasPermission, roleLabels } from './access/accessPolicy'
import './access/access.css'
import AccountControl from './auth/AccountControl'
import ResilienceInsights from './pages/ResilienceInsights'
import DrillComparison from './pages/DrillComparison'
import RecoveryPackages from './pages/RecoveryPackages'
import RecoveryPackageExport from './pages/RecoveryPackageExport'
import DrillWizard from './pages/DrillWizard'
import DrillResult from './pages/DrillResult'
import AIAnalysisPage from './pages/AIAnalysisPage'
import PolicyBuilder from './pages/PolicyBuilder'
import PolicyDetail from './pages/PolicyDetail'
import VerificationRunner from './pages/VerificationRunner'
import VerificationResult from './pages/VerificationResult'
import GraphEditorPage from './pages/GraphEditor'
import GraphDetail from './pages/GraphDetail'
import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import {
  NavLink,
  Navigate,
  Route,
  Routes,
  useNavigate,
  useLocation,
} from 'react-router'

import {
  Activity,
  ClipboardList,
  Database,
  LayoutDashboard,
  Network,
  Plus,
  RefreshCw,
  ShieldCheck,
  Users,
} from 'lucide-react'

import { api } from './api'
import type { Workspace } from './api'

import { Empty, ErrorMessage } from './components/ui'
import { message } from './utils'

import Overview from './pages/Overview'
import Datasets from './pages/Datasets'
import DatasetImport from './pages/DatasetImport'
import DatasetDetail from './pages/DatasetDetail'
import Dependencies from './pages/Dependencies'
import Drills from './pages/Drills'
import Policies from './pages/Policies'


export default function App() {

  const navigate = useNavigate()
  const location = useLocation()

  const accountSecurity = isAccountSecurityPath(
    location.pathname
  )

  const [workspaces, setWorkspaces] =
    useState<Workspace[] | null>(null)

  const [workspaceId, setWorkspaceId] =
    useState(
      () => sessionStorage.getItem(
        'exitdrill.workspace'
      ) ?? ''
    )

  const [revision, setRevision] = useState(0)

  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState('')
  const [saving, setSaving] = useState(false)
  const [createError, setCreateError] = useState('')


  useEffect(() => {

    window.scrollTo(0, 0)

  }, [location.pathname])


  useEffect(() => {

    if (workspaceId) {
      sessionStorage.setItem(
        'exitdrill.workspace',
        workspaceId,
      )
    }

  }, [workspaceId])


  useEffect(() => {

    const controller = new AbortController()

    api.workspaces(controller.signal)

      .then(items => {

        if (!controller.signal.aborted) {

          setWorkspaces(items)
          setError('')

          setWorkspaceId(current =>
            items.some(item => item.id === current)
              ? current
              : items[0]?.id ?? ''
          )

        }

      })

      .catch(error => {

        if (!controller.signal.aborted) {
          setError(message(error))
        }

      })

    return () => controller.abort()

  }, [revision])


  async function createWorkspace(
    event: FormEvent<HTMLFormElement>
  ) {

    event.preventDefault()

    if (!name.trim()) return

    setSaving(true)
    setCreateError('')

    try {

      const workspace =
        await api.createWorkspace(name.trim())

      setWorkspaces(current => [
        ...(current ?? []),
        workspace,
      ])

      setWorkspaceId(workspace.id)
      setName('')
      setCreating(false)

      navigate('/')

    } catch (error) {

      setCreateError(message(error))

    } finally {

      setSaving(false)
    }

  }


  const active = workspaces?.find(
    workspace => workspace.id === workspaceId
  )

  const {
    access,
    error: accessError,
  } = useWorkspaceAccess(active?.id, revision)



  return (
    <AccessContext.Provider value={access}>
    <div className="app">

      <aside className="sidebar">

        <div className="brand">

          <div className="brand-icon">
            <ShieldCheck size={26} />
          </div>

          <span>ExitDrill</span>

        </div>

        <nav>

          <NavLink to="/" end>
            <LayoutDashboard size={18} /> Overview
          </NavLink>

          <NavLink to="/datasets">
            <Database size={18} /> Datasets
          </NavLink>

          <NavLink to="/dependencies">
            <Network size={18} /> Dependency maps
          </NavLink>

          <NavLink to="/drills">
            <Activity size={18} /> Disruption drills
          </NavLink>

          <NavLink to="/policies">
            <ShieldCheck size={18} /> Recovery policies
          </NavLink>

          {hasPermission(access, 'audit:read') && (
            <NavLink to="/activity">
              <ClipboardList size={18} />
              Workspace activity
            </NavLink>
          )}

          {hasPermission(access, 'members:manage') && (
            <NavLink to="/team">
              <Users size={18} /> Team management
            </NavLink>
          )}

        </nav>

        <div className="sidebar-footer">
          Operational resilience platform
        </div>

      </aside>

      <main className="main">

        <header className="topbar">

          <div className="workspace-selector">

            <label htmlFor="workspace">Workspace</label>

            <select
              id="workspace"
              value={workspaceId}
              onChange={event => {
                setWorkspaceId(event.target.value)
                navigate('/')
              }}
            >

              {!workspaces?.length && (
                <option value="">No workspace</option>
              )}

              {workspaces?.map(workspace => (
                <option
                  value={workspace.id}
                  key={workspace.id}
                >
                  {workspace.name}
                </option>
              ))}

            </select>

          </div>

          <div className="header-actions">

            <span className="connection">

              <span className={
                `connection-dot ${
                  error ? 'offline' :
                  workspaces ? 'online' : ''
                }`
              } />

              {error
                ? 'API unavailable'
                : workspaces
                  ? 'API connected'
                  : 'Connecting'}

            </span>

            <button
              className="button secondary"
              onClick={() =>
                setRevision(current => current + 1)
              }
            >
              <RefreshCw size={16} /> Refresh
            </button>

            <button
              className="button primary"
              onClick={() => {
                if (accountSecurity) {
                  setCreating(true)
                  navigate('/')
                } else {
                  setCreating(current => !current)
                }
              }}
            >
              <Plus size={17} /> Workspace
            </button>

          </div>

        
          {access && (
            <span className="access-role-chip">
              {roleLabels[access.role]}
            </span>
          )}

          <AccountControl />
        </header>

        <div className="content">

          {accountSecurity ? (
            <AccountSecurity key={revision} />
          ) : (
            <>

          {creating && (

            <form
              className="panel"
              onSubmit={createWorkspace}
            >

              <h2>Create workspace</h2>

              <label className="field-label">

                Business name

                <input
                  required
                  maxLength={150}
                  value={name}
                  onChange={event =>
                    setName(event.target.value)
                  }
                />

              </label>

              {createError && (
                <ErrorMessage error={createError} />
              )}

              <div className="form-actions">

                <button
                  type="submit"
                  className="button primary"
                  disabled={saving || !name.trim()}
                >
                  {saving ? 'Creating...' : 'Create'}
                </button>

                <button
                  type="button"
                  className="button secondary"
                  onClick={() => setCreating(false)}
                >
                  Cancel
                </button>

              </div>

            </form>

          )}

          {error && <ErrorMessage error={error} />}

          {!error && !workspaces && (
            <Empty>Connecting to ExitDrill...</Empty>
          )}

          {!error && active && accessError && (
            <ErrorMessage error={accessError} />
          )}

          {!error && active && !access && !accessError && (
            <Empty>Checking workspace permissions...</Empty>
          )}

          {!error && active && access && (

            <Routes key={`${active.id}:${revision}:${access.permissions.join(',')}`}>

              <Route
                path="/"
                element={
                  <Overview workspaceId={active.id} />
                }
              />

              <Route
                path="/datasets"
                element={
                  <Datasets workspaceId={active.id} />
                }
              />

              <Route
                path="/datasets/new"
                element={
                  <RequirePermission permission="configuration:write"><DatasetImport workspaceId={active.id} /></RequirePermission>
                }
              />

              <Route
                path="/datasets/:datasetId"
                element={
                  hasPermission(access, 'records:read')
                    ? <DatasetDetail workspaceId={active.id} />
                    : <DatasetMetadata workspaceId={active.id} />
                }
              />

              
<Route
  path="/dependencies/new"
  element={<RequirePermission permission="configuration:write"><GraphEditorPage key="new-map" workspaceId={active.id} /></RequirePermission>}
/>
<Route
  path="/dependencies/:graphId"
  element={<GraphDetail workspaceId={active.id} />}
/>
<Route
  path="/dependencies/:graphId/revise"
  element={<RequirePermission permission="configuration:write"><GraphEditorPage workspaceId={active.id} /></RequirePermission>}
/>

              <Route
                path="/dependencies"
                element={
                  <Dependencies workspaceId={active.id} />
                }
              />

              
<Route
  path="/drills/new"
  element={<RequirePermission permission="drill:execute"><DrillWizard workspaceId={active.id} /></RequirePermission>}
/>

<Route
  path="/drills/:graphId/:simulationId"
  element={<DrillResult workspaceId={active.id} />}
/>

<Route
  path="/drills/:graphId/:simulationId/ai-analysis"
  element={
    <RequirePermission permission="ai:analyze">
      <AIAnalysisPage workspaceId={active.id} />
    </RequirePermission>
  }
/>

              
<Route
  path="/drills/packages"
  element={<RequirePermission permission="package:export"><RecoveryPackages workspaceId={active.id} /></RequirePermission>}
/>

<Route
  path="/drills/:graphId/:simulationId/package"
  element={<RequirePermission permission="package:export"><RecoveryPackageExport workspaceId={active.id} /></RequirePermission>}
/>

              
              <Route
                path="/drills/insights"
                element={<ResilienceInsights workspaceId={active.id} />}
              />
              <Route
                path="/drills/insights/compare"
                element={<DrillComparison workspaceId={active.id} />}
              />
              <Route
                path="/drills"
                element={
                  <Drills workspaceId={active.id} />
                }
              />

              
<Route
  path="/policies/new"
  element={<RequirePermission permission="configuration:write"><PolicyBuilder workspaceId={active.id} /></RequirePermission>}
/>

<Route
  path="/policies/:policyId"
  element={<PolicyDetail workspaceId={active.id} />}
/>

<Route
  path="/policies/:policyId/runs/new"
  element={<RequirePermission permission="drill:execute"><VerificationRunner workspaceId={active.id} /></RequirePermission>}
/>

<Route
  path="/policies/:policyId/runs/:runId"
  element={<VerificationResult workspaceId={active.id} />}
/>

              <Route
                path="/policies"
                element={
                  <Policies workspaceId={active.id} />
                }
              />

              <Route
                path="/activity"
                element={
                  <RequirePermission permission="audit:read">
                    <WorkspaceActivity workspaceId={active.id} />
                  </RequirePermission>
                }
              />

              <Route
                path="/team"
                element={
                  <RequirePermission permission="members:manage">
                    <TeamManagement workspaceId={active.id} />
                  </RequirePermission>
                }
              />

              <Route
                path="*"
                element={<Navigate to="/" replace />}
              />

            </Routes>

          )}

          {!error && workspaces?.length === 0 && (
            <Empty>Create your first business workspace.</Empty>
          )}

            </>
          )}

        </div>

      </main>

    </div>
    </AccessContext.Provider>
  )
}
