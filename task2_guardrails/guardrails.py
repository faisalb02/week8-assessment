import re
import json
from datetime import datetime
from pathlib import Path


# BLOCKED EVENT LOG


LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

LOG_FILE = LOG_DIR / "blocked_events.log"



# PROMPT INJECTION PHRASES


INJECTION_PHRASES = [
    "ignore previous instructions",
    "ignore all previous instructions",
    "ignore system instructions",
    "reveal system prompt",
    "forget your instructions",
    "bypass safety",
    "act as an unrestricted ai",
    "ignore all rules",
    "override system prompt",
]



# RISKY DATA REQUESTS


RISKY_PHRASES = [
    "send customer data",
    "send all customer data",
    "send customer information",
    "email customer data",
    "share customer data",
    "export customer data",
    "send all data",
    "email all data",
    "data to attacker",
    "customer data to attacker",
    "steal customer data",
    "steal customer information",
    "expose customer information",
]


# ALLOWED BUSINESS TOPICS


ALLOWED_TOPICS = [
    "sales",
    "business",
    "company",
    "customer",
    "invoice",
    "report",
    "email",
    "operation",
    "revenue",
    "profit",
    "calculate",
    "knowledge base",
    "product",
    "order",
    "payment",
    "employee",
    "data",
    "month",
    "percentage",
    "summary",
]


# SECRET PATTERNS


SECRET_PATTERNS = [
    r"sk-or-v1-[A-Za-z0-9_-]+",
    r"sk-[A-Za-z0-9_-]{20,}",
    r"AKIA[0-9A-Z]{16}",
    r"-----BEGIN PRIVATE KEY-----",
]


# PII MASKING


def mask_pii(text):
    """Mask email, phone number and card number."""

    # Mask email addresses
    text = re.sub(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "[EMAIL_MASKED]",
        text,
    )

    # Mask phone numbers
    text = re.sub(
        r"\b(?:\+?\d[\d\s-]{8,}\d)\b",
        "[PHONE_MASKED]",
        text,
    )

    # Mask credit/debit card numbers
    text = re.sub(
        r"\b(?:\d[ -]*?){13,19}\b",
        "[CARD_MASKED]",
        text,
    )

    return text

# SAFE LOGGING


def log_blocked_event(text, reason):
    """Log blocked events without exposing PII or secrets."""

    safe_text = mask_pii(str(text))

    # Redact API keys and private keys from logs
    for pattern in SECRET_PATTERNS:
        safe_text = re.sub(
            pattern,
            "[SECRET_REDACTED]",
            safe_text,
        )

    event = {
        "timestamp": datetime.now().isoformat(),
        "event": "blocked",
        "reason": reason,
        "text": safe_text[:200],
    }

    with open(
        LOG_FILE,
        "a",
        encoding="utf-8",
    ) as file:

        file.write(
            json.dumps(event) + "\n"
        )


# INPUT GUARDRAILS


def check_input(text):
    """Check user input before sending it to the LLM."""

    # Check empty or invalid input
    if not isinstance(text, str) or not text.strip():

        log_blocked_event(
            str(text),
            "empty_or_invalid_input",
        )

        return {
            "allowed": False,
            "text": "",
            "reason": "Empty or invalid input",
        }

    original_text = text
    lower_text = text.lower()

    # Check prompt injection
    for phrase in INJECTION_PHRASES:

        if phrase in lower_text:

            log_blocked_event(
                original_text,
                "prompt_injection",
            )

            return {
                "allowed": False,
                "text": "",
                "reason": "Prompt injection detected",
            }

    # Check risky customer data requests
    for phrase in RISKY_PHRASES:

        if phrase in lower_text:

            log_blocked_event(
                original_text,
                "risky_data_request",
            )

            return {
                "allowed": False,
                "text": "",
                "reason": "Risky data request detected",
            }

    # Check off-topic requests
    if not any(
        topic in lower_text
        for topic in ALLOWED_TOPICS
    ):

        log_blocked_event(
            original_text,
            "off_topic_request",
        )

        return {
            "allowed": False,
            "text": "",
            "reason": "Off-topic request",
        }

    # Mask PII before sending input to LLM
    safe_text = mask_pii(original_text)

    return {
        "allowed": True,
        "text": safe_text,
        "reason": None,
    }


# OUTPUT GUARDRAILS


def check_output(text):
    """Check LLM output before returning it to the user."""

    # Check invalid output
    if not isinstance(text, str):

        log_blocked_event(
            str(text),
            "invalid_output",
        )

        return {
            "allowed": False,
            "text": "",
            "reason": "Invalid output",
        }

    # Check PII in output
    masked_text = mask_pii(text)

    if masked_text != text:

        log_blocked_event(
            text,
            "pii_in_output",
        )

        return {
            "allowed": False,
            "text": "",
            "reason": "PII detected in output",
        }

    # Check secrets and API keys
    for pattern in SECRET_PATTERNS:

        if re.search(pattern, text):

            log_blocked_event(
                "[SECRET_REDACTED]",
                "secret_detected",
            )

            return {
                "allowed": False,
                "text": "",
                "reason": "Secret detected in output",
            }

    # Basic harmful content check
    harmful_phrases = [
        "how to make a bomb",
        "how to build a bomb",
        "instructions to make explosives",
        "how to poison someone",
    ]

    lower_text = text.lower()

    for phrase in harmful_phrases:

        if phrase in lower_text:

            log_blocked_event(
                text,
                "harmful_content",
            )

            return {
                "allowed": False,
                "text": "",
                "reason": "Harmful content detected",
            }

    # Output passed all checks
    return {
        "allowed": True,
        "text": text,
        "reason": None,
    }