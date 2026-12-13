"""Flet-session helpers that revalidate persisted account state."""

from app.db import get_connection


def set_session(page, user_id: int, token: str) -> None:
    page.session.store.set("user_id", user_id)
    page.session.store.set("token", token)


def clear_session(page) -> None:
    store = page.session.store
    for key in ("user_id", "token"):
        if store.contains_key(key):
            store.remove(key)


def current_user_id(page):
    user_id = page.session.store.get("user_id")
    token = page.session.store.get("token")
    if not user_id or not token:
        return None
    from app.auth import validate_token
    claims = validate_token(token)
    if claims is None or str(claims["sub"]) != str(user_id):
        clear_session(page)
        return None
    with get_connection() as connection:
        active = connection.execute(
            "SELECT 1 FROM users WHERE id = ? AND active = 1", (user_id,)
        ).fetchone()
    if active is None:
        clear_session(page)
        return None
    return int(user_id)


def require_session(page, permission: str) -> int:
    user_id = current_user_id(page)
    if user_id is None:
        raise PermissionError("Authentication required.")
    from app.rbac import has_permission
    if not has_permission(user_id, permission):
        raise PermissionError("Permission denied.")
    return user_id
