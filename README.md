
<div align="center">

# 🛡️ ExitDrill

### Evidence-Linked Business Operational Resilience Platform

**Map dependencies. Simulate disruption. Verify recovery. Understand business impact.**

![Version](https://img.shields.io/badge/Version-v0.1.0-176B60?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-MVP-2563EB?style=for-the-badge)
![Tests](https://img.shields.io/badge/Tests-282%20Passing-16A34A?style=for-the-badge)

![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?style=flat-square&logo=react)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-Local%20AI-black?style=flat-square)
![Qwen3](https://img.shields.io/badge/Qwen3-8B-7C3AED?style=flat-square)

[Overview](#-overview) ·
[Features](#-core-capabilities) ·
[Architecture](#-system-architecture) ·
[Demo](#-application-showcase) ·
[Installation](#-getting-started) ·
[Testing](#-testing)

</div>

---

## 🎯 Overview

ExitDrill is a full-stack operational resilience platform designed to
help organisations understand how business processes may be affected
when critical systems, resources or supporting datasets become unavailable.

The platform combines deterministic dependency analysis, disruption
simulation, recovery data verification and locally hosted AI-assisted
analysis within a unified business resilience workspace.

Rather than simply assuming that a backup is available, ExitDrill
can incorporate recorded recovery verification results into its
disruption simulations.

![ExitDrill Operational Resilience Dashboard](docs/images/overview.png)

---

## 💡 The Problem

Organisations frequently depend on interconnected systems, third-party
services and business-critical datasets.

A backup may exist, but its existence alone does not establish
that the data satisfies recovery requirements.

ExitDrill explores three fundamental questions:

- Which business processes depend on a disrupted component?
- Does the available recovery data satisfy configured recovery policies?
- How does recovery evidence change modelled business availability?

---

## 🚀 Core Capabilities

| Capability | Description |
|---|---|
| 🕸️ Dependency mapping | Interactive graphs of systems, datasets, processes and resources |
| ⚠️ Disruption simulation | Model component failures and cascading business impacts |
| 🔍 Structural analysis | Identify single points of failure and critical dependencies |
| 🛡️ Recovery verification | Evaluate datasets against configurable recovery policies |
| 📊 Evidence-linked analysis | Incorporate recorded verification outcomes into simulations |
| 🤖 Local AI analyst | Generate structured explanations and recommendations |
| 📄 Impact reporting | Download business disruption assessment reports |
| 📦 Offline recovery | Export selected recovery datasets and historical evidence |
| 🔐 Access control | Workspace isolation, authentication and role-based permissions |
| 📝 Audit activity | Record supported security and workspace operations |

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    UI["React + TypeScript Frontend"]
    API["FastAPI REST API"]
    AUTH["Authentication, RBAC & Audit Logging"]

    UI --> API
    API --> AUTH

    AUTH --> INGEST["Dataset Ingestion"]
    AUTH --> GRAPH["Dependency Graph Engine"]
    AUTH --> SIM["Disruption Simulation Engine"]
    AUTH --> VERIFY["Recovery Verification Engine"]
    AUTH --> REPORT["Reporting & Recovery Packages"]
    AUTH --> EVIDENCE["AI Evidence Extraction"]

    INGEST --> DB[("SQLite / SQLAlchemy")]
    GRAPH --> DB
    SIM --> DB
    VERIFY --> DB

    GRAPH --> SIM
    VERIFY --> SIM

    DB --> EVIDENCE
    EVIDENCE --> OLLAMA["Ollama Local Runtime"]
    OLLAMA --> LLM["Qwen3 8B"]
    LLM --> VALIDATE["Pydantic Output Validation"]
    VALIDATE --> API

    classDef interface fill:#176b60,stroke:#11564e,color:#ffffff
    classDef engine fill:#dceaf5,stroke:#7296b8,color:#16364f
    classDef ai fill:#eee6fa,stroke:#9872c7,color:#4b2777

    class UI,API,AUTH interface
    class INGEST,GRAPH,SIM,VERIFY,REPORT,DB engine
    class EVIDENCE,OLLAMA,LLM,VALIDATE ai
```

The deterministic simulation and verification engines remain the
source of truth. The language model provides advisory explanations
after the underlying results have been calculated.

---

## 🖥️ Application Showcase

### 1. Interactive Dependency Mapping

Model relationships between business-critical systems and processes,
identify prerequisite groups and inspect single points of failure.

![Interactive Business Dependency Map](docs/images/dependency-map.png)

### 2. Evidence-Linked Disruption Analysis

Compare declared availability assumptions with recorded recovery
verification evidence.

![Disruption Drill Comparison](docs/images/drill-comparison.png)

### 3. Recovery Verification

Configure recovery requirements, execute dataset verification and
inspect affected records without modifying historical results.

![Recovery Verification Results](docs/images/recovery-verification.png)

### 4. Local AI Resilience Analyst

Generate structured findings and prioritised recommendations using
Qwen3 8B, with clickable evidence references.

![AI Resilience Analyst](docs/images/ai-analysis.png)

---

## 📊 Demonstration Case Study

### CRM System Outage

A synthetic field services business depends on a CRM system,
customer data backup and scheduling system to operate its
critical Job Dispatch process.

Two disruption drills demonstrate the importance of recovery
evidence.

| Scenario | Customer backup | Critical process availability |
|---|---|---:|
| Model-only simulation | Assumed available | 100% |
| Evidence-linked simulation | Failed recovery verification | 0% |

In the evidence-linked scenario, the customer backup fails a
mandatory data quality check. When the CRM system is simulated
as unavailable, the critical Job Dispatch process loses its
alternative customer data dependency.

This demonstrates how evidence-linked simulations can expose
weaknesses that assumption-based modelling may overlook.

These percentages describe modelled availability in a synthetic
scenario, not measured production uptime.

---

## 🧠 AI Resilience Analysis

ExitDrill integrates an optional local language model through Ollama.

```mermaid
flowchart LR
    SIM["Saved Simulation"]
    FACTS["Structured Evidence Facts"]
    MODEL["Qwen3 8B"]
    SCHEMA["Schema & Reference Validation"]
    UI["AI Analysis Interface"]

    SIM --> FACTS --> MODEL --> SCHEMA --> UI
```

### AI capabilities

- Executive summaries based on saved disruption evidence.
- Evidence-linked findings.
- Prioritised recommendations.
- Structured JSON generation.
- Pydantic response validation.
- Anonymous component identifiers.
- Permission-controlled inference.

Raw customer records are not included in the model prompt.

No OpenAI or Anthropic API key is required. AI inference runs
through the local Ollama service.

AI outputs are advisory and may contain semantic inaccuracies.
They do not modify deterministic simulation outcomes.

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| 🐍 Backend | Python 3.13, FastAPI, Uvicorn |
| ⚛️ Frontend | React, TypeScript, Vite |
| 🗄️ Database | SQLite, SQLAlchemy |
| 🕸️ Graph analytics | NetworkX |
| 📐 Visualisation | React Flow |
| 📁 Data ingestion | CSV, JSON, OpenPyXL |
| 🤖 Local AI | Ollama, Qwen3 8B |
| ✅ Data validation | Pydantic |
| 🔐 Security | Argon2id, server-side sessions, RBAC |
| 🧪 Testing | Pytest, ESLint, TypeScript |
| 🔧 Version control | Git, GitHub |

---

## 🔐 Security and Access Control

ExitDrill implements backend-enforced workspace authorization.

| Capability | Owner | Administrator | Analyst | Viewer |
|---|:---:|:---:|:---:|:---:|
| View workspace and simulation metadata | ✅ | ✅ | ✅ | ✅ |
| Inspect dataset records | ✅ | ✅ | ✅ | ❌ |
| Modify resilience configuration | ✅ | ✅ | ❌ | ❌ |
| Execute disruption drills | ✅ | ✅ | ✅ | ❌ |
| Generate AI analysis | ✅ | ✅ | ❌ | ❌ |
| Download impact reports | ✅ | ✅ | ✅ | ❌ |
| Export recovery packages | ✅ | ✅ | ❌ | ❌ |
| Inspect workspace audit activity | ✅ | ✅ | ❌ | ❌ |
| Manage workspace members | ✅ | ❌ | ❌ | ❌ |

Additional security controls include:

- Argon2id password hashing.
- Hashed server-side session tokens.
- Workspace membership isolation.
- Trusted-origin request validation.
- Login rate limiting.
- Security response headers.
- Workspace and account security event logging.

---

## 📂 Project Structure

```text
exitdrill/
├── backend/
│   ├── app/
│   │   ├── engine/
│   │   ├── ai_analysis.py
│   │   ├── ai_evidence.py
│   │   ├── ai_api.py
│   │   ├── authorization.py
│   │   ├── permissions.py
│   │   └── main.py
│   └── tests/
├── frontend/
│   ├── src/
│   │   ├── access/
│   │   ├── auth/
│   │   ├── components/
│   │   ├── domain/
│   │   ├── pages/
│   │   └── api.ts
│   └── package.json
├── docs/
│   └── images/
├── pyproject.toml
└── README.md
```

Selected directories and modules are shown for brevity.

---

## ⚙️ Getting Started

### Prerequisites

- Python 3.13
- Git
- Node.js and npm compatible with the locked frontend dependencies
- Ollama (optional, for AI analysis)

### 1. Clone the repository

```bash
git clone https://github.com/MHaris2002/exitdrill.git
cd exitdrill
```

Repository access is required while the project is private.

### 2. Set up the Python environment

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

### 3. Configure local development

```bash
export EXITDRILL_AUTH_ORIGIN="http://127.0.0.1:5173"
export EXITDRILL_ALLOW_INSECURE_LOCAL_AUTH=1
```

The insecure authentication option is intended exclusively for
local HTTP development.

The default database is stored in `data/exitdrill.db`.

An alternative SQLAlchemy database URL can be configured using
`EXITDRILL_DATABASE_URL`.

### 4. Optional: Configure local AI

Install Ollama, start its local service and download Qwen3:

```bash
ollama pull qwen3:8b
ollama list
```

Enable AI analysis before starting the backend:

```bash
export EXITDRILL_AI_ENABLED=1
```

Without this option, the core resilience functionality remains
available.

### 5. Start the backend

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 6. Create a local user account

In a separate terminal, activate the virtual environment and use:

```bash
python -m backend.app.manage_users --email demo@example.com --name "Demo User"
```

Choose a password when prompted.

Use the same database configuration for the backend and account
management utility.

### 7. Start the frontend

```bash
cd frontend
npm ci
npm run dev
```

| Service | Local address |
|---|---|
| Frontend | `http://127.0.0.1:5173` |
| Backend API | `http://127.0.0.1:8000` |
| API documentation | `http://127.0.0.1:8000/docs` |
| Ollama | `http://127.0.0.1:11434` |

Use `127.0.0.1` consistently for local development.

---

## 🧪 Testing

![Backend Tests](https://img.shields.io/badge/Backend%20Tests-282%20Passed-success?style=for-the-badge)
![Lint](https://img.shields.io/badge/ESLint-Passed-success?style=for-the-badge)
![Build](https://img.shields.io/badge/Production%20Build-Passed-success?style=for-the-badge)

During v0.1.0 release preparation:

- All 282 automated backend tests passed.
- Frontend ESLint checks passed.
- TypeScript compilation and Vite production build completed.
- Real local Qwen3 inference was successfully tested.

### Backend tests

```bash
python -m pytest -q
```

### Frontend validation

```bash
cd frontend
npm run lint
npm run build
```

The automated AI tests use mocked model responses for reproducibility.

---

## ⚠️ Limitations

ExitDrill v0.1.0 is a functional local-development MVP.

- Simulations do not disrupt live systems.
- Recovery verification does not establish complete operational readiness.
- AI recommendations require human review.
- Valid evidence references do not guarantee correct model interpretation.
- Offline recovery packages are not encrypted by the application.
- Public production deployment requires additional security and infrastructure hardening.

Use synthetic data for development and demonstration.

---

## 👤 Author

**Muhammad Haris**

[![GitHub](https://img.shields.io/badge/GitHub-MHaris2002-181717?style=for-the-badge&logo=github)](https://github.com/MHaris2002)

---

<div align="center">

**ExitDrill — Model disruption. Evaluate recovery evidence. Inform resilience decisions.**

</div>
