"""Who may do what in the admin console. Every admin route checks one of these on the server;
the frontend only uses the list to decide which links to show."""

ADMIN = {
    "overview.view",
    "jobs.moderate",
    "companies.manage",
    "users.manage",
    "email.view",
    "email.manage",
    "audit.view",
}
SUPER_ADMIN = ADMIN | {"agent.control", "ai.view", "system.view", "admins.manage"}

PERMISSIONS: dict[str, set[str]] = {"admin": ADMIN, "super_admin": SUPER_ADMIN}


def permissions_for(role_names: set[str]) -> set[str]:
    out: set[str] = set()
    for role in role_names:
        out |= PERMISSIONS.get(role, set())
    return out


def has_permission(user, permission: str) -> bool:
    return permission in permissions_for(user.role_names)
