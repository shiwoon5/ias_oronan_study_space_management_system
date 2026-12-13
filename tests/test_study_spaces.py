import sqlite3
from datetime import date, datetime, timedelta, timezone

import pytest

from app.auth import login
from app.db import get_connection, init_schema
from app.services.checkin_service import check_in, check_out, current_status
from app.services.study_space_service import (
    create_space,
    list_spaces,
    update_space,
    weekly_occupancy,
)
from app.services.user_service import (
    accept_invite,
    create_guest_session,
    create_invite,
    deactivate_user,
    get_profile,
    list_invites,
    revoke_invite,
    update_profile,
)
from conftest import create_user


def test_study_space_access_capacity_and_status(database):
    admin = create_user("Admin", "space_admin")
    first = create_user("Member", "space_first")
    second = create_user("Member", "space_second")
    space_id = create_space(admin, "Main Library Hall", 1, location="North wing")

    with pytest.raises(PermissionError):
        create_space(first, "Restricted", 2)

    check_in(first, space_id)
    assert current_status(first)["space_name"] == "Main Library Hall"
    assert list_spaces(second)[0]["occupancy"] == 1
    with pytest.raises(ValueError, match="capacity"):
        check_in(second, space_id)

    with pytest.raises(ValueError, match="Capacity"):
        update_space(admin, space_id, "Main Library Hall", 0, "Open")
    update_space(admin, space_id, "Main Library Hall", 1, "Maintenance")
    with pytest.raises(ValueError, match="not available"):
        check_in(second, space_id)
    check_out(first)
    update_space(admin, space_id, "Main Library Hall", 2, "Open")
    check_in(first, space_id)
    check_in(second, space_id)
    with pytest.raises(ValueError, match="Capacity cannot be lower"):
        update_space(admin, space_id, "Main Library Hall", 1, "Open")


def test_weekly_calendar_returns_aggregate_occupancy_only(database):
    admin = create_user("Admin", "calendar_admin")
    auditor = create_user("Auditor", "calendar_auditor")
    member = create_user("Member", "calendar_member")
    other_member = create_user("Member", "calendar_other_member")
    space_id = create_space(admin, "Quiet Room", 4)
    monday = date.today() - timedelta(days=date.today().weekday())
    start = datetime.combine(monday, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=10)
    end = start + timedelta(minutes=30)
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO check_ins (owner_id, space_id, checked_in_at, checked_out_at)
               VALUES (?, ?, ?, ?)""",
            (member, space_id, start.isoformat(), end.isoformat()),
        )
        connection.execute(
            """INSERT INTO check_ins (owner_id, space_id, checked_in_at, checked_out_at)
               VALUES (?, ?, ?, ?)""",
            (other_member, space_id, end.isoformat(), (end + timedelta(minutes=30)).isoformat()),
        )

    calendar = weekly_occupancy(auditor, monday.isoformat())
    space = calendar["spaces"][0]
    assert space["name"] == "Quiet Room"
    assert space["days"][0]["slots"][10]["occupancy"] == 1
    assert not any("username" in item for item in space)
    with pytest.raises(PermissionError):
        weekly_occupancy(member, monday.isoformat())


def test_profile_private_fields_are_encrypted_at_rest(database):
    member = create_user("Member", "profile_member")
    update_profile(
        member,
        "profile_member",
        "profile@example.invalid",
        "STU-2468",
        "Computer Science",
        "555-0101",
        "I enjoy quiet study spaces.",
    )

    profile = get_profile(member)
    assert profile["student_id"] == "STU-2468"
    assert profile["department"] == "Computer Science"
    assert profile["phone"] == "555-0101"
    assert profile["bio"] == "I enjoy quiet study spaces."
    with get_connection() as connection:
        stored = connection.execute(
            """SELECT student_id_enc, department_enc, phone_enc, bio_enc
               FROM users WHERE id=?""",
            (member,),
        ).fetchone()
    assert "STU-2468" not in stored["student_id_enc"]
    assert "Computer Science" not in stored["department_enc"]
    assert "555-0101" not in stored["phone_enc"]
    assert "quiet study spaces" not in stored["bio_enc"]


def test_deactivating_a_user_closes_their_active_space_session(database):
    admin = create_user("Admin", "deactivation_admin")
    member = create_user("Member", "deactivation_member")
    space_id = create_space(admin, "Closing Space", 2)
    check_in(member, space_id)

    deactivate_user(admin, member, "SafePassword!2026")

    with get_connection() as connection:
        row = connection.execute(
            """SELECT checked_out_at FROM check_ins
               WHERE owner_id=? AND space_id=?""",
            (member, space_id),
        ).fetchone()
    assert row["checked_out_at"] is not None


def test_invitation_is_email_bound_single_use_and_role_scoped(database):
    admin = create_user("Admin", "invite_admin")
    invite = create_invite(
        admin,
        "new.student@example.invalid",
        "Member",
        "SafePassword!2026",
    )
    with get_connection() as connection:
        stored_hash = connection.execute(
            "SELECT token_hash FROM invites"
        ).fetchone()["token_hash"]
    assert stored_hash != invite["code"]

    with pytest.raises(ValueError, match="email address"):
        accept_invite(
            invite["code"],
            "new_student",
            "SafePassword!2026",
            "wrong@example.invalid",
        )
    student_id = accept_invite(
        invite["code"],
        "new_student",
        "SafePassword!2026",
        "new.student@example.invalid",
    )
    assert get_profile(student_id)["roles"] == "Member"
    assert list_invites(admin) == []
    with pytest.raises(ValueError, match="invalid, expired, or already used"):
        accept_invite(
            invite["code"],
            "another_student",
            "SafePassword!2026",
            "new.student@example.invalid",
        )


def test_continue_as_guest_creates_an_authenticated_guest_account(database):
    guest = create_guest_session()

    success, message, user_id, token = login(
        guest["username"],
        guest["password"],
    )

    assert success is True
    assert message == "Login successful."
    assert user_id is not None
    assert token

    with get_connection() as connection:
        role = connection.execute(
            """SELECT r.name FROM user_roles ur JOIN roles r ON r.id=ur.role_id
               WHERE ur.user_id=?""",
            (user_id,),
        ).fetchone()["name"]
    assert role == "Guest"


def test_admin_can_revoke_an_unused_invitation(database):
    admin = create_user("Admin", "revoke_invite_admin")
    invite = create_invite(admin, "", "Guest", "SafePassword!2026")
    pending = list_invites(admin)
    assert len(pending) == 1

    revoke_invite(admin, pending[0]["id"], "SafePassword!2026")

    assert list_invites(admin) == []
    with pytest.raises(ValueError, match="invalid, expired, or already used"):
        accept_invite(invite["code"], "revoked_guest", "SafePassword!2026")


def test_schema_upgrade_adds_space_and_profile_columns(database, tmp_path):
    old_database = tmp_path / "old.sqlite3"
    with sqlite3.connect(old_database) as connection:
        connection.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                failed_count INTEGER NOT NULL DEFAULT 0,
                locked_until TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE check_ins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL REFERENCES users(id),
                checked_in_at TEXT NOT NULL,
                checked_out_at TEXT
            );
            """
        )

    init_schema(old_database)
    with get_connection(old_database) as connection:
        user_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(users)")
        }
        checkin_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(check_ins)")
        }
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert {"student_id_enc", "department_enc", "phone_enc", "bio_enc"} <= user_columns
    assert "space_id" in checkin_columns
    assert {"study_spaces", "invites"} <= tables
