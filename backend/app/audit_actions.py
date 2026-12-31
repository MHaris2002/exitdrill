from backend.app.permissions import W, G, S, E, P


# Method and route template -> action, resource type, target parameter.

AUDITED_ACTIONS = {
    ("POST", "/api/v1/workspaces"): (
        "workspace.created", "workspace", None,
    ),

    ("POST", W + "/datasets"): (
        "dataset.imported", "dataset", None,
    ),

    ("GET", W + "/datasets/{dataset_id}/records"): (
        "dataset.records_viewed", "dataset", "dataset_id",
    ),

    ("POST", W + "/dependency-graphs"): (
        "dependency_graph.created", "dependency_graph", None,
    ),

    ("POST", G + "/simulations"): (
        "simulation.executed", "dependency_graph", "graph_id",
    ),

    ("GET", S + "/report/download"): (
        "report.requested", "simulation", "simulation_id",
    ),

    ("POST", W + "/recovery-policies"): (
        "recovery_policy.created", "recovery_policy", None,
    ),

    ("POST", P + "/runs"): (
        "recovery_verification.executed",
        "recovery_policy",
        "policy_id",
    ),

    ("POST", G + "/evidence-simulations"): (
        "evidence_simulation.executed",
        "dependency_graph",
        "graph_id",
    ),

    ('POST', '/api/v1/workspaces/{workspace_id}/dependency-graphs/{graph_id}/simulations/{simulation_id}/ai-analysis'): (
        "ai_analysis.generated",
        "simulation",
        "simulation_id",
    ),
    ("POST", E + "/package"): (
        "recovery_package.generated",
        "simulation",
        "simulation_id",
    ),

    ("POST", W + "/memberships"): (
        "member.added", "workspace_member", None,
    ),

    ("PATCH", W + "/memberships/{user_id}"): (
        "member.role_changed", "workspace_member", "user_id",
    ),

    ("DELETE", W + "/memberships/{user_id}"): (
        "member.removed", "workspace_member", "user_id",
    ),
}
