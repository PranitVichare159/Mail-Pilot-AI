import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from email_service.email_parser import parse_message
from storage.json_storage import read_json
from ai_service.reply_generator import normalize_reply_signature
from email_service.smtp_sender import build_reply_message
from routes.email_account_routes import normalize_gmail_credentials


class Phase12Tests(unittest.TestCase):
    def test_gmail_username_is_normalized_to_email_address(self):
        self.assertEqual(
            normalize_gmail_credentials(
                "priyanka@example.com",
                "Gmail",
                "Priyanka",
            ),
            "priyanka@example.com",
        )
    def test_reply_headers_strip_line_breaks(self):
        message = build_reply_message(
            from_name="Pranit\r\nAdmin",
            from_email="pranit@example.com",
            to_email="sender\r\n@example.com",
            subject="Leave request\r\nApproved",
            body="Hello",
            message_id="<bad\r\nmessage-id>",
            in_reply_to="<reply\r\nid>",
            references="<ref\r\none>",
        )
        self.assertEqual(str(message["To"]), "sender@example.com")
        self.assertEqual(str(message["Subject"]), "Leave request Approved")
        self.assertIn("Pranit Admin", str(message["From"]))
    def test_sender_signature_is_moved_to_the_end(self):
        reply = normalize_reply_signature(
            "Pranit Vichare\nvichare086@gmail.com\nHello, I can help.",
            "Pranit Vichare",
            "Pranit Vichare\nvichare086@gmail.com",
        )
        self.assertTrue(reply.endswith("Pranit Vichare\nvichare086@gmail.com"))
        self.assertFalse(reply.startswith("Pranit Vichare"))
    def test_plain_mime_parser(self):
        raw = (
            b"From: John Smith <john@example.com>\r\n"
            b"To: support@example.com\r\n"
            b"Subject: Timeline request\r\n"
            b"Content-Type: text/plain; charset=utf-8\r\n\r\n"
            b"Could you share the timeline by Friday?"
        )
        parsed = parse_message(raw)
        self.assertEqual(parsed["sender_name"], "John Smith")
        self.assertEqual(parsed["sender_email"], "john@example.com")
        self.assertIn("timeline", parsed["body"].lower())

    def test_html_is_sanitized(self):
        raw = (
            b"From: Jane <jane@example.com>\r\n"
            b"Subject: Test\r\n"
            b"Content-Type: text/html; charset=utf-8\r\n\r\n"
            b"<p>Hello</p><script>alert(1)</script><img src=javascript:alert(1)>"
        )
        parsed = parse_message(raw)
        self.assertNotIn("<script>", parsed["html_body"].lower())
        self.assertNotIn("javascript:", parsed["html_body"].lower())

    def test_required_json_files_exist(self):
        for filename in (
            "users.json",
            "admins.json",
            "email_accounts.json",
            "email_history.json",
            "generated_replies.json",
            "activity_logs.json",
        ):
            self.assertIsInstance(read_json(filename, []), list)


if __name__ == "__main__":
    unittest.main()
