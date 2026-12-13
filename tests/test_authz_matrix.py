import pytest

from app.db import get_connection
from app.rbac import has_permission, PermissionDenied
from app.services.audit_service import read_log
from app.services import checkin_service, incident_service, reservation_service, user_service
from app.services.study_space_service import create_space
from conftest import create_user


PERMISSIONS = {
    "users:read", "users:create", "users:update", "users:deactivate", "users:assign_role",
    "users:invite",
    "checkins:create", "checkins:read_own", "checkins:read_all", "checkins:checkout_own", "checkins:checkout_any",
    "spaces:read", "spaces:manage", "calendar:read",
    "reservations:create", "reservations:read_own", "reservations:read_all", "reservations:cancel_own", "reservations:cancel_any",
    "incidents:create", "incidents:read", "incidents:resolve", "audit:read", "audit:verify",
}
EXPECTED = {
    "Guest": {
        "checkins:create", "checkins:read_own", "checkins:checkout_own",
        "reservations:create", "reservations:read_own", "reservations:cancel_own",
        "users:update", "spaces:read",
    },
    "Member": {
        "checkins:create", "checkins:read_own", "checkins:checkout_own",
        "reservations:create", "reservations:read_own", "reservations:cancel_own",
        "incidents:create", "users:update", "spaces:read",
    },
    "Admin": PERMISSIONS,
    "Auditor": {
        "checkins:read_all", "reservations:read_all", "incidents:read",
        "audit:read", "audit:verify", "spaces:read", "calendar:read",
    },
}


@pytest.mark.parametrize("role", ["Guest", "Member", "Admin", "Auditor"])
def test_complete_role_permission_matrix(database, role):
    user_id = create_user(role, "matrix_" + role.lower())
    assert len(PERMISSIONS) == 24
    for permission in PERMISSIONS:
        assert has_permission(user_id, permission) is (permission in EXPECTED[role])


def test_deactivated_user_and_unknown_permission_are_denied(database):
    user_id = create_user("Admin", "inactive_admin")
    with get_connection() as connection:
        connection.execute("UPDATE users SET active=0 WHERE id=?", (user_id,))
    assert has_permission(user_id, "users:read") is False
    assert has_permission(user_id, "permissions:not_real") is False
    with get_connection() as connection:
        denied = connection.execute(
            "SELECT outcome FROM audit_log WHERE action='permissions:not_real'"
        ).fetchone()
    assert denied["outcome"] == "DENY"


def test_ownership_blocks_other_members(database):
    owner = create_user("Member", "member_owner")
    other = create_user("Member", "member_other")
    admin = create_user("Admin", "checkin_admin")
    space_id = create_space(admin, "Test Study Space", 10)
    checkin_service.check_in(owner, space_id)
    assert checkin_service.list_checkins(other) == []
    with pytest.raises(PermissionDenied):
        checkin_service.check_out(other, user_id=owner)
    reservation_id = reservation_service.create(
        owner, "Room A", "2026-12-20T09:00:00+00:00", "2026-12-20T10:00:00+00:00"
    )
    with pytest.raises(PermissionDenied):
        reservation_service.cancel(other, reservation_id)
    reservation_admin = create_user("Admin", "reservation_admin")
    reservation_service.cancel(reservation_admin, reservation_id)
    with pytest.raises(ValueError, match="not active"):
        reservation_service.cancel(owner, reservation_id)


@pytest.mark.parametrize(
    ("role", "expected_keys"),
    [
        ("Guest", {"my_checkins", "my_hours", "recent_checkins", "active_session", "study_spaces"}),
        ("Member", {"my_checkins", "my_hours", "recent_checkins", "active_session", "study_spaces"}),
        ("Admin", {"my_checkins", "my_hours", "recent_checkins", "active_session", "active_checkins", "admin_summary", "active_sessions", "study_spaces"}),
        ("Auditor", {"active_checkins", "study_spaces"}),
    ],
)
def test_dashboard_only_returns_permitted_sections(database, role, expected_keys):
    from app.services.dashboard_service import overview

    user_id = create_user(role, "dashboard_" + role.lower())
    assert set(overview(user_id)) == expected_keys


def test_auditor_can_read_but_not_write_and_admin_cannot_self_escalate(database):
    auditor = create_user("Auditor", "auditor_user")
    assert isinstance(read_log(auditor), list)
    with pytest.raises(PermissionError):
        checkin_service.check_in(auditor)
    with pytest.raises(PermissionError):
        incident_service.create(auditor, "Not permitted")
    admin = create_user("Admin", "admin_user")
    with pytest.raises(PermissionError):
        user_service.assign_role(admin, admin, "Guest", "SafePassword!2026")


def test_incident_reporter_cannot_resolve_own_report(database):
    reporter = create_user("Admin", "incident_reporter")
    admin = create_user("Admin", "incident_admin")
    incident_id = incident_service.create(reporter, "Fictional report")
    with pytest.raises(PermissionError):
        incident_service.resolve(reporter, incident_id)
    incident_service.resolve(admin, incident_id)


def test_last_admin_cannot_be_removed_and_unauthenticated_is_denied(database):
    admin = create_user("Admin", "only_admin")
    with pytest.raises(PermissionError):
        user_service.deactivate_user(admin, admin, "SafePassword!2026")
    with pytest.raises(PermissionError):
        checkin_service.check_in(0)


def test_auditor_role_is_exclusive(database):
    admin = create_user("Admin", "role_admin")
    member = create_user("Member", "role_member")
    auditor = create_user("Auditor", "role_auditor")
    user_service.assign_role(admin, member, "Auditor", "SafePassword!2026")
    assert has_permission(member, "audit:read") is True
    assert has_permission(member, "users:update") is False
    user_service.assign_role(admin, auditor, "Member", "SafePassword!2026")
    assert has_permission(auditor, "audit:read") is False
    assert has_permission(auditor, "users:update") is True
