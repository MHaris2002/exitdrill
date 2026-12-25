# System Architecture

## Architecture Approach

ExitDrill will use a modular monolith for the initial
release, with clearly separated domain components.

## Presentation Layer

React, TypeScript and Tailwind CSS.

Responsibilities:

- Business workspace management
- Data import interface
- Dependency graph visualisation
- Disruption scenario management
- Recovery assessment dashboard

## API Layer

Python and FastAPI.

Responsibilities:

- API request validation
- Workspace and dataset management
- Scenario execution
- Report generation
- Recovery workspace export

## Intelligence Engine

### Data Ingestion

Parse, validate, normalise and register source datasets
with provenance and snapshot timestamps.

### Dependency Engine

Represent business systems, datasets, services and tasks
using directed dependency graphs.

Evaluate mandatory and alternative dependencies.

### Simulation Engine

Simulate the unavailability of selected systems without
interrupting real software services.

Identify direct and cascading dependency impacts.

### Recovery Verification Engine

Evaluate essential recovery tasks against available
resources, independent snapshots and business rules.

Return passed, blocked or unknown outcomes with evidence.

### Recovery Workspace Generator

Export the minimum necessary demonstration records,
recovery procedures and a portable offline viewer.

## Persistence Layer

SQLite for the local MVP.

PostgreSQL may be introduced when multi-user deployment
and commercial requirements justify it.

## Data Flow

Business exports
  -> Validation and normalisation
  -> Dependency modelling
  -> Scenario evaluation
  -> Recovery verification
  -> Assessment report and offline workspace

## Planned API Groups

- /api/v1/workspaces
- /api/v1/datasets
- /api/v1/systems
- /api/v1/dependencies
- /api/v1/scenarios
- /api/v1/assessments
- /api/v1/recovery

## Design Principles

- Local-first data processing
- Deterministic and reproducible testing
- Explainable results
- Explicit handling of missing evidence
- Modular implementation
- No mandatory paid API dependencies
