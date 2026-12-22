from datetime import datetime, timezone
import secrets
import threading

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException, Request, status


password_hasher = PasswordHasher()
_sessions: dict[str, dict] = {}
_sessions_lock = threading.RLock()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_session(principal: dict) -> str:
    token = secrets.token_urlsafe(32)
    with _sessions_lock:
        _sessions[token] = {
            "id": principal["id"],
            "username": principal["username"],
            "full_name": principal.get("full_name", principal["username"]),
            "role": principal["role"],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    return token


def delete_session(request: Request) -> None:
    token = request.cookies.get("mailpilot_session")
    if token:
        with _sessions_lock:
            _sessions.pop(token, None)


def get_session(request: Request) -> dict:
    token = request.cookies.get("mailpilot_session")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    with _sessions_lock:
        session = _sessions.get(token)
    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    return session
