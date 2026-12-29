import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { Buffer } from 'node:buffer'
import ts from 'typescript'

const source = readFileSync(
  new URL('../src/auth/authApi.ts', import.meta.url),
  'utf8',
)

const compiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.ESNext,
    target: ts.ScriptTarget.ES2022,
  },
}).outputText

const { authApi } = await import(
  `data:text/javascript;base64,${Buffer.from(compiled).toString('base64')}`
)

const user = {
  id: 'test-user',
  email: 'demo@example.com',
  display_name: 'Demo User',
  is_active: true,
}

test('login uses same-origin session credentials', async t => {
  t.mock.method(
    globalThis,
    'fetch',
    async (url, options) => {
      assert.equal(url, '/api/v1/auth/login')
      assert.equal(options.method, 'POST')
      assert.equal(options.credentials, 'same-origin')
      assert.equal(options.headers['X-ExitDrill-Request'], '1')

      return Response.json(user)
    },
  )

  const result = await authApi.login(
    user.email,
    'test-password',
  )

  assert.deepEqual(result, user)
})

test('invalid login returns the API error', async t => {
  t.mock.method(
    globalThis,
    'fetch',
    async () => Response.json(
      { detail: 'Invalid email or password.' },
      { status: 401 },
    ),
  )

  await assert.rejects(
    authApi.login(user.email, 'wrong-password'),
    /Invalid email or password/,
  )
})

test('missing session returns anonymous state', async t => {
  t.mock.method(
    globalThis,
    'fetch',
    async () => Response.json(
      { detail: 'Authentication required.' },
      { status: 401 },
    ),
  )

  assert.equal(await authApi.me(), null)
})

test('valid session restores current user', async t => {
  t.mock.method(
    globalThis,
    'fetch',
    async () => Response.json(user),
  )

  assert.deepEqual(await authApi.me(), user)
})

test('server errors do not mean anonymous session', async t => {
  t.mock.method(
    globalThis,
    'fetch',
    async () => Response.json(
      { detail: 'Database unavailable.' },
      { status: 503 },
    ),
  )

  await assert.rejects(
    authApi.me(),
    /Database unavailable/,
  )
})

test('logout sends trusted request header', async t => {
  t.mock.method(
    globalThis,
    'fetch',
    async (url, options) => {
      assert.equal(url, '/api/v1/auth/logout')
      assert.equal(options.method, 'POST')
      assert.equal(
        options.headers['X-ExitDrill-Request'],
        '1',
      )

      return new Response(null, { status: 204 })
    },
  )

  await authApi.logout()
})

test('malformed account response is rejected', async t => {
  t.mock.method(
    globalThis,
    'fetch',
    async () => Response.json({
      email: 'invalid@example.com',
    }),
  )

  await assert.rejects(
    authApi.me(),
    /Invalid authentication response/,
  )
})
