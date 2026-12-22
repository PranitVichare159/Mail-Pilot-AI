import imaplib
import threading
import time
import logging
from datetime import datetime, timezone

from ai_service.email_analyzer import analyze_email
from email_service.email_parser import parse_message
from storage.encryption import decrypt_secret
from storage.json_storage import read_json, update_json
from notification_service import publish_event


logger = logging.getLogger("mailpilot.imap")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ImapMonitorManager:
    def __init__(self, poll_interval_seconds: int = 30) -> None:
        self.poll_interval_seconds = poll_interval_seconds
        self._threads: dict[str, threading.Thread] = {}
        self._stops: dict[str, threading.Event] = {}
        self._lock = threading.RLock()

    def sync_account_state(self, account_id: str, changes: dict) -> None:
        def mutate(accounts):
            for account in accounts:
                if account["id"] == account_id:
                    account.update(changes)
                    break
            return accounts
        update_json("email_accounts.json", [], mutate)

    def start_all(self) -> None:
        for account in read_json("email_accounts.json", []):
            if account.get("active", True) and account.get("monitoring", True):
                self.start(account["id"])

    def start(self, account_id: str) -> bool:
        with self._lock:
            if account_id in self._threads and self._threads[account_id].is_alive():
                return False
            stop_event = threading.Event()
            thread = threading.Thread(
                target=self._run,
                args=(account_id, stop_event),
                name=f"imap-{account_id}",
                daemon=True,
            )
            self._stops[account_id] = stop_event
            self._threads[account_id] = thread
            thread.start()
            return True

    def stop(self, account_id: str) -> bool:
        with self._lock:
            event = self._stops.get(account_id)
            if not event:
                return False
            event.set()
            self._stops.pop(account_id, None)
            self._threads.pop(account_id, None)
            self.sync_account_state(account_id, {
                "monitoring": False,
                "monitoring_status": "Stopped",
            })
            return True

    def restart(self, account_id: str) -> bool:
        with self._lock:
            event = self._stops.get(account_id)
            if event:
                event.set()
            self._stops.pop(account_id, None)
            self._threads.pop(account_id, None)
        self.sync_account_state(account_id, {"monitoring": True})
        return self.start(account_id)

    def status(self) -> dict[str, dict]:
        accounts = read_json("email_accounts.json", [])
        result = {}
        for account in accounts:
            thread = self._threads.get(account["id"])
            result[account["id"]] = {
                "running": bool(thread and thread.is_alive()),
                "monitoring_status": account.get("monitoring_status", "Not started"),
                "last_sync": account.get("last_sync"),
                "last_error": account.get("last_error"),
                "processed_count": len(account.get("processed_uids", [])),
                "latest_email": account.get("latest_email"),
            }
        return result

    def _run(self, account_id: str, stop_event: threading.Event) -> None:
        self.sync_account_state(account_id, {
            "monitoring": True,
            "monitoring_status": "Starting",
            "last_error": None,
        })

        while not stop_event.is_set():
            try:
                account = next(
                    (item for item in read_json("email_accounts.json", []) if item["id"] == account_id),
                    None,
                )
                if not account or not account.get("active", True) or not account.get("monitoring", True):
                    self.sync_account_state(account_id, {"monitoring_status": "Stopped"})
                    return

                self._poll(account)
                self.sync_account_state(account_id, {
                    "monitoring_status": "Connected",
                    "last_sync": now_iso(),
                    "last_error": None,
                })
            except Exception as exc:
                logger.error(
                    "IMAP account %s failed: %s",
                    account_id,
                    exc,
                )
                self.sync_account_state(account_id, {
                    "monitoring_status": "Error",
                    "last_error": str(exc),
                })

            stop_event.wait(self.poll_interval_seconds)

    def _poll(self, account: dict) -> None:
        password = decrypt_secret(account["credential_encrypted"]).replace(" ", "").replace("\t", "")
        with imaplib.IMAP4_SSL(account["imap_server"], account["imap_port"], timeout=15) as connection:
            connection.login(account["username"], password)
            connection.select("INBOX", readonly=True)
            status, data = connection.uid("search", None, "ALL")
            if status != "OK":
                raise RuntimeError("Could not search the INBOX")

            uids = data[0].split() if data and data[0] else []
            recent_uids = uids[-10:]
            processed_uids = set(account.get("processed_uids", []))
            newest_uid = recent_uids[-1].decode("ascii") if recent_uids else None

            for uid_bytes in recent_uids:
                uid = uid_bytes.decode("ascii")
                if uid in processed_uids:
                    continue

                fetch_status, fetch_data = connection.uid("fetch", uid_bytes, "(RFC822)")
                if fetch_status != "OK" or not fetch_data or not fetch_data[0]:
                    continue
                raw = fetch_data[0][1]
                parsed = parse_message(raw)
                history_key = f"{account['id']}:{uid}:{parsed['message_id']}"
                existing = read_json("email_history.json", [])
                if any(item.get("unique_key") == history_key for item in existing):
                    processed_uids.add(uid)
                    continue

                item = {
                    "id": f"{account['id']}:{uid}",
                    "account_id": account["id"],
                    "assigned_user_ids": account.get("assigned_user_ids", []),
                    "unique_key": history_key,
                    "uid": uid,
                    "sender_name": parsed["sender_name"],
                    "sender_email": parsed["sender_email"],
                    "subject": parsed["subject"],
                    "body": parsed["body"],
                    "html_body": parsed["html_body"],
                    "to": parsed["to"],
                    "cc": parsed["cc"],
                    "reply_to": parsed["reply_to"],
                    "attachments": parsed["attachments"],
                    "message_id": parsed["message_id"],
                    "in_reply_to": parsed["in_reply_to"],
                    "references": parsed["references"],
                    "received_at": parsed["received_at"],
                    "processing_status": "New",
                    "received_at_local": now_iso(),
                }

                def append(history):
                    if any(record.get("unique_key") == history_key for record in history):
                        return history
                    history.insert(0, item)
                    return history
                update_json("email_history.json", [], append)

                if uid == newest_uid:
                    try:
                        analysis = analyze_email(item)

                        def mark_analyzed(records):
                            for record in records:
                                if record["id"] == item["id"]:
                                    record["analysis"] = analysis
                                    record["processing_status"] = "Analyzed"
                            return records
                        update_json("email_history.json", [], mark_analyzed)
                    except Exception as exc:
                        def mark_analysis_error(records):
                            for record in records:
                                if record["id"] == item["id"]:
                                    record["processing_status"] = "Analysis Failed"
                                    record["analysis_error"] = str(exc)
                            return records
                        update_json("email_history.json", [], mark_analysis_error)

                processed_uids.add(uid)
                publish_event("email_received", {
                    "email_id": item["id"],
                    "account_id": item["account_id"],
                    "sender_name": item["sender_name"],
                    "sender_email": item["sender_email"],
                    "subject": item["subject"],
                })

            def update_account(accounts):
                for candidate in accounts:
                    if candidate["id"] == account["id"]:
                        candidate["processed_uids"] = sorted(processed_uids)
                        account_history = [
                            record for record in read_json("email_history.json", [])
                            if record.get("account_id") == account["id"]
                        ]
                        candidate["latest_email"] = (
                            account_history[0].get("received_at_local")
                            if account_history
                            else None
                        )
                        break
                return accounts
            update_json("email_accounts.json", [], update_account)
