"""
Tests for citation parsing and prompt construction (no LLM required).
"""
import re

import pytest

from app.qa.prompts import build_context_block, build_user_message

_CITATION_RE = re.compile(r"\[(\d+)\]")

# ---------------------------------------------------------------------------
# Sample data
# ---------------------------------------------------------------------------

SAMPLE_CHUNKS = [
    {
        "path": "src/auth.py",
        "start_line": 10,
        "end_line": 30,
        "commit_sha": "abc123def456abcd",
        "language": "python",
        "text": "def authenticate(user):\n    return True",
        "repo": "my-repo",
        "score": 0.95,
    },
    {
        "path": "src/session.py",
        "start_line": 55,
        "end_line": 80,
        "commit_sha": "abc123def456abcd",
        "language": "python",
        "text": "class Session:\n    pass",
        "repo": "my-repo",
        "score": 0.88,
    },
    {
        "path": "api/routes.ts",
        "start_line": 1,
        "end_line": 20,
        "commit_sha": "abc123def456abcd",
        "language": "typescript",
        "text": "export function getUser(id: string) {}",
        "repo": "my-repo",
        "score": 0.72,
    },
]


# ---------------------------------------------------------------------------
# build_context_block
# ---------------------------------------------------------------------------


def test_context_block_numbers_all_chunks():
    block = build_context_block(SAMPLE_CHUNKS)
    for i in range(1, len(SAMPLE_CHUNKS) + 1):
        assert f"[{i}]" in block


def test_context_block_includes_paths():
    block = build_context_block(SAMPLE_CHUNKS)
    assert "src/auth.py" in block
    assert "src/session.py" in block
    assert "api/routes.ts" in block


def test_context_block_includes_line_ranges():
    block = build_context_block(SAMPLE_CHUNKS)
    assert "lines 10-30" in block
    assert "lines 55-80" in block
    assert "lines 1-20" in block


def test_context_block_includes_short_sha():
    block = build_context_block(SAMPLE_CHUNKS)
    # Only first 8 chars of the SHA should appear
    assert "abc123de" in block
    assert "abc123def456abcd" not in block


def test_context_block_includes_language_fence():
    block = build_context_block(SAMPLE_CHUNKS)
    assert "```python" in block
    assert "```typescript" in block


def test_context_block_includes_code_text():
    block = build_context_block(SAMPLE_CHUNKS)
    assert "def authenticate" in block
    assert "class Session" in block


def test_empty_chunks_returns_empty_string():
    assert build_context_block([]) == ""


# ---------------------------------------------------------------------------
# build_user_message
# ---------------------------------------------------------------------------


def test_user_message_contains_question():
    block = build_context_block(SAMPLE_CHUNKS)
    msg = build_user_message("How does auth work?", block)
    assert "How does auth work?" in msg


def test_user_message_contains_context():
    block = build_context_block(SAMPLE_CHUNKS)
    msg = build_user_message("test question", block)
    assert "Code snippets:" in msg
    assert "[1]" in msg


# ---------------------------------------------------------------------------
# Citation regex (mirrors the logic in qa/service.py)
# ---------------------------------------------------------------------------


def test_citation_regex_extracts_single():
    answer = "The session is managed in [2]."
    cited = {int(m) for m in _CITATION_RE.findall(answer)}
    assert cited == {2}


def test_citation_regex_extracts_multiple():
    answer = "Auth is in [1] and the session is in [2]. See also [3]."
    cited = {int(m) for m in _CITATION_RE.findall(answer)}
    assert cited == {1, 2, 3}


def test_citation_regex_no_match():
    answer = "I could not find information about that in the indexed codebase."
    cited = {int(m) for m in _CITATION_RE.findall(answer)}
    assert cited == set()


def test_citation_regex_ignores_out_of_range():
    answer = "See [99] for details."
    cited = {int(m) for m in _CITATION_RE.findall(answer)}
    # The regex finds 99; it's the service's job to filter out-of-range — just verify parsing
    assert 99 in cited
