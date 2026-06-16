"""Regex-based redactor for outbound content.

Strips AWS keys, JWTs, key=value secrets, emails, IPs, and PEM blocks before
any text crosses the egress boundary. This is belt-and-braces: ingest also
strips secrets at index time.
"""
from __future__ import annotations

import re

# Each entry: (label_for_replacement, compiled_pattern)
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    # AWS access key IDs
    ("AWS_KEY_ID", re.compile(r"AKIA[0-9A-Z]{16}")),
    # AWS secret access keys following a known keyword
    (
        "AWS_SECRET",
        re.compile(
            r"(?i)(?:aws_secret_access_key|aws_secret)\s*[=:]\s*[A-Za-z0-9/+=]{40}"
        ),
    ),
    # JSON Web Tokens
    (
        "JWT",
        re.compile(r"eyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]*"),
    ),
    # Generic key=value / key: value secrets
    (
        "SECRET_KV",
        re.compile(
            r"(?i)(?:password|passwd|secret|token|api_key|apikey|api_secret"
            r"|client_secret|auth_token|access_token|private_key|encryption_key)"
            r"\s*[=:]\s*\S+"
        ),
    ),
    # PEM private/certificate key blocks
    (
        "PEM_BLOCK",
        re.compile(
            r"-----BEGIN [A-Z ]+-----[\s\S]+?-----END [A-Z ]+-----",
            re.MULTILINE,
        ),
    ),
    # Email addresses
    (
        "EMAIL",
        re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"),
    ),
    # IPv4 addresses (skip localhost and 0.0.0.0)
    (
        "IP",
        re.compile(
            r"\b(?!127\.0\.0\.1\b)(?!0\.0\.0\.0\b)(?:\d{1,3}\.){3}\d{1,3}\b"
        ),
    ),
]


def redact(text: str) -> str:
    """Return *text* with all sensitive patterns replaced by [REDACTED:LABEL]."""
    for label, pattern in _PATTERNS:
        text = pattern.sub(f"[REDACTED:{label}]", text)
    return text


def redact_messages(messages: list[dict]) -> list[dict]:
    """Redact all text inside a Bedrock Converse messages list.

    Handles plain text blocks and toolResult blocks (file contents and search
    results fed back to the model must also be sanitized before they re-cross
    the boundary).
    """
    result: list[dict] = []
    for msg in messages:
        new_msg = dict(msg)
        if "content" in new_msg:
            new_content = []
            for block in new_msg["content"]:
                new_block = dict(block)
                if "text" in new_block:
                    new_block["text"] = redact(new_block["text"])
                if "toolResult" in new_block:
                    tr = dict(new_block["toolResult"])
                    tr["content"] = [
                        {**item, "text": redact(item["text"])}
                        if "text" in item
                        else item
                        for item in tr.get("content", [])
                    ]
                    new_block["toolResult"] = tr
                new_content.append(new_block)
            new_msg["content"] = new_content
        result.append(new_msg)
    return result
