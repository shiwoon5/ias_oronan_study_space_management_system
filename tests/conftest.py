import os
import pytest

from app.db import get_connection, init_schema


@pytest.fixture
def database(tmp_path, monkeypatch):
    database_path = tmp_path / "test.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(database_path))
    monkeypatch.setenv("JWT_SECRET", "test-secret-value-that-is-at-least-32-bytes-long")
    monkeypatch.setenv("AUDIT_KEY", "test-audit-key-that-is-at-least-32-bytes-long")
    monkeypatch.setenv("FIELD_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=")
    init_schema(database_path)
    return database_path


def create_user(role, username, password="SafePassword!2026"):
    from app.auth import hash_password
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (username, username + "@example.invalid", hash_password(password), "2026-01-01T00:00:00+00:00"),
        )
        user_id = int(cursor.lastrowid)
        role_id = connection.execute("SELECT id FROM roles WHERE name=?", (role,)).fetchone()["id"]
        connection.execute("INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)", (user_id, role_id))
    return user_id
