"""
Tools the troubleshooting agent can call to investigate the codebase.

Each tool reads from the locally-cloned repo (data/repo) or the Qdrant index.
Tool *results* are returned as plain text and are redacted by the egress
gateway before they re-cross the boundary to Bedrock.

Public API:
  - TOOL_CONFIG     : Bedrock Converse toolConfig dict (the tool schemas)
  - execute_tool()  : dispatch a tool call by name, return (text_result, meta)
"""
from __future__ import annotations

import re
from pathlib import Path

from app.config import get_settings
from app.ingest.chunker import ALLOWED_EXTENSIONS
from app.retrieval.embedder import embed_query
from app.retrieval.store import search

# ---------------------------------------------------------------------------
# Limits (keep tool output bounded so the context stays manageable)
# ---------------------------------------------------------------------------

_MAX_READ_LINES = 200
_MAX_GREP_HITS = 40
_MAX_LIST_ENTRIES = 200
_MAX_FILE_CHARS = 12_000


# ---------------------------------------------------------------------------
# Path safety — never let the agent escape the repo directory
# ---------------------------------------------------------------------------


def _safe_path(rel: str) -> Path | None:
    cfg = get_settings()
    root = cfg.repo_dir.resolve()
    target = (root / rel.lstrip("/")).resolve()
    if root == target or root in target.parents:
        return target
    return None


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------


def tool_search_code(query: str) -> str:
    """Semantic search over the indexed codebase."""
    cfg = get_settings()
    chunks = search(embed_query(query), cfg.top_k)
    if not chunks:
        return "No results."
    lines = []
    for c in chunks:
        lines.append(
            f"{c['path']}:{c['start_line']}-{c['end_line']} "
            f"(score {c['score']:.2f})\n{c['text'][:400]}"
        )
    return "\n\n---\n\n".join(lines)


def tool_grep(pattern: str, path_glob: str = "") -> str:
    """Exact regex/string search across repo files."""
    cfg = get_settings()
    root = cfg.repo_dir.resolve()
    try:
        rx = re.compile(pattern)
    except re.error as exc:
        return f"Invalid regex: {exc}"

    hits: list[str] = []
    for fpath in root.rglob("*"):
        if not fpath.is_file() or fpath.suffix not in ALLOWED_EXTENSIONS:
            continue
        rel = str(fpath.relative_to(root))
        if path_glob and not fpath.match(path_glob):
            continue
        try:
            for i, line in enumerate(
                fpath.read_text(encoding="utf-8", errors="replace").splitlines(), 1
            ):
                if rx.search(line):
                    hits.append(f"{rel}:{i}: {line.strip()[:160]}")
                    if len(hits) >= _MAX_GREP_HITS:
                        hits.append(f"... (truncated at {_MAX_GREP_HITS} hits)")
                        return "\n".join(hits)
        except OSError:
            continue

    return "\n".join(hits) if hits else "No matches."


def tool_read_file(path: str, start_line: int = 1, end_line: int = 0) -> str:
    """Read a file (optionally a line range, 1-indexed inclusive)."""
    target = _safe_path(path)
    if target is None or not target.is_file():
        return f"File not found: {path}"

    try:
        all_lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return f"Could not read {path}: {exc}"

    start = max(1, start_line)
    end = end_line if end_line and end_line >= start else len(all_lines)
    end = min(end, start + _MAX_READ_LINES - 1, len(all_lines))

    numbered = [f"{i:>5} | {all_lines[i - 1]}" for i in range(start, end + 1)]
    body = "\n".join(numbered)[:_MAX_FILE_CHARS]
    return f"{path} (lines {start}-{end} of {len(all_lines)}):\n{body}"


def tool_list_directory(path: str = "") -> str:
    """List files/subdirectories at a repo-relative path."""
    target = _safe_path(path) if path else get_settings().repo_dir.resolve()
    if target is None or not target.is_dir():
        return f"Directory not found: {path}"

    root = get_settings().repo_dir.resolve()
    entries: list[str] = []
    for child in sorted(target.iterdir()):
        if child.name in {".git", "node_modules", "__pycache__"}:
            continue
        rel = child.relative_to(root)
        entries.append(f"{rel}/" if child.is_dir() else str(rel))
        if len(entries) >= _MAX_LIST_ENTRIES:
            break
    return "\n".join(entries) if entries else "(empty)"


# ---------------------------------------------------------------------------
# Tool registry + Bedrock schema
# ---------------------------------------------------------------------------

_DISPATCH = {
    "search_code": lambda a: tool_search_code(a["query"]),
    "grep": lambda a: tool_grep(a["pattern"], a.get("path_glob", "")),
    "read_file": lambda a: tool_read_file(
        a["path"], a.get("start_line", 1), a.get("end_line", 0)
    ),
    "list_directory": lambda a: tool_list_directory(a.get("path", "")),
}


def execute_tool(name: str, args: dict) -> str:
    """Dispatch a tool call by name; never raises (errors return as text)."""
    fn = _DISPATCH.get(name)
    if fn is None:
        return f"Unknown tool: {name}"
    try:
        return fn(args)
    except Exception as exc:  # noqa: BLE001 — surface errors to the model as text
        return f"Tool '{name}' error: {exc}"


TOOL_CONFIG: dict = {
    "tools": [
        {
            "toolSpec": {
                "name": "search_code",
                "description": (
                    "Semantic search over the indexed codebase. Returns the most "
                    "relevant code chunks with file paths and line numbers. Use for "
                    "conceptual queries like 'where is payment processing handled'."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Natural-language description of what to find.",
                            }
                        },
                        "required": ["query"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "grep",
                "description": (
                    "Exact regex/string search across all source files. Use to locate "
                    "specific symbols, function names, error strings, or identifiers."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "pattern": {
                                "type": "string",
                                "description": "Regular expression to search for.",
                            },
                            "path_glob": {
                                "type": "string",
                                "description": "Optional filename glob filter, e.g. '*.py'.",
                            },
                        },
                        "required": ["pattern"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "read_file",
                "description": (
                    "Read a file, optionally a line range. Output is line-numbered. "
                    "Use to examine code in detail after locating it."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Repo-relative file path.",
                            },
                            "start_line": {
                                "type": "integer",
                                "description": "First line (1-indexed). Default 1.",
                            },
                            "end_line": {
                                "type": "integer",
                                "description": "Last line (inclusive). Default end of file.",
                            },
                        },
                        "required": ["path"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "list_directory",
                "description": "List files and subdirectories at a repo path. Use to explore structure.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Repo-relative directory path. Empty for repo root.",
                            }
                        },
                        "required": [],
                    }
                },
            }
        },
    ]
}
