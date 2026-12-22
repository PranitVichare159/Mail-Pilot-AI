from fastapi import APIRouter, Request

from auth.authentication import get_session
from routes.email_routes import require_assigned_account
from storage.json_storage import read_json


router = APIRouter(prefix="/api/dashboard", tags=["dashboards"])


@router.get("/user")
def user_dashboard(request: Request) -> dict:
    session = get_session(request)
    if session["role"] != "user":
        return {
            "total_emails": 0,
            "unread_emails": 0,
            "replies_generated": 0,
            "pending_approvals": 0,
            "sent_replies": 0,
            "connected_accounts": 0,
            "recent_activity": [],
        }

    users = read_json("users.json", [])
    user = next((item for item in users if item["id"] == session["id"]), None)
    account_ids = set(user.get("assigned_account_ids", [])) if user else set()
    emails = [
        item for item in read_json("email_history.json", [])
        if item.get("account_id") in account_ids
    ]
    replies = []
    for item in read_json("generated_replies.json", []):
        if item.get("account_id") in account_ids:
            replies.append(item)

    return {
        "total_emails": len(emails),
        "unread_emails": sum(1 for item in emails if not item.get("read", False)),
        "replies_generated": len(replies),
        "pending_approvals": sum(
            1 for item in replies
            if item.get("status") in ("Pending Approval", "Reply Generated")
        ),
        "sent_replies": sum(1 for item in replies if item.get("status") == "Sent"),
        "failed_replies": sum(1 for item in replies if item.get("status") == "Failed"),
        "connected_accounts": len(account_ids),
        "recent_emails": sorted(
            emails,
            key=lambda item: item.get("received_at_local", ""),
            reverse=True,
        )[:8],
        "recent_replies": sorted(
            replies,
            key=lambda item: item.get("created_at", ""),
            reverse=True,
        )[:8],
    }


@router.get("/conversation/{email_id}")
def conversation(email_id: str, request: Request) -> dict:
    session = get_session(request)
    email = next(
        (item for item in read_json("email_history.json", []) if item["id"] == email_id),
        None,
    )
    if not email:
        return {"original": None, "replies": []}
    require_assigned_account(session, email["account_id"])
    replies = [
        item for item in read_json("generated_replies.json", [])
        if item.get("email_id") == email_id
    ]
    return {"original": email, "replies": replies}
