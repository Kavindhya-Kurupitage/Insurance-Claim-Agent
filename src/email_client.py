import base64
import json
import re
from dataclasses import dataclass, field
from email.mime.text import MIMEText
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

import config
from src.attachment_processor import EmailAttachment


@dataclass
class IncomingEmail:
    message_id: str
    thread_id: str
    subject: str
    sender: str
    reply_to: str
    body: str
    received_at: str
    attachments: list[EmailAttachment] = field(default_factory=list)


class GmailClient:
    """Read and send emails via Gmail API."""

    def __init__(self) -> None:
        self._service = build("gmail", "v1", credentials=self._get_credentials())

    def _get_credentials(self) -> Credentials:
        config.CREDENTIALS_DIR.mkdir(parents=True, exist_ok=True)
        creds: Credentials | None = None

        if config.GMAIL_TOKEN_FILE.exists():
            creds = Credentials.from_authorized_user_file(
                str(config.GMAIL_TOKEN_FILE), config.GMAIL_SCOPES
            )

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not config.GMAIL_CREDENTIALS_FILE.exists():
                    raise FileNotFoundError(
                        f"Gmail credentials not found at {config.GMAIL_CREDENTIALS_FILE}. "
                        "Download OAuth credentials from Google Cloud Console and run "
                        "python scripts/setup_gmail.py"
                    )
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(config.GMAIL_CREDENTIALS_FILE), config.GMAIL_SCOPES
                )
                creds = flow.run_local_server(port=0)

            config.GMAIL_TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

        return creds

    @staticmethod
    def _extract_email_address(raw: str) -> str:
        match = re.search(r"<([^>]+)>", raw)
        if match:
            return match.group(1).strip()
        return raw.strip()

    @staticmethod
    def _decode_body(payload: dict) -> str:
        body = ""

        if payload.get("body", {}).get("data"):
            body = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")

        for part in payload.get("parts", []):
            mime = part.get("mimeType", "")
            if mime == "text/plain" and part.get("body", {}).get("data"):
                body = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
                break
            if mime.startswith("multipart/"):
                nested = GmailClient._decode_body(part)
                if nested:
                    body = nested
                    break
            if mime == "text/html" and not body and part.get("body", {}).get("data"):
                raw = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
                body = re.sub(r"<[^>]+>", " ", raw)
                body = re.sub(r"\s+", " ", body).strip()

        return body.strip()

    def _download_attachment(self, message_id: str, attachment_id: str) -> bytes:
        att = (
            self._service.users()
            .messages()
            .attachments()
            .get(userId="me", messageId=message_id, id=attachment_id)
            .execute()
        )
        return base64.urlsafe_b64decode(att["data"])

    def _collect_attachments(self, message_id: str, payload: dict) -> list[EmailAttachment]:
        attachments: list[EmailAttachment] = []

        def walk(part: dict) -> None:
            filename = part.get("filename") or ""
            body = part.get("body", {})
            mime = part.get("mimeType", "application/octet-stream")

            if filename and body.get("attachmentId"):
                ext = Path(filename).suffix.lower()
                if ext in config.SUPPORTED_ATTACHMENT_EXTENSIONS:
                    data = self._download_attachment(message_id, body["attachmentId"])
                    attachments.append(
                        EmailAttachment(
                            filename=filename,
                            mime_type=mime,
                            data=data,
                            size_bytes=len(data),
                        )
                    )

            for nested in part.get("parts", []):
                walk(nested)

        walk(payload)
        return attachments

    def fetch_unread_claims(self, query: str | None = None) -> list[IncomingEmail]:
        query = query or config.GMAIL_CLAIM_QUERY
        result = (
            self._service.users()
            .messages()
            .list(userId="me", q=query, maxResults=20)
            .execute()
        )

        emails: list[IncomingEmail] = []
        for item in result.get("messages", []):
            msg = (
                self._service.users()
                .messages()
                .get(userId="me", id=item["id"], format="full")
                .execute()
            )
            headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
            sender = headers.get("from", "unknown")
            reply_to = headers.get("reply-to") or sender

            emails.append(
                IncomingEmail(
                    message_id=msg["id"],
                    thread_id=msg.get("threadId", msg["id"]),
                    subject=headers.get("subject", "(no subject)"),
                    sender=sender,
                    reply_to=self._extract_email_address(reply_to),
                    body=self._decode_body(msg["payload"]),
                    received_at=headers.get("date", ""),
                    attachments=self._collect_attachments(msg["id"], msg["payload"]),
                )
            )

        return emails

    def send_reply(
        self,
        to: str,
        subject: str,
        body: str,
        thread_id: str | None = None,
        in_reply_to_message_id: str | None = None,
    ) -> str:
        message = MIMEText(body, "plain", "utf-8")
        message["to"] = to
        message["subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"

        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
        send_body: dict = {"raw": raw}
        if thread_id:
            send_body["threadId"] = thread_id

        sent = (
            self._service.users()
            .messages()
            .send(userId="me", body=send_body)
            .execute()
        )
        return sent["id"]

    def mark_as_read(self, message_id: str) -> None:
        self._service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"removeLabelIds": ["UNREAD"]},
        ).execute()


class ProcessedEmailTracker:
    """Persist IDs of emails already handled by the agent."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or config.PROCESSED_IDS_FILE
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._ids: set[str] = self._load()

    def _load(self) -> set[str]:
        if not self._path.exists():
            return set()
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return set(data.get("processed_ids", []))
        except (json.JSONDecodeError, OSError):
            return set()

    def _save(self) -> None:
        self._path.write_text(
            json.dumps({"processed_ids": sorted(self._ids)}, indent=2),
            encoding="utf-8",
        )

    def is_processed(self, message_id: str) -> bool:
        return message_id in self._ids

    def mark_processed(self, message_id: str) -> None:
        self._ids.add(message_id)
        self._save()
