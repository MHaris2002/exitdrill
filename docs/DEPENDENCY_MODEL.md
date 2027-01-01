# ExitDrill Dependency Model

## Graph Representation

The dependency engine models business operations using
a directed acyclic graph.

Supported node types:

- System
- Dataset
- Process
- Resource

Edges are directed from prerequisites to dependent nodes.

## Requirement Semantics

A dependent node may contain multiple requirement groups.

All requirement groups must be satisfied (AND).

Within a requirement group, any available prerequisite
can satisfy that group (OR).

## Availability States

- Available
- Unavailable
- Unknown

Unspecified root nodes are classified as unknown.

Derived nodes are evaluated using their prerequisite
groups unless a direct intrinsic state is supplied.

Computed availability indicates modelled feasibility,
not proof of real-world operational recovery.

## Structural Single Points of Failure

The engine establishes a hypothetical baseline in which
all root nodes are available.

It then individually simulates relevant node failures and
identifies critical processes that become unavailable.

Results depend on the accuracy and completeness of the
configured dependency model.

## Limitations

The initial engine rejects cyclic dependencies.

It does not automatically infer dependencies from
business records or verify backup freshness.

Future modules will connect the graph to evidence-backed
recovery verification and dataset availability.
