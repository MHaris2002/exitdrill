from dataclasses import dataclass
from enum import StrEnum
from collections.abc import Iterable, Mapping

from backend.app.engine.dependency import (
    Availability,
    DependencyError,
    DependencyModel,
    DependencyNode,
    RequirementGroup,
    NodeEvaluation,
)


class SimulationError(DependencyError):
    pass


class Transition(StrEnum):
    UNCHANGED = "unchanged"

    AVAILABLE_TO_UNAVAILABLE = (
        "available_to_unavailable"
    )

    AVAILABLE_TO_UNKNOWN = (
        "available_to_unknown"
    )

    UNKNOWN_TO_UNAVAILABLE = (
        "unknown_to_unavailable"
    )


@dataclass(frozen=True)
class StatusCounts:
    available: int
    unavailable: int
    unknown: int
    total: int


@dataclass(frozen=True)
class NodeImpact:
    node_id: str
    label: str
    kind: str
    critical: bool
    forced_failure: bool
    baseline: NodeEvaluation
    scenario: NodeEvaluation
    transition: Transition


@dataclass(frozen=True)
class ImpactSummary:
    baseline: StatusCounts
    scenario: StatusCounts

    available_to_unavailable: tuple[str, ...]
    available_to_unknown: tuple[str, ...]
    unknown_to_unavailable: tuple[str, ...]
    unchanged: tuple[str, ...]


@dataclass(frozen=True)
class SimulationResult:
    failed_node_ids: tuple[str, ...]
    nodes: tuple[NodeImpact, ...]
    all_nodes: ImpactSummary
    critical_processes: ImpactSummary
    assumption: str


def classify_transition(
    baseline: Availability,
    scenario: Availability,
) -> Transition:

    if baseline == scenario:
        return Transition.UNCHANGED

    transitions = {
        (
            Availability.AVAILABLE,
            Availability.UNAVAILABLE,
        ): Transition.AVAILABLE_TO_UNAVAILABLE,

        (
            Availability.AVAILABLE,
            Availability.UNKNOWN,
        ): Transition.AVAILABLE_TO_UNKNOWN,

        (
            Availability.UNKNOWN,
            Availability.UNAVAILABLE,
        ): Transition.UNKNOWN_TO_UNAVAILABLE,
    }

    result = transitions.get((baseline, scenario))

    if result is None:
        raise SimulationError(
            f"Unexpected transition: {baseline} -> {scenario}"
        )

    return result


def count_statuses(
    states: Iterable[Availability],
) -> StatusCounts:

    values = tuple(states)

    return StatusCounts(
        available=values.count(Availability.AVAILABLE),
        unavailable=values.count(Availability.UNAVAILABLE),
        unknown=values.count(Availability.UNKNOWN),
        total=len(values),
    )


def summarise_impacts(
    impacts: Iterable[NodeImpact],
) -> ImpactSummary:

    items = tuple(impacts)

    return ImpactSummary(
        baseline=count_statuses(
            item.baseline.status for item in items
        ),

        scenario=count_statuses(
            item.scenario.status for item in items
        ),

        available_to_unavailable=tuple(
            item.node_id for item in items
            if item.transition
            == Transition.AVAILABLE_TO_UNAVAILABLE
        ),

        available_to_unknown=tuple(
            item.node_id for item in items
            if item.transition
            == Transition.AVAILABLE_TO_UNKNOWN
        ),

        unknown_to_unavailable=tuple(
            item.node_id for item in items
            if item.transition
            == Transition.UNKNOWN_TO_UNAVAILABLE
        ),

        unchanged=tuple(
            item.node_id for item in items
            if item.transition == Transition.UNCHANGED
        ),
    )


def simulate_disruption(
    nodes: Iterable[DependencyNode],
    requirements: Iterable[RequirementGroup],
    failed_node_ids: Iterable[str],
    baseline_states: Mapping[
        str, Availability | str
    ] | None = None,
) -> SimulationResult:

    if isinstance(failed_node_ids, str):
        raise SimulationError(
            "Failed nodes must be a collection of IDs"
        )

    failures = tuple(failed_node_ids)

    if not failures:
        raise SimulationError(
            "At least one failed node must be specified"
        )

    if any(
        not isinstance(node_id, str) or not node_id.strip()
        for node_id in failures
    ):
        raise SimulationError(
            "Failed node IDs must be non-empty strings"
        )

    if len(set(failures)) != len(failures):
        raise SimulationError(
            "Duplicate failed node IDs are not allowed"
        )

    failures = tuple(sorted(failures))
    failed_set = set(failures)

    node_items = tuple(nodes)
    requirement_items = tuple(requirements)

    model = DependencyModel(
        node_items,
        requirement_items,
    )

    node_lookup = {
        node.id: node
        for node in node_items
    }

    states = dict(baseline_states or {})

    baseline = model.evaluate(
        intrinsic_states=states,
    )

    scenario = model.evaluate(
        intrinsic_states=states,
        failed_node_ids=failures,
    )

    impacts = tuple(
        NodeImpact(
            node_id=node_id,
            label=node_lookup[node_id].label,
            kind=node_lookup[node_id].kind,
            critical=node_lookup[node_id].critical,
            forced_failure=node_id in failed_set,
            baseline=baseline[node_id],
            scenario=scenario[node_id],
            transition=classify_transition(
                baseline[node_id].status,
                scenario[node_id].status,
            ),
        )
        for node_id in model.topological_order
    )

    critical_impacts = tuple(
        impact for impact in impacts
        if impact.critical
        and impact.kind == "process"
    )

    return SimulationResult(
        failed_node_ids=failures,
        nodes=impacts,

        all_nodes=summarise_impacts(impacts),

        critical_processes=summarise_impacts(
            critical_impacts
        ),

        assumption=(
            "Results represent hypothetical modelled "
            "availability based on supplied baseline states. "
            "Unspecified root availability remains unknown. "
            "No live systems are disrupted and recovery "
            "has not been independently verified."
        ),
    )
