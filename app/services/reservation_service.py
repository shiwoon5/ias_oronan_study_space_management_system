"""Reservation operations with owner-scoped reads and cancellation."""

from datetime import datetime, timezone

from app.audit import log_event
from app.db import get_connection
from app.rbac import PermissionDenied, require_permission

MAX_ROOM_LENGTH = 120


def create(actor_id: int, room: str, starts_at: str, ends_at: str) -> int:
    require_permission(actor_id, "reservations:create", "reservation_service")
    try:
        start = datetime.fromisoformat(starts_at)
        end = datetime.fromisoformat(ends_at)
        valid_interval = start < end
    except (TypeError, ValueError):
        valid_interval = False
    if (
        not isinstance(room, str)
        or not room.strip()
        or len(room) > MAX_ROOM_LENGTH
        or not valid_interval
    ):
        log_event(actor_id, "reservation.create", "invalid_input", "DENY")
        raise ValueError(
            "A room of no more than {} characters and valid reservation interval are required.".format(
                MAX_ROOM_LENGTH
            )
        )
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO reservations (owner_id, room, starts_at, ends_at) VALUES (?, ?, ?, ?)",
            (actor_id, room.strip(), starts_at, ends_at),
        )
        reservation_id = int(cursor.lastrowid)
        log_event(actor_id, "reservation.create", str(reservation_id), "SUCCESS", connection)
    return reservation_id


def list_reservations(actor_id: int, all_users: bool = False):
    require_permission(
        actor_id,
        "reservations:read_all" if all_users else "reservations:read_own",
        "reservation_service",
    )
    with get_connection() as connection:
        if all_users:
            rows = connection.execute(
                """SELECT r.*, u.username FROM reservations r JOIN users u ON u.id=r.owner_id
                   ORDER BY r.starts_at DESC"""
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM reservations WHERE owner_id=? ORDER BY starts_at DESC", (actor_id,)
            ).fetchall()
    log_event(actor_id, "reservation.read", "all" if all_users else str(actor_id), "SUCCESS")
    return [dict(row) for row in rows]


def cancel(actor_id: int, reservation_id: int) -> None:
    with get_connection() as connection:
        row = connection.execute("SELECT owner_id, status FROM reservations WHERE id=?", (reservation_id,)).fetchone()
        if row is None:
            log_event(actor_id, "reservation.cancel", str(reservation_id), "DENY")
            raise PermissionDenied("Reservation not found or permission denied.")
        permission = (
            "reservations:cancel_own"
            if row["owner_id"] == actor_id
            else "reservations:cancel_any"
        )
        require_permission(actor_id, permission, str(reservation_id))
        if row["status"] != "active":
            log_event(actor_id, "reservation.cancel", str(reservation_id), "DENY")
            raise ValueError("Reservation is not active.")
        connection.execute("UPDATE reservations SET status='cancelled' WHERE id=?", (reservation_id,))
        log_event(actor_id, "reservation.cancel", str(reservation_id), "SUCCESS", connection)
