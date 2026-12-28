import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { Buffer } from 'node:buffer'
import ts from 'typescript'

const source = readFileSync(
  new URL('../src/domain/resilience.ts', import.meta.url),
  'utf8',
)

const compiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.ESNext,
    target: ts.ScriptTarget.ES2022,
  },
}).outputText

const { compareDrills } = await import(
  `data:text/javascript;base64,${Buffer.from(compiled).toString('base64')}`
)

function fixture() {
  const graph = {
    id: 'graph-1',
    nodes: [
      { id: 'crm', label: 'CRM', kind: 'system' },
      { id: 'backup', label: 'Backup', kind: 'dataset' },
      {
        id: 'dispatch',
        label: 'Dispatch',
        kind: 'process',
        critical: true,
      },
    ],
  }

  const model = {
    graph_id: 'graph-1',
    engine_version: 'dependency-simulation-v1',
    failed_node_ids: ['crm'],
    baseline_states: {
      crm: 'available',
      backup: 'available',
    },
    result: {
      nodes: [
        {
          node_id: 'dispatch',
          scenario: { status: 'available' },
        },
      ],
    },
  }

  const evidence = {
    requested_baseline_states: {
      crm: 'available',
    },
    simulation: {
      graph_id: 'graph-1',
      engine_version: 'evidence-linked-simulation-v1',
      failed_node_ids: ['crm'],
      result: {
        nodes: [
          {
            node_id: 'dispatch',
            scenario: { status: 'unavailable' },
          },
        ],
      },
    },
  }

  return { graph, model, evidence }
}

test('calculates the availability assumption gap', () => {
  const { graph, model, evidence } = fixture()
  const result = compareDrills(graph, model, evidence)

  assert.equal(result.comparable, true)
  assert.equal(result.modelPercentage, 100)
  assert.equal(result.evidencePercentage, 0)
  assert.equal(result.availabilityGap, 100)
})

test('rejects different dependency maps', () => {
  const { graph, model, evidence } = fixture()
  evidence.simulation.graph_id = 'other-graph'

  assert.equal(
    compareDrills(graph, model, evidence).comparable,
    false,
  )
})

test('rejects different simulated failures', () => {
  const { graph, model, evidence } = fixture()
  evidence.simulation.failed_node_ids = ['backup']

  assert.equal(
    compareDrills(graph, model, evidence).comparable,
    false,
  )
})

test('rejects different non-dataset assumptions', () => {
  const { graph, model, evidence } = fixture()
  evidence.requested_baseline_states.crm = 'unknown'

  assert.equal(
    compareDrills(graph, model, evidence).comparable,
    false,
  )
})

test('rejects missing baseline assumptions', () => {
  const { graph, model, evidence } = fixture()
  delete model.baseline_states

  assert.equal(
    compareDrills(graph, model, evidence).comparable,
    false,
  )
})

test('does not count unknown processes as available', () => {
  const { graph, model, evidence } = fixture()

  evidence.simulation.result.nodes[0].scenario.status = 'unknown'

  const result = compareDrills(graph, model, evidence)

  assert.equal(result.comparable, true)
  assert.equal(result.evidencePercentage, 0)
})

test('returns no percentage when no critical processes exist', () => {
  const { graph, model, evidence } = fixture()
  graph.nodes[2].critical = false

  const result = compareDrills(graph, model, evidence)

  assert.equal(result.comparable, true)
  assert.equal(result.modelPercentage, null)
  assert.equal(result.evidencePercentage, null)
  assert.equal(result.availabilityGap, null)
})

test('rejects missing critical process results', () => {
  const { graph, model, evidence } = fixture()
  evidence.simulation.result.nodes = []

  assert.equal(
    compareDrills(graph, model, evidence).comparable,
    false,
  )
})
