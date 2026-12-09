"""FastAPI 서버: 웹 UI(static/index.html)와 에이전트 사이의 REST API.

실행:  uvicorn crossroads.api:app --reload
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .agent import AgentError, CrossroadsAgent
from .db import Store

ROOT = Path(__file__).resolve().parent.parent
STATUS = {"empty_input": 400, "bad_index": 400, "bad_answer": 400, "bad_feedback": 400, "empty_answer": 400, "not_ready": 409,
          "not_found": 404, "provider_mismatch": 409, "rate_limited": 429, "quota_daily": 429, "busy": 503, "refusal": 422, "auth": 503, "connection": 503}

app = FastAPI(title="생각의 교차로")
store = Store(os.environ.get("CROSSROADS_DB", ROOT / "crossroads.db"))
_agent: CrossroadsAgent | None = None


def agent() -> CrossroadsAgent:
    # Claude 클라이언트는 첫 요청 때 만든다: 자격 증명이 없어도 저장된 기록과 사고지도는 열린다.
    global _agent
    if _agent is None:
        _agent = CrossroadsAgent(store)
    return _agent


@app.exception_handler(AgentError)
def _agent_error(_: Request, e: AgentError):
    # 사용자에게는 짧은 안내만 보낸다. 깨진 JSON이나 내부 오류는 노출하지 않는다 (PRD 27장).
    return JSONResponse({"error": e.code, "message": str(e)}, status_code=STATUS.get(e.code, 502))


class NewThought(BaseModel):
    text: str = Field(min_length=1, max_length=200)


class Choice(BaseModel):
    index: int


class Rating(BaseModel):
    kind: str  # connection | question
    index: int = 0
    verdict: str | None = None  # None이면 평가 취소


class Reply(BaseModel):
    answer: str = ""
    free: str = Field("", max_length=2000)


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.post("/api/sessions")
def start(body: NewThought):
    return agent().start(body.text)


@app.post("/api/sessions/{sid}/more")
def more(sid: str):
    return agent().more(sid)


@app.post("/api/sessions/{sid}/choose")
def choose(sid: str, body: Choice):
    return agent().choose(sid, body.index)


@app.post("/api/sessions/{sid}/save")
def save(sid: str, body: Reply):
    return agent().save(sid, body.answer, body.free)


@app.put("/api/sessions/{sid}/feedback")
def rate(sid: str, body: Rating):
    return agent().rate(sid, body.kind, body.index, body.verdict)


@app.get("/api/feedback")
def feedback(prompt_version: str | None = None):
    return store.list_feedback(prompt_version)


@app.get("/api/feedback/summary")
def feedback_summary():
    return store.feedback_summary()


@app.get("/api/trails")
def trails(limit: int = 500):
    return store.list_trails(min(max(limit, 1), 1000))


@app.get("/api/trails/{tid}")
def trail(tid: str):
    t = store.get_trail(tid)
    if not t:
        raise AgentError("기록을 찾을 수 없어요.", "not_found")
    return t


@app.delete("/api/trails/{tid}")
def delete_trail(tid: str):
    if not store.delete_trail(tid):
        raise AgentError("기록을 찾을 수 없어요.", "not_found")
    return {"ok": True}


@app.get("/api/map")
def thought_map():
    return store.thought_map()
