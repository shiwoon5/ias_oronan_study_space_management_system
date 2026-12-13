"""Encryption helpers for sensitive incident narratives."""

from cryptography.fernet import Fernet

from app.config import get_settings


def encrypt(value: str) -> str:
    return Fernet(get_settings().field_key).encrypt(value.encode("utf-8")).decode("ascii")


def decrypt(value: str) -> str:
    return Fernet(get_settings().field_key).decrypt(value.encode("ascii")).decode("utf-8")


def mask(value: str, visible: int = 4) -> str:
    if not value:
        return ""
    return "*" * max(0, len(value) - visible) + value[-visible:]


def mask_email(value: str) -> str:
    if not value:
        return ""
    local, separator, domain = value.partition("@")
    if not separator or not local or not domain:
        return "*" * len(value)
    return local[0] + "***@" + domain
