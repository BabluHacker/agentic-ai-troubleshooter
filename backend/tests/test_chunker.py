"""
Tests for ingest/chunker.py
"""
import tempfile
from pathlib import Path

import pytest

from app.ingest.chunker import MAX_CHARS, RawChunk, split_file

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

PYTHON_SAMPLE = '''\
"""Module docstring."""
import os

CONSTANT = 42


def foo():
    return 1


def bar(x):
    return x + 1


class MyClass:
    def method(self):
        pass

    def other(self):
        return 42
'''

JS_SAMPLE = '''\
const VERSION = "1.0";

function greet(name) {
    return `Hello ${name}`;
}

export function add(a, b) {
    return a + b;
}

export class Calculator {
    add(a, b) { return a + b; }
}
'''

GO_SAMPLE = '''\
package main

import "fmt"

func hello() {
    fmt.Println("hi")
}

type User struct {
    Name string
}
'''


def _write_temp(content: str, suffix: str) -> Path:
    f = tempfile.NamedTemporaryFile(
        mode="w", suffix=suffix, delete=False, encoding="utf-8"
    )
    f.write(content)
    f.close()
    return Path(f.name)


# ---------------------------------------------------------------------------
# Python
# ---------------------------------------------------------------------------


def test_python_splits_on_def():
    p = _write_temp(PYTHON_SAMPLE, ".py")
    chunks = split_file(p, "python")
    texts = [c.text for c in chunks]
    assert any("def foo" in t for t in texts)
    assert any("def bar" in t for t in texts)


def test_python_splits_on_class():
    p = _write_temp(PYTHON_SAMPLE, ".py")
    chunks = split_file(p, "python")
    texts = [c.text for c in chunks]
    assert any("class MyClass" in t for t in texts)


# ---------------------------------------------------------------------------
# JavaScript / TypeScript
# ---------------------------------------------------------------------------


def test_js_splits_on_function():
    p = _write_temp(JS_SAMPLE, ".js")
    chunks = split_file(p, "javascript")
    texts = [c.text for c in chunks]
    assert any("function greet" in t for t in texts)


def test_js_splits_on_export():
    p = _write_temp(JS_SAMPLE, ".js")
    chunks = split_file(p, "javascript")
    texts = [c.text for c in chunks]
    assert any("export function add" in t or "export class Calculator" in t for t in texts)


# ---------------------------------------------------------------------------
# Go
# ---------------------------------------------------------------------------


def test_go_splits_on_func():
    p = _write_temp(GO_SAMPLE, ".go")
    chunks = split_file(p, "go")
    texts = [c.text for c in chunks]
    assert any("func hello" in t for t in texts)


def test_go_splits_on_type():
    p = _write_temp(GO_SAMPLE, ".go")
    chunks = split_file(p, "go")
    texts = [c.text for c in chunks]
    assert any("type User" in t for t in texts)


# ---------------------------------------------------------------------------
# Line numbers
# ---------------------------------------------------------------------------


def test_line_numbers_are_1_indexed():
    p = _write_temp(PYTHON_SAMPLE, ".py")
    chunks = split_file(p, "python")
    assert all(c.start_line >= 1 for c in chunks)
    assert all(c.end_line >= c.start_line for c in chunks)


def test_line_numbers_are_contiguous():
    """Chunks from a boundary split should cover the whole file without gaps."""
    p = _write_temp(PYTHON_SAMPLE, ".py")
    chunks = split_file(p, "python")
    # Sort by start line and verify no backward jumps
    sorted_chunks = sorted(chunks, key=lambda c: c.start_line)
    for i in range(1, len(sorted_chunks)):
        assert sorted_chunks[i].start_line <= sorted_chunks[i - 1].end_line + 1


# ---------------------------------------------------------------------------
# Max chars cap
# ---------------------------------------------------------------------------


def test_chunks_do_not_exceed_max_chars():
    big = "x = 1\n" * 1000  # 6 000 chars, well over MAX_CHARS
    p = _write_temp(big, ".py")
    chunks = split_file(p, "python")
    assert all(len(c.text) <= MAX_CHARS for c in chunks)


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


def test_empty_file_returns_no_chunks():
    p = _write_temp("", ".py")
    assert split_file(p, "python") == []


def test_whitespace_only_file_returns_no_chunks():
    p = _write_temp("   \n\n\t\n", ".py")
    assert split_file(p, "python") == []


def test_file_with_no_boundaries_uses_fixed_window():
    # A plain text/yaml file has no definition boundaries → fixed window
    content = "key: value\n" * 10
    p = _write_temp(content, ".yaml")
    chunks = split_file(p, "yaml")
    assert len(chunks) >= 1
    assert all(isinstance(c, RawChunk) for c in chunks)
