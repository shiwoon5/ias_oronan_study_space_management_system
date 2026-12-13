import pytest

from app import config


def test_required_environment_configuration_fails_closed(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda *_args, **_kwargs: None)
    for name in ("DATABASE_PATH", "JWT_SECRET", "AUDIT_KEY", "FIELD_KEY"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(RuntimeError, match="Missing required configuration"):
        config.get_settings()


def test_example_secrets_are_rejected(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.setenv("DATABASE_PATH", "test.sqlite3")
    monkeypatch.setenv("JWT_SECRET", "replace-this-example-with-a-generated-secret")
    monkeypatch.setenv("AUDIT_KEY", "valid-length-audit-key-for-test-only-0000")
    monkeypatch.setenv("FIELD_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=")
    with pytest.raises(ValueError, match="Replace the example JWT_SECRET"):
        config.get_settings()
