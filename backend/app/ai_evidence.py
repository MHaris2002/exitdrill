from dataclasses import dataclass
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    StrictBool,
    ValidationError,
)

from backend.app.ai_analysis import (
    AIAnalysisError,
    EvidenceFact,
    MAX_FACTS,
)


Availability = Literal[
    "available",
    "unavailable",
    "unknown",
]

ComponentKind = Literal[
    "system",
    "dataset",
    "process",
    "resource",
]


class SavedRequirement(BaseModel):

    status: Availability

    alternatives: list[
        tuple[str, Availability]
    ] = Field(min_length=1)


class SavedState(BaseModel):

    status: Availability

    requirements: list[SavedRequirement] = Field(
        default_factory=list,
    )


class SavedNode(BaseModel):

    node_id: str

    kind: ComponentKind

    critical: StrictBool

    forced_failure: StrictBool

    baseline: SavedState

    scenario: SavedState


class SavedResult(BaseModel):

    nodes: list[SavedNode] = Field(min_length=1)


class SavedEvidenceDecision(BaseModel):

    node_id: str

    verification_status: Literal[
        "pass",
        "fail",
        "unknown",
    ] | None = None

    effective_state: Availability


@dataclass
class EvidenceBundle:

    facts: list[EvidenceFact]

    # Retained by ExitDrill.
    # Never transmitted to the language model.
    component_aliases: dict[str, str]


def build_simulation_evidence(
    result: dict,
    decisions: list[dict] | None = None,
) -> EvidenceBundle:

    try:

        saved_result = SavedResult.model_validate(
            result
        )

        evidence_decisions = [
            SavedEvidenceDecision.model_validate(
                decision
            )
            for decision in (decisions or [])
        ]

    except ValidationError as exc:

        raise AIAnalysisError(
            "Saved simulation evidence is incompatible.",
            422,
        ) from exc

    nodes = saved_result.nodes

    node_ids = [
        node.node_id
        for node in nodes
    ]

    if len(node_ids) != len(set(node_ids)):

        raise AIAnalysisError(
            "Simulation contains duplicate component IDs.",
            422,
        )

    aliases = {
        node.node_id: f"C{index}"
        for index, node in enumerate(nodes, start=1)
    }

    node_lookup = {
        node.node_id: node
        for node in nodes
    }

    facts: list[EvidenceFact] = []

    def add_fact(statement: str):

        if (
            len(facts) >= MAX_FACTS
            or len(statement) > 500
        ):

            raise AIAnalysisError(
                "Simulation exceeds the supported AI analysis limit.",
                422,
            )

        facts.append(
            EvidenceFact(
                fact_id=f"F{len(facts) + 1}",
                statement=statement,
            )
        )

    if decisions is None:

        add_fact(
            "This is a model-only disruption simulation. "
            "Availability represents declared assumptions "
            "and model-derived states, not verified live recovery."
        )

    else:

        add_fact(
            "This is an evidence-linked disruption simulation. "
            "Recorded dataset checks inform modelled availability. "
            "These results do not establish live operational recovery."
        )

    critical_processes = [
        node
        for node in nodes
        if node.kind == "process" and node.critical
    ]

    total = len(critical_processes)

    if total:

        baseline_available = sum(
            node.baseline.status == "available"
            for node in critical_processes
        )

        scenario_available = sum(
            node.scenario.status == "available"
            for node in critical_processes
        )

        scenario_unknown = sum(
            node.scenario.status == "unknown"
            for node in critical_processes
        )

        scenario_unavailable = sum(
            node.scenario.status == "unavailable"
            for node in critical_processes
        )

        add_fact(
            f"There are {total} modelled critical processes. "
            f"{baseline_available} were available before disruption. "
            f"During disruption, {scenario_available} are available, "
            f"{scenario_unavailable} unavailable and "
            f"{scenario_unknown} unknown."
        )

    else:

        add_fact(
            "No critical processes are configured in this simulation."
        )

    for node in nodes:

        alias = aliases[node.node_id]

        critical = (
            "critical process"
            if node.kind == "process" and node.critical
            else node.kind
        )

        failure_description = (
            "This component was explicitly forced unavailable."
            if node.forced_failure
            else "This component was not explicitly failed."
        )

        add_fact(
            f"Component {alias} is a {critical}. "
            f"Baseline state: {node.baseline.status}. "
            f"Scenario state: {node.scenario.status}. "
            f"{failure_description}"
        )

    for node in nodes:

        alias = aliases[node.node_id]

        for index, requirement in enumerate(
            node.scenario.requirements,
            start=1,
        ):

            alternatives = []

            for prerequisite_id, state in (
                requirement.alternatives
            ):

                if prerequisite_id not in aliases:

                    raise AIAnalysisError(
                        "Invalid simulation prerequisite.",
                        422,
                    )

                alternatives.append(
                    f"{aliases[prerequisite_id]}: {state}"
                )

            alternatives_text = ", ".join(
                alternatives
            )

            add_fact(
                f"Requirement group {index} for component "
                f"{alias} has scenario state "
                f"{requirement.status}. "
                f"Its alternative prerequisites are "
                f"{alternatives_text}. "
                "Any available alternative satisfies the group; "
                "all attached requirement groups must be satisfied."
            )

    seen_decisions = set()

    for decision in evidence_decisions:

        node = node_lookup.get(decision.node_id)

        if node is None or node.kind != "dataset":

            raise AIAnalysisError(
                "Invalid recovery evidence component.",
                422,
            )

        if decision.node_id in seen_decisions:

            raise AIAnalysisError(
                "Duplicate recovery evidence decision.",
                422,
            )

        seen_decisions.add(decision.node_id)

        alias = aliases[decision.node_id]

        verification = (
            decision.verification_status
            or "not recorded"
        )

        add_fact(
            f"Dataset component {alias} has "
            f"recorded recovery verification status: "
            f"{verification}. "
            f"Its effective availability state is "
            f"{decision.effective_state}."
        )

    return EvidenceBundle(
        facts=facts,
        component_aliases={
            alias: node_id
            for node_id, alias in aliases.items()
        },
    )