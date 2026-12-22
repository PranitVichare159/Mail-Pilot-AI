import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from auth.authentication import hash_password
from auth.authorization import require_role
from storage.json_storage import read_json, update_json, write_json


router = APIRouter(prefix="/api/admin", tags=["administration"])


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def public_user(item: dict) -> dict:
    return {
        "id": item["id"],
        "full_name": item["full_name"],
        "username": item["username"],
        "email": item.get("email", ""),
        "contact": item.get("contact", ""),
        "active": item.get("active", True),
        "assigned_account_ids": item.get("assigned_account_ids", []),
        "created_at": item.get("created_at"),
    }


def public_admin(item: dict) -> dict:
    return {
        "id": item["id"],
        "full_name": item["full_name"],
        "username": item["username"],
        "active": item.get("active", True),
        "created_at": item.get("created_at"),
    }


def log_activity(action: str, actor: dict, details: str) -> None:
    def append(logs):
        logs.insert(0, {
            "id": str(uuid.uuid4()),
            "action": action,
            "actor": actor["username"],
            "details": details,
            "created_at": now_iso(),
        })
        return logs[:1000]
    update_json("activity_logs.json", [], append)


def validate_account_mappings(account_ids: list[str]) -> None:
    known = {item["id"] for item in read_json("email_accounts.json", [])}
    unknown = [account_id for account_id in account_ids if account_id not in known]
    if unknown:
        raise HTTPException(status_code=400, detail="One or more assigned email accounts do not exist")


def sync_account_mappings(user_id: str, account_ids: list[str]) -> None:
    def mutate(accounts):
        for account in accounts:
            assigned = set(account.get("assigned_user_ids", []))
            if account["id"] in account_ids:
                assigned.add(user_id)
            else:
                assigned.discard(user_id)
            account["assigned_user_ids"] = sorted(assigned)
        return accounts
    update_json("email_accounts.json", [], mutate)


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=128)
    email: str = Field(max_length=160, default="")
    contact: str = Field(max_length=160, default="")
    assigned_account_ids: list[str] = Field(default_factory=list)
    active: bool = True


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    username: Optional[str] = Field(default=None, min_length=3, max_length=80)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    email: Optional[str] = Field(default=None, max_length=160)
    contact: Optional[str] = Field(default=None, max_length=160)
    assigned_account_ids: Optional[list[str]] = None
    active: Optional[bool] = None


class AdminCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=128)
    active: bool = True


class AdminUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    username: Optional[str] = Field(default=None, min_length=3, max_length=80)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    active: Optional[bool] = None


@router.get("/dashboard")
def dashboard(request: Request) -> dict:
    actor = require_role(request, "admin")
    users = read_json("users.json", [])
    admins = read_json("admins.json", [])
    accounts = read_json("email_accounts.json", [])
    emails = read_json("email_history.json", [])
    replies = read_json("generated_replies.json", [])
    logs = read_json("activity_logs.json", [])
    return {
        "total_users": len(users),
        "active_users": sum(1 for item in users if item.get("active", True)),
        "total_admins": len(admins),
        "active_admins": sum(1 for item in admins if item.get("active", True)),
        "total_email_accounts": len(accounts),
        "total_emails": len(emails),
        "total_replies": len(replies),
        "pending_approvals": sum(
            1 for item in replies
            if item.get("status") in ("Pending Approval", "Reply Generated")
        ),
        "sent_emails": sum(1 for item in replies if item.get("status") == "Sent"),
        "recent_activity": logs[:8],
    }


@router.get("/users")
def list_users(request: Request) -> list[dict]:
    require_role(request, "admin")
    return [public_user(item) for item in read_json("users.json", [])]


@router.post("/users", status_code=201)
def create_user(payload: UserCreate, request: Request) -> dict:
    actor = require_role(request, "admin")
    users = read_json("users.json", [])
    if any(item["username"].lower() == payload.username.strip().lower() for item in users):
        raise HTTPException(status_code=409, detail="Username already exists")
    account_ids = list(dict.fromkeys(payload.assigned_account_ids))
    validate_account_mappings(account_ids)

    item = {
        "id": str(uuid.uuid4()),
        "full_name": payload.full_name.strip(),
        "username": payload.username.strip(),
        "email": payload.email.strip(),
        "contact": payload.contact.strip(),
        "password_hash": hash_password(payload.password),
        "active": payload.active,
        "assigned_account_ids": account_ids,
        "created_at": now_iso(),
    }
    update_json("users.json", [], lambda items: items + [item])
    sync_account_mappings(item["id"], account_ids)
    log_activity("user.created", actor, f"Created user {item['username']}")
    return public_user(item)


@router.patch("/users/{user_id}")
def update_user(user_id: str, payload: UserUpdate, request: Request) -> dict:
    actor = require_role(request, "admin")
    found = {}
    if payload.assigned_account_ids is not None:
        validate_account_mappings(payload.assigned_account_ids)

    def mutate(items):
        nonlocal found
        for index, item in enumerate(items):
            if item["id"] != user_id:
                continue
            new_username = payload.username.strip() if payload.username is not None else item["username"]
            if any(
                other["id"] != user_id and other["username"].lower() == new_username.lower()
                for other in items
            ):
                raise HTTPException(status_code=409, detail="Username already exists")
            if payload.full_name is not None:
                item["full_name"] = payload.full_name.strip()
            if payload.username is not None:
                item["username"] = new_username
            if payload.password is not None:
                item["password_hash"] = hash_password(payload.password)
            if payload.email is not None:
                item["email"] = payload.email.strip()
            if payload.contact is not None:
                item["contact"] = payload.contact.strip()
            if payload.assigned_account_ids is not None:
                item["assigned_account_ids"] = list(dict.fromkeys(payload.assigned_account_ids))
            if payload.active is not None:
                item["active"] = payload.active
            item["updated_at"] = now_iso()
            found = public_user(item)
            items[index] = item
            return items
        raise HTTPException(status_code=404, detail="User not found")

    update_json("users.json", [], mutate)
    if payload.assigned_account_ids is not None:
        sync_account_mappings(user_id, found["assigned_account_ids"])
    log_activity("user.updated", actor, f"Updated user {found['username']}")
    return found


@router.delete("/users/{user_id}")
def delete_user(user_id: str, request: Request) -> dict:
    actor = require_role(request, "admin")
    found = {}

    def mutate(items):
        nonlocal found
        for item in items:
            if item["id"] == user_id:
                found = public_user(item)
                return [other for other in items if other["id"] != user_id]
        raise HTTPException(status_code=404, detail="User not found")

    update_json("users.json", [], mutate)
    def remove_user_from_accounts(accounts):
        for account in accounts:
            account["assigned_user_ids"] = [
                assigned_id for assigned_id in account.get("assigned_user_ids", [])
                if assigned_id != user_id
            ]
        return accounts
    update_json("email_accounts.json", [], remove_user_from_accounts)
    log_activity("user.deleted", actor, f"Deleted user {found['username']}")
    return {"deleted": True, "id": user_id}


@router.get("/admins")
def list_admins(request: Request) -> list[dict]:
    require_role(request, "admin")
    return [public_admin(item) for item in read_json("admins.json", [])]


@router.post("/admins", status_code=201)
def create_admin(payload: AdminCreate, request: Request) -> dict:
    actor = require_role(request, "admin")
    admins = read_json("admins.json", [])
    if any(item["username"].lower() == payload.username.strip().lower() for item in admins):
        raise HTTPException(status_code=409, detail="Administrator username already exists")
    item = {
        "id": str(uuid.uuid4()),
        "full_name": payload.full_name.strip(),
        "username": payload.username.strip(),
        "password_hash": hash_password(payload.password),
        "active": payload.active,
        "created_at": now_iso(),
    }
    update_json("admins.json", [], lambda items: items + [item])
    log_activity("admin.created", actor, f"Created administrator {item['username']}")
    return public_admin(item)


@router.patch("/admins/{admin_id}")
def update_admin(admin_id: str, payload: AdminUpdate, request: Request) -> dict:
    actor = require_role(request, "admin")
    found = {}

    def mutate(items):
        nonlocal found
        target = next((item for item in items if item["id"] == admin_id), None)
        if target is None:
            raise HTTPException(status_code=404, detail="Administrator not found")
        new_username = payload.username.strip() if payload.username is not None else target["username"]
        if any(other["id"] != admin_id and other["username"].lower() == new_username.lower() for other in items):
            raise HTTPException(status_code=409, detail="Administrator username already exists")
        if payload.full_name is not None:
            target["full_name"] = payload.full_name.strip()
        if payload.username is not None:
            target["username"] = new_username
        if payload.password is not None:
            target["password_hash"] = hash_password(payload.password)
        if payload.active is not None:
            if not payload.active:
                active_count = sum(1 for item in items if item.get("active", True))
                if active_count <= 1 and target.get("active", True):
                    raise HTTPException(status_code=400, detail="Cannot deactivate the last active administrator")
            target["active"] = payload.active
        target["updated_at"] = now_iso()
        found = public_admin(target)
        return items

    update_json("admins.json", [], mutate)
    log_activity("admin.updated", actor, f"Updated administrator {found['username']}")
    return found


@router.delete("/admins/{admin_id}")
def delete_admin(admin_id: str, request: Request) -> dict:
    actor = require_role(request, "admin")
    found = {}

    def mutate(items):
        nonlocal found
        target = next((item for item in items if item["id"] == admin_id), None)
        if target is None:
            raise HTTPException(status_code=404, detail="Administrator not found")
        active_count = sum(1 for item in items if item.get("active", True))
        if target.get("active", True) and active_count <= 1:
            raise HTTPException(status_code=400, detail="Cannot delete the last active administrator")
        found = public_admin(target)
        return [item for item in items if item["id"] != admin_id]

    update_json("admins.json", [], mutate)
    log_activity("admin.deleted", actor, f"Deleted administrator {found['username']}")
    return {"deleted": True, "id": admin_id}
