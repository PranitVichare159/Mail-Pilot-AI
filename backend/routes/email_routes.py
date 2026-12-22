from fastapi import APIRouter, HTTPException, Request

from auth.authentication import get_session
from storage.json_storage import read_json


router = APIRouter(prefix="/api/emails", tags=["emails"])


def require_assigned_account(session: dict, account_id: str) -> None:
    if session["role"] == "admin":
        return
    users = read_json("users.json", [])
    user = next((item for item in users if item["id"] == session["id"]), None)
    if not user or account_id not in user.get("assigned_account_ids", []):
        raise HTTPException(status_code=403, detail="Email account is not assigned to this user")


@router.get("")
def list_assigned_emails(request: Request, account_id: str | None = None, status: str | None = None, search: str | None = None) -> list[dict]:
    session = get_session(request)
    history = read_json("email_history.json", [])

    if session["role"] == "admin":
        allowed_account_ids = {item["id"] for item in read_json("email_accounts.json", [])}
    else:
        users = read_json("users.json", [])
        user = next((item for item in users if item["id"] == session["id"]), None)
        if not user:
            raise HTTPException(status_code=403, detail="User account not found")
        allowed_account_ids = set(user.get("assigned_account_ids", []))

    query = search.strip().lower() if search else ""
    result = []
    for item in history:
        if item["account_id"] not in allowed_account_ids:
            continue
        if account_id and item["account_id"] != account_id:
            continue
        if status and item.get("processing_status", "").lower() != status.lower():
            continue
        if query:
            searchable = " ".join([
                item.get("sender_name", ""),
                item.get("sender_email", ""),
                item.get("subject", ""),
                item.get("body", ""),
            ]).lower()
            if query not in searchable:
                continue
        result.append(item)
    return result


@router.get("/{email_id}")
def email_detail(email_id: str, request: Request) -> dict:
    session = get_session(request)
    item = next((record for record in read_json("email_history.json", []) if record["id"] == email_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Email not found")
    require_assigned_account(session, item["account_id"])
    return item


@router.patch("/{email_id}/read")
def mark_email_read(email_id: str, request: Request) -> dict:
    session = get_session(request)
    history = read_json("email_history.json", [])
    item = next((record for record in history if record["id"] == email_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Email not found")
    require_assigned_account(session, item["account_id"])
    item["read"] = True

    def mutate(records):
        for record in records:
            if record["id"] == email_id:
                record["read"] = True
        return records
    from storage.json_storage import update_json
    update_json("email_history.json", [], mutate)
    return {"id": email_id, "read": True}


@router.delete("")
def delete_all_assigned_emails(request: Request, account_id: str | None = None, status: str | None = None, search: str | None = None) -> dict:
    session = get_session(request)
    history = read_json("email_history.json", [])

    if session["role"] == "admin":
        allowed_account_ids = {item["id"] for item in read_json("email_accounts.json", [])}
    else:
        users = read_json("users.json", [])
        user = next((item for item in users if item["id"] == session["id"]), None)
        if not user:
            raise HTTPException(status_code=403, detail="User account not found")
        allowed_account_ids = set(user.get("assigned_account_ids", []))

    query = search.strip().lower() if search else ""
    removed_ids = set()
    for item in history:
        if item.get("account_id") not in allowed_account_ids:
            continue
        if account_id and item.get("account_id") != account_id:
            continue
        if status and item.get("processing_status", "").lower() != status.lower():
            continue
        if query:
            searchable = " ".join([
                item.get("sender_name", ""),
                item.get("sender_email", ""),
                item.get("subject", ""),
                item.get("body", ""),
            ]).lower()
            if query not in searchable:
                continue
        removed_ids.add(item["id"])

    from storage.json_storage import update_json

    update_json(
        "email_history.json",
        [],
        lambda records: [
            record for record in records
            if record.get("id") not in removed_ids
        ],
    )
    update_json(
        "generated_replies.json",
        [],
        lambda records: [
            record for record in records
            if record.get("email_id") not in removed_ids
        ],
    )
    update_json(
        "activity_logs.json",
        [],
        lambda records: [
            record for record in records
            if record.get("email_id") not in removed_ids
            and record.get("entity_id") not in removed_ids
        ],
    )
    return {"deleted": len(removed_ids), "ids": list(removed_ids)}


@router.delete("/{email_id}")
def delete_email(email_id: str, request: Request) -> dict:
    session = get_session(request)
    history = read_json("email_history.json", [])
    item = next((record for record in history if record["id"] == email_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Email not found")
    require_assigned_account(session, item["account_id"])

    from storage.json_storage import update_json

    def remove_email(records):
        return [record for record in records if record["id"] != email_id]

    update_json("email_history.json", [], remove_email)

    def remove_generated_replies(records):
        return [record for record in records if record.get("email_id") != email_id]

    update_json("generated_replies.json", [], remove_generated_replies)

    def remove_related_activity(records):
        return [
            record for record in records
            if record.get("email_id") != email_id
            and record.get("entity_id") != email_id
        ]

    update_json("activity_logs.json", [], remove_related_activity)
    return {"id": email_id, "deleted": True}
