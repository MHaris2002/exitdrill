# ExitDrill

Vendor-independent operational resilience and recovery
verification platform for businesses.

## Vision

Keep businesses running even when their software stops.

ExitDrill evaluates whether essential business operations can
continue during digital system disruptions by mapping
dependencies, simulating failures, verifying recovery
capabilities and generating portable recovery workspaces.

## Core Capabilities

- Business data ingestion and validation
- Dependency graph modelling
- Digital disruption simulation
- Automated recovery verification
- Evidence-based resilience assessments
- Portable offline recovery workspaces

## Technology Stack

- Python 3.13
- FastAPI
- React and TypeScript
- SQLite
- NetworkX
- Polars
- Pytest

## Project Status

Under active development.

Current milestone: v0.1.0 - Minimum Viable Product.

## Documentation

- [Product Requirements](docs/PRD.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Development Roadmap](docs/ROADMAP.md)
- [Security and Privacy](docs/SECURITY.md)

## Author

Muhammad Haris, MBCS

## Licence

All rights reserved pending a formal licensing decision.

## Local Development

### Installation

    python3.13 -m venv .venv
    source .venv/bin/activate
    python -m pip install -e ".[dev]"

### Run the Backend

    python -m uvicorn backend.app.main:app --reload

API documentation: http://127.0.0.1:8000/docs

### Run Tests

    python -m pytest -v

The backend uses a local SQLite database that is
automatically initialised on application startup.

