"""
Tests for egress/redactor.py

Strategy: plant fake secrets, verify they are stripped; verify clean code is untouched.
"""
import pytest
from app.egress.redactor import redact, redact_messages


# ---------------------------------------------------------------------------
# AWS credentials
# ---------------------------------------------------------------------------


def test_redacts_aws_access_key_id():
    text = "Configure with AKIAIOSFODNN7EXAMPLE as the key ID."
    assert "AKIAIOSFODNN7EXAMPLE" not in redact(text)


def test_redacts_aws_secret_via_keyword():
    text = "aws_secret_access_key=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
    assert "wJalrXUtnFEMI" not in redact(text)


# ---------------------------------------------------------------------------
# JWT
# ---------------------------------------------------------------------------


def test_redacts_jwt():
    jwt = (
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
        ".eyJzdWIiOiIxMjM0NTY3ODkwIn0"
        ".SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    )
    result = redact(jwt)
    assert jwt not in result
    assert "[REDACTED:JWT]" in result


# ---------------------------------------------------------------------------
# Generic key=value secrets
# ---------------------------------------------------------------------------


def test_redacts_password_equals():
    assert "hunter2" not in redact("password=hunter2")


def test_redacts_token_colon():
    assert "tok_abc123" not in redact("token: tok_abc123")


def test_redacts_api_key():
    assert "sk-12345" not in redact("api_key=sk-12345")


# ---------------------------------------------------------------------------
# PEM block
# ---------------------------------------------------------------------------


def test_redacts_pem_block():
    pem = (
        "-----BEGIN RSA PRIVATE KEY-----\n"
        "MIIEpAIBAAKCAQEAvery_fake_key_data\n"
        "-----END RSA PRIVATE KEY-----"
    )
    result = redact(pem)
    assert "MIIEpAIBAAKCAQEAvery_fake_key_data" not in result
    assert "[REDACTED:PEM_BLOCK]" in result


# ---------------------------------------------------------------------------
# Email / IP
# ---------------------------------------------------------------------------


def test_redacts_email():
    result = redact("Contact dev@example.com for support.")
    assert "dev@example.com" not in result
    assert "[REDACTED:EMAIL]" in result


def test_redacts_ipv4():
    result = redact("Server at 192.168.1.42 failed.")
    assert "192.168.1.42" not in result


def test_preserves_localhost():
    text = "Listening on 127.0.0.1:8000"
    assert "127.0.0.1" in redact(text)


# ---------------------------------------------------------------------------
# Clean code passes through unmodified
# ---------------------------------------------------------------------------


def test_clean_python_unchanged():
    code = "def authenticate(user_id: str) -> bool:\n    return True"
    assert redact(code) == code


def test_clean_variable_name_unchanged():
    code = "token_count = len(tokens)"
    # "token_count" should NOT be matched — pattern requires a value after =/:
    result = redact(code)
    assert "token_count" in result


# ---------------------------------------------------------------------------
# redact_messages
# ---------------------------------------------------------------------------


def test_redact_messages_strips_from_content():
    messages = [
        {"role": "user", "content": [{"text": "My password=secret123 is here"}]}
    ]
    result = redact_messages(messages)
    assert "secret123" not in result[0]["content"][0]["text"]


def test_redact_messages_preserves_structure():
    messages = [
        {"role": "user", "content": [{"text": "Hello world"}]},
        {"role": "assistant", "content": [{"text": "Hi there"}]},
    ]
    result = redact_messages(messages)
    assert len(result) == 2
    assert result[0]["role"] == "user"
    assert result[1]["role"] == "assistant"
