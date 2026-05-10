"""
Input sanitization utilities.

Protects against prompt injection attacks by cleaning invoice field values
before they are passed to the LLM prompt.
"""

import re
from typing import Optional


# Patterns commonly used in prompt injection attempts
INJECTION_PATTERNS = [
    r"ignore\s+(previous|above|all)\s+(instructions?|prompts?)",
    r"disregard\s+(previous|above|all)",
    r"forget\s+(everything|all|previous)",
    r"system\s*:\s*",
    r"<\|?(system|user|assistant)\|?>",
    r"\[INST\]",
    r"\[/INST\]",
    r"<<SYS>>",
    r"<</SYS>>",
    r"###\s*(instruction|system|human|assistant)",
]

# Compile patterns for efficiency
_INJECTION_RE = re.compile(
    "|".join(INJECTION_PATTERNS), re.IGNORECASE
)


def sanitize_string(value: str, max_length: int = 500) -> str:
    """
    Sanitize a string field for safe LLM prompt injection.

    - Strips whitespace
    - Removes prompt injection patterns
    - Escapes special prompt characters
    - Truncates to max length
    """
    if not value:
        return value

    # Strip whitespace
    value = value.strip()

    # Remove prompt injection patterns
    value = _INJECTION_RE.sub("", value)

    # Escape characters that could be interpreted as prompt delimiters
    value = value.replace("```", "")
    value = value.replace("---", "")
    value = value.replace("===", "")

    # Remove control characters (except newline/tab)
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value)

    # Truncate to max length
    if len(value) > max_length:
        value = value[:max_length] + "..."

    return value


def sanitize_invoice_id(invoice_id: str) -> str:
    """Sanitize invoice ID — allow only alphanumeric, hyphens, underscores."""
    cleaned = re.sub(r"[^a-zA-Z0-9\-_]", "", invoice_id.strip())
    return cleaned[:50]  # Max 50 chars


def sanitize_email(email: str) -> str:
    """Sanitize email address — lowercase, strip whitespace."""
    return email.strip().lower()


def sanitize_amount(amount: float) -> str:
    """Format amount for display in emails."""
    if amount >= 0:
        return f"₹{amount:,.2f}"
    return f"-₹{abs(amount):,.2f}"


def sanitize_for_prompt(data: dict) -> dict:
    """
    Sanitize all string fields in a dictionary for LLM prompt use.

    Returns a new dictionary with sanitized values.
    """
    sanitized = {}
    for key, value in data.items():
        if isinstance(value, str):
            sanitized[key] = sanitize_string(value)
        else:
            sanitized[key] = value
    return sanitized


def is_potentially_malicious(text: str) -> bool:
    """Check if text contains potential prompt injection patterns."""
    if not text:
        return False
    return bool(_INJECTION_RE.search(text))
