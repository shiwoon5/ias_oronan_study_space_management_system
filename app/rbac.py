"""Database-backed role authorization with deny-by-default behavior."""

from functools import wraps

from app.audit import log_event
from app.db import get_connection


class PermissionDenied(PermissionError):
    """Raised when an actor lacks a required permission."""


def has_permission(user_id: int, permission: str) -> bool:
    with get_connection() as connection:
        known = connection.execute(
            "SELECT 1 FROM permissions WHERE name = ?", (permission,)
        ).fetchone()
        if known is None:
            active = None
        else:
            active = connection.execute(
                "SELECT 1 FROM users WHERE id = ? AND active = 1", (user_id,)
            ).fetchone()
        if known is None:
            allowed = False
        elif active is None:
            allowed = False
        else:
            row = connection.execute(
                """SELECT 1 FROM user_roles ur
                   JOIN role_permissions rp ON rp.role_id = ur.role_id
                   JOIN permissions p ON p.id = rp.permission_id
                   WHERE ur.user_id = ? AND p.name = ? LIMIT 1""",
                (user_id, permission),
            ).fetchone()
            allowed = row is not None
    if known is None:
        log_event(user_id, permission, "unknown_permission", "DENY")
        return False
    return allowed


def require_permission(actor_id: int, permission: str, target: str) -> None:
    if not has_permission(actor_id, permission):
        with get_connection() as connection:
            known = connection.execute(
                "SELECT 1 FROM permissions WHERE name = ?", (permission,)
            ).fetchone()
        if known is not None:
            log_event(actor_id, permission, target, "DENY")
        raise PermissionDenied("Permission denied.")


def require(permission: str):
    def decorate(function):
        @wraps(function)
        def guarded(actor_id, *args, **kwargs):
            require_permission(actor_id, permission, function.__name__)
            return function(actor_id, *args, **kwargs)
        return guarded
    return decorate


def enforce_separation_of_duties(reporter_id: int, resolver_id: int) -> None:
    if reporter_id == resolver_id:
        raise PermissionDenied("The incident reporter cannot resolve their own report.")
