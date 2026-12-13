"""Auditor-facing access to the integrity-protected audit log."""

from app.audit import log_event, verify_chain as verify_audit_chain
from app.db import get_connection
from app.rbac import PermissionDenied, has_permission


def read_log(actor_id: int, limit: int = 500):
    if not has_permission(actor_id, "audit:read"):
        log_event(actor_id, "audit:read", "audit_log", "DENY")
        raise PermissionDenied("Permission denied.")
    log_event(actor_id, "audit:read", "audit_log", "SUCCESS")
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT id, stamp, actor_id, action, target, outcome FROM audit_log ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def verify(actor_id: int):
    if not has_permission(actor_id, "audit:verify"):
        log_event(actor_id, "audit:verify", "audit_log", "DENY")
        raise PermissionDenied("Permission denied.")
    log_event(actor_id, "audit:verify", "audit_log", "SUCCESS")
    return verify_audit_chain()
