"""User account and role operations."""

import re
import hashlib
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.audit import log_event
from app.auth import hash_password, verify_user_password
from app.crypto import decrypt, encrypt
from app.db import get_connection
from app.rbac import PermissionDenied, has_permission, require_permission

USERNAME_MAX_LENGTH = 80
EMAIL_MAX_LENGTH = 254
STUDENT_ID_MAX_LENGTH = 80
DEPARTMENT_MAX_LENGTH = 120
PHONE_MAX_LENGTH = 40
BIO_MAX_LENGTH = 500
INVITE_LIFETIME = timedelta(days=7)
_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_identity(username: str, email: str) -> tuple[str, str]:
    if not isinstance(username, str):
        raise ValueError("Username must be 1-80 characters using letters, numbers, '.', '_' or '-'.")
    username = username.strip()
    if (
        not username
        or len(username) > USERNAME_MAX_LENGTH
        or not _USERNAME_PATTERN.fullmatch(username)
    ):
        raise ValueError("Username must be 1-80 characters using letters, numbers, '.', '_' or '-'.")
    if not isinstance(email, str):
        raise ValueError("Enter a valid email address.")
    email = email.strip()
    if email and (
        len(email) > EMAIL_MAX_LENGTH or not _EMAIL_PATTERN.fullmatch(email)
    ):
        raise ValueError("Enter a valid email address.")
    return username, email


def _reauthenticate(actor_id: int, password: str, action: str, target: str) -> None:
    if not verify_user_password(actor_id, password):
        log_event(actor_id, action, target, "DENY")
        raise PermissionDenied("Re-authentication failed.")


def _validate_profile_fields(student_id, department, phone, bio):
    fields = (
        ("Student ID", student_id, STUDENT_ID_MAX_LENGTH),
        ("Department", department, DEPARTMENT_MAX_LENGTH),
        ("Phone", phone, PHONE_MAX_LENGTH),
        ("Bio", bio, BIO_MAX_LENGTH),
    )
    for label, value, maximum in fields:
        if not isinstance(value, str) or len(value.strip()) > maximum:
            raise ValueError("{} must be no more than {} characters.".format(label, maximum))
    return tuple(value.strip() for _, value, _ in fields)


def _encrypt_optional(value):
    return encrypt(value) if value else ""


def _decrypt_optional(value):
    return decrypt(value) if value else ""


def _invite_digest(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def register_guest(username: str, password: str, email: str = "") -> int:
    username, email = _validate_identity(username, email)
    password_hash = hash_password(password, username)
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (username, email, password_hash, datetime.now(timezone.utc).isoformat()),
            )
            user_id = int(cursor.lastrowid)
            guest_role = connection.execute("SELECT id FROM roles WHERE name = 'Guest'").fetchone()
            connection.execute("INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)", (user_id, guest_role["id"]))
            log_event(user_id, "user.register", str(user_id), "SUCCESS", connection)
    except sqlite3.IntegrityError as exc:
        raise ValueError("Username already exists.") from exc
    return user_id


def create_guest_session() -> dict:
    """Create and return credentials for a unique, disposable-style Guest account."""
    while True:
        username = "Guest-" + secrets.token_hex(5)
        try:
            password = secrets.token_urlsafe(24)
            register_guest(username, password, "")
            return {"username": username, "password": password}
        except ValueError as exc:
            if "Username already exists" not in str(exc):
                raise


def create_invite(actor_id, email, role, reauth_password):
    require_permission(actor_id, "users:invite", "user_service")
    if not isinstance(email, str):
        log_event(actor_id, "user.invite.create", "invalid_email", "DENY")
        raise ValueError("Enter a valid email address.")
    email = email.strip()
    _reauthenticate(actor_id, reauth_password, "user.invite.create", "invitation")
    if email and (
        len(email) > EMAIL_MAX_LENGTH or not _EMAIL_PATTERN.fullmatch(email)
    ):
        log_event(actor_id, "user.invite.create", "invalid_email", "DENY")
        raise ValueError("Enter a valid email address.")
    if not isinstance(role, str):
        log_event(actor_id, "user.invite.create", "invalid_role", "DENY")
        raise ValueError("Choose a valid role.")
    code = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    with get_connection() as connection:
        role_row = connection.execute(
            "SELECT id FROM roles WHERE name=?", (role,)
        ).fetchone()
        if role_row is None:
            log_event(actor_id, "user.invite.create", role, "DENY", connection)
            connection.commit()
            raise ValueError("Choose a valid role.")
        cursor = connection.execute(
            """INSERT INTO invites
               (token_hash, email, role_id, created_by, created_at, expires_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                _invite_digest(code),
                email,
                role_row["id"],
                actor_id,
                now.isoformat(),
                (now + INVITE_LIFETIME).isoformat(),
            ),
        )
        invite_id = int(cursor.lastrowid)
        log_event(actor_id, "user.invite.create", str(invite_id), "SUCCESS", connection)
    return {"code": code, "expires_at": (now + INVITE_LIFETIME).isoformat()}


def list_invites(actor_id):
    require_permission(actor_id, "users:read", "user_service")
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT i.id, i.email, r.name AS role, i.created_at, i.expires_at
               FROM invites i JOIN roles r ON r.id=i.role_id
               WHERE i.used_at IS NULL AND i.revoked_at IS NULL AND i.expires_at > ?
               ORDER BY i.created_at DESC""",
            (now,),
        ).fetchall()
    log_event(actor_id, "user.invite.read", "pending", "SUCCESS")
    return [dict(row) for row in rows]


def revoke_invite(actor_id, invite_id, reauth_password):
    require_permission(actor_id, "users:invite", "user_service")
    _reauthenticate(actor_id, reauth_password, "user.invite.revoke", str(invite_id))
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        row = connection.execute(
            """SELECT used_at, revoked_at, expires_at FROM invites WHERE id=?""",
            (invite_id,),
        ).fetchone()
        if (
            row is None
            or row["used_at"] is not None
            or row["revoked_at"] is not None
            or row["expires_at"] <= now
        ):
            log_event(actor_id, "user.invite.revoke", str(invite_id), "DENY", connection)
            connection.commit()
            raise ValueError("Invite is not active.")
        connection.execute(
            "UPDATE invites SET revoked_at=? WHERE id=?", (now, invite_id)
        )
        log_event(actor_id, "user.invite.revoke", str(invite_id), "SUCCESS", connection)


def accept_invite(code, username, password, email=""):
    if not isinstance(code, str) or not code.strip() or len(code) > 200:
        log_event(None, "user.invite.accept", "invalid_code", "DENY")
        raise ValueError("Enter a valid invitation code.")
    username, email = _validate_identity(username, email)
    password_hash = hash_password(password, username)
    now = datetime.now(timezone.utc)
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        invite = connection.execute(
            """SELECT i.id, i.email, i.role_id, i.expires_at, i.used_at, i.revoked_at
               FROM invites i WHERE i.token_hash=?""",
            (_invite_digest(code.strip()),),
        ).fetchone()
        if (
            invite is None
            or invite["used_at"] is not None
            or invite["revoked_at"] is not None
            or invite["expires_at"] <= now.isoformat()
        ):
            log_event(None, "user.invite.accept", "invalid_or_expired", "DENY", connection)
            connection.commit()
            raise ValueError("Invitation code is invalid, expired, or already used.")
        if invite["email"] and email and invite["email"].casefold() != email.casefold():
            log_event(None, "user.invite.accept", str(invite["id"]), "DENY", connection)
            connection.commit()
            raise ValueError("Use the email address this invitation was issued to.")
        email = email or invite["email"]
        try:
            cursor = connection.execute(
                """INSERT INTO users (username, email, password_hash, created_at)
                   VALUES (?, ?, ?, ?)""",
                (username, email, password_hash, now.isoformat()),
            )
        except sqlite3.IntegrityError as exc:
            log_event(None, "user.invite.accept", username, "DENY", connection)
            connection.commit()
            raise ValueError("Username already exists.") from exc
        user_id = int(cursor.lastrowid)
        connection.execute(
            "INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)",
            (user_id, invite["role_id"]),
        )
        connection.execute(
            "UPDATE invites SET used_at=?, used_by=? WHERE id=?",
            (now.isoformat(), user_id, invite["id"]),
        )
        log_event(user_id, "user.invite.accept", str(invite["id"]), "SUCCESS", connection)
    return user_id


def list_users(actor_id: int, role: Optional[str] = None, status: Optional[str] = None, query: Optional[str] = None):
    require_permission(actor_id, "users:read", "user_service")
    sql = """SELECT u.id, u.username, u.email, u.department_enc, u.active, u.failed_count, u.locked_until,
                    u.created_at, GROUP_CONCAT(r.name, ', ') AS roles
             FROM users u LEFT JOIN user_roles ur ON ur.user_id = u.id
             LEFT JOIN roles r ON r.id = ur.role_id"""
    clauses = []
    params = []
    if role and role != "All Roles":
        clauses.append("EXISTS (SELECT 1 FROM user_roles x JOIN roles y ON y.id=x.role_id WHERE x.user_id=u.id AND y.name=?)")
        params.append(role)
    if status == "Active":
        clauses.append("u.active = 1")
    elif status == "Inactive":
        clauses.append("u.active = 0")
    if query:
        clauses.append("(u.username LIKE ? OR u.email LIKE ?)")
        params.extend(("%" + query.strip() + "%", "%" + query.strip() + "%"))
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " GROUP BY u.id ORDER BY u.id"
    with get_connection() as connection:
        rows = [dict(row) for row in connection.execute(sql, params).fetchall()]
    log_event(actor_id, "users:read", "user_list", "SUCCESS")
    for row in rows:
        row["department"] = _decrypt_optional(row.pop("department_enc"))
    return rows


def create_user(
    actor_id: int,
    username: str,
    password: str,
    reauth_password: str,
    role: str = "Guest",
    email: str = "",
) -> int:
    require_permission(actor_id, "users:create", "user_service")
    _reauthenticate(actor_id, reauth_password, "user.create", "new_user")
    username, email = _validate_identity(username, email)
    if role != "Guest" and not has_permission(actor_id, "users:assign_role"):
        log_event(actor_id, "user.create", "new_user", "DENY")
        raise PermissionError("Permission denied.")
    password_hash = hash_password(password, username)
    try:
        with get_connection() as connection:
            role_row = connection.execute("SELECT id FROM roles WHERE name = ?", (role,)).fetchone()
            if role_row is None:
                raise ValueError("Unknown role.")
            cursor = connection.execute(
                "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (username, email, password_hash, datetime.now(timezone.utc).isoformat()),
            )
            user_id = int(cursor.lastrowid)
            connection.execute("INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)", (user_id, role_row["id"]))
            log_event(actor_id, "user.create", str(user_id), "SUCCESS", connection)
    except sqlite3.IntegrityError as exc:
        raise ValueError("Username already exists.") from exc
    return user_id


def _is_last_admin(connection, user_id: int) -> bool:
    row = connection.execute(
        """SELECT COUNT(*) AS count FROM users u
           JOIN user_roles ur ON ur.user_id=u.id JOIN roles r ON r.id=ur.role_id
           WHERE u.active=1 AND r.name='Admin'"""
    ).fetchone()
    target_is_admin = connection.execute(
        """SELECT 1 FROM user_roles ur JOIN roles r ON r.id=ur.role_id
           WHERE ur.user_id=? AND r.name='Admin'""", (user_id,)
    ).fetchone()
    return bool(target_is_admin and row["count"] <= 1)


def deactivate_user(actor_id: int, user_id: int, reauth_password: str) -> None:
    require_permission(actor_id, "users:deactivate", "user_service")
    _reauthenticate(actor_id, reauth_password, "user.deactivate", str(user_id))
    if actor_id == user_id:
        log_event(actor_id, "user.deactivate", str(user_id), "DENY")
        raise PermissionError("You cannot deactivate your own account.")
    with get_connection() as connection:
        if _is_last_admin(connection, user_id):
            log_event(actor_id, "user.deactivate", str(user_id), "DENY")
            raise PermissionError("The last active administrator cannot be deactivated.")
        connection.execute("UPDATE users SET active=0 WHERE id=?", (user_id,))
        connection.execute("UPDATE auth_sessions SET revoked=1 WHERE user_id=?", (user_id,))
        checked_out_at = datetime.now(timezone.utc).isoformat()
        closed_sessions = connection.execute(
            """UPDATE check_ins SET checked_out_at=?
               WHERE owner_id=? AND checked_out_at IS NULL""",
            (checked_out_at, user_id),
        ).rowcount
        log_event(actor_id, "user.deactivate", str(user_id), "SUCCESS", connection)
        if closed_sessions:
            log_event(
                actor_id,
                "checkin.force_checkout",
                str(user_id),
                "SUCCESS",
                connection,
            )


def reactivate_user(actor_id: int, user_id: int, reauth_password: str) -> None:
    require_permission(actor_id, "users:deactivate", "user_service")
    _reauthenticate(actor_id, reauth_password, "user.reactivate", str(user_id))
    with get_connection() as connection:
        connection.execute("UPDATE users SET active=1, failed_count=0, locked_until=NULL WHERE id=?", (user_id,))
        log_event(actor_id, "user.reactivate", str(user_id), "SUCCESS", connection)


def lock_user(actor_id: int, user_id: int, locked: bool, reauth_password: str) -> None:
    require_permission(actor_id, "users:deactivate", "user_service")
    _reauthenticate(actor_id, reauth_password, "user.lock", str(user_id))
    if actor_id == user_id:
        log_event(actor_id, "user.lock", str(user_id), "DENY")
        raise PermissionError("You cannot change your own lock status.")
    from datetime import timedelta
    lock_until = (
        (datetime.now(timezone.utc) + timedelta(days=36500)).isoformat()
        if locked else None
    )
    with get_connection() as connection:
        connection.execute(
            "UPDATE users SET locked_until=?, failed_count=0 WHERE id=?",
            (lock_until, user_id),
        )
        log_event(actor_id, "user.lock" if locked else "user.unlock", str(user_id), "SUCCESS", connection)


def delete_user(actor_id: int, user_id: int, reauth_password: str) -> None:
    """Deactivate an account; retain its foreign-key history."""
    deactivate_user(actor_id, user_id, reauth_password)


def assign_role(actor_id: int, user_id: int, role: str, reauth_password: str) -> None:
    require_permission(actor_id, "users:assign_role", "user_service")
    _reauthenticate(actor_id, reauth_password, "user.role.assign", str(user_id))
    if actor_id == user_id:
        log_event(actor_id, "user.role.assign", str(user_id), "DENY")
        raise PermissionError("You cannot change your own roles.")
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        role_row = connection.execute("SELECT id FROM roles WHERE name=?", (role,)).fetchone()
        if role_row is None:
            raise ValueError("Unknown role.")
        target = connection.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone()
        if target is None:
            raise ValueError("User not found.")
        existing_roles = [
            row["name"]
            for row in connection.execute(
                """SELECT r.name FROM user_roles ur JOIN roles r ON r.id=ur.role_id
                   WHERE ur.user_id=?""",
                (user_id,),
            )
        ]
        if "Admin" in existing_roles and role != "Admin" and _is_last_admin(connection, user_id):
            log_event(actor_id, "user.role.assign", str(user_id) + ":" + role, "DENY", connection)
            connection.commit()
            raise PermissionError("The last active administrator role cannot be revoked.")
        connection.execute("DELETE FROM user_roles WHERE user_id=?", (user_id,))
        connection.execute(
            "INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)",
            (user_id, role_row["id"]),
        )
        log_event(actor_id, "user.role.assign", str(user_id) + ":" + role, "SUCCESS", connection)


def revoke_role(actor_id: int, user_id: int, role: str, reauth_password: str) -> None:
    require_permission(actor_id, "users:assign_role", "user_service")
    _reauthenticate(actor_id, reauth_password, "user.role.revoke", str(user_id))
    if actor_id == user_id:
        log_event(actor_id, "user.role.revoke", str(user_id), "DENY")
        raise PermissionError("You cannot change your own roles.")
    with get_connection() as connection:
        if role == "Admin" and _is_last_admin(connection, user_id):
            log_event(actor_id, "user.role.revoke", str(user_id) + ":" + role, "DENY")
            raise PermissionError("The last active administrator role cannot be revoked.")
        connection.execute(
            """DELETE FROM user_roles WHERE user_id=?
               AND role_id=(SELECT id FROM roles WHERE name=?)""", (user_id, role)
        )
        log_event(actor_id, "user.role.revoke", str(user_id) + ":" + role, "SUCCESS", connection)


def reset_password(actor_id: int, user_id: int, new_password: str, reauth_password: str) -> None:
    require_permission(actor_id, "users:update", "user_service")
    if actor_id != user_id and not has_permission(actor_id, "users:assign_role"):
        log_event(actor_id, "user.password.reset", str(user_id), "DENY")
        raise PermissionError("Permission denied.")
    if not verify_user_password(actor_id, reauth_password):
        log_event(actor_id, "user.password.reset", str(user_id), "DENY")
        raise PermissionError("Re-authentication failed.")
    with get_connection() as connection:
        target = connection.execute(
            "SELECT username FROM users WHERE id=?", (user_id,)
        ).fetchone()
    if target is None:
        raise ValueError("User not found.")
    password_hash = hash_password(new_password, target["username"])
    with get_connection() as connection:
        connection.execute(
            "UPDATE users SET password_hash=?, failed_count=0, locked_until=NULL WHERE id=?",
            (password_hash, user_id),
        )
        connection.execute("UPDATE auth_sessions SET revoked=1 WHERE user_id=?", (user_id,))
        log_event(actor_id, "user.password.reset", str(user_id), "SUCCESS", connection)


def update_profile(
    actor_id: int,
    username: str,
    email: str,
    student_id: str = "",
    department: str = "",
    phone: str = "",
    bio: str = "",
) -> None:
    require_permission(actor_id, "users:update", "user_service")
    try:
        username, email = _validate_identity(username, email)
        student_id, department, phone, bio = _validate_profile_fields(
            student_id, department, phone, bio
        )
    except ValueError:
        log_event(actor_id, "profile.update", "invalid_input", "DENY")
        raise
    try:
        with get_connection() as connection:
            connection.execute(
                """UPDATE users
                   SET username=?, email=?, student_id_enc=?, department_enc=?, phone_enc=?, bio_enc=?
                   WHERE id=?""",
                (
                    username,
                    email,
                    _encrypt_optional(student_id),
                    _encrypt_optional(department),
                    _encrypt_optional(phone),
                    _encrypt_optional(bio),
                    actor_id,
                ),
            )
            log_event(
                actor_id,
                "profile.update",
                "identity_and_contact_fields",
                "SUCCESS",
                connection,
            )
    except sqlite3.IntegrityError as exc:
        raise ValueError("Username already exists.") from exc


def get_profile(actor_id: int):
    require_permission(actor_id, "users:update", "user_service")
    with get_connection() as connection:
        row = connection.execute(
            """SELECT u.id, u.username, u.email, u.student_id_enc, u.department_enc,
                      u.phone_enc, u.bio_enc, u.created_at,
                      GROUP_CONCAT(r.name, ', ') AS roles
               FROM users u LEFT JOIN user_roles ur ON ur.user_id=u.id
               LEFT JOIN roles r ON r.id=ur.role_id
               WHERE u.id=? GROUP BY u.id""",
            (actor_id,),
        ).fetchone()
    if row is None:
        raise LookupError("User not found.")
    log_event(actor_id, "profile.read", str(actor_id), "SUCCESS")
    profile = dict(row)
    profile["student_id"] = _decrypt_optional(profile.pop("student_id_enc"))
    profile["department"] = _decrypt_optional(profile.pop("department_enc"))
    profile["phone"] = _decrypt_optional(profile.pop("phone_enc"))
    profile["bio"] = _decrypt_optional(profile.pop("bio_enc"))
    return profile
