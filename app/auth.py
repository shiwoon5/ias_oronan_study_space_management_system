"""Password hashing, login lockout, and revocable JWT sessions."""

import bcrypt
import jwt
import secrets
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.audit import log_event
from app.config import get_settings
from app.db import get_connection

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15
TOKEN_MINUTES = 20
GENERIC_LOGIN_MESSAGE = "Invalid username or password."
_DUMMY_HASH = b"$2b$12$4sV5eA1FmNUmIh5jQkXWQO8z4eM1G0HUJZxH5nV7oMxWbM9Tz4LdK"
_BLOCKLIST_PATH = Path(__file__).resolve().parent.parent / "data" / "common_passwords.txt"
_BLOCKLIST = {
    line.strip().lower()
    for line in _BLOCKLIST_PATH.read_text(encoding="utf-8").splitlines()
    if line.strip()
}


def validate_password(password: str, username: str = "") -> None:
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters.")
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be no more than 72 UTF-8 bytes.")
    if password.strip().lower() in _BLOCKLIST:
        raise ValueError("Choose a password that is not commonly used.")
    if username and len(username) >= 3 and username.casefold() in password.casefold():
        raise ValueError("Password must not contain your username.")


def hash_password(password: str, username: str = "") -> str:
    validate_password(password, username)
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password_hash(password: str, encoded_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), encoded_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def verify_user_password(user_id: int, password: str) -> bool:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT password_hash, active FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return bool(row and row["active"] and verify_password_hash(password, row["password_hash"]))


def _issue_token(connection, user_id: int) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=TOKEN_MINUTES)
    token_id = secrets.token_urlsafe(24)
    token = jwt.encode(
        {"sub": str(user_id), "jti": token_id, "iat": now, "exp": expires},
        settings.jwt_secret,
        algorithm="HS256",
    )
    connection.execute(
        "INSERT INTO auth_sessions (jti, user_id, expires_at, revoked) VALUES (?, ?, ?, 0)",
        (token_id, user_id, expires.isoformat()),
    )
    return token


def login(username: str, password: str):
    key = (username or "").strip()
    now = datetime.now(timezone.utc)
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, password_hash, active, failed_count, locked_until FROM users WHERE username = ?",
            (key,),
        ).fetchone()
        encoded_hash = row["password_hash"] if row else _DUMMY_HASH.decode("ascii")
        password_ok = verify_password_hash(password or "", encoded_hash)
        locked = bool(row and row["locked_until"] and
                      datetime.fromisoformat(row["locked_until"]) > now)
        lock_expired = bool(row and row["locked_until"] and not locked)
        if lock_expired:
            connection.execute(
                "UPDATE users SET failed_count=0, locked_until=NULL WHERE id=?",
                (row["id"],),
            )
        if row is None or not row["active"] or locked or not password_ok:
            if row and row["active"] and not locked:
                failed_count = (0 if lock_expired else row["failed_count"]) + 1
                locked_until = (
                    (now + timedelta(minutes=LOCKOUT_MINUTES)).isoformat()
                    if failed_count >= MAX_FAILED_ATTEMPTS else None
                )
                connection.execute(
                    "UPDATE users SET failed_count = ?, locked_until = ? WHERE id = ?",
                    (failed_count, locked_until, row["id"]),
                )
            log_event(
                row["id"] if row else None,
                "login",
                str(row["id"]) if row else "unknown_user",
                "DENY",
                connection,
            )
            connection.commit()
            return False, GENERIC_LOGIN_MESSAGE, None, None

        connection.execute(
            "UPDATE users SET failed_count = 0, locked_until = NULL WHERE id = ?",
            (row["id"],),
        )
        token = _issue_token(connection, row["id"])
        log_event(row["id"], "login", str(row["id"]), "SUCCESS", connection)
        connection.commit()
        return True, "Login successful.", int(row["id"]), token


def validate_token(token: str) -> Optional[dict]:
    try:
        settings = get_settings()
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "jti"]},
        )
        with get_connection() as connection:
            session = connection.execute(
                """SELECT 1 FROM auth_sessions
                   WHERE jti = ? AND user_id = ? AND revoked = 0 AND expires_at > ?""",
                (claims["jti"], int(claims["sub"]), datetime.now(timezone.utc).isoformat()),
            ).fetchone()
            active = connection.execute(
                "SELECT 1 FROM users WHERE id = ? AND active = 1", (int(claims["sub"]),)
            ).fetchone()
        return claims if session and active else None
    except (jwt.PyJWTError, KeyError, TypeError, ValueError, RuntimeError):
        return None


def logout(token: str) -> None:
    settings = get_settings()
    claims = jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=["HS256"],
        options={"require": ["sub", "jti"], "verify_exp": False},
    )
    user_id = int(claims["sub"])
    with get_connection() as connection:
        connection.execute("UPDATE auth_sessions SET revoked = 1 WHERE jti = ?", (claims["jti"],))
        log_event(user_id, "logout", "session", "SUCCESS", connection)
