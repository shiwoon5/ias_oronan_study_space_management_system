"""Encrypted incident reporting and separation-of-duties resolution."""

from datetime import datetime, timezone

from app.audit import log_event
from app.crypto import decrypt, encrypt
from app.db import get_connection
from app.rbac import (
    PermissionDenied,
    enforce_separation_of_duties,
    require_permission,
)

MAX_NARRATIVE_LENGTH = 5000


def create(actor_id: int, narrative: str) -> int:
    require_permission(actor_id, "incidents:create", "incident_service")
    if (
        not isinstance(narrative, str)
        or not narrative.strip()
        or len(narrative) > MAX_NARRATIVE_LENGTH
    ):
        log_event(actor_id, "incident.create", "invalid_input", "DENY")
        raise ValueError(
            "Incident narrative is required and must be no more than {} characters.".format(
                MAX_NARRATIVE_LENGTH
            )
        )
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO incident_reports (reporter_id, narrative, created_at) VALUES (?, ?, ?)",
            (actor_id, encrypt(narrative), datetime.now(timezone.utc).isoformat()),
        )
        incident_id = int(cursor.lastrowid)
        log_event(actor_id, "incident.create", str(incident_id), "SUCCESS", connection)
    return incident_id


def read(actor_id: int):
    require_permission(actor_id, "incidents:read", "incident_service")
    log_event(actor_id, "incident.read", "all", "SUCCESS")
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT i.*, u.username AS reporter FROM incident_reports i
               JOIN users u ON u.id=i.reporter_id ORDER BY i.id DESC"""
        ).fetchall()
    reports = []
    for row in rows:
        report = dict(row)
        report["narrative"] = decrypt(report["narrative"])
        reports.append(report)
    return reports


def resolve(actor_id: int, incident_id: int) -> None:
    require_permission(actor_id, "incidents:resolve", "incident_service")
    with get_connection() as connection:
        row = connection.execute(
            "SELECT reporter_id, status FROM incident_reports WHERE id=?", (incident_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Incident not found.")
        try:
            enforce_separation_of_duties(row["reporter_id"], actor_id)
        except PermissionError:
            log_event(actor_id, "incident.resolve", str(incident_id), "DENY")
            raise
        if row["status"] != "open":
            raise ValueError("Incident is already resolved.")
        connection.execute(
            "UPDATE incident_reports SET status='resolved', resolved_by=?, resolved_at=? WHERE id=?",
            (actor_id, datetime.now(timezone.utc).isoformat(), incident_id),
        )
        log_event(actor_id, "incident.resolve", str(incident_id), "SUCCESS", connection)
