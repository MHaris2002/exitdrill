# Product Requirements Document

## 1. Product Overview

ExitDrill is an operational resilience testing platform
designed to help businesses identify vulnerabilities in
their digital operations and verify their ability to
continue essential services during disruptions.

## 2. Problem Statement

Businesses depend on multiple digital systems for customer
management, accounting, communication and operations.

Traditional backups do not necessarily establish whether
critical business activities can continue during an outage.

## 3. Target Customers

- Small and medium-sized businesses
- Operations managers
- Business owners
- IT service providers
- Managed service providers

## 4. Product Objectives

- Identify critical operational dependencies.
- Simulate digital system unavailability.
- Detect missing recovery resources and records.
- Verify essential operational tasks.
- Reduce reliance on individual software platforms.
- Produce actionable, evidence-backed recovery assessments.

## 5. Functional Requirements

FR-01: Import structured business datasets.

FR-02: Validate and standardise imported records.

FR-03: Define business systems, services and dependencies.

FR-04: Construct interactive dependency graphs.

FR-05: Create and execute simulated disruption scenarios.

FR-06: Evaluate recovery requirements and available data.

FR-07: Classify recovery tests as passed, blocked or unknown.

FR-08: Generate evidence-backed recovery reports.

FR-09: Generate a portable, read-only recovery workspace.

FR-10: Retain historical assessment results locally.

## 6. MVP Scope

Version 0.1.0 will support:

- Single-workspace deployment
- CSV ingestion, followed by Excel and JSON support
- Synthetic business demonstration datasets
- Configurable dependency mapping
- Software outage simulation
- Deterministic recovery tests
- Recovery assessment dashboard
- Independent offline workspace generation

## 7. Acceptance Criteria

- Valid input records can be imported successfully.
- Invalid records produce clear validation errors.
- Disruption scenarios identify affected dependencies.
- Missing information is classified as unknown.
- Valid independent snapshots remain available during
  simulated source-system outages.
- Every recovery test provides supporting evidence.
- The demonstration workspace opens without an internet
  connection.

## 8. Out of Scope for v0.1.0

- Real disruption of external systems
- Live enterprise software integrations
- Automated production recovery
- Multi-tenant commercial hosting
- Regulatory compliance certification

The MVP is a testing and assessment product, not a
replacement for backup or disaster recovery services.

## 9. Commercial Validation

Pilot demonstrations will evaluate usefulness, usability,
assessment accuracy and willingness to pay before broader
commercial development.
