import test from 'node:test'
import assert from 'node:assert/strict'

import {
  hasPermission,
  permissionForPath,
} from '../src/access/accessPolicy.ts'


test('missing access fails closed', () => {

  assert.equal(
    hasPermission(null, 'workspace:read'),
    false,
  )

})


test('viewer can read workspace metadata', () => {

  const access = {
    role: 'viewer',
    permissions: ['workspace:read'],
  }

  assert.equal(
    hasPermission(access, 'workspace:read'),
    true,
  )

  assert.equal(
    hasPermission(access, 'records:read'),
    false,
  )

})


test('viewer cannot import datasets', () => {

  const access = {
    role: 'viewer',
    permissions: ['workspace:read'],
  }

  assert.equal(
    hasPermission(
      access,
      permissionForPath('/datasets/new'),
    ),
    false,
  )

})


test('dataset metadata remains readable', () => {

  assert.equal(
    permissionForPath('/datasets/example'),
    'workspace:read',
  )

})


test('dependency creation requires configuration permission', () => {

  assert.equal(
    permissionForPath('/dependencies/new'),
    'configuration:write',
  )

})


test('dependency revision requires configuration permission', () => {

  assert.equal(
    permissionForPath('/dependencies/example/revise'),
    'configuration:write',
  )

})


test('policy creation requires configuration permission', () => {

  assert.equal(
    permissionForPath('/policies/new'),
    'configuration:write',
  )

})


test('drill execution requires execution permission', () => {

  assert.equal(
    permissionForPath('/drills/new'),
    'drill:execute',
  )

})


test('verification execution requires execution permission', () => {

  assert.equal(
    permissionForPath('/policies/demo/runs/new'),
    'drill:execute',
  )

})


test('recovery packages require export permission', () => {

  assert.equal(
    permissionForPath('/drills/packages'),
    'package:export',
  )

  assert.equal(
    permissionForPath('/drills/graph/run/package'),
    'package:export',
  )

})


test('report downloads require report permission', () => {

  assert.equal(
    permissionForPath(
      '/api/v1/workspaces/example/dependency-graphs/'
      + 'graph/simulations/run/report/download'
    ),
    'report:download',
  )

})


test('team management requires management permission', () => {

  assert.equal(
    permissionForPath('/team'),
    'members:manage',
  )

})


test('query strings do not bypass permission requirements', () => {

  assert.equal(
    permissionForPath('/drills/new?graph=example'),
    'drill:execute',
  )

})


test('trailing slashes do not bypass permission requirements', () => {

  assert.equal(
    permissionForPath('/team/'),
    'members:manage',
  )

})


test('analyst can execute a drill but cannot export packages', () => {

  const access = {
    role: 'analyst',
    permissions: [
      'workspace:read',
      'records:read',
      'drill:execute',
      'report:download',
    ],
  }

  assert.equal(
    hasPermission(
      access,
      permissionForPath('/drills/new'),
    ),
    true,
  )

  assert.equal(
    hasPermission(
      access,
      permissionForPath('/drills/packages'),
    ),
    false,
  )

})
