import pytest

from backend.app.engine.dependency import (
    Availability,
    DependencyError,
    DependencyModel,
    DependencyNode,
    RequirementGroup,
)


def make_node(node_id, kind="system", critical=False):
    return DependencyNode(
        id=node_id,
        label=node_id,
        kind=kind,
        critical=critical,
    )


def make_fallback_model():
    return DependencyModel(
        nodes=[
            make_node("crm"),
            make_node("backup", "dataset"),
            make_node("payments"),
            make_node("service", "process", True),
        ],
        requirements=[
            RequirementGroup(
                "service",
                "customer_access",
                ("crm", "backup"),
            ),
            RequirementGroup(
                "service",
                "payment_access",
                ("payments",),
            ),
        ],
    )


def test_mandatory_chain():
    model = DependencyModel(
        nodes=[
            make_node("crm"),
            make_node("customers", "dataset"),
            make_node("service", "process", True),
        ],
        requirements=[
            RequirementGroup(
                "customers", "source", ("crm",)
            ),
            RequirementGroup(
                "service", "records", ("customers",)
            ),
        ],
    )

    result = model.evaluate(
        {"crm": "available"},
        failed_node_ids=["crm"],
    )

    assert (
        result["customers"].status
        == Availability.UNAVAILABLE
    )
    assert (
        result["service"].status
        == Availability.UNAVAILABLE
    )


def test_alternative_fallback():
    model = make_fallback_model()

    result = model.evaluate({
        "crm": "unavailable",
        "backup": "available",
        "payments": "available",
    })

    assert (
        result["service"].status
        == Availability.AVAILABLE
    )


def test_both_alternatives_fail():
    model = make_fallback_model()

    result = model.evaluate({
        "crm": "unavailable",
        "backup": "unavailable",
        "payments": "available",
    })

    assert (
        result["service"].status
        == Availability.UNAVAILABLE
    )


def test_groups_are_mandatory():
    model = make_fallback_model()

    result = model.evaluate({
        "crm": "available",
        "backup": "available",
        "payments": "unavailable",
    })

    assert (
        result["service"].status
        == Availability.UNAVAILABLE
    )


def test_unknown_root():
    model = make_fallback_model()
    result = model.evaluate()

    assert (
        result["crm"].status
        == Availability.UNKNOWN
    )


def test_unknown_fallback():
    model = make_fallback_model()

    result = model.evaluate({
        "crm": "unavailable",
        "payments": "available",
    })

    assert (
        result["service"].status
        == Availability.UNKNOWN
    )


def test_direct_unknown():
    model = make_fallback_model()

    result = model.evaluate({
        "crm": "available",
        "backup": "available",
        "payments": "available",
        "service": "unknown",
    })

    assert (
        result["service"].status
        == Availability.UNKNOWN
    )


def test_unknown_prerequisite():
    with pytest.raises(DependencyError):
        DependencyModel(
            [make_node("crm")],
            [
                RequirementGroup(
                    "crm", "access", ("missing",)
                )
            ],
        )


def test_duplicate_group():
    group = RequirementGroup(
        "service", "access", ("crm",)
    )

    with pytest.raises(DependencyError):
        DependencyModel(
            [
                make_node("crm"),
                make_node("service", "process"),
            ],
            [group, group],
        )


def test_cycle_rejected():
    with pytest.raises(DependencyError):
        DependencyModel(
            [make_node("a"), make_node("b")],
            [
                RequirementGroup("a", "x", ("b",)),
                RequirementGroup("b", "y", ("a",)),
            ],
        )


def test_self_dependency():
    with pytest.raises(DependencyError):
        DependencyModel(
            [make_node("crm")],
            [
                RequirementGroup(
                    "crm", "access", ("crm",)
                )
            ],
        )


def test_single_points_of_failure():
    model = make_fallback_model()

    impacts = (
        model.structural_single_points_of_failure()
    )

    assert len(impacts) == 1
    assert impacts[0].failed_node_id == "payments"
    assert (
        impacts[0].affected_critical_processes
        == ("service",)
    )


def test_deterministic_topological_order():
    model = DependencyModel(
        [
            make_node("b"),
            make_node("a"),
            make_node("c", "process"),
        ],
        [
            RequirementGroup("c", "x", ("a", "b")),
        ],
    )

    assert model.topological_order == ("a", "b", "c")


def test_duplicate_node():
    with pytest.raises(DependencyError):
        DependencyModel(
            [make_node("crm"), make_node("crm")],
            [],
        )


def test_unknown_failed_node():
    model = make_fallback_model()

    with pytest.raises(DependencyError):
        model.evaluate(
            failed_node_ids=["missing"]
        )


def test_invalid_availability_state():
    model = make_fallback_model()

    with pytest.raises(DependencyError):
        model.evaluate({"crm": "invalid"})


def test_empty_requirement_group():
    with pytest.raises(DependencyError):
        DependencyModel(
            [make_node("crm")],
            [
                RequirementGroup(
                    "crm", "access", ()
                )
            ],
        )
