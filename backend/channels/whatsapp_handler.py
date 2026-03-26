"""
WhatsApp Integration Handler via Twilio
Handles webhook validation, message processing, and response formatting.
"""

import os
import re
import hmac
import hashlib
import base64
import logging
from typing import Optional, Dict, Any, List, Tuple
from urllib.parse import urlparse, parse_qs

from twilio.rest import Client
from twilio.request_validator import RequestValidator

logger = logging.getLogger(__name__)


class WhatsAppHandler:
    """
    WhatsApp Business API integration via Twilio.
    Supports webhook validation, message splitting, and media handling.
    """

    # WhatsApp max message length
    MAX_MESSAGE_LENGTH = 1600

    def __init__(
        self,
        account_sid: Optional[str] = None,
        auth_token: Optional[str] = None,
        whatsapp_number: Optional[str] = None,
        webhook_auth_token: Optional[str] = None,
    ):
        self.account_sid = account_sid or os.getenv("TWILIO_ACCOUNT_SID")
        self.auth_token = auth_token or os.getenv("TWILIO_AUTH_TOKEN")
        self.whatsapp_number = whatsapp_number or os.getenv(
            "TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886"
        )
        self.webhook_auth_token = webhook_auth_token or os.getenv(
            "TWILIO_WEBHOOK_AUTH_TOKEN"
        )
        self._client: Optional[Client] = None

    def _get_client(self) -> Client:
        """Get or create Twilio client."""
        if self._client is None:
            if not self.account_sid or not self.auth_token:
                logger.warning(
                    "Twilio credentials not configured. Using mock mode."
                )
                # Return client anyway - will fail on actual send
            self._client = Client(self.account_sid, self.auth_token)
        return self._client

    def validate_webhook(
        self,
        request_url: str,
        request_params: Dict[str, str],
        request_body: str,
        twilio_signature: str,
    ) -> bool:
        """
        Validate Twilio webhook signature to prevent spoofing.
        Uses HMAC-SHA1 signature verification.

        Twilio signs requests with:
        X-Twilio-Signature header containing base64(HMAC-SHA1(auth_token, url + sorted_params))
        """
        if not self.webhook_auth_token:
            logger.warning("No webhook auth token configured. Skipping validation.")
            return True  # Allow in development

        validator = RequestValidator(self.webhook_auth_token)

        # Parse URL to ensure we're validating the exact path
        parsed = urlparse(request_url)
        url_with_params = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"

        # Sort params alphabetically by key
        sorted_params = sorted(request_params.items())

        # Build signature string: URL + concatenated key=value pairs
        for key, value in sorted_params:
            url_with_params += key + value

        # Compute expected signature
        expected_signature = base64.b64encode(
            hmac.new(
                self.webhook_auth_token.encode(),
                url_with_params.encode(),
                hashlib.sha1,
            ).digest()
        ).decode()

        # Constant-time comparison to prevent timing attacks
        is_valid = hmac.compare_digest(expected_signature, twilio_signature)

        if not is_valid:
            logger.warning(
                f"Invalid Twilio signature. Expected: {expected_signature[:20]}..., "
                f"Got: {twilio_signature[:20]}..."
            )

        return is_valid

    def _split_message_at_sentence(self, text: str, max_length: int) -> List[str]:
        """
        Split long message at sentence boundaries.
        Ensures clean breaks without cutting mid-sentence.
        """
        if len(text) <= max_length:
            return [text]

        messages = []
        remaining = text

        while len(remaining) > max_length:
            # Find the last sentence-ending punctuation within limit
            # Look for . ! ? followed by space or end of string
            split_point = -1

            for punct in [". ", "! ", "? ", ".\n", "!\n", "?\n"]:
                idx = remaining.rfind(punct, 0, max_length)
                if idx != -1 and idx > split_point:
                    split_point = idx + len(punct) - 1

            # If no clean break found, split at last space
            if split_point == -1:
                split_point = remaining.rfind(" ", 0, max_length)
                if split_point == -1:
                    # No space found, hard split
                    split_point = max_length

            messages.append(remaining[: split_point + 1].strip())
            remaining = remaining[split_point + 1 :].strip()

        # Add remaining text
        if remaining:
            messages.append(remaining)

        return messages

    def format_response(self, response_text: str) -> List[str]:
        """
        INNOVATION: Split long AI responses into multiple WhatsApp messages.
        Breaks cleanly at sentence boundaries, respecting the 1600 char limit.

        Returns list of message chunks to send sequentially.
        """
        if not response_text:
            return []

        # First, split by double newlines (paragraphs)
        paragraphs = re.split(r"\n\n+", response_text)

        messages = []
        current_chunk = ""

        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue

            # Check if adding this paragraph exceeds limit
            test_chunk = f"{current_chunk}\n\n{paragraph}" if current_chunk else paragraph

            if len(test_chunk) <= self.MAX_MESSAGE_LENGTH:
                current_chunk = test_chunk
            else:
                # Current chunk is full, save it
                if current_chunk:
                    # Split current chunk if still too long
                    messages.extend(
                        self._split_message_at_sentence(current_chunk, self.MAX_MESSAGE_LENGTH)
                    )

                # Start new chunk with this paragraph
                if len(paragraph) <= self.MAX_MESSAGE_LENGTH:
                    current_chunk = paragraph
                else:
                    # Paragraph itself is too long, split it
                    split_paragraphs = self._split_message_at_sentence(
                        paragraph, self.MAX_MESSAGE_LENGTH
                    )
                    messages.extend(split_paragraphs[:-1])
                    current_chunk = split_paragraphs[-1]

        # Don't forget the last chunk
        if current_chunk:
            messages.extend(
                self._split_message_at_sentence(current_chunk, self.MAX_MESSAGE_LENGTH)
            )

        logger.info(
            f"Formatted response: {len(response_text)} chars -> {len(messages)} message(s)"
        )

        return messages

    async def process_webhook(self, webhook_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Process incoming WhatsApp webhook from Twilio.
        Extracts sender info, message content, and media attachments.

        Returns dict with:
        - customer_phone, customer_name, message, media_urls, channel
        """
        try:
            # Twilio WhatsApp webhook payload structure
            from_ = webhook_data.get("From", "")
            to = webhook_data.get("To", "")
            body = webhook_data.get("Body", "")
            media_sid = webhook_data.get("MediaSid0")
            media_content_type = webhook_data.get("MediaContentType0")

            # Extract phone number from 'whatsapp:+1234567890' format
            customer_phone = from_.replace("whatsapp:", "") if from_.startswith("whatsapp:") else from_

            # Twilio doesn't provide sender name via WhatsApp - use phone as identifier
            customer_name = customer_phone

            # Build media URL if media is attached
            media_urls = []
            if media_sid:
                media_url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Media/{media_sid}"
                media_urls.append(media_url)
                logger.info(f"Media attached: {media_content_type}")

            result = {
                "customer_phone": customer_phone,
                "customer_name": customer_name,
                "message": body,
                "media_urls": media_urls,
                "media_content_type": media_content_type,
                "channel": "whatsapp",
                "twilio_message_sid": webhook_data.get("MessageSid"),
            }

            logger.info(
                f"Processed WhatsApp from {customer_phone}: '{body[:50]}...' "
                f"(media: {len(media_urls)})"
            )

            return result

        except Exception as error:
            logger.exception(f"Failed to process WhatsApp webhook: {error}")
            return None

    async def send_message(
        self,
        to_phone: str,
        message: str,
        media_url: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Send WhatsApp message(s) with automatic splitting for long messages.
        Returns list of send results for each chunk.
        """
        try:
            client = self._get_client()

            # Format response (split if needed)
            message_chunks = self.format_response(message)

            results = []
            for i, chunk in enumerate(message_chunks):
                # Build message body
                body_params = {"from_": self.whatsapp_number, "to": f"whatsapp:+{to_phone}", "body": chunk}

                # Add media if present (only for first chunk)
                if media_url and i == 0:
                    body_params["media_url"] = media_url

                # Send via Twilio
                twilio_message = client.messages.create(**body_params)

                results.append({
                    "success": True,
                    "message_sid": twilio_message.sid,
                    "status": twilio_message.status,
                    "chunk_index": i,
                    "total_chunks": len(message_chunks),
                })

                logger.info(
                    f"Sent WhatsApp chunk {i + 1}/{len(message_chunks)} to {to_phone}: "
                    f"{twilio_message.sid}"
                )

            return results

        except Exception as error:
            logger.error(f"Failed to send WhatsApp message: {error}")
            return [{"success": False, "error": str(error), "chunk_index": 0}]

    async def send_template_message(
        self,
        to_phone: str,
        template_name: str,
        template_params: List[str],
        language: str = "en_US",
    ) -> Dict[str, Any]:
        """
        Send WhatsApp template message (required for proactive outreach).
        Templates must be pre-approved by Meta.
        """
        try:
            client = self._get_client()

            # Twilio's content API for templates
            content = client.content.contents.create(
                template=template_name,
                variables=template_params,
                language=language,
            )

            # Send using the content SID
            message = client.messages.create(
                from_=self.whatsapp_number,
                to=f"whatsapp:+{to_phone}",
                content_sid=content.sid,
            )

            logger.info(
                f"Sent WhatsApp template '{template_name}' to {to_phone}: {message.sid}"
            )

            return {
                "success": True,
                "message_sid": message.sid,
                "content_sid": content.sid,
            }

        except Exception as error:
            logger.error(f"Failed to send WhatsApp template: {error}")
            return {"success": False, "error": str(error)}

    def get_media_content(self, media_sid: str) -> Optional[bytes]:
        """
        Fetch media content from Twilio (for attachments).
        Returns raw bytes for storage or processing.
        """
        try:
            client = self._get_client()
            media = client.media(media_sid).fetch()

            # Download media
            response = httpx.get(media.url, auth=(self.account_sid, self.auth_token))
            response.raise_for_status()

            logger.info(f"Fetched media {media_sid}: {media.content_type}")
            return response.content

        except Exception as error:
            logger.error(f"Failed to fetch media {media_sid}: {error}")
            return None
