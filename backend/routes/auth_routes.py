from datetime import datetime, timezone
import threading
import uuid

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from auth.authentication import (
    create_session,
    delete_session,
    get_session,
    verify_password,
)
from storage.json_storage import read_json, write_json


router = APIRouter(prefix="/api/auth", tags=["authentication"])

_failed_attempts: dict[str, list[datetime]] = {}
_attempts_lock = threading.RLock()


class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=128)


def _check_rate_limit(username: str) -> None:
    now = datetime.now(timezone.utc)
    key = username.strip().lower()
    with _attempts_lock:
        recent = [attempt for attempt in _failed_attempts.get(key, []) if (now - attempt).total_seconds() < 300]
        if len(recent) >= 5:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many login attempts")
        _failed_attempts[key] = recent


def _record_failed_attempt(username: str) -> None:
    key = username.strip().lower()
    with _attempts_lock:
        _failed_attempts.setdefault(key, []).append(datetime.now(timezone.utc))



@router.post("/login/{role}")
def login(
    role: str,
    payload: LoginRequest,
    request: Request,
    response: Response
) -> dict:
    if role not in ("user", "admin"):
        raise HTTPException(status_code=400, detail="Invalid role")

    _check_rate_limit(payload.username)

    filename = "admins.json" if role == "admin" else "users.json"
    accounts = read_json(filename, [])

    account = next(
        (
            item for item in accounts
            if item.get("username", "").lower() == payload.username.strip().lower()
            and item.get("active", True)
        ),
        None,
    )

    if not account or not verify_password(
        payload.password,
        account.get("password_hash", "")
    ):
        _record_failed_attempt(payload.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )

    token = create_session({
        "id": account.get("id", str(uuid.uuid4())),
        "username": account["username"],
        "full_name": account.get("full_name", account["username"]),
        "role": role,
    })

    is_https = request.url.scheme == "https"

    response.set_cookie(
        key="mailpilot_session",
        value=token,
        httponly=True,
        secure=is_https,
        samesite="none" if is_https else "lax",
        max_age=28800,
        path="/",
    )

    return {
        "authenticated": True,
        "role": role,
        "user": {
            "id": account.get("id"),
            "username": account["username"],
            "full_name": account.get("full_name", account["username"]),
        },
    }

@router.get("/me")
def me(request: Request) -> dict:
    return get_session(request)


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    delete_session(request)
    response.delete_cookie("mailpilot_session", path="/")
    return {"authenticated": False}
