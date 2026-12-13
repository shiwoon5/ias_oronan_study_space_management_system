from app.audit import log_event, verify_chain
from app.db import backup_database, get_connection, restore_database
from conftest import create_user


def test_backup_restore_to_separate_database_preserves_rows_and_hash(database, tmp_path):
    actor = create_user("Admin", "backup_admin")
    log_event(actor, "backup.test", "row")
    backup = tmp_path / "backup.sqlite3"
    restored = tmp_path / "restored.sqlite3"
    backup_database(backup)
    restore_database(backup, restored)
    with get_connection() as connection:
        source_count = connection.execute("SELECT COUNT(*) AS n FROM audit_log").fetchone()["n"]
        source_head = connection.execute("SELECT head_hash FROM audit_head WHERE id=1").fetchone()["head_hash"]
    with get_connection(restored) as connection:
        user_count = connection.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        audit_count = connection.execute("SELECT COUNT(*) AS n FROM audit_log").fetchone()["n"]
        head = connection.execute("SELECT head_hash FROM audit_head WHERE id=1").fetchone()["head_hash"]
    assert user_count == 1
    assert audit_count == source_count == 1
    assert head == source_head
    from app.audit import verify_chain
    assert verify_chain(restored)["valid"] is True
