# ExitDrill

An evidence-linked operational resilience platform for modelling
business dependencies, simulating disruption, verifying recovery
datasets and generating AI-assisted resilience recommendations.

## Overview

ExitDrill helps organisations explore whether critical business
processes can remain available when systems or supporting
dependencies become unavailable.

Unlike a conventional dependency map, ExitDrill combines
deterministic disruption simulations with recorded recovery
verification results.

An optional locally hosted language model provides explanatory
analysis and recommendations without requiring a paid external
AI API.

## Core Features

### Business Dependency Mapping

- Interactive dependency graphs
- Systems, datasets, resources and business processes
- Alternative prerequisite groups
- Critical process identification
- Single point of failure analysis
- Dependency graph revisions

### Disruption Simulation

- Model-only disruption scenarios
- Evidence-linked disruption scenarios
- Cascading dependency impact analysis
- Baseline and scenario availability comparison
- Available, unavailable and unknown states
- Historical drill comparisons

### Recovery Verification

- CSV, JSON and XLSX dataset ingestion
- Required column validation
- Mandatory value verification
- Unique identifier validation
- Minimum record count checks
- Relationship validation
- Snapshot freshness requirements
- Recovery evidence history and record inspection

### AI Resilience Analyst

- Local inference using Ollama and Qwen3 8B
- Structured executive summaries
- Evidence-linked findings
- Prioritised recommendations
- Validated JSON responses using Pydantic
- Anonymous component references
- Explicit user confirmation before inference
- Optional AI functionality
- Permission-controlled generation

The LLM does not determine simulation outcomes or modify
recovery verification results.

### Reporting and Offline Recovery

- Business impact reports
- Downloadable HTML reports
- Portable offline recovery packages
- Selected dataset exports
- Integrity manifests
- Historical simulation documentation

### Authentication and Security

- Argon2id password hashing
- Server-side session management
- Hashed session tokens
- Workspace membership isolation
- Role-based access control
- Trusted-origin validation
- Login rate limiting
- Audit logging
- Account security activity
- Security response headers

## Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI |
| Frontend | React, TypeScript, Vite |
| Database | SQLite, SQLAlchemy |
| Graph analysis | NetworkX |
| Graph visualisation | React Flow |
| Data processing | OpenPyXL, Python |
| AI inference | Ollama, Qwen3 8B |
| Validation | Pydantic |
| Backend testing | Pytest |
| Frontend quality checks | TypeScript, ESLint |
| Version control | Git, GitHub |

## System Architecture

```mermaid
flowchart TD
    UI[React and TypeScript Frontend]
    API[FastAPI REST API]
    AUTH[Authentication and Workspace Authorization]
    DATA[Dataset Ingestion]
    GRAPH[Dependency Graph Engine]
    SIM[Disruption Simulation]
    VERIFY[Recovery Verification]
    REPORT[Reports and Recovery Packages]
    FACTS[Evidence Extraction]
    AI[Local Qwen3 via Ollama]
    DB[(SQLite Database)]

    UI --> API
    API --> AUTH
    AUTH --> DATA
    AUTH --> GRAPH
    AUTH --> SIM
    AUTH --> VERIFY
    AUTH --> REPORT
    AUTH --> FACTS

    DATA --> DB
    GRAPH --> DB
    VERIFY --> DB
    SIM --> DB

    GRAPH --> SIM
    VERIFY --> SIM

    DB --> FACTS
    FACTS --> AI
    AI --> API
```

## Resilience Analysis Methodology

ExitDrill represents dependencies through a directed dependency
graph.

A requirement group may contain alternative prerequisites.
At least one available alternative is needed to satisfy such
a group, while all attached requirement groups must be satisfied
for a dependent component to be modelled as available.

The deterministic simulation engine evaluates availability
under declared disruption scenarios.

Evidence-linked simulations incorporate recorded recovery
verification outcomes when determining modelled dataset
availability.

AI-generated explanations are produced after simulation
and evidence extraction.

## Getting Started

### Prerequisites

- Python 3.13
- Git
- Node.js and npm compatible with the frontend's locked
  dependencies
- Ollama, if local AI inference is required

### Backend Setup

```bash
git clone https://github.com/MHaris2002/exitdrill.git
cd exitdrill

python3.13 -m venv .venv
source .venv/bin/activate

python -m pip install -e ".[dev]"
```

Access to the repository is required if it is private.

### Local Development Configuration

```bash
export EXITDRILL_AUTH_ORIGIN="http://127.0.0.1:5173"
export EXITDRILL_ALLOW_INSECURE_LOCAL_AUTH=1
```

The insecure local authentication option is intended only
for local development over HTTP.

### User Account Setup

Use the local account management utility:

```bash
python -m backend.app.manage_users --help
```

Create a local demonstration account using the utility's
account creation command.

Passwords must not be committed to the repository or
shared through command logs.

### Start the Backend

```bash
python -m uvicorn backend.app.main:app \
  --host 127.0.0.1 \
  --port 8000 \
  --reload
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### Start the Frontend

In a separate terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open:

```text
http://127.0.0.1:5173
```

## Optional Local AI Setup

Install Ollama and download the model:

```bash
ollama pull qwen3:8b
```

Ensure that the Ollama service is running.

Verify model availability:

```bash
ollama list
```

Enable AI analysis before starting the backend:

```bash
export EXITDRILL_AI_ENABLED=1
```

ExitDrill communicates with the local Ollama service through
its loopback HTTP API.

No OpenAI or Anthropic API key is required.

The core simulation and recovery verification functionality
does not depend on an active language model.

## Example Workflow

1. Create a workspace.
2. Import synthetic business datasets.
3. Construct a business dependency graph.
4. Identify critical business processes.
5. Configure a recovery verification policy.
6. Execute recovery verification.
7. Run a model-only or evidence-linked disruption drill.
8. Inspect the cascading impact on critical processes.
9. Optionally generate local AI analysis.
10. Download an impact report or offline recovery package.

## Testing

Run the backend regression suite:

```bash
python -m pytest -v
```

Run frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

The backend test suite covers API behaviour, data ingestion,
dependency analysis, simulation logic, recovery verification,
authentication, authorization, audit logging and AI response
validation.

Automated AI tests use mocked model responses for
repeatability.

## Design Principles

- Deterministic computation remains the source of truth.
- Unknown availability is not treated as available.
- Recovery evidence is distinguished from declared assumptions.
- Historical verification does not establish live recovery.
- Raw customer records are not included in AI analysis prompts.
- AI recommendations require human review.
- Workspace access is enforced by the backend.

## Limitations

ExitDrill v0.1.0 is a local-development MVP and is not
presented as a production-certified resilience platform.

- Simulations do not disrupt live systems.
- Dataset verification cannot independently establish
  complete operational readiness or evidence provenance.
- AI-generated statements may contain semantic inaccuracies,
  even when their evidence references are valid.
- AI analysis is limited to supported simulation structures
  and a bounded number of extracted evidence facts.
- Recovery packages are not encrypted by the application.
- Local development authentication must not be exposed
  publicly.
- Production deployment would require additional security,
  operational validation and infrastructure hardening.

Use synthetic demonstration data during development.

## Project Status

Version: 0.1.0

Functional MVP for operational resilience modelling,
evidence-linked disruption analysis and local AI-assisted
decision support.

## Author

Muhammad Haris

MSc Artificial Intelligence Technology