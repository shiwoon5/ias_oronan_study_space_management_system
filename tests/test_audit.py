from concurrent.futures import ThreadPoolExecutor

from app.audit import log_event, verify_chain
from app.db import get_connection
from conftest import create_user


def test_audit_chain_detects_edit_and_deletion(database):
    actor = create_user("Admin", "audit_admin")
    log_event(actor, "one", "target")
    log_event(actor, "two", "target")
    assert verify_chain()["valid"] is True
    with get_connection() as connection:
        connection.execute("UPDATE audit_log SET target='changed' WHERE id=1")
    assert verify_chain() == {"valid": False, "first_bad_entry": 1}
    with get_connection() as connection:
        connection.execute("UPDATE audit_log SET target='target' WHERE id=1")
        connection.execute("DELETE FROM audit_log WHERE id=2")
    assert verify_chain()["valid"] is False


def test_authenticated_head_detects_truncation_and_head_edit(database):
    log_event(None, "first")
    log_event(None, "second")
    log_event(None, "third")
    with get_connection() as connection:
        connection.execute("DELETE FROM audit_log WHERE id=3")
        connection.execute(
            "UPDATE audit_head SET entry_count=2, head_hash=? WHERE id=1",
            (
                connection.execute(
                    "SELECT entry_hash FROM audit_log WHERE id=2"
                ).fetchone()["entry_hash"],
            ),
        )
    assert verify_chain()["valid"] is False


def test_concurrent_events_preserve_a_single_audit_chain(database):
    def write_events(worker):
        for index in range(50):
            log_event(None, "concurrent", "{}:{}".format(worker, index))

    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(write_events, (1, 2)))
    assert verify_chain() == {"valid": True, "first_bad_entry": None}
