"""
Gmail Integration Handler
Handles Gmail Pub/Sub webhooks and Gmail API for sending/receiving emails.
"""

import os
import base64
import logging
from typing import Optional, Dict, Any, List
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default

import httpx
from google.oauth2.credentials import Credentials
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)


class GmailHandler:
    """
    Gmail integration with push notification support via Pub/Sub.
    Maintains conversation continuity via threadId tracking.
    """

    SCOPES = [
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/gmail.send",
    ]

    def __init__(
        self,
        credentials_path: Optional[str] = None,
        token_path: Optional[str] = None,
        topic_name: Optional[str] = None,
    ):
        self.credentials_path = credentials_path or os.getenv(
            "GMAIL_CREDENTIALS_PATH", "credentials.json"
        )
        self.token_path = token_path or os.getenv("GMAIL_TOKEN_PATH", "token.json")
        self.topic_name = topic_name or os.getenv("GMAIL_PUBSUB_TOPIC", "gmail-tickets")
        self._service: Optional[Any] = None
        self._credentials: Optional[Credentials] = None

    def _get_credentials(self) -> Credentials:
        """Load or refresh OAuth2 credentials."""
        if self._credentials:
            return self._credentials

        # Service account for production
        if os.path.exists(self.credentials_path):
            self._credentials = service_account.Credentials.from_service_account_file(
                self.credentials_path, scopes=self.SCOPES
            )
        else:
            # Fallback to OAuth token (development)
            logger.warning(
                f"Credentials file not found at {self.credentials_path}. "
                "Using default credentials (development mode)."
            )
            self._credentials = Credentials(
                token=None,  # Will trigger refresh
                refresh_token=os.getenv("GMAIL_REFRESH_TOKEN"),
                token_uri="https://oauth2.googleapis.com/token",
                client_id=os.getenv("GMAIL_CLIENT_ID"),
                client_secret=os.getenv("GMAIL_CLIENT_SECRET"),
                scopes=self.SCOPES,
            )

        return self._credentials

    def _get_service(self) -> Any:
        """Get or create Gmail API service instance."""
        if self._service is None:
            credentials = self._get_credentials()
            self._service = build("gmail", "v1", credentials=credentials)
        return self._service

    async def setup_push_notifications(
        self, email_address: str, history_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Set up Gmail push notifications via Pub/Sub.
        Returns watch status and expiration.
        """
        try:
            service = self._get_service()
            topic = f"projects/{os.getenv('GCP_PROJECT_ID')}/topics/{self.topic_name}"

            watch_request = {
                "labelIds": ["INBOX", "IMPORTANT"],
                "topicName": topic,
            }

            if history_id:
                watch_request["historyTypes"] = ["messageAdded", "labelAdded"]

            result = service.users().watch(userId="me", body=watch_request).execute()

            logger.info(
                f"Push notifications enabled for {email_address}. "
                f"Expires at {result.get('expiration', 'unknown')}"
            )

            return {
                "success": True,
                "history_id": result.get("historyId"),
                "expiration": result.get("expiration"),
            }

        except HttpError as error:
            logger.error(f"Failed to setup push notifications: {error}")
            return {"success": False, "error": str(error)}

    async def stop_push_notifications(self) -> bool:
        """Stop Gmail push notifications."""
        try:
            service = self._get_service()
            service.users().stop(userId="me").execute()
            logger.info("Push notifications stopped")
            return True
        except HttpError as error:
            logger.error(f"Failed to stop push notifications: {error}")
            return False

    def _clean_email_body(self, raw_body: str) -> str:
        """
        Remove quoted text, signatures, and reply headers from email body.
        Keeps only the newest message content.
        """
        # Common reply indicators to strip
        reply_markers = [
            "\nOn .* wrote:",
            "\nFrom:",
            "\nSent:",
            "\nTo:",
            "\nSubject:",
            "\n-----Original Message-----",
            "\n> ",  # Quoted reply lines
            "\n__",  # Underscore signature separator
            "\n-- \n",  # Standard signature separator
            "\nBest regards",
            "\nKind regards",
            "\nThanks",
            "\nThank you",
        ]

        cleaned = raw_body

        # Find and truncate at first reply marker
        import re

        for marker in reply_markers:
            match = re.search(marker, cleaned, re.IGNORECASE | re.MULTILINE)
            if match:
                cleaned = cleaned[: match.start()].strip()
                break

        # Remove multiple consecutive newlines
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

        return cleaned.strip()

    def _decode_mime_message(self, data: str) -> EmailMessage:
        """Decode base64url-encoded MIME message."""
        # Gmail uses base64url encoding (URL-safe)
        data = data.replace("-", "+").replace("_", "/")
        # Add padding if needed
        padding = 4 - len(data) % 4
        if padding != 4:
            data += "=" * padding

        raw_bytes = base64.b64decode(data)
        return BytesParser(policy=default).parsebytes(raw_bytes)

    async def process_pubsub_message(
        self, pubsub_payload: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Process incoming Pub/Sub webhook message from Gmail.
        Extracts email metadata and fetches full content via Gmail API.

        Returns dict with:
        - customer_email, customer_name, subject, body, threadId, messageId, labels
        """
        try:
            # Pub/Sub message structure
            message_data = pubsub_payload.get("message", {})
            decoded_data = base64.b64decode(message_data.get("data", "")).decode()

            # Gmail history notification
            import json

            history = json.loads(decoded_data)
            email_address = history.get("emailAddress")
            history_id = history.get("historyId")

            logger.info(f"Processing Gmail update for {email_address}, historyId={history_id}")

            # Fetch the actual message
            service = self._get_service()

            # Get message ID from history (simplified - in prod, query history API)
            messages_response = (
                service.users()
                .messages()
                .list(userId="me", maxResults=1, labelIds=["INBOX"])
                .execute()
            )

            messages = messages_response.get("messages", [])
            if not messages:
                logger.warning("No messages found in inbox")
                return None

            message_id = messages[0]["id"]

            # Fetch full message with headers and body
            full_message = (
                service.users()
                .messages()
                .get(userId="me", id=message_id, format="full", metadataHeaders=["From", "To", "Subject", "Thread-Id"])
                .execute()
            )

            # Extract headers
            headers = {h["name"]: h["value"] for h in full_message.get("headers", [])}

            from_email = headers.get("From", "")
            subject = headers.get("Subject", "")
            thread_id = headers.get("Thread-Id") or full_message.get("threadId")

            # Parse sender name and email
            from email.utils import parseaddr

            sender_name, sender_email = parseaddr(from_email)

            # Extract body
            body = ""
            if "payload" in full_message:
                payload = full_message["payload"]

                # Multipart message
                if payload.get("mimeType", "").startswith("multipart/"):
                    for part in payload.get("parts", []):
                        if part.get("mimeType") == "text/plain":
                            body_data = part.get("body", {}).get("data", "")
                            if body_data:
                                body = base64.urlsafe_b64decode(body_data).decode("utf-8")
                                break
                # Simple text message
                elif payload.get("mimeType") == "text/plain":
                    body_data = payload.get("body", {}).get("data", "")
                    if body_data:
                        body = base64.urlsafe_b64decode(body_data).decode("utf-8")

            # Clean the body
            cleaned_body = self._clean_email_body(body)

            # Extract labels for priority detection
            labels = full_message.get("labelIds", [])
            is_important = "IMPORTANT" in labels
            is_starred = "STARRED" in labels

            result = {
                "customer_email": sender_email,
                "customer_name": sender_name or sender_email.split("@")[0],
                "subject": subject,
                "body": cleaned_body,
                "thread_id": thread_id,
                "message_id": message_id,
                "labels": labels,
                "is_important": is_important,
                "is_starred": is_starred,
                "channel": "gmail",
            }

            logger.info(
                f"Processed email from {sender_email}: subject='{subject[:50]}...', "
                f"threadId={thread_id}"
            )

            return result

        except Exception as error:
            logger.exception(f"Failed to process Pub/Sub message: {error}")
            return None

    async def send_reply(
        self,
        thread_id: str,
        to_email: str,
        subject: str,
        body: str,
        in_reply_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send email reply within the same thread.
        Uses Gmail's threading via In-Reply-To header.
        """
        try:
            service = self._get_service()

            # Construct MIME message
            message = EmailMessage()
            message["To"] = to_email
            message["From"] = "support@company.com"  # Configurable
            message["Subject"] = f"Re: {subject}"
            message.set_content(body)

            # Threading headers
            if in_reply_to:
                message["In-Reply-To"] = in_reply_to
                message["References"] = in_reply_to

            # Encode for Gmail API
            encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()

            # Create send request
            send_request = {"raw": encoded_message}

            # If we have a thread_id, send within that thread
            if thread_id:
                # Gmail's send API doesn't directly support thread_id,
                # but In-Reply-To header handles threading
                response = (
                    service.users()
                    .messages()
                    .send(userId="me", body=send_request)
                    .execute()
                )
            else:
                response = (
                    service.users()
                    .messages()
                    .send(userId="me", body=send_request)
                    .execute()
                )

            logger.info(
                f"Sent email reply to {to_email}, threadId={thread_id}, "
                f"messageId={response.get('id')}"
            )

            return {
                "success": True,
                "message_id": response.get("id"),
                "thread_id": response.get("threadId"),
            }

        except HttpError as error:
            logger.error(f"Failed to send email reply: {error}")
            return {"success": False, "error": str(error)}

    async def fetch_email_thread(
        self, thread_id: str
    ) -> List[Dict[str, Any]]:
        """
        Fetch all messages in a Gmail thread for context.
        Returns list of messages with role detection (user/assistant).
        """
        try:
            service = self._get_service()

            thread = (
                service.users()
                .threads()
                .get(userId="me", id=thread_id, format="full")
                .execute()
            )

            messages = []
            for msg in thread.get("messages", []):
                headers = {h["name"]: h["value"] for h in msg.get("headers", [])}
                from_email = headers.get("From", "")

                # Extract body
                body = ""
                if "payload" in msg:
                    payload = msg["payload"]
                    if payload.get("mimeType") == "text/plain":
                        body_data = payload.get("body", {}).get("data", "")
                        if body_data:
                            body = base64.urlsafe_b64decode(body_data).decode("utf-8")

                # Determine role
                sender_domain = from_email.split("@")[-1] if "@" in from_email else ""
                is_internal = sender_domain == "company.com"  # Configurable

                messages.append({
                    "message_id": msg["id"],
                    "from": from_email,
                    "body": self._clean_email_body(body),
                    "role": "assistant" if is_internal else "user",
                    "timestamp": msg.get("internalDate"),
                })

            logger.info(f"Fetched {len(messages)} messages from thread {thread_id}")
            return messages

        except HttpError as error:
            logger.error(f"Failed to fetch email thread: {error}")
            return []
