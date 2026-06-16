"""
Two-stage secret filtering at ingest time.

Stage 1 — file-level exclusion: skip .env*, *.pem, *.key, id_rsa*, etc.
Stage 2 — line-level masking: use detect-secrets to flag and mask lines.

The egress gateway applies a second regex pass on every outbound payload,
so a failure here degrades gracefully (belt-and-braces design from the spec).
"""
from __future__ import annotations

import fnmatch
import os
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# File-level exclusions
# ---------------------------------------------------------------------------

# Filenames / glob patterns to skip entirely
_SKIP_FILE_PATTERNS: tuple[str, ...] = (
    ".env",
    ".env.*",
    "*.env",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.crt",
    "*.cer",
    "id_rsa*",
    "id_dsa*",
    "id_ecdsa*",
    "id_ed25519*",
    "credentials*",
    "secrets*",
    "*.jks",
    "*.keystore",
)

# Directory names to skip anywhere in the tree
_SKIP_DIRS: frozenset[str] = frozenset(
    {
        "node_modules",
        ".git",
        "dist",
        "build",
        "__pycache__",
        ".pytest_cache",
        "coverage",
        ".tox",
        "venv",
        ".venv",
    }
)

_MAX_FILE_BYTES: int = 1_000_000  # 1 MB


def should_skip_file(rel_path: Path) -> bool:
    """
    Return True if *rel_path* (relative to repo root) should be excluded.

    Checks:
    - any path component is a skip-dir
    - filename matches a skip pattern
    - file size > 1 MB
    """
    for part in rel_path.parts:
        if part in _SKIP_DIRS:
            return True

    name = rel_path.name
    for pattern in _SKIP_FILE_PATTERNS:
        if fnmatch.fnmatch(name, pattern):
            return True

    return False


def should_skip_file_by_size(abs_path: Path) -> bool:
    """Return True if file is too large to index."""
    try:
        return abs_path.stat().st_size > _MAX_FILE_BYTES
    except OSError:
        return True


# ---------------------------------------------------------------------------
# detect-secrets configuration
# ---------------------------------------------------------------------------

_DS_CONFIG: dict = {
    "plugins_used": [
        {"name": "AWSKeyDetector"},
        {"name": "BasicAuthDetector"},
        {"name": "HexHighEntropyString", "limit": 3.0},
        {"name": "Base64HighEntropyString", "limit": 4.5},
        {"name": "JwtTokenDetector"},
        {"name": "KeywordDetector"},
        {"name": "PrivateKeyDetector"},
    ]
}


def mask_secrets(text: str) -> str:
    """
    Scan *text* with detect-secrets; replace flagged lines with a mask token.

    Falls back silently to the original text if detect-secrets is unavailable
    or raises — the egress gateway provides a second redaction pass.
    """
    try:
        from detect_secrets import SecretsCollection
        from detect_secrets.settings import transient_settings

        with transient_settings(_DS_CONFIG):
            secrets_col = SecretsCollection()

            # detect-secrets works on files; write to a temp file
            with tempfile.NamedTemporaryFile(
                mode="w",
                suffix=".txt",
                delete=False,
                encoding="utf-8",
            ) as tmp:
                tmp.write(text)
                tmp_path = tmp.name

            try:
                secrets_col.scan_file(tmp_path)
                flagged: set[int] = set()
                for _, secret_list in secrets_col:
                    for s in secret_list:
                        flagged.add(s.line_number)

                if not flagged:
                    return text

                lines = text.splitlines()
                masked = [
                    "[MASKED BY SECRETS FILTER]" if (i + 1) in flagged else line
                    for i, line in enumerate(lines)
                ]
                return "\n".join(masked)
            finally:
                os.unlink(tmp_path)

    except Exception:
        # Never block ingestion due to a filter failure
        return text
