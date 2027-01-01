from dataclasses import dataclass
from datetime import datetime

from backend.app.engine.dependency import (
    Availability,
    GroupEvaluation,
)

from backend.app.engine.simulation import (
    ImpactSummary,
    SimulationResult,
    StatusCounts,
    Transition,
)


@dataclass(frozen=True)
class NodeFinding:
    node_id: str
    label: str
    kind: str
    critical: bool
    baseline_status: Availability
    scenario_status: Availability
    transition: Transition
    impact_type: str
    non_available_requirements: tuple[GroupEvaluation, ...]


@dataclass(frozen=True)
class BusinessImpactReport:
    simulation_id: str
    graph_id: str
    name: str
    engine_version: str
    created_at: datetime

    executive_summary: str

    all_nodes: ImpactSummary
    critical_processes: ImpactSummary

    critical_availability_before_pct: float | None
    critical_availability_after_pct: float | None

    direct_failure_ids: tuple[str, ...]
    cascading_impact_ids: tuple[str, ...]

    nodes: tuple[NodeFinding, ...]
    recommendations: tuple[str, ...]
    assumption: str


def availability_percentage(
    counts: StatusCounts,
) -> float | None:

    if counts.total == 0:
        return None

    return round(
        counts.available / counts.total * 100,
        2,
    )


def build_impact_report(
    *,
    simulation_id: str,
    graph_id: str,
    name: str,
    engine_version: str,
    created_at: datetime,
    result: SimulationResult,
) -> BusinessImpactReport:

    findings = []
    recommendations = []
    cascading_ids = []

    for item in result.nodes:

        if item.forced_failure:
            impact_type = "direct_simulated_failure"

        elif item.transition != Transition.UNCHANGED:
            impact_type = "cascading_impact"
            cascading_ids.append(item.node_id)

        else:
            impact_type = "unchanged"

        affected_groups = tuple(
            group
            for group in item.scenario.requirements
            if group.status != Availability.AVAILABLE
        )

        findings.append(
            NodeFinding(
                node_id=item.node_id,
                label=item.label,
                kind=item.kind,
                critical=item.critical,
                baseline_status=item.baseline.status,
                scenario_status=item.scenario.status,
                transition=item.transition,
                impact_type=impact_type,
                non_available_requirements=affected_groups,
            )
        )

        if not item.critical:
            continue

        if item.baseline.status != Availability.AVAILABLE:
            recommendations.append(
                f"Establish a verified baseline for "
                f"{item.label} before drawing continuity "
                f"conclusions."
            )

        if item.scenario.status == Availability.AVAILABLE:
            continue

        if item.forced_failure:
            recommendations.append(
                f"Document and independently test a "
                f"recovery procedure for {item.label}."
            )

        for group in affected_groups:

            if group.status == Availability.UNAVAILABLE:
                recommendations.append(
                    f"Investigate and test an alternative "
                    f"dependency for {item.label}, "
                    f"requirement {group.group_id}."
                )

            else:
                recommendations.append(
                    f"Collect availability and recovery "
                    f"evidence for {item.label}, "
                    f"requirement {group.group_id}."
                )

        if not item.forced_failure and not affected_groups:
            recommendations.append(
                f"Verify the intrinsic availability and "
                f"recovery prerequisites of {item.label}."
            )

    critical = result.critical_processes

    if critical.baseline.total == 0:
        summary = (
            "No critical business processes were registered. "
            "Critical process availability cannot be calculated."
        )

        recommendations.append(
            "Register critical business processes before "
            "using the report for operational planning."
        )

    else:
        summary = (
            f"The simulation evaluated "
            f"{critical.baseline.total} critical processes. "
            f"{critical.baseline.available} were modelled "
            f"as available before the disruption and "
            f"{critical.scenario.available} afterwards. "
            f"{len(critical.available_to_unavailable)} "
            f"became unavailable from an available baseline. "
            f"{critical.scenario.unknown} have uncertain "
            f"scenario availability."
        )

    recommendations.append(
        "Independently verify recovery data and procedures "
        "before treating modelled availability as evidence "
        "of operational recovery."
    )

    return BusinessImpactReport(
        simulation_id=simulation_id,
        graph_id=graph_id,
        name=name,
        engine_version=engine_version,
        created_at=created_at,
        executive_summary=summary,
        all_nodes=result.all_nodes,
        critical_processes=critical,
        critical_availability_before_pct=(
            availability_percentage(critical.baseline)
        ),
        critical_availability_after_pct=(
            availability_percentage(critical.scenario)
        ),
        direct_failure_ids=result.failed_node_ids,
        cascading_impact_ids=tuple(cascading_ids),
        nodes=tuple(findings),
        recommendations=tuple(recommendations),
        assumption=result.assumption,
    )
