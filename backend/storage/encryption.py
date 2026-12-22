import base64
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from config import get_settings


def _get_key() -> bytes:
    settings = get_settings()
    key = getattr(settings, "credential_encryption_key", "")
    if not key:
        raise RuntimeError("CREDENTIAL_ENCRYPTION_KEY is missing")
    try:
        return key.encode("utf-8")
    except Exception as exc:
        raise RuntimeError("CREDENTIAL_ENCRYPTION_KEY is invalid") from exc


def encrypt_secret(value: str) -> str:
    key = _get_key()
    try:
        return Fernet(key).encrypt(value.encode("utf-8")).decode("utf-8")
    except Exception as exc:
        raise RuntimeError("Unable to encrypt email credential") from exc


def decrypt_secret(value: str) -> str:
    try:
        return Fernet(_get_key()).decrypt(value.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise RuntimeError("Unable to decrypt email credential") from exc
