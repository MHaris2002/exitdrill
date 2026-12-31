from sqlalchemy.orm import Session

from backend.app.permission_models import (
    WorkspaceAccessProfile,
)


WORKSPACE_READ = "workspace:read"
RECORDS_READ = "records:read"
CONFIGURATION_WRITE = "configuration:write"
DRILL_EXECUTE = "drill:execute"
REPORT_DOWNLOAD = "report:download"
PACKAGE_EXPORT = "package:export"
MEMBERS_MANAGE = "members:manage"
AUDIT_READ = "audit:read"
AI_ANALYZE = "ai:analyze"


ALL_PERMISSIONS = frozenset({
    WORKSPACE_READ,
    RECORDS_READ,
    CONFIGURATION_WRITE,
    DRILL_EXECUTE,
    REPORT_DOWNLOAD,
    PACKAGE_EXPORT,
    MEMBERS_MANAGE,
    AUDIT_READ,
    AI_ANALYZE,
})


ROLE_PERMISSIONS = {
    "owner": ALL_PERMISSIONS,

    "administrator": ALL_PERMISSIONS - {
        MEMBERS_MANAGE,
    },

    "analyst": frozenset({
        WORKSPACE_READ,
        RECORDS_READ,
        DRILL_EXECUTE,
        REPORT_DOWNLOAD,
    }),

    "viewer": frozenset({
        WORKSPACE_READ,
    }),
}


def effective_role(
    db: Session,
    membership,
) -> str:

    if membership.role == "owner":
        return "owner"

    if membership.role != "member":
        return "unclassified"

    profile = db.get(
        WorkspaceAccessProfile,
        (
            membership.workspace_id,
            membership.user_id,
        ),
    )

    if profile is None:
        return "viewer"

    if profile.role in {
        "administrator",
        "analyst",
        "viewer",
    }:
        return profile.role

    return "unclassified"


W = "/api/v1/workspaces/{workspace_id}"
G = W + "/dependency-graphs/{graph_id}"
S = G + "/simulations/{simulation_id}"
E = G + "/evidence-simulations/{simulation_id}"
P = W + "/recovery-policies/{policy_id}"


ROUTE_PERMISSIONS = {
    ("GET", W): WORKSPACE_READ,

    ("GET", W + "/datasets"): WORKSPACE_READ,

    ("POST", W + "/datasets"): CONFIGURATION_WRITE,

    ("GET", W + "/datasets/{dataset_id}"):
        WORKSPACE_READ,

    ("GET", W + "/datasets/{dataset_id}/records"):
        RECORDS_READ,

    ("GET", W + "/dependency-graphs"):
        WORKSPACE_READ,

    ("POST", W + "/dependency-graphs"):
        CONFIGURATION_WRITE,

    ("GET", G): WORKSPACE_READ,

    ("GET", G + "/analysis"): WORKSPACE_READ,

    ("POST", G + "/simulations"): DRILL_EXECUTE,

    ("GET", G + "/simulations"): WORKSPACE_READ,

    ("GET", S): WORKSPACE_READ,

    ("POST", S + "/ai-analysis"): AI_ANALYZE,

    ("GET", S + "/report"): WORKSPACE_READ,

    ("GET", S + "/report/download"):
        REPORT_DOWNLOAD,

    ("GET", W + "/recovery-policies"):
        WORKSPACE_READ,

    ("POST", W + "/recovery-policies"):
        CONFIGURATION_WRITE,

    ("GET", P): WORKSPACE_READ,

    ("POST", P + "/runs"): DRILL_EXECUTE,

    ("GET", P + "/runs"): WORKSPACE_READ,

    ("GET", P + "/runs/{run_id}"):
        WORKSPACE_READ,

    ("POST", G + "/evidence-simulations"):
        DRILL_EXECUTE,

    ("GET", E): WORKSPACE_READ,

    ("POST", E + "/package"): PACKAGE_EXPORT,

    ("GET", W + "/audit-events"): AUDIT_READ,
    ("GET", W + "/access"): WORKSPACE_READ,

    ("GET", W + "/memberships"): MEMBERS_MANAGE,

    ("POST", W + "/memberships"): MEMBERS_MANAGE,

    ("PATCH", W + "/memberships/{user_id}"):
        MEMBERS_MANAGE,

    ("DELETE", W + "/memberships/{user_id}"):
        MEMBERS_MANAGE,
}
