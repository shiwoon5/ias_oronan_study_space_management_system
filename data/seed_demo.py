"""Create fictional demo records and an initial administrator interactively."""

import getpass
import os
from datetime import datetime, timedelta, timezone

from app.auth import hash_password
from app.db import get_connection, init_schema


def main():
    init_schema()
    username = os.environ.get("DEMO_ADMIN_USERNAME", "admin")
    password = os.environ.get("DEMO_ADMIN_PASSWORD") or getpass.getpass("Initial admin password: ")
    password_hash = hash_password(password, username)
    now = datetime.now(timezone.utc)
    with get_connection() as connection:
        existing = connection.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        if existing:
            raise RuntimeError("The requested initial admin username already exists.")
        cursor = connection.execute(
            "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (username, "admin@example.invalid", password_hash, now.isoformat()),
        )
        admin_id = int(cursor.lastrowid)
        admin_role = connection.execute("SELECT id FROM roles WHERE name='Admin'").fetchone()
        connection.execute("INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)", (admin_id, admin_role["id"]))

        demo_id = None
        if not connection.execute("SELECT 1 FROM users WHERE username='demo_member'").fetchone():
            member_password = os.environ.get("DEMO_MEMBER_PASSWORD") or getpass.getpass(
                "Fictional demo member password (12+ characters): "
            )
            member_hash = hash_password(member_password, "demo_member")
            member = connection.execute(
                "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                ("demo_member", "member@example.invalid", member_hash, now.isoformat()),
            )
            demo_id = int(member.lastrowid)
            role = connection.execute("SELECT id FROM roles WHERE name='Member'").fetchone()
            connection.execute("INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)", (demo_id, role["id"]))
            connection.execute(
                "INSERT INTO reservations (owner_id, room, starts_at, ends_at) VALUES (?, ?, ?, ?)",
                (demo_id, "Demo Room A", (now + timedelta(days=1)).isoformat(), (now + timedelta(days=1, hours=1)).isoformat()),
            )
    print("Created fictional demo administrator and member records.")


if __name__ == "__main__":
    main()
