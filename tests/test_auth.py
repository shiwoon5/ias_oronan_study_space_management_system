from datetime import datetime, timedelta, timezone

import jwt
import pytest

import app.auth as auth
from app.config import get_settings
from app.db import get_connection
from app.services.user_service import register_guest
from conftest import create_user


@pytest.mark.parametrize("password", ["short", "password1234", "é" * 37])
def test_password_policy_rejects_short_blocklisted_and_over_72_bytes(database, password):
    with pytest.raises(ValueError):
        auth.validate_password(password)


def test_login_failures_are_generic_and_unknown_user_uses_dummy_hash(database, monkeypatch):
    user_id = register_guest("login_user", "CorrectHorse!Battery7", "login@example.invalid")
    results = []
    for username, password in (
        ("missing_user", "wrong-password"),
        ("login_user", "wrong-password"),
    ):
        results.append(auth.login(username, password)[:2])
    assert results[0] == results[1] == (False, auth.GENERIC_LOGIN_MESSAGE)

    observed = []
    original = auth.verify_password_hash

    def spy(password, encoded_hash):
        observed.append(encoded_hash)
        return original(password, encoded_hash)

    monkeypatch.setattr(auth, "verify_password_hash", spy)
    auth.login("still_missing", "wrong-password")
    assert observed[-1] == auth._DUMMY_HASH.decode("ascii")
    with get_connection() as connection:
        connection.execute("UPDATE users SET active=0 WHERE id=?", (user_id,))
    assert auth.login("login_user", "CorrectHorse!Battery7")[:2] == (
        False, auth.GENERIC_LOGIN_MESSAGE
    )


def test_lockout_and_unlock_on_success(database):
    user_id = register_guest("lock_user", "CorrectHorse!Battery7")
    for _ in range(auth.MAX_FAILED_ATTEMPTS):
        auth.login("lock_user", "incorrect-password")
    with get_connection() as connection:
        row = connection.execute("SELECT locked_until FROM users WHERE id=?", (user_id,)).fetchone()
    assert row["locked_until"] is not None
    assert auth.login("lock_user", "CorrectHorse!Battery7")[:2] == (
        False, auth.GENERIC_LOGIN_MESSAGE
    )
    with get_connection() as connection:
        connection.execute("UPDATE users SET locked_until=NULL, failed_count=0 WHERE id=?", (user_id,))
    success, _, logged_in_id, token = auth.login("lock_user", "CorrectHorse!Battery7")
    assert success and logged_in_id == user_id and auth.validate_token(token)
    with get_connection() as connection:
        event = connection.execute(
            "SELECT target FROM audit_log WHERE action='login' AND outcome='SUCCESS'"
        ).fetchone()
    assert event["target"] == str(user_id)
    auth.logout(token)
    assert auth.validate_token(token) is None


def test_expired_lockout_resets_failure_counter(database):
    user_id = register_guest("expired_lock", "CorrectHorse!Battery7")
    with get_connection() as connection:
        connection.execute(
            "UPDATE users SET failed_count=4, locked_until=? WHERE id=?",
            (
                (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
                user_id,
            ),
        )
    auth.login("expired_lock", "incorrect-password")
    with get_connection() as connection:
        row = connection.execute(
            "SELECT failed_count, locked_until FROM users WHERE id=?", (user_id,)
        ).fetchone()
    assert row["failed_count"] == 1
    assert row["locked_until"] is None


def test_unknown_username_is_not_written_to_audit_log(database):
    secret_username = "secret-looking-user-49e1"
    auth.login(secret_username, "incorrect-password")
    with get_connection() as connection:
        rows = connection.execute("SELECT * FROM audit_log").fetchall()
    assert all(secret_username not in str(tuple(row)) for row in rows)
    assert rows[-1]["target"] == "unknown_user"


def test_expired_tampered_and_none_algorithm_tokens_are_rejected(database):
    user_id = create_user("Guest", "jwt_user")
    settings = get_settings()
    expired = jwt.encode(
        {"sub": str(user_id), "jti": "expired", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.jwt_secret,
        algorithm="HS256",
    )
    assert auth.validate_token(expired) is None
    _, _, _, valid = auth.login("jwt_user", "SafePassword!2026")
    head, payload, signature = valid.split(".")
    changed = signature[:-1] + ("A" if signature[-1] != "A" else "B")
    assert auth.validate_token(head + "." + payload + "." + changed) is None
    none_token = jwt.encode(
        {"sub": str(user_id), "jti": "none", "exp": datetime.now(timezone.utc) + timedelta(minutes=2)},
        key="",
        algorithm="none",
    )
    assert auth.validate_token(none_token) is None
