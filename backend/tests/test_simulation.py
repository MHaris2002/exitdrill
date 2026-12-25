import pytest

from backend.app.engine.dependency import (
    Availability,
    DependencyError,
    DependencyNode,
    RequirementGroup,
)

from backend.app.engine.simulation import (
    SimulationError,
    Transition,
    simulate_disruption,
)


@pytest.fixture
def business_graph():
    nodes = [
        DependencyNode(
            id="crm",
            label="CRM System",
            kind="system",
        ),
        DependencyNode(
            id="backup",
            label="Customer Export",
            kind="dataset",
        ),
        DependencyNode(
            id="scheduler",
            label="Scheduling System",
            kind="system",
        ),
        DependencyNode(
            id="dispatch",
            label="Job Dispatch",
            kind="process",
            critical=True,
        ),
        DependencyNode(
            id="billing",
            label="Customer Billing",
            kind="process",
            critical=True,
        ),
    ]

    requirements = [
        RequirementGroup(
            dependent_id="dispatch",
            group_id="customer-data",
            prerequisite_ids=("crm", "backup"),
        ),
        RequirementGroup(
            dependent_id="dispatch",
            group_id="scheduling",
            prerequisite_ids=("scheduler",),
        ),
        RequirementGroup(
            dependent_id="billing",
            group_id="completed-jobs",
            prerequisite_ids=("dispatch",),
        ),
    ]

    return nodes, requirements


@pytest.fixture
def healthy_baseline():
    return {
        "crm": "available",
        "backup": "available",
        "scheduler": "available",
    }


def run_simulation(
    business_graph,
    failures,
    baseline=None,
):
    nodes, requirements = business_graph

    return simulate_disruption(
        nodes=nodes,
        requirements=requirements,
        failed_node_ids=failures,
        baseline_states=baseline,
    )


def test_mandatory_failure_cascades(
    business_graph,
    healthy_baseline,
):
    result = run_simulation(
        business_graph,
        ["scheduler"],
        healthy_baseline,
    )

    assert result.critical_processes.baseline.available == 2
    assert result.critical_processes.scenario.unavailable == 2

    assert set(
        result.critical_processes.available_to_unavailable
    ) == {"dispatch", "billing"}


def test_alternative_dependency_survives(
    business_graph,
    healthy_baseline,
):
    result = run_simulation(
        business_graph,
        ["crm"],
        healthy_baseline,
    )

    assert result.critical_processes.scenario.available == 2

    assert (
        result.critical_processes.available_to_unavailable
        == ()
    )


def test_simultaneous_failures(
    business_graph,
    healthy_baseline,
):
    result = run_simulation(
        business_graph,
        ["crm", "backup"],
        healthy_baseline,
    )

    assert result.critical_processes.scenario.unavailable == 2

    assert set(result.failed_node_ids) == {
        "crm",
        "backup",
    }


def test_unknown_alternative(
    business_graph,
    healthy_baseline,
):
    healthy_baseline["backup"] = "unknown"

    result = run_simulation(
        business_graph,
        ["crm"],
        healthy_baseline,
    )

    assert result.critical_processes.scenario.unknown == 2

    assert set(
        result.critical_processes.available_to_unknown
    ) == {"dispatch", "billing"}


def test_missing_baseline_remains_unknown(
    business_graph,
):
    result = run_simulation(
        business_graph,
        ["scheduler"],
    )

    assert result.critical_processes.baseline.unknown == 2

    assert result.critical_processes.scenario.unavailable == 2

    assert set(
        result.critical_processes.unknown_to_unavailable
    ) == {"dispatch", "billing"}


def test_preexisting_unavailability(
    business_graph,
    healthy_baseline,
):
    healthy_baseline["scheduler"] = "unavailable"

    result = run_simulation(
        business_graph,
        ["crm"],
        healthy_baseline,
    )

    assert result.critical_processes.baseline.unavailable == 2

    assert result.critical_processes.scenario.unavailable == 2

    assert (
        result.critical_processes.available_to_unavailable
        == ()
    )

    assert set(
        result.critical_processes.unchanged
    ) == {"dispatch", "billing"}


def test_direct_critical_process_failure(
    business_graph,
    healthy_baseline,
):
    result = run_simulation(
        business_graph,
        ["dispatch"],
        healthy_baseline,
    )

    impacts = {
        item.node_id: item
        for item in result.nodes
    }

    assert impacts["dispatch"].forced_failure is True
    assert impacts["billing"].forced_failure is False

    assert (
        impacts["billing"].scenario.status
        == Availability.UNAVAILABLE
    )

    assert (
        impacts["billing"].transition
        == Transition.AVAILABLE_TO_UNAVAILABLE
    )


def test_empty_failure_list(
    business_graph,
):
    with pytest.raises(SimulationError):
        run_simulation(
            business_graph,
            [],
        )


def test_duplicate_failure_ids(
    business_graph,
):
    with pytest.raises(SimulationError):
        run_simulation(
            business_graph,
            ["crm", "crm"],
        )


def test_unknown_failed_node(
    business_graph,
):
    with pytest.raises(DependencyError):
        run_simulation(
            business_graph,
            ["nonexistent"],
        )


def test_invalid_baseline_state(
    business_graph,
):
    with pytest.raises(DependencyError):
        run_simulation(
            business_graph,
            ["crm"],
            {"crm": "invalid"},
        )


def test_deterministic_simulation(
    business_graph,
    healthy_baseline,
):
    first = run_simulation(
        business_graph,
        ["crm", "backup"],
        healthy_baseline,
    )

    second = run_simulation(
        business_graph,
        ["backup", "crm"],
        healthy_baseline,
    )

    assert first == second
