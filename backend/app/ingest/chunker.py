"""
Language-aware file chunker.

Strategy
--------
1. For known languages split on top-level definition boundaries
   (def/class for Python; function/export/class for JS/TS; etc.).
2. Fallback: fixed sliding windows of ~80 lines with 15-line overlap.
3. Hard cap: 2 000 chars per chunk — oversized sections are re-split.

The public entry point is ``split_file(path, language) -> list[RawChunk]``.
Swapping in a tree-sitter implementation later requires only replacing
that function.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# ---------------------------------------------------------------------------
# Extension → language mapping (allowlist)
# ---------------------------------------------------------------------------

EXTENSION_TO_LANGUAGE: dict[str, str] = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".java": "java",
    ".kt": "kotlin",
    ".go": "go",
    ".sql": "sql",
    ".md": "markdown",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".sh": "shell",
}

ALLOWED_EXTENSIONS: frozenset[str] = frozenset(EXTENSION_TO_LANGUAGE)

# ---------------------------------------------------------------------------
# Per-language boundary patterns
# ---------------------------------------------------------------------------

_PYTHON_BOUNDARY = re.compile(r"^(def |class |async def )", re.MULTILINE)

_JS_BOUNDARY = re.compile(
    r"^(export |function |class |const \w+ = (?:async )?(?:function|\(|\w+ =>))",
    re.MULTILINE,
)

_JAVA_KT_BOUNDARY = re.compile(
    r"^(public |private |protected |fun |class |interface |object )",
    re.MULTILINE,
)

_GO_BOUNDARY = re.compile(r"^(func |type )", re.MULTILINE)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

WINDOW_LINES: int = 80
OVERLAP_LINES: int = 15
MAX_CHARS: int = 2_000


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class RawChunk:
    start_line: int  # 1-indexed
    end_line: int    # 1-indexed, inclusive
    text: str


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def split_file(path: Path, language: str) -> list[RawChunk]:
    """Split *path* into RawChunks using language-appropriate strategy."""
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    if not content.strip():
        return []

    lines = content.splitlines()

    if language == "python":
        chunks = _split_by_boundary(lines, _PYTHON_BOUNDARY)
    elif language in ("typescript", "javascript"):
        chunks = _split_by_boundary(lines, _JS_BOUNDARY)
    elif language in ("java", "kotlin"):
        chunks = _split_by_boundary(lines, _JAVA_KT_BOUNDARY)
    elif language == "go":
        chunks = _split_by_boundary(lines, _GO_BOUNDARY)
    else:
        chunks = _fixed_window(lines)

    return _enforce_max_chars(chunks)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _split_by_boundary(
    lines: list[str], pattern: re.Pattern[str]
) -> list[RawChunk]:
    """Split at definition boundaries; fall back to fixed windows if none found."""
    boundary_idxs: list[int] = [
        i for i, line in enumerate(lines) if pattern.match(line)
    ]

    if not boundary_idxs:
        return _fixed_window(lines)

    chunks: list[RawChunk] = []

    # Preamble (imports, module-level constants before first definition)
    if boundary_idxs[0] > 0:
        preamble = lines[: boundary_idxs[0]]
        chunks.append(
            RawChunk(start_line=1, end_line=boundary_idxs[0], text="\n".join(preamble))
        )

    # Each definition section
    for idx, start in enumerate(boundary_idxs):
        end = boundary_idxs[idx + 1] if idx + 1 < len(boundary_idxs) else len(lines)
        chunks.append(
            RawChunk(
                start_line=start + 1,
                end_line=end,
                text="\n".join(lines[start:end]),
            )
        )

    return chunks


def _fixed_window(lines: list[str]) -> list[RawChunk]:
    """Fixed sliding window fallback."""
    if not lines:
        return []

    chunks: list[RawChunk] = []
    step = WINDOW_LINES - OVERLAP_LINES
    i = 0

    while i < len(lines):
        window = lines[i : i + WINDOW_LINES]
        chunks.append(
            RawChunk(
                start_line=i + 1,
                end_line=i + len(window),
                text="\n".join(window),
            )
        )
        if i + WINDOW_LINES >= len(lines):
            break
        i += step

    return chunks


def _enforce_max_chars(chunks: list[RawChunk]) -> list[RawChunk]:
    """Re-split any chunk that exceeds MAX_CHARS using fixed windows."""
    result: list[RawChunk] = []
    for chunk in chunks:
        if len(chunk.text) <= MAX_CHARS:
            result.append(chunk)
        else:
            sub_lines = chunk.text.splitlines()
            for sub in _fixed_window(sub_lines):
                result.append(
                    RawChunk(
                        start_line=chunk.start_line + sub.start_line - 1,
                        end_line=chunk.start_line + sub.end_line - 1,
                        text=sub.text,
                    )
                )
    return result
