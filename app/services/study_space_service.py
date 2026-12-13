"""Permission-scoped study-space administration and occupancy queries."""

from datetime import date, datetime, time, timedelta, timezone
import sqlite3

from app.audit import log_event
from app.db import get_connection
from app.rbac import require_permission

MAX_SPACE_NAME = 120
MAX_LOCATION_LENGTH = 200
MAX_AMENITIES_LENGTH = 1000
MAX_CAPACITY = 10000
CALENDAR_HOURS = tuple(range(24))


def _validate_space(name, capacity, status, location, amenities):
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > MAX_SPACE_NAME:
        raise ValueError("Space name is required and must be no more than 120 characters.")
    if type(capacity) is not int or not 1 <= capacity <= MAX_CAPACITY:
        raise ValueError("Capacity must be a whole number between 1 and 10000.")
    if status not in ("Open", "Maintenance"):
        raise ValueError("Status must be Open or Maintenance.")
    if not isinstance(location, str) or len(location.strip()) > MAX_LOCATION_LENGTH:
        raise ValueError("Location must be no more than 200 characters.")
    if not isinstance(amenities, str) or len(amenities.strip()) > MAX_AMENITIES_LENGTH:
        raise ValueError("Amenities must be no more than 1000 characters.")
    return name.strip(), location.strip(), amenities.strip()


def create_space(actor_id, name, capacity, status="Open", location="", amenities=""):
    require_permission(actor_id, "spaces:manage", "study_space_service")
    try:
        name, location, amenities = _validate_space(
            name, capacity, status, location, amenities
        )
    except ValueError:
        log_event(actor_id, "space.create", "invalid_input", "DENY")
        raise
    stamp = datetime.now(timezone.utc).isoformat()
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                """INSERT INTO study_spaces
                   (name, capacity, status, location, amenities, created_by, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (name, capacity, status, location, amenities, actor_id, stamp, stamp),
            )
            space_id = int(cursor.lastrowid)
            log_event(actor_id, "space.create", str(space_id), "SUCCESS", connection)
    except sqlite3.IntegrityError as exc:
        log_event(actor_id, "space.create", name, "DENY")
        raise ValueError("A study space with that name already exists.") from exc
    return space_id


def update_space(actor_id, space_id, name, capacity, status, location="", amenities=""):
    require_permission(actor_id, "spaces:manage", "study_space_service")
    try:
        name, location, amenities = _validate_space(
            name, capacity, status, location, amenities
        )
    except ValueError:
        log_event(actor_id, "space.update", str(space_id), "DENY")
        raise
    stamp = datetime.now(timezone.utc).isoformat()
    try:
        with get_connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            space = connection.execute(
                "SELECT id FROM study_spaces WHERE id=?", (space_id,)
            ).fetchone()
            if space is None:
                log_event(actor_id, "space.update", str(space_id), "DENY", connection)
                connection.commit()
                raise ValueError("Study space not found.")
            occupied = connection.execute(
                """SELECT COUNT(*) AS count FROM check_ins
                   WHERE space_id=? AND checked_out_at IS NULL""",
                (space_id,),
            ).fetchone()["count"]
            if capacity < occupied:
                log_event(actor_id, "space.update", str(space_id), "DENY", connection)
                connection.commit()
                raise ValueError("Capacity cannot be lower than current occupancy.")
            connection.execute(
                """UPDATE study_spaces
                   SET name=?, capacity=?, status=?, location=?, amenities=?, updated_at=?
                   WHERE id=?""",
                (name, capacity, status, location, amenities, stamp, space_id),
            )
            log_event(actor_id, "space.update", str(space_id), "SUCCESS", connection)
    except sqlite3.IntegrityError as exc:
        log_event(actor_id, "space.update", str(space_id), "DENY")
        raise ValueError("A study space with that name already exists.") from exc


def list_spaces(actor_id):
    require_permission(actor_id, "spaces:read", "study_space_service")
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT s.id, s.name, s.capacity, s.status, s.location, s.amenities,
                      COUNT(c.id) AS occupancy
               FROM study_spaces s
               LEFT JOIN check_ins c
                 ON c.space_id=s.id AND c.checked_out_at IS NULL
               GROUP BY s.id
               ORDER BY s.name COLLATE NOCASE"""
        ).fetchall()
    log_event(actor_id, "space.read", "all", "SUCCESS")
    return [dict(row) for row in rows]


def weekly_occupancy(actor_id, week_start=None):
    require_permission(actor_id, "calendar:read", "study_space_service")
    if week_start is None:
        today = datetime.now(timezone.utc).date()
        week_start = today - timedelta(days=today.weekday())
    elif isinstance(week_start, str):
        try:
            week_start = date.fromisoformat(week_start)
        except ValueError as exc:
            raise ValueError("Week start must be an ISO date.") from exc
    if not isinstance(week_start, date):
        raise ValueError("Week start must be an ISO date.")
    week_start = week_start - timedelta(days=week_start.weekday())
    start = datetime.combine(week_start, time.min, tzinfo=timezone.utc)
    end = start + timedelta(days=7)
    now = datetime.now(timezone.utc)

    with get_connection() as connection:
        spaces = [
            dict(row)
            for row in connection.execute(
                """SELECT id, name, capacity, status FROM study_spaces
                   ORDER BY name COLLATE NOCASE"""
            ).fetchall()
        ]
        sessions = connection.execute(
            """SELECT space_id, checked_in_at, checked_out_at FROM check_ins
               WHERE space_id IS NOT NULL AND checked_in_at < ?
                 AND (checked_out_at IS NULL OR checked_out_at > ?)""",
            (end.isoformat(), start.isoformat()),
        ).fetchall()

    def parse_stamp(value):
        stamp = datetime.fromisoformat(value)
        return stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp.astimezone(timezone.utc)

    by_space = {}
    for session in sessions:
        session_start = parse_stamp(session["checked_in_at"])
        session_end = (
            parse_stamp(session["checked_out_at"])
            if session["checked_out_at"]
            else min(now, end)
        )
        by_space.setdefault(session["space_id"], []).append(
            (session_start, session_end)
        )

    calendar = []
    for space in spaces:
        days = []
        for day_offset in range(7):
            current_day = week_start + timedelta(days=day_offset)
            slots = []
            for hour in CALENDAR_HOURS:
                slot_start = datetime.combine(
                    current_day, time(hour), tzinfo=timezone.utc
                )
                slot_end = slot_start + timedelta(hours=1)
                changes = []
                for session_start, session_end in by_space.get(space["id"], ()):
                    overlap_start = max(session_start, slot_start)
                    overlap_end = min(session_end, slot_end)
                    if overlap_start < overlap_end:
                        changes.extend(((overlap_start, 1), (overlap_end, -1)))
                occupancy = 0
                peak = 0
                for _, change in sorted(changes, key=lambda event: (event[0], event[1])):
                    occupancy += change
                    peak = max(peak, occupancy)
                slots.append({"hour": hour, "occupancy": peak})
            days.append({"date": current_day.isoformat(), "slots": slots})
        calendar.append({**space, "days": days})
    log_event(actor_id, "calendar.read", week_start.isoformat(), "SUCCESS")
    return {"week_start": week_start.isoformat(), "spaces": calendar}
