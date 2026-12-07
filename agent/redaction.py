"""Secret detection and redaction applied to EVERY piece of outbound LLM context (X03/N01).

This is defence in depth on top of Gitleaks; it is not permission to send private code.
"""

from __future__ import annotations

import re

PATTERNS: list[tuple[str, re.Pattern]] = [
    ("demo-synthetic-secret", re.compile(r"DEMO_ONLY_FAKE_[A-Z0-9_]{6,}")),
    ("google-api-key", re.compile(r"AIza[0-9A-Za-z_\-]{35}")),
    ("aws-access-key", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\b(ghp|gho|ghu|ghs|ghr|github_pat)_[A-Za-z0-9_]{20,}")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----|$)")),
    ("bearer-token", re.compile(r"(?i)bearer\s+[A-Za-z0-9\-._~+/]{20,}=*")),
    ("assigned-credential", re.compile(
        r"(?i)\b(api_key|apikey|secret|password|passwd|token)\s*[:=]\s*[\"']([^\"'\s]{8,})[\"']")),
]

REDACTED = "[REDACTED]"


def detect(text: str) -> list[str]:
    """Return the names of secret patterns found (never the values)."""
    return [name for name, pat in PATTERNS if pat.search(text or "")]


def redact(text: str) -> str:
    out = text or ""
    for name, pat in PATTERNS:
        if name == "assigned-credential":
            out = pat.sub(lambda m: m.group(0).replace(m.group(2), REDACTED), out)
        else:
            out = pat.sub(REDACTED, out)
    return out
