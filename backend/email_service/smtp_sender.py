import smtplib
import threading
import uuid
import re
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

from storage.encryption import decrypt_secret


_send_locks: dict[str, threading.RLock] = {}
_send_locks_guard = threading.Lock()


def get_send_lock(reply_id: str) -> threading.RLock:
    with _send_locks_guard:
        return _send_locks.setdefault(reply_id, threading.RLock())


def sanitize_header_value(value: str) -> str:
    value = str(value or "").replace("\0", "")
    return re.sub(r"\s+", " ", value).strip()


def sanitize_email_address(value: str) -> str:
    _, address = parseaddr(sanitize_header_value(value))
    return address.strip()


def build_reply_message(
    from_name: str,
    from_email: str,
    to_email: str,
    subject: str,
    body: str,
    message_id: str,
    in_reply_to: str,
    references: str,
) -> EmailMessage:
    body = body.strip()
    name = sanitize_header_value(from_name)
    email = sanitize_email_address(from_email).lower()
    to_email = sanitize_email_address(to_email)
    subject = sanitize_header_value(subject)
    message_id = sanitize_header_value(message_id)
    in_reply_to = sanitize_header_value(in_reply_to)
    references = sanitize_header_value(references)
    signature = f"{name}\n{email}".strip()
    lines = body.splitlines()
    while lines:
        first = lines[0].strip()
        if first.lower() in (name.lower(), email, signature.lower()):
            lines.pop(0)
            continue
        break
    body = "\n".join(lines).strip()

    while body:
        lines = body.splitlines()
        last = lines[-1].strip()
        if last.lower() in (name.lower(), email):
            lines.pop()
            body = "\n".join(lines).rstrip()
            continue
        if body.lower().endswith(signature.lower()):
            body = body[: -len(signature)].rstrip()
        break
    body = f"{body}\n\n{signature}".strip()

    message = EmailMessage()
    message["From"] = formataddr((name, email))
    message["To"] = to_email
    message["Subject"] = subject
    domain = email.split("@")[-1].replace(" ", "") if "@" in email else "mailpilot.local"
    message["Message-ID"] = f"<mailpilot-{uuid.uuid4()}@{domain}>"
    message["Auto-Submitted"] = "no"
    if in_reply_to:
        message["In-Reply-To"] = in_reply_to
    elif message_id:
        message["In-Reply-To"] = message_id
    reference_values = []
    if references:
        reference_values.append(references)
    if message_id and message_id not in references:
        reference_values.append(message_id)
    if reference_values:
        message["References"] = " ".join(reference_values)
    message.set_content(body)
    return message


def send_reply(account: dict, message: EmailMessage) -> dict:
    password = decrypt_secret(account["credential_encrypted"]).replace(" ", "").replace("\t", "")
    with smtplib.SMTP(account["smtp_server"], account["smtp_port"], timeout=20) as connection:
        connection.ehlo()
        connection.starttls()
        connection.ehlo()
        connection.login(account["username"], password)
        send_result = connection.send_message(message)
    if send_result:
        rejected = ", ".join(send_result.keys())
        raise RuntimeError(f"SMTP rejected recipients: {rejected}")
    return {
        "smtp_message_id": message["Message-ID"],
        "recipient": message["To"],
    }
