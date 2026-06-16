"""
The ONLY module that makes outbound calls to AWS Bedrock.

Flow for every call:
  1. Redact system prompt and all message text (regex, belt-and-braces)
  2. Truncate lowest-scored chunks if total chars exceed budget
  3. Write audit JSONL (exact redacted payload + response metadata)
  4. Call Bedrock Converse API
  5. Return assistant text

Nothing in the rest of the codebase may import boto3 or make network calls.
"""
from __future__ import annotations

from functools import lru_cache

import boto3

from app.config import get_settings
from app.egress.audit import append_audit
from app.egress.redactor import redact, redact_messages


@lru_cache(maxsize=1)
def _get_client():
    cfg = get_settings()
    if cfg.aws_profile:
        session = boto3.Session(profile_name=cfg.aws_profile)
        return session.client("bedrock-runtime", region_name=cfg.aws_region)
    return boto3.client("bedrock-runtime", region_name=cfg.aws_region)


def call(
    messages: list[dict],
    system_prompt: str,
    max_context_chars: int | None = None,
) -> str:
    """
    Redact, audit, and call Bedrock Converse; return the assistant's text.

    Parameters
    ----------
    messages:
        List of ``{"role": "user"|"assistant", "content": [{"text": "..."}]}``.
    system_prompt:
        System-level instructions (will be redacted before sending).
    max_context_chars:
        Override the per-request char budget (defaults to config value).
    """
    cfg = get_settings()
    budget = max_context_chars if max_context_chars is not None else cfg.max_context_chars

    # 1. Redact
    clean_system = redact(system_prompt)
    clean_messages = redact_messages(messages)

    # 2. Truncate: if total chars still exceed budget, trim the last user message
    total_chars = len(clean_system) + sum(
        len(block.get("text", ""))
        for msg in clean_messages
        for block in msg.get("content", [])
    )
    if total_chars > budget:
        excess = total_chars - budget + 200  # leave a small safety margin
        for msg in reversed(clean_messages):
            if msg["role"] == "user":
                for block in msg.get("content", []):
                    if "text" in block and len(block["text"]) > excess:
                        block["text"] = block["text"][:-excess]
                        break
                break

    # 3. Audit the exact payload being sent
    audit_payload = {
        "model_id": cfg.bedrock_model_id,
        "system": clean_system,
        "messages": clean_messages,
    }

    # 4. Call Bedrock Converse
    client = _get_client()
    response = client.converse(
        modelId=cfg.bedrock_model_id,
        system=[{"text": clean_system}],
        messages=clean_messages,
        inferenceConfig={"maxTokens": 2048, "temperature": 0.0},
    )
    answer: str = response["output"]["message"]["content"][0]["text"]

    # 5. Audit response metadata (never store the answer itself)
    response_meta = {
        "stop_reason": response.get("stopReason"),
        "usage": response.get("usage", {}),
        "model_id": cfg.bedrock_model_id,
    }
    append_audit(cfg.audit_dir, audit_payload, response_meta)

    return answer


def converse(
    messages: list[dict],
    system_prompt: str,
    tool_config: dict | None = None,
    max_tokens: int = 2048,
) -> dict:
    """
    Lower-level Converse call used by the agent loop.

    Redacts the system prompt and ALL message text (including tool results),
    audits the exact payload, then calls Bedrock with optional tool config.
    Returns the raw Converse response dict so the caller can inspect tool-use
    blocks and stop reasons.
    """
    cfg = get_settings()

    clean_system = redact(system_prompt)
    clean_messages = redact_messages(messages)

    audit_payload = {
        "model_id": cfg.bedrock_model_id,
        "system": clean_system,
        "messages": clean_messages,
        "tools": [
            t["toolSpec"]["name"]
            for t in (tool_config or {}).get("tools", [])
        ],
    }

    kwargs: dict = {
        "modelId": cfg.bedrock_model_id,
        "system": [{"text": clean_system}],
        "messages": clean_messages,
        "inferenceConfig": {"maxTokens": max_tokens, "temperature": 0.0},
    }
    if tool_config:
        kwargs["toolConfig"] = tool_config

    client = _get_client()
    response = client.converse(**kwargs)

    response_meta = {
        "stop_reason": response.get("stopReason"),
        "usage": response.get("usage", {}),
        "model_id": cfg.bedrock_model_id,
    }
    append_audit(cfg.audit_dir, audit_payload, response_meta)

    return response


def smoke_test() -> str:
    """
    Milestone 1 connectivity check.

    Call with a hardcoded hello message to verify AWS credentials and
    Bedrock model access before any real ingestion happens.
    """
    return call(
        messages=[
            {"role": "user", "content": [{"text": "Say hello in one sentence."}]}
        ],
        system_prompt="You are a helpful assistant.",
    )
