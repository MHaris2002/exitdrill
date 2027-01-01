import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import ts from 'typescript'

async function loadTypescript(relativePath) {
  const source = readFileSync(
    new URL(relativePath, import.meta.url),
    'utf8',
  )

  const output = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.ESNext,
      target: ts.ScriptTarget.ES2022,
    },
  }).outputText

  const encoded = Buffer
    .from(output)
    .toString('base64')

  return import(
    `data:text/javascript;base64,${encoded}`
  )
}

const activity = await loadTypescript(
  '../src/domain/activity.ts',
)

const access = await loadTypescript(
  '../src/access/accessPolicy.ts',
)

const { api } = await loadTypescript(
  '../src/api.ts',
)

test('workspace audit action labels', () => {
  assert.equal(
    activity.workspaceActionLabel(
      'dataset.imported'
    ),
    'Dataset imported',
  )

  assert.equal(
    activity.workspaceActionLabel(
      'member.role_changed'
    ),
    'Member role changed',
  )
})

test('unknown audit actions remain visible', () => {
  assert.equal(
    activity.workspaceActionLabel('future.action'),
    'future.action',
  )
})

test('account security action labels', () => {
  assert.equal(
    activity.securityActionLabel('auth.login'),
    'Account login',
  )

  assert.equal(
    activity.securityActionLabel('auth.logout'),
    'Account logout',
  )
})

test('activity timestamps explicitly identify UTC', () => {
  assert.match(
    activity.formatActivityTime(
      '2026-12-29T22:56:13Z'
    ),
    /UTC$/,
  )
})

test('invalid timestamps handled safely', () => {
  assert.equal(
    activity.formatActivityTime('invalid'),
    'Unknown time',
  )
})

test('account security route recognition', () => {
  assert.equal(
    activity.isAccountSecurityPath(
      '/account/security/'
    ),
    true,
  )

  assert.equal(
    activity.isAccountSecurityPath('/activity'),
    false,
  )
})

test('audit route requires audit read permission', () => {
  assert.equal(
    access.permissionForPath('/activity'),
    'audit:read',
  )

  assert.equal(
    access.permissionForPath('/activity/?offset=20'),
    'audit:read',
  )
})

test('audit API URL requires audit read permission', () => {
  assert.equal(
    access.permissionForPath(
      '/api/v1/workspaces/example/audit-events'
    ),
    'audit:read',
  )
})

test('workspace audit access fails closed', () => {
  assert.equal(
    access.hasPermission(null, 'audit:read'),
    false,
  )

  assert.equal(
    access.hasPermission({
      role: 'viewer',
      permissions: ['workspace:read'],
    }, 'audit:read'),
    false,
  )

  assert.equal(
    access.hasPermission({
      role: 'administrator',
      permissions: ['workspace:read', 'audit:read'],
    }, 'audit:read'),
    true,
  )
})

test('activity pagination range', () => {
  assert.equal(
    activity.activityRange(57, 20, 20),
    '21–40 of 57 events',
  )

  assert.equal(
    activity.activityRange(0, 0, 0),
    '0 events shown · 0 matching',
  )
})

test('workspace activity request includes filters', async () => {
  const original = globalThis.fetch

  try {
    globalThis.fetch = async (url, options) => {
      const parsed = new URL(url, 'http://localhost')

      assert.equal(
        parsed.pathname,
        '/api/v1/workspaces/demo/audit-events',
      )

      assert.equal(
        parsed.searchParams.get('action'),
        'dataset.imported',
      )

      assert.equal(
        parsed.searchParams.get('outcome'),
        'success',
      )

      assert.equal(
        parsed.searchParams.get('offset'),
        '20',
      )

      assert.equal(
        options.credentials,
        'same-origin',
      )

      assert.equal(options.cache, 'no-store')

      return new Response(JSON.stringify({
        total: 0,
        limit: 20,
        offset: 20,
        items: [],
      }))
    }

    await api.workspaceAuditEvents('demo', {
      limit: 20,
      offset: 20,
      action: 'dataset.imported',
      outcome: 'success',
    })
  } finally {
    globalThis.fetch = original
  }
})

test('account history request is workspace independent', async () => {
  const original = globalThis.fetch

  try {
    globalThis.fetch = async (url, options) => {
      const parsed = new URL(url, 'http://localhost')

      assert.equal(
        parsed.pathname,
        '/api/v1/auth/security-events',
      )

      assert.equal(
        parsed.searchParams.get('limit'),
        '20',
      )

      assert.equal(
        options.credentials,
        'same-origin',
      )

      assert.equal(options.cache, 'no-store')

      return new Response(JSON.stringify({
        total: 0,
        limit: 20,
        offset: 0,
        items: [],
      }))
    }

    await api.accountSecurityEvents(20, 0)
  } finally {
    globalThis.fetch = original
  }
})
