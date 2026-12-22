import imaplib
import smtplib
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from auth.authorization import require_role
from storage.encryption import decrypt_secret, encrypt_secret
from storage.json_storage import read_json, update_json


router = APIRouter(prefix="/api/admin/email-accounts", tags=["email accounts"])
monitor_manager = None


def set_monitor_manager(manager) -> None:
    global monitor_manager
    monitor_manager = manager


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class EmailAccountCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email_address: str = Field(min_length=3, max_length=160)
    provider: str = Field(default="Gmail", max_length=40)
    imap_server: str = Field(min_length=3, max_length=160)
    imap_port: int = Field(default=993, ge=1, le=65535)
    smtp_server: str = Field(min_length=3, max_length=160)
    smtp_port: int = Field(default=587, ge=1, le=65535)
    username: str = Field(min_length=3, max_length=160)
    credential: str = Field(min_length=1, max_length=512)
    assigned_user_ids: list[str] = Field(default_factory=list)
    active: bool = True


class EmailAccountUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email_address: Optional[str] = Field(default=None, min_length=3, max_length=160)
    provider: Optional[str] = Field(default=None, max_length=40)
    imap_server: Optional[str] = Field(default=None, min_length=3, max_length=160)
    imap_port: Optional[int] = Field(default=None, ge=1, le=65535)
    smtp_server: Optional[str] = Field(default=None, min_length=3, max_length=160)
    smtp_port: Optional[int] = Field(default=None, ge=1, le=65535)
    username: Optional[str] = Field(default=None, min_length=3, max_length=160)
    credential: Optional[str] = Field(default=None, min_length=1, max_length=512)
    assigned_user_ids: Optional[list[str]] = None
    active: Optional[bool] = None


def public_account(item: dict) -> dict:
    return {
        "id": item["id"],
        "name": item["name"],
        "email_address": item["email_address"],
        "provider": item["provider"],
        "imap_server": item["imap_server"],
        "imap_port": item["imap_port"],
        "smtp_server": item["smtp_server"],
        "smtp_port": item["smtp_port"],
        "username": item["username"],
        "assigned_user_ids": item.get("assigned_user_ids", []),
        "active": item.get("active", True),
        "monitoring": item.get("monitoring", True),
        "monitoring_status": item.get("monitoring_status", "Not started"),
        "last_sync": item.get("last_sync"),
        "last_error": item.get("last_error"),
        "processed_count": len(item.get("processed_uids", [])),
        "latest_email": item.get("latest_email"),
        "created_at": item.get("created_at"),
    }


def log_activity(actor: dict, action: str, details: str) -> None:
    def append(items):
        items.insert(0, {
            "id": str(uuid.uuid4()),
            "action": action,
            "actor": actor["username"],
            "details": details,
            "created_at": now_iso(),
        })
        return items[:1000]
    update_json("activity_logs.json", [], append)


def validate_mappings(user_ids: list[str]) -> None:
    users = read_json("users.json", [])
    known = {item["id"] for item in users}
    unknown = [item for item in user_ids if item not in known]
    if unknown:
        raise HTTPException(status_code=400, detail="One or more assigned users do not exist")


def normalize_gmail_credentials(email_address: str, provider: str, username: str) -> str:
    email_address = email_address.strip().lower()
    username = username.strip()
    if provider.strip().lower() == "gmail":
        if "@" not in username or username.lower() != email_address:
            return email_address
    return username


def sync_user_mappings(account_id: str, user_ids: list[str]) -> None:
    def mutate(users):
        for user in users:
            mapped = set(user.get("assigned_account_ids", []))
            if user["id"] in user_ids:
                mapped.add(account_id)
            else:
                mapped.discard(account_id)
            user["assigned_account_ids"] = sorted(mapped)
        return users
    update_json("users.json", [], mutate)


@router.get("")
def list_accounts(request: Request) -> list[dict]:
    require_role(request, "admin")
    return [public_account(item) for item in read_json("email_accounts.json", [])]


@router.post("", status_code=201)
def create_account(payload: EmailAccountCreate, request: Request) -> dict:
    actor = require_role(request, "admin")
    validate_mappings(payload.assigned_user_ids)
    accounts = read_json("email_accounts.json", [])
    email_address = payload.email_address.strip().lower()
    if any(item["email_address"].lower() == email_address for item in accounts):
        raise HTTPException(status_code=409, detail="Email account already exists")
    username = normalize_gmail_credentials(
        email_address,
        payload.provider,
        payload.username,
    )
    item = {
        "id": str(uuid.uuid4()),
        "name": payload.name.strip(),
        "email_address": email_address,
        "provider": payload.provider.strip(),
        "imap_server": payload.imap_server.strip(),
        "imap_port": payload.imap_port,
        "smtp_server": payload.smtp_server.strip(),
        "smtp_port": payload.smtp_port,
        "username": username,
        "credential_encrypted": encrypt_secret(payload.credential.replace(" ", "").replace("\t", "")),
        "assigned_user_ids": list(dict.fromkeys(payload.assigned_user_ids)),
        "active": payload.active,
        "monitoring": payload.active,
        "monitoring_status": "Not started",
        "last_sync": None,
        "last_error": None,
        "created_at": now_iso(),
    }
    update_json("email_accounts.json", [], lambda items: items + [item])
    sync_user_mappings(item["id"], item["assigned_user_ids"])
    log_activity(actor, "email_account.created", f"Created email account {item['email_address']}")
    if monitor_manager is not None and item["active"] and item["monitoring"]:
        monitor_manager.start(item["id"])
    return public_account(item)


@router.patch("/{account_id}")
def update_account(account_id: str, payload: EmailAccountUpdate, request: Request) -> dict:
    actor = require_role(request, "admin")
    found = {}

    def mutate(items):
        nonlocal found
        target = next((item for item in items if item["id"] == account_id), None)
        if target is None:
            raise HTTPException(status_code=404, detail="Email account not found")
        if payload.assigned_user_ids is not None:
            validate_mappings(payload.assigned_user_ids)
        for field in (
            "name", "email_address", "provider", "imap_server", "imap_port",
            "smtp_server", "smtp_port", "username", "active",
        ):
            value = getattr(payload, field)
            if value is not None:
                target[field] = value.strip() if isinstance(value, str) else value
        if "email_address" in target:
            target["email_address"] = target["email_address"].strip().lower()
        target["username"] = normalize_gmail_credentials(
            target["email_address"],
            target["provider"],
            target["username"],
        )
        if payload.credential is not None:
            target["credential_encrypted"] = encrypt_secret(payload.credential.replace(" ", "").replace("\t", ""))
        if payload.assigned_user_ids is not None:
            target["assigned_user_ids"] = list(dict.fromkeys(payload.assigned_user_ids))
        if payload.active is not None:
            target["monitoring"] = payload.active
        target["updated_at"] = now_iso()
        found = public_account(target)
        return items

    update_json("email_accounts.json", [], mutate)
    sync_user_mappings(account_id, found["assigned_user_ids"])
    log_activity(actor, "email_account.updated", f"Updated email account {found['email_address']}")
    if monitor_manager is not None:
        if found["active"] and found["monitoring"]:
            monitor_manager.restart(account_id)
        else:
            monitor_manager.stop(account_id)
    return found


@router.delete("/{account_id}")
def delete_account(account_id: str, request: Request) -> dict:
    actor = require_role(request, "admin")
    found = {}

    def mutate(items):
        nonlocal found
        target = next((item for item in items if item["id"] == account_id), None)
        if target is None:
            raise HTTPException(status_code=404, detail="Email account not found")
        found = public_account(target)
        return [item for item in items if item["id"] != account_id]

    update_json("email_accounts.json", [], mutate)
    sync_user_mappings(account_id, [])
    log_activity(actor, "email_account.deleted", f"Deleted email account {found['email_address']}")
    if monitor_manager is not None:
        monitor_manager.stop(account_id)
    return {"deleted": True, "id": account_id}


@router.post("/{account_id}/test-imap")
def test_imap(account_id: str, request: Request) -> dict:
    require_role(request, "admin")
    target = next((item for item in read_json("email_accounts.json", []) if item["id"] == account_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Email account not found")
    try:
        with imaplib.IMAP4_SSL(target["imap_server"], target["imap_port"], timeout=10) as connection:
            connection.login(target["username"], decrypt_secret(target["credential_encrypted"]).replace(" ", "").replace("\t", ""))
            connection.select("INBOX", readonly=True)
        return {"success": True, "protocol": "IMAP", "message": "IMAP connection successful"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"IMAP connection failed: {exc}") from exc


@router.post("/{account_id}/test-smtp")
def test_smtp(account_id: str, request: Request) -> dict:
    require_role(request, "admin")
    target = next((item for item in read_json("email_accounts.json", []) if item["id"] == account_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Email account not found")
    try:
        with smtplib.SMTP(target["smtp_server"], target["smtp_port"], timeout=10) as connection:
            connection.ehlo()
            connection.starttls()
            connection.login(target["username"], decrypt_secret(target["credential_encrypted"]).replace(" ", "").replace("\t", ""))
        return {"success": True, "protocol": "SMTP", "message": "SMTP connection successful"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"SMTP connection failed: {exc}") from exc
