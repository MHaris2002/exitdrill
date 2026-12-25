# Business Disruption Simulation Engine

## Purpose

ExitDrill evaluates how hypothetical software, data,
resource and process failures affect critical business
operations.

## Methodology

1. Load a validated dependency graph.
2. Evaluate the baseline availability state.
3. Apply one or more hypothetical node failures.
4. Propagate availability through the dependency graph.
5. Compare baseline and disrupted states.
6. Identify direct and cascading operational impacts.
7. Summarise effects on critical business processes.

## Availability States

- Available
- Unavailable
- Unknown

Unknown availability must not be interpreted as
successful recovery.

## Supported Scenarios

- Single software provider failure
- Simultaneous software provider failures
- Alternative dependency failure
- Cascading process disruption
- Pre-existing dependency unavailability
- Uncertain baseline availability

## Safety and Limitations

Simulation is performed entirely on dependency models.

ExitDrill does not stop, disconnect or modify live
business systems.

A modelled available state does not independently
demonstrate that business operations can recover.

Recovery verification requires additional evidence
and operational validation.

## Engineering Properties

- Deterministic simulation results
- Explainable dependency propagation
- Explicit uncertainty handling
- Separate critical-process impact summaries
- No external API or paid service dependency
