from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ai_service.reply_generator import generate_reply
from auth.authentication import get_session
from routes.email_routes import require_assigned_account
from storage.json_storage import read_json, update_json
from email_service.smtp_sender import build_reply_message, get_send_lock, send_reply
from notification_service import publish_event


router = APIRouter(prefix="/api/replies", tags=["generated replies"])


class ReplyUpdate(BaseModel):
    body: str = Field(min_length=1, max_length=30000)
    subject: str | None = Field(default=None, max_length=300)
    tone: str | None = Field(default=None, max_length=30)


class RegenerateReplyRequest(BaseModel):
    tone: str = Field(default="Professional", max_length=30)
    additional_context: str = Field(default="", max_length=3000)


def public_reply(reply: dict) -> dict:
    return {
        key: value for key, value in reply.items()
        if key not in ("internal_notes",)
    }


def find_reply_for_session(reply_id: str, session: dict) -> dict:
    reply = next(
        (item for item in read_json("generated_replies.json", []) if item["id"] == reply_id),
        None,
    )
    if not reply:
        raise HTTPException(status_code=404, detail="Generated reply not found")
    require_assigned_account(session, reply["account_id"])
    return reply


@router.get("")
def list_replies(request: Request, email_id: str | None = None) -> list[dict]:
    session = get_session(request)
    replies = read_json("generated_replies.json", [])
    allowed = []
    for reply in replies:
        if email_id and reply["email_id"] != email_id:
            continue
        try:
            require_assigned_account(session, reply["account_id"])
            allowed.append(public_reply(reply))
        except HTTPException:
            continue
    return allowed


@router.get("/{reply_id}")
def get_reply(reply_id: str, request: Request) -> dict:
    session = get_session(request)
    return public_reply(find_reply_for_session(reply_id, session))


@router.patch("/{reply_id}")
def update_reply(reply_id: str, payload: ReplyUpdate, request: Request) -> dict:
    session = get_session(request)
    find_reply_for_session(reply_id, session)
    found = {}

    def mutate(records):
        nonlocal found
        for record in records:
            if record["id"] == reply_id:
                record["body"] = payload.body.strip()
                if payload.subject is not None:
                    record["subject"] = payload.subject.strip()
                if payload.tone is not None:
                    record["tone"] = payload.tone.strip()
                record["status"] = "Pending Approval"
                record["approved_at"] = None
                record["edited_at"] = datetime.now(timezone.utc).isoformat()
                found = public_reply(record)
                break
        return records
    update_json("generated_replies.json", [], mutate)

    return found


@router.post("/{reply_id}/regenerate")
def regenerate_reply(reply_id: str, payload: RegenerateReplyRequest, request: Request) -> dict:
    session = get_session(request)
    reply = find_reply_for_session(reply_id, session)

    email_item = next(
        (item for item in read_json("email_history.json", []) if item["id"] == reply["email_id"]),
        None,
    )
    if not email_item:
        raise HTTPException(status_code=404, detail="Original email not found")

    analysis = email_item.get("analysis") or {}
    account = next(
        (item for item in read_json("email_accounts.json", []) if item["id"] == reply["account_id"]),
        None,
    )
    sender_signature = session["full_name"]
    if account:
        sender_signature = f"{session['full_name']}\n{account['email_address']}"

    body = generate_reply(
        email_item,
        analysis,
        tone=payload.tone,
        sender_name=session["full_name"],
        sender_signature=sender_signature,
        additional_context=payload.additional_context,
    )
    found = {}

    def mutate(records):
        nonlocal found
        for record in records:
            if record["id"] == reply_id:
                record["body"] = body
                record["tone"] = payload.tone
                record["status"] = "Pending Approval"
                record["approved_at"] = None
                record["regenerated_at"] = datetime.now(timezone.utc).isoformat()
                found = public_reply(record)
                break
        return records
    update_json("generated_replies.json", [], mutate)
    return found


@router.post("/{reply_id}/approve")
def approve_reply(reply_id: str, request: Request) -> dict:
    session = get_session(request)
    reply = find_reply_for_session(reply_id, session)
    if reply.get("status") == "Sent":
        raise HTTPException(status_code=409, detail="This reply has already been sent")
    found = {}

    def mutate(records):
        nonlocal found
        for record in records:
            if record["id"] == reply_id:
                record["status"] = "Approved"
                record["approved_at"] = datetime.now(timezone.utc).isoformat()
                record["approved_by"] = session["username"]
                found = public_reply(record)
                break
        return records
    update_json("generated_replies.json", [], mutate)
    return found


@router.post("/{reply_id}/send")
def send_approved_reply(reply_id: str, request: Request) -> dict:
    session = get_session(request)
    reply = find_reply_for_session(reply_id, session)

    if reply.get("status") == "Sent":
        return public_reply(reply)
    if reply.get("status") != "Approved":
        raise HTTPException(
            status_code=409,
            detail="Human approval is required before sending",
        )

    lock = get_send_lock(reply_id)
    with lock:
        reply = find_reply_for_session(reply_id, session)
        if reply.get("status") == "Sent":
            return public_reply(reply)

        account = next(
            (
                item for item in read_json("email_accounts.json", [])
                if item["id"] == reply["account_id"]
            ),
            None,
        )
        original = next(
            (
                item for item in read_json("email_history.json", [])
                if item["id"] == reply["email_id"]
            ),
            None,
        )
        if not account or not account.get("active", True):
            raise HTTPException(status_code=400, detail="The source email account is unavailable")
        if not original:
            raise HTTPException(status_code=404, detail="Original email not found")

        def mark_sending(records):
            for record in records:
                if record["id"] == reply_id:
                    record["status"] = "Sending"
                    record["sending_started_at"] = datetime.now(timezone.utc).isoformat()
            return records
        update_json("generated_replies.json", [], mark_sending)

        try:
            message = build_reply_message(
                from_name=session["full_name"],
                from_email=account["email_address"],
                to_email=reply["to"] or original["sender_email"],
                subject=reply["subject"],
                body=reply["body"],
                message_id=original.get("message_id", ""),
                in_reply_to=original.get("in_reply_to", ""),
                references=original.get("references", ""),
            )
            smtp_result = send_reply(account, message)

            def mark_sent(records):
                for record in records:
                    if record["id"] == reply_id:
                        record["status"] = "Sent"
                        record["sent_at"] = datetime.now(timezone.utc).isoformat()
                        record["send_count"] = record.get("send_count", 0) + 1
                        record["smtp_message_id"] = smtp_result["smtp_message_id"]
                        record["send_error"] = None
                        record["sent_by"] = session["username"]
                return records
            update_json("generated_replies.json", [], mark_sent)

            def update_history(records):
                for record in records:
                    if record["id"] == reply["email_id"]:
                        record["processing_status"] = "Sent"
                return records
            update_json("email_history.json", [], update_history)
            publish_event("reply_sent", {
                "reply_id": reply_id,
                "email_id": reply["email_id"],
                "status": "Sent",
            })

            return public_reply(
                next(
                    item for item in read_json("generated_replies.json", [])
                    if item["id"] == reply_id
                )
            )
        except Exception as exc:
            error_text = str(exc)

            def mark_failed(records):
                for record in records:
                    if record["id"] == reply_id:
                        record["status"] = "Failed"
                        record["send_error"] = error_text
                        record["failed_at"] = datetime.now(timezone.utc).isoformat()
                return records
            update_json("generated_replies.json", [], mark_failed)
            raise HTTPException(status_code=502, detail=f"SMTP send failed: {error_text}") from exc
