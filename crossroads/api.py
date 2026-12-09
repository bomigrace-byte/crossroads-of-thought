"""FastAPI 서버: 웹 UI(static/index.html)와 에이전트 사이의 REST API.

실행:  uvicorn crossroads.api:app --reload

사용자 구분: 로그인 없이, 처음 온 브라우저에 익명 ID 쿠키(cx_uid)를 준다. 모든 API는 그 사용자의 것만 다룬다.
평가 모아보기(/api/feedback*)는 다른 사람의 입력이 담겨 있어서, CROSSROADS_ADMIN_TOKEN을 아는 사람만 연다
(요청 헤더 X-Admin-Token). 토큰을 설정하지 않으면 닫혀 있다.
"""

from __future__ import annotations

import hmac
import os
import re
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, Header, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .agent import AgentError, CrossroadsAgent
from .db import Store

ROOT = Path(__file__).resolve().parent.parent
STATUS = {"empty_input": 400, "bad_index": 400, "bad_answer": 400, "bad_feedback": 400, "empty_answer": 400, "not_ready": 409,
          "not_found": 404, "forbidden": 403, "provider_mismatch": 409, "rate_limited": 429, "quota_daily": 429, "busy": 503, "refusal": 422, "auth": 503, "connection": 503}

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


COOKIE = "cx_uid"
UID_RE = re.compile(r"u_[0-9a-f]{20}")


def _ensure_uid(request: Request, response: Response) -> str:
    uid = request.cookies.get(COOKIE, "")
    if not UID_RE.fullmatch(uid):
        uid = "u_" + uuid.uuid4().hex[:20]
        https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
        response.set_cookie(COOKIE, uid, max_age=60 * 60 * 24 * 365, httponly=True, samesite="lax", secure=https)
    return uid


def user_id(request: Request, response: Response) -> str:
    """이 브라우저의 익명 사용자 ID. 없거나 형식이 틀리면 새로 만들어 쿠키로 준다."""
    return _ensure_uid(request, response)


def admin(x_admin_token: str = Header("")) -> None:
    token = os.environ.get("CROSSROADS_ADMIN_TOKEN", "")
    if not token or not hmac.compare_digest(x_admin_token, token):
        raise AgentError("관리자만 볼 수 있어요.", "forbidden")


@app.get("/")
def index(request: Request):
    # 파일 응답에는 주입된 Response의 쿠키가 붙지 않아서, 응답에 직접 쿠키를 단다
    resp = FileResponse(ROOT / "static" / "index.html", headers={"Cache-Control": "no-cache"})
    _ensure_uid(request, resp)
    return resp


@app.post("/api/sessions")
def start(body: NewThought, uid: str = Depends(user_id)):
    return agent().start(body.text, uid)


@app.post("/api/sessions/{sid}/more")
def more(sid: str, uid: str = Depends(user_id)):
    return agent().more(sid, uid)


@app.post("/api/sessions/{sid}/choose")
def choose(sid: str, body: Choice, uid: str = Depends(user_id)):
    return agent().choose(sid, body.index, uid)


@app.post("/api/sessions/{sid}/save")
def save(sid: str, body: Reply, uid: str = Depends(user_id)):
    return agent().save(sid, body.answer, body.free, uid)


@app.put("/api/sessions/{sid}/feedback")
def rate(sid: str, body: Rating, uid: str = Depends(user_id)):
    return agent().rate(sid, body.kind, body.index, body.verdict, uid)


@app.get("/api/feedback", dependencies=[Depends(admin)])
def feedback(prompt_version: str | None = None):
    return store.list_feedback(prompt_version)


@app.get("/api/feedback/summary", dependencies=[Depends(admin)])
def feedback_summary():
    return store.feedback_summary()


@app.get("/api/trails")
def trails(limit: int = 500, uid: str = Depends(user_id)):
    return store.list_trails(uid, min(max(limit, 1), 1000))


@app.get("/api/trails/{tid}")
def trail(tid: str, uid: str = Depends(user_id)):
    t = store.get_trail(tid, uid)
    if not t:
        raise AgentError("기록을 찾을 수 없어요.", "not_found")
    return t


@app.delete("/api/trails/{tid}")
def delete_trail(tid: str, uid: str = Depends(user_id)):
    if not store.delete_trail(tid, uid):
        raise AgentError("기록을 찾을 수 없어요.", "not_found")
    return {"ok": True}


@app.get("/api/map")
def thought_map(uid: str = Depends(user_id)):
    return store.thought_map(uid)


@app.get("/api/info")
def info():
    """화면에 보여줄 안내: 입력이 어느 AI로 가는지."""
    provider = (os.environ.get("CROSSROADS_PROVIDER") or
                ("gemini" if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") else "anthropic")).lower()
    if provider == "gemini":
        notice = ("입력한 생각은 Google Gemini로 보내져요. 무료 등급이라 Google 서비스 개선에 쓰일 수 있으니, "
                  "이름·연락처 같은 민감한 개인정보는 적지 말아 주세요.")
    else:
        notice = "입력한 생각은 Anthropic Claude로 보내져요. 이름·연락처 같은 민감한 개인정보는 적지 말아 주세요."
    return {"provider": provider, "notice": notice}


@app.get("/healthz")
def healthz():
    return {"ok": True}
