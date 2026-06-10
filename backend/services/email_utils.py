"""Shared email parsing helpers."""
import re

EMAIL_ADDRESS_RE = re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}")
SKIP_RE = re.compile(
    r"^(skip|none|no|nope|no cc|no bcc|nothing|not needed|pass|na|n/a)\.?$",
    re.I,
)


def parse_email_addresses(text: str) -> list[str]:
    if not text:
        return []
    return list(dict.fromkeys(EMAIL_ADDRESS_RE.findall(text)))


def is_skip_response(text: str) -> bool:
    return bool(SKIP_RE.match(text.strip()))
