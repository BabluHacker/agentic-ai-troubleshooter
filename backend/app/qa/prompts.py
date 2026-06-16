"""Prompt templates for the QA service."""
from __future__ import annotations

SYSTEM_PROMPT = """\
You are a senior software-engineer assistant for the eClever codebase.

Rules you must follow without exception:
1. Answer ONLY from the numbered code snippets provided below. Do not invent \
or assume code that is not shown.
2. Every factual claim about the code MUST be backed by a citation in the \
form [N] where N is the snippet number.
3. If the answer cannot be found in the provided snippets, respond with \
exactly: "I could not find information about that in the indexed codebase."
4. Be concise and precise. Prefer short explanations with inline citations \
over long paragraphs.
5. When showing code in your answer, keep excerpts short and always cite \
the source snippet.
"""


def build_context_block(chunks: list[dict]) -> str:
    """
    Render retrieved chunks as numbered snippets.

    Format per chunk:
        [N] path/to/file.ext (lines START-END, commit SHORTSHA)
        ```language
        <code text>
        ```
    """
    lines: list[str] = []
    for i, chunk in enumerate(chunks, start=1):
        short_sha = chunk.get("commit_sha", "")[:8]
        header = (
            f"[{i}] {chunk['path']} "
            f"(lines {chunk['start_line']}-{chunk['end_line']}, "
            f"commit {short_sha})"
        )
        lang = chunk.get("language", "")
        lines += [header, f"```{lang}", chunk["text"], "```", ""]
    return "\n".join(lines)


def build_user_message(question: str, context_block: str) -> str:
    return f"Code snippets:\n\n{context_block}\nQuestion: {question}"
