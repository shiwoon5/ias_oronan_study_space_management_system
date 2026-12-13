"""Environment-backed application configuration."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    database_path: Path
    jwt_secret: str
    audit_key: bytes
    field_key: bytes


def get_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env")
    required = ("DATABASE_PATH", "JWT_SECRET", "AUDIT_KEY", "FIELD_KEY")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError("Missing required configuration: " + ", ".join(missing))

    jwt_secret = os.environ["JWT_SECRET"]
    if jwt_secret.startswith("replace-this-example"):
        raise ValueError("Replace the example JWT_SECRET with a generated secret.")
    audit_key = os.environ["AUDIT_KEY"].encode("utf-8")
    if audit_key.startswith(b"replace-this-example"):
        raise ValueError("Replace the example AUDIT_KEY with a generated key.")
    field_key = os.environ["FIELD_KEY"].encode("ascii")
    if len(jwt_secret.encode("utf-8")) < 32:
        raise ValueError("JWT_SECRET must be at least 32 bytes.")
    if len(audit_key) < 32:
        raise ValueError("AUDIT_KEY must be at least 32 bytes.")

    from cryptography.fernet import Fernet, InvalidToken

    try:
        Fernet(field_key)
    except (ValueError, TypeError, InvalidToken) as exc:
        raise ValueError("FIELD_KEY must be a valid Fernet key.") from exc

    database_path = Path(os.environ["DATABASE_PATH"]).expanduser()
    if not database_path.is_absolute():
        database_path = PROJECT_ROOT / database_path
    return Settings(database_path, jwt_secret, audit_key, field_key)
