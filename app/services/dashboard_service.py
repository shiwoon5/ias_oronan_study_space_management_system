"""Permission-scoped student and administrator dashboard queries."""

from datetime import datetime, timezone

from app.audit import verify_chain
from app.db import get_connection
from app.rbac import PermissionDenied, has_permission
from app.services.study_space_service import list_spaces


def overview(actor_id: int):
    can_read_own = has_permission(actor_id, "checkins:read_own")
    can_read_all = has_permission(actor_id, "checkins:read_all")
    can_read_spaces = has_permission(actor_id, "spaces:read")
    if not can_read_own and not can_read_all:
        raise PermissionDenied("Permission denied.")

    now = datetime.now(timezone.utc).isoformat()
    values = {}
    with get_connection() as connection:
        if can_read_own:
            values["my_checkins"] = connection.execute(
                """SELECT COUNT(*) AS n FROM check_ins
                   WHERE owner_id=? AND checked_out_at IS NOT NULL""",
                (actor_id,),
            ).fetchone()["n"]
            values["my_hours"] = round(
                connection.execute(
                    """SELECT COALESCE(SUM(
                               (julianday(COALESCE(checked_out_at, ?)) - julianday(checked_in_at)) * 24
                           ), 0) AS hours
                       FROM check_ins WHERE owner_id=?""",
                    (now, actor_id),
                ).fetchone()["hours"],
                2,
            )
            recent = connection.execute(
                """SELECT c.checked_in_at, c.checked_out_at, s.name AS space_name
                   FROM check_ins c LEFT JOIN study_spaces s ON s.id=c.space_id
                   WHERE c.owner_id=? ORDER BY c.id DESC LIMIT 5""",
                (actor_id,),
            ).fetchall()
            values["recent_checkins"] = [dict(row) for row in recent]
            active = connection.execute(
                """SELECT c.id, c.checked_in_at, s.name AS space_name
                   FROM check_ins c LEFT JOIN study_spaces s ON s.id=c.space_id
                   WHERE c.owner_id=? AND c.checked_out_at IS NULL
                   ORDER BY c.id DESC LIMIT 1""",
                (actor_id,),
            ).fetchone()
            if active:
                session = dict(active)
                started = datetime.fromisoformat(session["checked_in_at"])
                if started.tzinfo is None:
                    started = started.replace(tzinfo=timezone.utc)
                session["duration_minutes"] = max(
                    0,
                    int(
                        (
                            datetime.now(timezone.utc)
                            - started.astimezone(timezone.utc)
                        ).total_seconds()
                        // 60
                    ),
                )
                values["active_session"] = session
            else:
                values["active_session"] = None
        if can_read_all:
            values["active_checkins"] = connection.execute(
                "SELECT COUNT(*) AS n FROM check_ins WHERE checked_out_at IS NULL"
            ).fetchone()["n"]

        if has_permission(actor_id, "users:read"):
            totals = connection.execute(
                """SELECT COUNT(*) AS total_users,
                          SUM(CASE WHEN active=1 THEN 1 ELSE 0 END) AS active_users
                   FROM users"""
            ).fetchone()
            active_sessions = connection.execute(
                """SELECT c.id, c.checked_in_at, u.username, s.name AS space_name
                   FROM check_ins c
                   JOIN users u ON u.id=c.owner_id
                   LEFT JOIN study_spaces s ON s.id=c.space_id
                   WHERE c.checked_out_at IS NULL
                   ORDER BY c.checked_in_at"""
            ).fetchall()
            occupied_users = connection.execute(
                """SELECT COUNT(DISTINCT owner_id) AS count FROM check_ins
                   WHERE checked_out_at IS NULL"""
            ).fetchone()["count"]
            total_hours = connection.execute(
                """SELECT COALESCE(SUM(
                           (julianday(COALESCE(checked_out_at, ?)) - julianday(checked_in_at)) * 24
                       ), 0) AS hours FROM check_ins""",
                (now,),
            ).fetchone()["hours"]
            values["admin_summary"] = {
                "total_users": totals["total_users"],
                "active_accounts": totals["active_users"] or 0,
                "active_users": occupied_users,
                "active_sessions": len(active_sessions),
                "total_hours": round(total_hours, 2),
                "system_health": "Operational",
                "rbac_status": "Enforced",
                "audit_integrity": bool(verify_chain()["valid"]),
            }
            values["active_sessions"] = []
            now_dt = datetime.now(timezone.utc)
            for row in active_sessions:
                session = dict(row)
                started = datetime.fromisoformat(session["checked_in_at"])
                if started.tzinfo is None:
                    started = started.replace(tzinfo=timezone.utc)
                session["duration_minutes"] = max(
                    0, int((now_dt - started.astimezone(timezone.utc)).total_seconds() // 60)
                )
                values["active_sessions"].append(session)

    if can_read_spaces:
        values["study_spaces"] = list_spaces(actor_id)
        if "admin_summary" in values:
            values["admin_summary"]["total_spaces"] = len(values["study_spaces"])
    return values
