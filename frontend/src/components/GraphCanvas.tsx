import { useState } from 'react'
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  MarkerType,
  Position,
  useNodesState,
} from '@xyflow/react'
import type { Node, Edge } from '@xyflow/react'
import type { GraphNodeSpec, RequirementSpec, Availability } from '../api'
import '@xyflow/react/style.css'

interface Props {
  nodes: GraphNodeSpec[]
  requirements: RequirementSpec[]
  scenarioStates?: Record<string, Availability>
}

function componentId(id: string) {
  return `component:${id}`
}

function createLayout({ nodes, requirements, scenarioStates }: Props) {
  const flowNodes: Node[] = nodes.map((node) => ({
    id: componentId(node.id),
    position: { x: 0, y: 0 },
    data: {
      label: (
        <div className="flow-node-content">
          <span className="flow-node-kind">{node.kind}</span>
          <strong title={node.label}>{node.label}</strong>
          {scenarioStates?.[node.id] && (
            <span className={`flow-state ${scenarioStates[node.id]}`}>
              {scenarioStates[node.id]}
            </span>
          )}
          {node.critical && (
            <span className="flow-critical">Critical process</span>
          )}
        </div>
      ),
    },
    className: `flow-${node.kind}` + (scenarioStates?.[node.id] ? ` flow-state-${scenarioStates[node.id]}` : ''),
    sourcePosition: Position.Bottom,
    targetPosition: Position.Top,
    style: { width: 190 },
  }))

  const edges: Edge[] = []
  const knownIds = new Set(nodes.map((node) => node.id))

  requirements.forEach((group, index) => {
    if (!knownIds.has(group.dependent_id)) return

    const id = `requirement:${index}`

    flowNodes.push({
      id,
      position: { x: 0, y: 0 },
      data: {
        label: (
          <div className="flow-node-content">
            <strong title={group.group_id}>{group.group_id}</strong>
            <span className="flow-node-kind">
              {group.prerequisite_ids.length > 1
                ? 'ANY / OR'
                : 'Required'}
            </span>
          </div>
        ),
      },
      className: 'flow-requirement',
      sourcePosition: Position.Bottom,
      targetPosition: Position.Top,
      style: { width: 170 },
    })

    group.prerequisite_ids.forEach((source, edgeIndex) => {
      if (!knownIds.has(source)) return

      edges.push({
        id: `input:${index}:${edgeIndex}`,
        source: componentId(source),
        target: id,
      })
    })

    edges.push({
      id: `output:${index}`,
      source: id,
      target: componentId(group.dependent_id),
      markerEnd: { type: MarkerType.ArrowClosed },
    })
  })

  const incoming = new Map<string, number>()
  const outgoing = new Map<string, string[]>()
  const levels = new Map<string, number>()

  for (const node of flowNodes) {
    incoming.set(node.id, 0)
    outgoing.set(node.id, [])
    levels.set(node.id, 0)
  }

  for (const edge of edges) {
    incoming.set(edge.target, (incoming.get(edge.target) ?? 0) + 1)
    outgoing.get(edge.source)?.push(edge.target)
  }

  const queue = flowNodes
    .filter((node) => incoming.get(node.id) === 0)
    .map((node) => node.id)

  for (let i = 0; i < queue.length; i++) {
    const current = queue[i]

    for (const target of outgoing.get(current) ?? []) {
      levels.set(
        target,
        Math.max(
          levels.get(target) ?? 0,
          (levels.get(current) ?? 0) + 1,
        ),
      )

      const remaining = (incoming.get(target) ?? 1) - 1
      incoming.set(target, remaining)

      if (remaining === 0) queue.push(target)
    }
  }

  const cyclic = queue.length !== flowNodes.length
  const rows = new Map<number, Node[]>()

  for (const node of flowNodes) {
    const depth = levels.get(node.id) ?? 0
    const row = rows.get(depth) ?? []
    row.push(node)
    rows.set(depth, row)
  }

  for (const [depth, row] of rows.entries()) {
    row.forEach((node, index) => {
      node.position = {
        x: (index - (row.length - 1) / 2) * 245,
        y: depth * 155,
      }
    })
  }

  return { flowNodes, edges, cyclic }
}

function InteractiveCanvas({
  flowNodes,
  edges,
}: {
  flowNodes: Node[]
  edges: Edge[]
}) {
  const [nodes, , onNodesChange] = useNodesState(flowNodes)

  return (
    <div className="graph-canvas">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        nodesConnectable={false}
        deleteKeyCode={null}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        minZoom={0.1}
        maxZoom={2}
      >
        <Background gap={20} />
        <Controls showInteractive={false} />
        <MiniMap pannable zoomable />
      </ReactFlow>
    </div>
  )
}

export default function GraphCanvas(props: Props) {
  const { flowNodes, edges, cyclic } = createLayout(props)
  const [revision, setRevision] = useState(0)

  if (!props.nodes.length) {
    return (
      <div className="graph-empty">
        Add a business component to start your dependency map.
      </div>
    )
  }

  return (
    <div>
      <div className="graph-toolbar">
        <div className="graph-legend">
          <span><i className="legend-system" />System</span>
          <span><i className="legend-dataset" />Dataset</span>
          <span><i className="legend-process" />Process</span>
          <span><i className="legend-resource" />Resource</span>
          <span><i className="legend-requirement" />Requirement</span>
        </div>
        <button
          type="button"
          className="button secondary"
          onClick={() => setRevision((value) => value + 1)}
        >
          Reset layout
        </button>
      </div>

      {cyclic && (
        <div className="error">
          Circular dependency detected. Review the requirement groups.
        </div>
      )}

      <InteractiveCanvas
        key={`${revision}:${JSON.stringify(props)}`}
        flowNodes={flowNodes}
        edges={edges}
      />

      <p className="graph-help">
        Any prerequisite within an OR group can satisfy that group.
        All requirement groups attached to a component must be satisfied.
        Drag components to explore the diagram.
      </p>
    </div>
  )
}
