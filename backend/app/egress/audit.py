"""Append-only JSONL audit log.

Every outbound Bedrock call writes the exact redacted payload that was sent
plus the response metadata. The answer text itself is NOT stored — only meta.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def append_audit(
    audit_dir: Path,
    redacted_payload: dict,
    response_meta: dict,
) -> None:
    """Append one audit record to data/audit/audit.jsonl."""
    audit_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "redacted_payload": redacted_payload,
        "response_meta": response_meta,
    }
    log_path = audit_dir / "audit.jsonl"
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
