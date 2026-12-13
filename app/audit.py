"""Append-only HMAC-chained audit events."""

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Optional

from app.config import get_settings
from app.db import get_connection


def _digest(key: bytes, entry: dict) -> str:
    payload = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hmac.new(key, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def _head_digest(key: bytes, entry_count: int, head_hash: str) -> str:
    payload = json.dumps(
        {"entry_count": entry_count, "head_hash": head_hash},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hmac.new(key, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def log_event(
    actor_id: Optional[int],
    action: str,
    target: str = "",
    outcome: str = "SUCCESS",
    connection=None,
) -> int:
    settings = get_settings()
    owns_connection = connection is None
    connection = connection or get_connection()
    try:
        if not connection.in_transaction:
            connection.execute("BEGIN IMMEDIATE")
        if actor_id is not None and connection.execute(
            "SELECT 1 FROM users WHERE id = ?", (actor_id,)
        ).fetchone() is None:
            actor_id = None
        head = connection.execute(
            "SELECT entry_count, head_hash, head_mac FROM audit_head WHERE id = 1"
        ).fetchone()
        if head is None:
            raise RuntimeError("Audit chain head is missing.")
        if (
            not isinstance(head["entry_count"], int)
            or not isinstance(head["head_hash"], str)
            or not isinstance(head["head_mac"], str)
        ):
            raise RuntimeError("Audit chain head is malformed.")
        expected_head_mac = _head_digest(
            settings.audit_key, head["entry_count"], head["head_hash"]
        )
        if not hmac.compare_digest(head["head_mac"], expected_head_mac):
            raise RuntimeError("Audit chain head authentication failed.")
        stamp = datetime.now(timezone.utc).isoformat()
        entry = {
            "stamp": stamp,
            "actor_id": actor_id,
            "action": action,
            "target": target,
            "outcome": outcome,
            "prev_hash": head["head_hash"],
        }
        entry_hash = _digest(settings.audit_key, entry)
        cursor = connection.execute(
            """INSERT INTO audit_log
               (stamp, actor_id, action, target, outcome, prev_hash, entry_hash)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                stamp, actor_id, action, target, outcome,
                head["head_hash"], entry_hash,
            ),
        )
        entry_count = head["entry_count"] + 1
        connection.execute(
            "UPDATE audit_head SET entry_count = ?, head_hash = ?, head_mac = ? WHERE id = 1",
            (
                entry_count,
                entry_hash,
                _head_digest(settings.audit_key, entry_count, entry_hash),
            ),
        )
        if owns_connection:
            connection.commit()
        return int(cursor.lastrowid)
    except Exception:
        if owns_connection:
            connection.rollback()
        raise
    finally:
        if owns_connection:
            connection.close()


def verify_chain(database_path=None):
    settings = get_settings()
    with get_connection(database_path) as connection:
        rows = connection.execute("SELECT * FROM audit_log ORDER BY id").fetchall()
        head = connection.execute("SELECT * FROM audit_head WHERE id = 1").fetchone()
    previous = ""
    for row in rows:
        entry = {
            "stamp": row["stamp"],
            "actor_id": row["actor_id"],
            "action": row["action"],
            "target": row["target"],
            "outcome": row["outcome"],
            "prev_hash": row["prev_hash"],
        }
        expected = _digest(settings.audit_key, entry)
        if row["prev_hash"] != previous or not hmac.compare_digest(row["entry_hash"], expected):
            return {"valid": False, "first_bad_entry": row["id"]}
        previous = row["entry_hash"]
    if head is None or (
        not isinstance(head["entry_count"], int)
        or not isinstance(head["head_hash"], str)
        or not isinstance(head["head_mac"], str)
    ):
        return {"valid": False, "first_bad_entry": (rows[-1]["id"] if rows else 1)}
    if (
        head["entry_count"] != len(rows)
        or head["head_hash"] != previous
        or not hmac.compare_digest(
            head["head_mac"],
            _head_digest(settings.audit_key, head["entry_count"], head["head_hash"]),
        )
    ):
        return {"valid": False, "first_bad_entry": (rows[-1]["id"] if rows else 1)}
    return {"valid": True, "first_bad_entry": None}
