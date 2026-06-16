"""FastAPI application — eClever AI Troubleshooter backend."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.qa.service import ask
from app.qa.agent import investigate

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


class AgentRequest(BaseModel):
    question: str
    mode: str = "investigate"  # "investigate" | "diagnose"


class TraceStep(BaseModel):
    step: int
    tool: str
    input: str
    preview: str


class AgentCitation(BaseModel):
    n: int
    path: str
    start_line: int
    end_line: int
    url: str


class AgentResponse(BaseModel):
    answer: str
    trace: list[TraceStep]
    citations: list[AgentCitation]
    steps: int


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


@app.post("/api/agent", response_model=AgentResponse)
def agent_endpoint(req: AgentRequest) -> AgentResponse:
    if not req.question.strip():
        raise HTTPException(status_code=422, detail="Question cannot be empty.")
    if req.mode not in ("investigate", "diagnose"):
        raise HTTPException(status_code=422, detail="mode must be 'investigate' or 'diagnose'.")
    try:
        result = investigate(req.question, mode=req.mode)
        return AgentResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
