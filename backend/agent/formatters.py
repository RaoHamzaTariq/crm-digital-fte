"""
Channel-Specific Response Formatters

This module formats the AI's raw response text for each communication channel.
Each formatter applies channel-specific conventions, length limits, and styling.
"""

import re
from typing import Optional


def strip_markdown(text: str) -> str:
    """
    Remove markdown formatting from text for plain-text channels.
    Converts **bold** to bold, *italic* to italic, removes links, etc.
    """
    # Remove code blocks
    text = re.sub(r"```[\s\S]*?```", "", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)

    # Convert bold/italic to plain
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"_([^_]+)_", r"\1", text)

    # Remove links but keep text
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)

    # Remove headers
    text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)

    # Remove blockquotes
    text = re.sub(r"^>\s*", "", text, flags=re.MULTILINE)

    # Clean up multiple newlines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def format_for_email(
    message: str,
    customer_name: Optional[str] = None,
    include_greeting: bool = True,
    include_closing: bool = True,
) -> str:
    """
    Format response for email channel.

    Characteristics:
    - Formal greeting with customer name
    - Detailed, well-structured content
    - Professional signature
    - Markdown preserved for HTML email rendering

    Args:
        message: Raw AI response text
        customer_name: Customer's name for personalization
        include_greeting: Whether to include greeting
        include_closing: Whether to include closing signature

    Returns:
        Formatted email body
    """
    formatted = message.strip()

    # Build email
    parts = []

    # Greeting
    if include_greeting:
        if customer_name:
            parts.append(f"Dear {customer_name},")
        else:
            parts.append("Hello,")
        parts.append("")  # Empty line after greeting

    # Main message
    parts.append(formatted)

    # Closing
    if include_closing:
        parts.append("")
        parts.append("Best regards,")
        parts.append("Customer Success Team")
        parts.append("")
        parts.append("---")
        parts.append("This email was sent by your AI Customer Success Assistant.")
        parts.append("Need immediate help? Reply to this email or visit our help center.")

    return "\n".join(parts)


def format_for_whatsapp(
    message: str,
    customer_name: Optional[str] = None,
    include_greeting: bool = True,
    include_closing: bool = True,
    max_length: int = 300,
) -> list[str]:
    """
    Format response for WhatsApp channel.

    Characteristics:
    - Casual greeting with emoji
    - CONCISE: Under 300 characters per message
    - No markdown (WhatsApp doesn't support it well)
    - Emojis used sparingly (1-2 max)
    - Long messages split into multiple parts

    Args:
        message: Raw AI response text
        customer_name: Customer's name for personalization
        include_greeting: Whether to include greeting
        include_closing: Whether to include closing
        max_length: Maximum characters per message (default 300)

    Returns:
        List of message chunks to send sequentially
    """
    # Strip markdown for plain text
    plain_text = strip_markdown(message)

    # Build message
    parts = []

    # Greeting
    if include_greeting:
        if customer_name:
            greeting = f"Hi {customer_name}! 👋"
        else:
            greeting = "Hi there! 👋"
        parts.append(greeting)

    # Split main message into chunks
    chunks = _split_message(plain_text, max_length - 50)  # Reserve space for greeting/closing

    parts.extend(chunks)

    # Closing
    if include_closing and len(parts) < 5:  # Don't add closing if too many chunks
        parts.append("Thanks,\nSupport Team")

    # Ensure each part is under limit
    final_messages = []
    for part in parts:
        if len(part) > max_length:
            # Further split if needed
            sub_chunks = _split_message(part, max_length)
            final_messages.extend(sub_chunks)
        else:
            final_messages.append(part)

    return final_messages


def format_for_web(
    message: str,
    customer_name: Optional[str] = None,
    include_greeting: bool = True,
    include_closing: bool = True,
) -> str:
    """
    Format response for web form channel.

    Characteristics:
    - Semi-formal greeting
    - Balanced length (not too short, not too long)
    - Professional but approachable tone
    - Markdown preserved for rich text display

    Args:
        message: Raw AI response text
        customer_name: Customer's name for personalization
        include_greeting: Whether to include greeting
        include_closing: Whether to include closing

    Returns:
        Formatted web response (HTML-safe markdown)
    """
    formatted = message.strip()

    # Build response
    parts = []

    # Greeting
    if include_greeting:
        if customer_name:
            parts.append(f"Hello {customer_name},")
        else:
            parts.append("Hello,")
        parts.append("")

    # Main message
    parts.append(formatted)

    # Closing
    if include_closing:
        parts.append("")
        parts.append("Best,")
        parts.append("Customer Support Team")

    return "\n".join(parts)


def _split_message(text: str, max_length: int) -> list[str]:
    """
    Split long text into chunks at natural boundaries (sentences, paragraphs).

    Args:
        text: Text to split
        max_length: Maximum length per chunk

    Returns:
        List of text chunks
    """
    if len(text) <= max_length:
        return [text]

    chunks = []
    remaining = text

    while len(remaining) > max_length:
        # Try to split at paragraph boundary
        split_idx = remaining.rfind("\n\n", 0, max_length)

        # Try sentence boundary
        if split_idx == -1:
            for punct in [". ", "! ", "? "]:
                idx = remaining.rfind(punct, 0, max_length)
                if idx != -1:
                    split_idx = idx + 1
                    break

        # Try word boundary
        if split_idx == -1:
            split_idx = remaining.rfind(" ", 0, max_length)

        # Hard split if no boundary found
        if split_idx == -1:
            split_idx = max_length

        chunks.append(remaining[:split_idx].strip())
        remaining = remaining[split_idx:].strip()

    if remaining:
        chunks.append(remaining)

    return chunks


def apply_tone_adaptation(
    message: str,
    tone: str,
    sentiment_score: Optional[float] = None,
) -> str:
    """
    INNOVATION: Apply tone adaptation to raw message.

    Adjusts the message slightly based on the detected sentiment:
    - Adds empathy phrases for frustrated customers
    - Adds enthusiasm for happy customers
    - Adds urgency markers for critical issues

    Args:
        message: Raw AI response
        tone: Tone type (empathetic, professional, friendly, urgent)
        sentiment_score: Optional sentiment score for fine-tuning

    Returns:
        Tone-adapted message
    """
    # These adaptations should ideally be done by the LLM itself
    # This function provides post-hoc adjustments if needed

    if tone == "empathetic":
        # Add empathy prefix if message doesn't already have it
        if not any(word in message.lower() for word in ["sorry", "apologize", "understand", "frustration"]):
            prefix = "I understand how frustrating this must be, and I sincerely apologize for the inconvenience. "
            message = prefix + message

    elif tone == "urgent":
        # Add urgency marker
        if not any(word in message.lower() for word in ["priority", "urgent", "immediately", "right away"]):
            prefix = "I'm treating this as a top priority and working on it right away. "
            message = prefix + message

    elif tone == "friendly":
        # Add warmth
        if not any(word in message.lower() for word in ["great", "glad", "happy", "wonderful"]):
            prefix = "Great to hear from you! "
            message = prefix + message

    return message
