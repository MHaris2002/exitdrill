import json

import pytest

from backend.app.ai_analysis import AIAnalysisError

from backend.app.ai_evidence import (
    build_simulation_evidence,
)


def make_node(
    node_id,
    kind,
    baseline="available",
    scenario="available",
    critical=False,
    forced_failure=False,
    requirements=None,
):

    return {
        "node_id": node_id,
        "label": "PRIVATE_COMPONENT_LABEL",
        "kind": kind,
        "critical": critical,
        "forced_failure": forced_failure,
        "baseline": {
            "status": baseline,
            "requirements": [],
        },
        "scenario": {
            "status": scenario,
            "requirements": requirements or [],
        },
    }


@pytest.fixture
def simulation():

    return {
        "nodes": [
            make_node(
                "crm",
                "system",
                scenario="unavailable",
                forced_failure=True,
            ),
            make_node(
                "backup",
                "dataset",
                baseline="unavailable",
                scenario="unavailable",
            ),
            make_node(
                "scheduler",
                "system",
            ),
            make_node(
                "dispatch",
                "process",
                scenario="unavailable",
                critical=True,
                requirements=[
                    {
                        "status": "unavailable",
                        "alternatives": [
                            ["crm", "unavailable"],
                            ["backup", "unavailable"],
                        ],
                    },
                    {
                        "status": "available",
                        "alternatives": [
                            ["scheduler", "available"],
                        ],
                    },
                ],
            ),
        ]
    }


@pytest.fixture
def decisions():

    return [
        {
            "node_id": "backup",
            "verification_status": "fail",
            "effective_state": "unavailable",
            "reason": "PRIVATE_RECOVERY_REASON",
        },
    ]


def test_extract_simulation_facts(
    simulation,
    decisions,
):

    bundle = build_simulation_evidence(
        simulation,
        decisions,
    )

    assert len(bundle.facts) == 9

    assert bundle.component_aliases["C1"] == "crm"

    assert bundle.component_aliases["C4"] == "dispatch"


def test_private_labels_not_exposed(
    simulation,
    decisions,
):

    bundle = build_simulation_evidence(
        simulation,
        decisions,
    )

    payload = json.dumps([
        fact.model_dump()
        for fact in bundle.facts
    ])

    assert "PRIVATE_COMPONENT_LABEL" not in payload

    assert "PRIVATE_RECOVERY_REASON" not in payload

    assert '"crm"' not in payload

    assert '"dispatch"' not in payload


def test_model_only_simulation(simulation):

    bundle = build_simulation_evidence(simulation)

    assert "model-only" in bundle.facts[0].statement


def test_evidence_linked_simulation(
    simulation,
    decisions,
):

    bundle = build_simulation_evidence(
        simulation,
        decisions,
    )

    assert "evidence-linked" in bundle.facts[0].statement

    assert any(
        "verification status: fail" in fact.statement
        for fact in bundle.facts
    )


def test_critical_process_summary(simulation):

    bundle = build_simulation_evidence(simulation)

    summary = bundle.facts[1].statement

    assert "1 modelled critical processes" in summary

    assert "0 are available" in summary

    assert "1 unavailable" in summary


def test_unknown_state_preserved():

    result = {
        "nodes": [
            make_node(
                "process",
                "process",
                baseline="unknown",
                scenario="unknown",
                critical=True,
            )
        ]
    }

    bundle = build_simulation_evidence(result)

    assert "1 unknown" in bundle.facts[1].statement

    assert "0 unavailable" in bundle.facts[1].statement


def test_duplicate_components_rejected(simulation):

    simulation["nodes"].append(
        simulation["nodes"][0]
    )

    with pytest.raises(AIAnalysisError):
        build_simulation_evidence(simulation)


def test_unrecognised_prerequisite(simulation):

    simulation["nodes"][3]["scenario"][
        "requirements"
    ][0]["alternatives"] = [
        ["missing-component", "available"]
    ]

    with pytest.raises(AIAnalysisError):
        build_simulation_evidence(simulation)


def test_invalid_availability_rejected(simulation):

    simulation["nodes"][0]["scenario"]["status"] = (
        "invalid"
    )

    with pytest.raises(AIAnalysisError):
        build_simulation_evidence(simulation)


def test_invalid_evidence_component(simulation):

    with pytest.raises(AIAnalysisError):

        build_simulation_evidence(
            simulation,
            [
                {
                    "node_id": "missing",
                    "verification_status": "pass",
                    "effective_state": "available",
                },
            ],
        )


def test_no_critical_processes():

    result = {
        "nodes": [
            make_node("system", "system")
        ]
    }

    bundle = build_simulation_evidence(result)

    assert "No critical processes" in (
        bundle.facts[1].statement
    )


def test_analysis_size_limit():

    result = {
        "nodes": [
            make_node(
                f"system-{index}",
                "system",
            )
            for index in range(40)
        ]
    }

    with pytest.raises(AIAnalysisError) as error:
        build_simulation_evidence(result)

    assert error.value.status_code == 422