"""Ownership-enforced check-in operations."""

from datetime import datetime, timezone

from app.audit import log_event
from app.db import get_connection
from app.rbac import has_permission, PermissionDenied, require_permission


def current_status(actor_id: int):
    require_permission(actor_id, "checkins:read_own", "checkin_service")
    with get_connection() as connection:
        row = connection.execute(
            """SELECT c.id, c.space_id, c.checked_in_at, s.name AS space_name
               FROM check_ins c LEFT JOIN study_spaces s ON s.id=c.space_id
               WHERE c.owner_id=? AND c.checked_out_at IS NULL
               ORDER BY c.id DESC LIMIT 1""",
            (actor_id,),
        ).fetchone()
    log_event(actor_id, "checkin.read", str(actor_id), "SUCCESS")
    return dict(row) if row else None


def check_in(actor_id: int, space_id=None) -> int:
    require_permission(actor_id, "checkins:create", "checkin_service")
    if type(space_id) is not int or space_id < 1:
        log_event(actor_id, "checkin.create", "invalid_space", "DENY")
        raise ValueError("Select an available study space.")
    stamp = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        active = connection.execute(
            "SELECT 1 FROM check_ins WHERE owner_id=? AND checked_out_at IS NULL", (actor_id,)
        ).fetchone()
        if active:
            log_event(actor_id, "checkin.create", str(actor_id), "DENY", connection)
            connection.commit()
            raise ValueError("Already checked in.")
        space = connection.execute(
            "SELECT id, status, capacity FROM study_spaces WHERE id=?", (space_id,)
        ).fetchone()
        if space is None or space["status"] != "Open":
            log_event(actor_id, "checkin.create", str(space_id), "DENY", connection)
            connection.commit()
            raise ValueError("That study space is not available.")
        occupancy = connection.execute(
            """SELECT COUNT(*) AS count FROM check_ins
               WHERE space_id=? AND checked_out_at IS NULL""",
            (space_id,),
        ).fetchone()["count"]
        if occupancy >= space["capacity"]:
            log_event(actor_id, "checkin.create", str(space_id), "DENY", connection)
            connection.commit()
            raise ValueError("That study space is at capacity.")
        cursor = connection.execute(
            "INSERT INTO check_ins (owner_id, space_id, checked_in_at) VALUES (?, ?, ?)",
            (actor_id, space_id, stamp),
        )
        record_id = int(cursor.lastrowid)
        log_event(actor_id, "checkin.create", str(record_id), "SUCCESS", connection)
    return record_id


def check_out(actor_id: int, user_id=None) -> None:
    target = user_id if user_id is not None else actor_id
    permission = "checkins:checkout_any" if target != actor_id else "checkins:checkout_own"
    require_permission(actor_id, permission, "checkin_service")
    stamp = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id FROM check_ins WHERE owner_id=? AND checked_out_at IS NULL ORDER BY id DESC LIMIT 1",
            (target,),
        ).fetchone()
        if row is None:
            log_event(actor_id, "checkin.checkout", str(target), "DENY")
            raise ValueError("No active check-in.")
        connection.execute("UPDATE check_ins SET checked_out_at=? WHERE id=?", (stamp, row["id"]))
        log_event(actor_id, "checkin.checkout", str(row["id"]), "SUCCESS", connection)


def list_checkins(actor_id: int, all_users: bool = False, limit: int = 100):
    permission = "checkins:read_all" if all_users else "checkins:read_own"
    require_permission(actor_id, permission, "checkin_service")
    with get_connection() as connection:
        if all_users:
            rows = connection.execute(
                """SELECT c.*, u.username, s.name AS space_name
                   FROM check_ins c JOIN users u ON u.id=c.owner_id
                   LEFT JOIN study_spaces s ON s.id=c.space_id
                   ORDER BY c.id DESC LIMIT ?""", (limit,)
            ).fetchall()
        else:
            rows = connection.execute(
                """SELECT c.*, u.username, s.name AS space_name
                   FROM check_ins c JOIN users u ON u.id=c.owner_id
                   LEFT JOIN study_spaces s ON s.id=c.space_id
                   WHERE c.owner_id=? ORDER BY c.id DESC LIMIT ?""", (actor_id, limit)
            ).fetchall()
    log_event(actor_id, "checkin.read", "all" if all_users else str(actor_id), "SUCCESS")
    return [dict(row) for row in rows]


def dashboard_counts(actor_id: int):
    can_read_own = has_permission(actor_id, "checkins:read_own")
    can_read_all = has_permission(actor_id, "checkins:read_all")
    if not can_read_own and not can_read_all:
        log_event(actor_id, "checkin.dashboard", "counts", "DENY")
        raise PermissionError("Permission denied.")
    with get_connection() as connection:
        values = {}
        if can_read_own:
            values["my_checkins"] = connection.execute(
                "SELECT COUNT(*) AS n FROM check_ins WHERE owner_id=? AND checked_out_at IS NOT NULL",
                (actor_id,),
            ).fetchone()["n"]
        if can_read_all:
            values["active_checkins"] = connection.execute(
                "SELECT COUNT(*) AS n FROM check_ins WHERE checked_out_at IS NULL"
            ).fetchone()["n"]
    log_event(actor_id, "checkin.dashboard", "counts", "SUCCESS")
    return values
