"""
The troubleshooting agent loop.

Drives a multi-step Bedrock Converse conversation in which the model can call
tools (search_code, grep, read_file, list_directory) to investigate the
codebase before producing a final, cited answer.

Every Bedrock call routes through the egress gateway (redaction + audit).
The full tool-call trace is captured so the UI can show how the agent reasoned.
"""
from __future__ import annotations

from app.config import get_settings
from app.egress.gateway import converse
from app.qa.tools import TOOL_CONFIG, execute_tool

_MAX_STEPS = 8

# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

INVESTIGATE_PROMPT = """\
You are a senior software engineer investigating the eClever codebase to answer
a developer's question. You have tools to explore the code.

Method:
1. Plan briefly, then USE TOOLS to gather evidence. Do not guess.
2. Prefer grep for exact symbols/strings and search_code for concepts. Use
   read_file to confirm details before concluding.
3. Investigate across multiple files when the answer spans services.
4. Stop calling tools once you have enough evidence.

Final answer rules:
- Ground every claim in code you actually read.
- Cite sources inline as `path:start-end` (e.g. `auth-service/app.py:40-58`).
- Be concise and concrete. Quote short code snippets where helpful.
- If the codebase does not contain the answer, say so plainly.
"""

DIAGNOSE_PROMPT = """\
You are a senior engineer doing root-cause analysis on the eClever codebase.
The developer will describe a bug, a symptom, an error, or a stack trace.

Method:
1. Use tools to locate the relevant code (grep for error strings/symbols,
   search_code for behavior, read_file to inspect). Trace the data/control flow
   across files as needed.
2. Identify the precise ROOT CAUSE — the specific line(s) and why they are wrong
   (race condition, off-by-one, missing validation, wrong status code, etc.).
3. Consider edge cases and confirm by reading the actual code.

Final answer format (use these markdown sections):
## Root cause
One or two sentences naming the exact problem, with a `path:start-end` citation.

## Why it happens
A short explanation grounded in the code you read.

## Proposed fix
A minimal unified diff or a corrected code snippet, with the file path.

## Severity
One of: Critical / High / Medium / Low — and a one-line justification.

Always cite `path:start-end` for the code you reference.
"""


def _summarize_tool_input(name: str, args: dict) -> str:
    if name == "search_code":
        return args.get("query", "")
    if name == "grep":
        g = args.get("path_glob")
        return args.get("pattern", "") + (f"  (in {g})" if g else "")
    if name == "read_file":
        s, e = args.get("start_line"), args.get("end_line")
        rng = f":{s}-{e}" if s or e else ""
        return f"{args.get('path', '')}{rng}"
    if name == "list_directory":
        return args.get("path", "") or "/"
    return str(args)


def investigate(question: str, mode: str = "investigate") -> dict:
    """
    Run the agentic investigation loop.

    Parameters
    ----------
    question : the developer's question / bug report / stack trace
    mode     : "investigate" (default) or "diagnose" (bug root-cause analysis)

    Returns
    -------
    {
        "answer":    str,            # final markdown answer
        "trace":     list[dict],     # step-by-step tool calls + previews
        "citations": list[dict],     # files the agent read (with deep links)
        "steps":     int,
    }
    """
    cfg = get_settings()
    system_prompt = DIAGNOSE_PROMPT if mode == "diagnose" else INVESTIGATE_PROMPT

    messages: list[dict] = [{"role": "user", "content": [{"text": question}]}]
    trace: list[dict] = []
    read_files: dict[str, dict] = {}  # path -> {start,end} (for citations)

    answer = ""
    steps = 0

    for steps in range(1, _MAX_STEPS + 1):
        response = converse(messages, system_prompt, TOOL_CONFIG)
        out_msg = response["output"]["message"]
        messages.append(out_msg)
        stop = response.get("stopReason")

        # Capture any assistant prose ("thinking out loud")
        for block in out_msg["content"]:
            if "text" in block and block["text"].strip():
                answer = block["text"]  # last text wins as the running answer

        if stop != "tool_use":
            break

        # Execute every tool call in this turn, collect results
        tool_results = []
        for block in out_msg["content"]:
            if "toolUse" not in block:
                continue
            tu = block["toolUse"]
            name, args = tu["name"], tu.get("input", {})
            result = execute_tool(name, args)

            trace.append(
                {
                    "step": steps,
                    "tool": name,
                    "input": _summarize_tool_input(name, args),
                    "preview": result[:300],
                }
            )

            # Track read files for citation deep links
            if name == "read_file" and not result.startswith("File not found"):
                path = args.get("path", "")
                if path:
                    read_files[path] = {
                        "start": args.get("start_line", 1) or 1,
                        "end": args.get("end_line", 0) or 0,
                    }

            tool_results.append(
                {
                    "toolResult": {
                        "toolUseId": tu["toolUseId"],
                        "content": [{"text": result}],
                    }
                }
            )

        messages.append({"role": "user", "content": tool_results})

    citations = _build_citations(read_files)
    return {"answer": answer, "trace": trace, "citations": citations, "steps": steps}


def _build_citations(read_files: dict[str, dict]) -> list[dict]:
    cfg = get_settings()
    base = cfg.bitbucket_repo_url.rstrip("/").removesuffix(".git")
    is_github = "github.com" in base
    # Best-effort commit pin: read from any indexed chunk's metadata is overkill;
    # use the cloned repo HEAD instead.
    sha = _repo_head(cfg.repo_dir)

    citations = []
    for n, (path, rng) in enumerate(read_files.items(), start=1):
        start = rng["start"]
        end = rng["end"] or start
        whole_file = rng["start"] == 1 and not rng["end"]
        if is_github:
            anchor = "" if whole_file else f"#L{start}-L{end}"
            url = f"{base}/blob/{sha}/{path}{anchor}"
        else:
            anchor = "" if whole_file else f"#lines-{start}:{end}"
            url = f"{base}/src/{sha}/{path}{anchor}"
        citations.append(
            {"n": n, "path": path, "start_line": start, "end_line": end, "url": url}
        )
    return citations


def _repo_head(repo_dir) -> str:
    import subprocess

    try:
        r = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
        return r.stdout.strip()
    except Exception:
        return "HEAD"
