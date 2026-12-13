from types import SimpleNamespace

from flet.messaging.session_store import SessionStore

from app.session import clear_session, set_session


def test_flet_session_store_sets_and_clears_auth_state():
    store = SessionStore()
    store.set("dark_mode", True)
    page = SimpleNamespace(session=SimpleNamespace(store=store))

    set_session(page, 17, "session-token")
    assert store.get("user_id") == 17
    assert store.get("token") == "session-token"

    clear_session(page)
    assert not store.contains_key("user_id")
    assert not store.contains_key("token")
    assert store.get("dark_mode") is True


def test_clear_session_is_safe_when_auth_state_is_already_empty():
    page = SimpleNamespace(session=SimpleNamespace(store=SessionStore()))

    clear_session(page)

    assert page.session.store.get_keys() == []
