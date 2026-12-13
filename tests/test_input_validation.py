import pytest

from app.services import incident_service, reservation_service, user_service
from conftest import create_user


@pytest.mark.parametrize(
    "username",
    ["", "   ", "a" * 81, "bad username", "bad/name"],
)
def test_guest_registration_rejects_invalid_usernames(database, username):
    with pytest.raises(ValueError, match="Username"):
        user_service.register_guest(username, "SafePassword!2026")


def test_guest_registration_rejects_invalid_email_and_duplicate_username(database):
    with pytest.raises(ValueError, match="email"):
        user_service.register_guest("valid_user", "SafePassword!2026", "not-an-email")
    user_service.register_guest("duplicate_user", "SafePassword!2026")
    with pytest.raises(ValueError, match="already exists"):
        user_service.register_guest("duplicate_user", "SafePassword!2026")
    with pytest.raises(ValueError, match="username"):
        user_service.register_guest("safe_user", "SafePassword!2026safe_user")


def test_create_and_update_user_validate_identity(database):
    admin = create_user("Admin", "validation_admin")
    with pytest.raises(ValueError, match="email"):
        user_service.create_user(
            admin,
            "new_user",
            "SafePassword!2026",
            "SafePassword!2026",
            email="invalid",
        )
    existing_username = "existing_user"
    user_service.create_user(
        admin,
        existing_username,
        "SafePassword!2026",
        "SafePassword!2026",
    )
    with pytest.raises(ValueError, match="already exists"):
        user_service.create_user(
            admin,
            existing_username,
            "SafePassword!2026",
            "SafePassword!2026",
        )
    with pytest.raises(ValueError, match="Username"):
        user_service.update_profile(admin, "bad username", "a@example.com")
    with pytest.raises(ValueError, match="email"):
        user_service.update_profile(admin, "validation_admin", "invalid")
    with pytest.raises(ValueError, match="already exists"):
        user_service.update_profile(admin, existing_username, "a@example.com")


def test_services_enforce_room_and_narrative_limits(database):
    member = create_user("Member", "limits_member")
    with pytest.raises(ValueError, match="room"):
        reservation_service.create(
            member,
            "r" * (reservation_service.MAX_ROOM_LENGTH + 1),
            "2026-12-20T09:00:00+00:00",
            "2026-12-20T10:00:00+00:00",
        )
    with pytest.raises(ValueError, match="room"):
        reservation_service.create(
            member,
            None,
            "2026-12-20T09:00:00+00:00",
            "2026-12-20T10:00:00+00:00",
        )
    with pytest.raises(ValueError, match="narrative"):
        incident_service.create(
            member, "x" * (incident_service.MAX_NARRATIVE_LENGTH + 1)
        )
    with pytest.raises(ValueError, match="narrative"):
        incident_service.create(member, "   ")
    with pytest.raises(ValueError, match="narrative"):
        incident_service.create(member, None)
