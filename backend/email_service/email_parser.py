import email
import email.utils
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime
import bleach


def decode_text(value: str) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def get_sender_name(address_header: str) -> str:
    parsed = email.utils.parseaddr(address_header)
    return decode_text(parsed[0]) or parsed[1].split("@")[0]


def get_sender_address(address_header: str) -> str:
    return email.utils.parseaddr(address_header)[1]


def get_plain_or_safe_html(message: email.message.EmailMessage) -> tuple[str, str]:
    plain_parts = []
    html_parts = []

    for part in message.walk():
        if part.get_content_maintype() == "multipart":
            continue
        if part.get_filename():
            continue
        disposition = str(part.get("Content-Disposition", "")).lower()
        if "attachment" in disposition:
            continue
        try:
            charset = part.get_content_charset() or "utf-8"
            content = part.get_payload(decode=True)
            text = content.decode(charset, errors="replace") if content else ""
        except Exception:
            text = str(part.get_payload(decode=True) or "")

        if part.get_content_type() == "text/plain":
            plain_parts.append(text)
        elif part.get_content_type() == "text/html":
            html_parts.append(text)

    plain = "\n".join(plain_parts).strip()
    html = "\n".join(html_parts).strip()
    html = bleach.clean(
        html,
        tags={
            "a", "b", "blockquote", "br", "div", "em", "h1", "h2", "h3",
            "hr", "i", "li", "ol", "p", "span", "strong", "table", "tbody",
            "td", "th", "thead", "tr", "u", "ul",
        },
        attributes={
            "a": ["href", "title"],
        },
        protocols={"http", "https", "mailto"},
        strip=True,
    )
    html = bleach.clean(
        html,
        tags={
            "a", "b", "blockquote", "br", "div", "em", "h1", "h2", "h3",
            "hr", "i", "li", "ol", "p", "span", "strong", "table", "tbody",
            "td", "th", "thead", "tr", "u", "ul",
        },
        attributes={"a": ["href", "title"]},
        protocols={"http", "https", "mailto"},
        strip=True,
    )
    if not plain and html:
        plain = html
    return plain or "(No readable email body found)", html


def get_address_list(value: str) -> list[dict]:
    if not value:
        return []
    result = []
    for name, address in email.utils.getaddresses([value]):
        if address:
            result.append({
                "name": decode_text(name) or address.split("@")[0],
                "email": address,
            })
    return result


def get_attachments(message: email.message.EmailMessage) -> list[dict]:
    attachments = []
    for part in message.walk():
        filename = decode_text(part.get_filename() or "")
        disposition = str(part.get("Content-Disposition", "")).lower()
        if filename or "attachment" in disposition:
            payload = part.get_payload(decode=True)
            attachments.append({
                "filename": filename or "unnamed_attachment",
                "content_type": part.get_content_type(),
                "size": len(payload) if payload else 0,
            })
    return attachments


def parse_message(raw_bytes: bytes) -> dict:
    message = email.message_from_bytes(raw_bytes)
    sender_header = decode_text(message.get("From", ""))
    subject = decode_text(message.get("Subject", "(No subject)"))
    body, html_body = get_plain_or_safe_html(message)
    received = parsedate_to_datetime(message.get("Date")) if message.get("Date") else None

    return {
        "sender_name": get_sender_name(sender_header),
        "sender_email": get_sender_address(sender_header),
        "subject": subject,
        "body": body,
        "html_body": html_body,
        "to": get_address_list(decode_text(message.get("To", ""))),
        "cc": get_address_list(decode_text(message.get("Cc", ""))),
        "reply_to": get_address_list(decode_text(message.get("Reply-To", ""))),
        "attachments": get_attachments(message),
        "message_id": (message.get("Message-ID") or "").strip(),
        "in_reply_to": (message.get("In-Reply-To") or "").strip(),
        "references": (message.get("References") or "").strip(),
        "received_at": received.isoformat() if received else None,
    }
