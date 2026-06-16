"""FastAPI application — eClever AI Troubleshooter backend."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.qa.service import ask

app = FastAPI(
    title="eClever AI Troubleshooter",
    version="0.1.0",
    description="Self-hosted RAG assistant over the eClever Bitbucket codebase.",
)


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class AskRequest(BaseModel):
    question: str


class Citation(BaseModel):
    n: int
    path: str
    start_line: int
    end_line: int
    commit_sha: str
    url: str


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/ask", response_model=AskResponse)
def ask_endpoint(req: AskRequest) -> AskResponse:
    if not req.question.strip():
        raise HTTPException(status_code=422, detail="Question cannot be empty.")
    try:
        result = ask(req.question)
        return AskResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
