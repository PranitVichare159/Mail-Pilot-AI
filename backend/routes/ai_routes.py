from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ai_service.email_analyzer import analyze_email
from ai_service.ollama_client import check_ollama
from ai_service.reply_generator import generate_reply
from auth.authentication import get_session
from routes.email_routes import require_assigned_account
from storage.json_storage import read_json, update_json
from notification_service import publish_event


router = APIRouter(prefix="/api/ai", tags=["local ai"])


class GenerateReplyRequest(BaseModel):
    tone: str = Field(default="Professional", max_length=30)
    additional_context: str = Field(default="", max_length=3000)


@router.get("/status")
def ai_status(request: Request) -> dict:
    get_session(request)
    return check_ollama()


@router.post("/emails/{email_id}/analyze")
def analyze(email_id: str, request: Request) -> dict:
    session = get_session(request)
    item = next((record for record in read_json("email_history.json", []) if record["id"] == email_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Email not found")
    require_assigned_account(session, item["account_id"])

    analysis = analyze_email(item)
    item["analysis"] = analysis
    item["processing_status"] = "Analyzing"

    def mutate(records):
        for record in records:
            if record["id"] == email_id:
                record["analysis"] = analysis
                record["processing_status"] = "Analyzing"
        return records
    update_json("email_history.json", [], mutate)
    return {"email_id": email_id, "analysis": analysis}


@router.post("/emails/{email_id}/generate")
def generate(email_id: str, payload: GenerateReplyRequest, request: Request) -> dict:
    session = get_session(request)
    item = next((record for record in read_json("email_history.json", []) if record["id"] == email_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Email not found")
    require_assigned_account(session, item["account_id"])

    analysis = item.get("analysis") or analyze_email(item)
    account = next(
        (record for record in read_json("email_accounts.json", []) if record["id"] == item["account_id"]),
        None,
    )
    sender_name = session["full_name"]
    sender_signature = sender_name
    if account:
        sender_signature = f"{sender_name}\n{account['email_address']}"

    reply_text = generate_reply(
        item,
        analysis,
        tone=payload.tone,
        sender_name=sender_name,
        sender_signature=sender_signature,
        additional_context=payload.additional_context,
    )

    reply = {
        "id": str(uuid.uuid4()),
        "email_id": email_id,
        "account_id": item["account_id"],
        "to": item["sender_email"],
        "subject": item["subject"].lower().startswith("re:")
            and item["subject"] or f"Re: {item['subject']}",
        "body": reply_text,
        "tone": payload.tone,
        "status": "Pending Approval",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "approved_at": None,
        "sent_at": None,
        "send_error": None,
        "send_count": 0,
    }

    from storage.json_storage import read_json as read_storage
    replies = read_storage("generated_replies.json", [])
    replies.insert(0, reply)

    def append_reply(records):
        records.insert(0, reply)
        return records
    update_json("generated_replies.json", [], append_reply)

    def update_history(records):
        for record in records:
            if record["id"] == email_id:
                record["analysis"] = analysis
                record["processing_status"] = "Pending Approval"
                record["reply_id"] = reply["id"]
        return records
    update_json("email_history.json", [], update_history)
    publish_event("reply_generated", {
        "reply_id": reply["id"],
        "email_id": email_id,
        "status": reply["status"],
    })
    return reply
