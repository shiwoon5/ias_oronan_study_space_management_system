"""SQLite connection, schema initialization, and safe database maintenance."""

import sqlite3
from pathlib import Path
from typing import Optional, Union

from app.config import get_settings

DatabasePath = Union[str, Path]


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def get_connection(database_path: Optional[DatabasePath] = None) -> sqlite3.Connection:
    path = Path(database_path) if database_path is not None else get_settings().database_path
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=10, factory=ClosingConnection)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_schema(database_path: Optional[DatabasePath] = None) -> None:
    schema_path = Path(__file__).resolve().parent.parent / "data" / "schema.sql"
    with schema_path.open("r", encoding="utf-8") as schema_file:
        schema = schema_file.read()
    with get_connection(database_path) as connection:
        connection.executescript(schema)
        migrations = {
            "users": {
                "student_id_enc": "TEXT NOT NULL DEFAULT ''",
                "department_enc": "TEXT NOT NULL DEFAULT ''",
                "phone_enc": "TEXT NOT NULL DEFAULT ''",
                "bio_enc": "TEXT NOT NULL DEFAULT ''",
            },
            "check_ins": {
                "space_id": "INTEGER REFERENCES study_spaces(id) ON DELETE SET NULL",
            },
        }
        for table, definitions in migrations.items():
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info({})".format(table))
            }
            for name, definition in definitions.items():
                if name not in columns:
                    connection.execute(
                        "ALTER TABLE {} ADD COLUMN {} {}".format(table, name, definition)
                    )
        connection.execute(
            """CREATE INDEX IF NOT EXISTS idx_check_ins_space_time
               ON check_ins(space_id, checked_in_at, checked_out_at)"""
        )
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(audit_head)")
        }
        if "head_mac" not in columns:
            connection.execute(
                "ALTER TABLE audit_head ADD COLUMN head_mac TEXT NOT NULL DEFAULT ''"
            )
        head = connection.execute(
            "SELECT entry_count, head_hash, head_mac FROM audit_head WHERE id=1"
        ).fetchone()
        if head and not head["head_mac"]:
            from app.audit import _digest, _head_digest
            from app.config import get_settings

            settings = get_settings()
            rows = connection.execute("SELECT * FROM audit_log ORDER BY id").fetchall()
            previous = ""
            valid = True
            for row in rows:
                entry = {
                    "stamp": row["stamp"],
                    "actor_id": row["actor_id"],
                    "action": row["action"],
                    "target": row["target"],
                    "outcome": row["outcome"],
                    "prev_hash": row["prev_hash"],
                }
                if row["prev_hash"] != previous or row["entry_hash"] != _digest(
                    settings.audit_key, entry
                ):
                    valid = False
                    break
                previous = row["entry_hash"]
            if (
                valid
                and head["entry_count"] == len(rows)
                and head["head_hash"] == previous
            ):
                connection.execute(
                    "UPDATE audit_head SET head_mac=? WHERE id=1",
                    (
                        _head_digest(
                            settings.audit_key, head["entry_count"], head["head_hash"]
                        ),
                    ),
                )


def backup_database(destination: DatabasePath) -> None:
    source_path = get_settings().database_path
    destination_path = Path(destination)
    if source_path.resolve() == destination_path.resolve():
        raise ValueError("Backup destination must differ from the application database.")
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    with get_connection(source_path) as source, get_connection(destination_path) as target:
        source.backup(target)


def restore_database(backup_path: DatabasePath, test_database_path: DatabasePath) -> None:
    """Restore a backup only into the explicitly supplied test database."""
    backup_path = Path(backup_path)
    test_database_path = Path(test_database_path)
    if not backup_path.is_file():
        raise FileNotFoundError("Backup database does not exist.")
    if backup_path.resolve() == test_database_path.resolve():
        raise ValueError("The test database must be separate from the backup.")
    if test_database_path.resolve() == get_settings().database_path.resolve():
        raise ValueError("Restore target cannot be the configured application database.")
    with get_connection(backup_path) as source, get_connection(test_database_path) as target:
        source.backup(target)
