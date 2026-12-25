from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

import networkx as nx


MAX_NODES = 1000
MAX_REQUIREMENTS = 10000

NodeKind = Literal[
    "system",
    "dataset",
    "process",
    "resource",
]


class DependencyError(ValueError):
    """Raised when a dependency model is invalid."""


class Availability(StrEnum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class DependencyNode:
    id: str
    label: str
    kind: NodeKind
    critical: bool = False


@dataclass(frozen=True)
class RequirementGroup:
    dependent_id: str
    group_id: str
    prerequisite_ids: tuple[str, ...]


@dataclass(frozen=True)
class GroupEvaluation:
    group_id: str
    status: Availability
    alternatives: tuple[
        tuple[str, Availability], ...
    ]


@dataclass(frozen=True)
class NodeEvaluation:
    node_id: str
    status: Availability
    intrinsic_state: Availability
    requirements: tuple[GroupEvaluation, ...]


@dataclass(frozen=True)
class FailureImpact:
    failed_node_id: str
    affected_nodes: tuple[str, ...]
    affected_critical_processes: tuple[str, ...]


def evaluate_and(
    states: Iterable[Availability],
) -> Availability:
    states = tuple(states)

    if Availability.UNAVAILABLE in states:
        return Availability.UNAVAILABLE

    if Availability.UNKNOWN in states:
        return Availability.UNKNOWN

    return Availability.AVAILABLE


def evaluate_or(
    states: Iterable[Availability],
) -> Availability:
    states = tuple(states)

    if Availability.AVAILABLE in states:
        return Availability.AVAILABLE

    if Availability.UNKNOWN in states:
        return Availability.UNKNOWN

    return Availability.UNAVAILABLE


class DependencyModel:

    def __init__(
        self,
        nodes: Iterable[DependencyNode],
        requirements: Iterable[RequirementGroup],
    ):
        nodes = tuple(nodes)
        requirements = tuple(requirements)

        if not nodes:
            raise DependencyError(
                "At least one node is required."
            )

        if len(nodes) > MAX_NODES:
            raise DependencyError(
                "Maximum node limit exceeded."
            )

        if sum(
            len(group.prerequisite_ids)
            for group in requirements
        ) > MAX_REQUIREMENTS:
            raise DependencyError(
                "Maximum dependency limit exceeded."
            )

        self._nodes = {}
        self._graph = nx.DiGraph()
        self._requirements = {}

        allowed_kinds = {
            "system",
            "dataset",
            "process",
            "resource",
        }

        for node in nodes:
            if (
                not node.id
                or node.id != node.id.strip()
                or len(node.id) > 128
                or not node.label.strip()
            ):
                raise DependencyError(
                    "Invalid node identifier or label."
                )

            if node.id in self._nodes:
                raise DependencyError(
                    f"Duplicate node: {node.id}"
                )

            if node.kind not in allowed_kinds:
                raise DependencyError(
                    f"Invalid node kind: {node.kind}"
                )

            if node.critical and node.kind != "process":
                raise DependencyError(
                    "Only process nodes can be marked critical."
                )

            self._nodes[node.id] = node

            self._graph.add_node(
                node.id,
                label=node.label,
                kind=node.kind,
                critical=node.critical,
            )

            self._requirements[node.id] = {}

        for group in requirements:
            self._add_requirement(group)

        if not nx.is_directed_acyclic_graph(self._graph):
            raise DependencyError(
                "Cyclic dependencies are unsupported."
            )

        self._topological_order = tuple(
            nx.lexicographical_topological_sort(
                self._graph
            )
        )

    def _add_requirement(
        self,
        group: RequirementGroup,
    ):
        dependent_id = group.dependent_id

        if dependent_id not in self._nodes:
            raise DependencyError(
                f"Unknown dependent node: {dependent_id}"
            )

        if not group.group_id.strip():
            raise DependencyError(
                "Requirement group ID is empty."
            )

        if group.group_id in self._requirements[dependent_id]:
            raise DependencyError(
                f"Duplicate requirement group: {group.group_id}"
            )

        prerequisites = tuple(
            group.prerequisite_ids
        )

        if not prerequisites:
            raise DependencyError(
                "Requirement group cannot be empty."
            )

        if len(set(prerequisites)) != len(prerequisites):
            raise DependencyError(
                "Duplicate prerequisite in requirement group."
            )

        for prerequisite_id in prerequisites:
            if prerequisite_id not in self._nodes:
                raise DependencyError(
                    f"Unknown prerequisite: {prerequisite_id}"
                )

            if prerequisite_id == dependent_id:
                raise DependencyError(
                    "Self-dependencies are unsupported."
                )

            self._graph.add_edge(
                prerequisite_id,
                dependent_id,
            )

        self._requirements[dependent_id][group.group_id] = (
            tuple(sorted(prerequisites))
        )

    @property
    def graph(self):
        return self._graph.copy()

    @property
    def topological_order(self):
        return self._topological_order

    @property
    def root_ids(self):
        return tuple(sorted(
            node_id
            for node_id in self._nodes
            if self._graph.in_degree(node_id) == 0
        ))

    def evaluate(
        self,
        intrinsic_states: Mapping[
            str, Availability | str
        ] | None = None,
        failed_node_ids: Iterable[str] = (),
    ) -> dict[str, NodeEvaluation]:
        intrinsic_states = dict(
            intrinsic_states or {}
        )

        failed_node_ids = set(failed_node_ids)

        unknown_ids = (
            set(intrinsic_states)
            | failed_node_ids
        ) - set(self._nodes)

        if unknown_ids:
            raise DependencyError(
                f"Unknown node IDs: {sorted(unknown_ids)}"
            )

        validated_states = {}

        for node_id, state in intrinsic_states.items():
            try:
                validated_states[node_id] = (
                    Availability(state)
                )
            except (ValueError, TypeError) as exc:
                raise DependencyError(
                    f"Invalid availability state for {node_id}"
                ) from exc

        results = {}

        for node_id in self._topological_order:
            groups = self._requirements[node_id]

            if node_id in failed_node_ids:
                intrinsic = Availability.UNAVAILABLE

            elif node_id in validated_states:
                intrinsic = validated_states[node_id]

            elif not groups:
                intrinsic = Availability.UNKNOWN

            else:
                intrinsic = Availability.AVAILABLE

            group_evaluations = []

            for group_id in sorted(groups):
                alternatives = tuple(
                    (
                        prerequisite_id,
                        results[prerequisite_id].status,
                    )
                    for prerequisite_id in groups[group_id]
                )

                group_status = evaluate_or(
                    state
                    for _, state in alternatives
                )

                group_evaluations.append(
                    GroupEvaluation(
                        group_id=group_id,
                        status=group_status,
                        alternatives=alternatives,
                    )
                )

            final_status = evaluate_and([
                intrinsic,
                *[
                    group.status
                    for group in group_evaluations
                ],
            ])

            results[node_id] = NodeEvaluation(
                node_id=node_id,
                status=final_status,
                intrinsic_state=intrinsic,
                requirements=tuple(group_evaluations),
            )

        return results

    def structural_single_points_of_failure(
        self,
    ) -> list[FailureImpact]:
        baseline_states = {
            node_id: Availability.AVAILABLE
            for node_id in self.root_ids
        }

        baseline = self.evaluate(baseline_states)

        critical_processes = {
            node.id
            for node in self._nodes.values()
            if node.critical
        }

        impacts = []

        for candidate in sorted(self._nodes):
            descendants = nx.descendants(
                self._graph,
                candidate,
            )

            if not descendants & critical_processes:
                continue

            scenario = self.evaluate(
                baseline_states,
                failed_node_ids=[candidate],
            )

            affected = tuple(sorted(
                node_id
                for node_id in self._nodes
                if node_id != candidate
                and baseline[node_id].status
                    == Availability.AVAILABLE
                and scenario[node_id].status
                    == Availability.UNAVAILABLE
            ))

            affected_critical = tuple(sorted(
                set(affected) & critical_processes
            ))

            if affected_critical:
                impacts.append(
                    FailureImpact(
                        failed_node_id=candidate,
                        affected_nodes=affected,
                        affected_critical_processes=(
                            affected_critical
                        ),
                    )
                )

        return sorted(
            impacts,
            key=lambda impact: (
                -len(impact.affected_critical_processes),
                impact.failed_node_id,
            ),
        )
