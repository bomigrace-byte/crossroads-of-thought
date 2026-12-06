"""생각의 교차로 에이전트.

한 탐색 세션 = Claude와의 대화 하나. 단계마다 사용자 메시지를 하나 보내고, 에이전트가
도구를 쓰다가 그 단계의 출구 도구(present_connections / present_exploration)를 부르면 멈춘다.
출구 도구의 결과는 다음 단계의 사용자 메시지 앞에 붙여 보낸다(호출 한 번을 아낀다).

대화 기록은 append-only로 저장한다. 앞선 메시지나 thinking 블록을 고치면 이후 thinking이 무효가 된다.
Thought Trail 저장은 LLM을 거치지 않는 코드 경로라서, Claude가 실패해도 사용자의 응답은 잃지 않는다.
"""

from __future__ import annotations

import json
import os
import uuid

import anthropic

from . import prompts
from .db import Store, now_ms
from .tools import TOOLS, ToolInputError, validate_connections, validate_exploration

MODEL = os.environ.get("CROSSROADS_MODEL", "claude-opus-5-5")
# Claude Opus 5.5의 기본 effort는 medium. 연결 품질을 더 올리고 싶으면 high로 (응답이 느려진다).
EFFORT = os.environ.get("CROSSROADS_EFFORT", "medium")
MAX_STEPS = 6  # 한 단계 안에서 모델 호출 최대 횟수 (조회 → 제시 → 검증 실패 시 재시도 여유)

SYSTEM = [{"type": "text", "text": prompts.SYSTEM_PROMPT}]


class AgentError(Exception):
    """사용자에게 보여줄 수 있는 짧은 메시지를 가진 오류."""

    def __init__(self, message: str, code: str = "agent_error"):
        super().__init__(message)
        self.code = code


def _echo_blocks(content) -> list[dict]:
    """응답 content를 다음 요청에 그대로 되돌려 보낼 형태로 바꾼다.

    서버 측 fallback이 출력 도중 일어났다면 마지막 fallback 블록 앞의
    thinking / redacted_thinking / tool_use 블록은 빼고, fallback 블록은 제자리에 둔다.
    """
    blocks = [b.model_dump(mode="json", exclude_none=True) for b in content]
    last_fb = max((i for i, b in enumerate(blocks) if b.get("type") == "fallback"), default=-1)
    if last_fb <= 0:
        return blocks
    drop = {"thinking", "redacted_thinking", "tool_use"}
    return [b for i, b in enumerate(blocks) if i >= last_fb or b.get("type") not in drop]


class CrossroadsAgent:
    def __init__(self, store: Store, client: anthropic.Anthropic | None = None):
        self.store = store
        self.client = client or anthropic.Anthropic()

    # ---------- 공개 단계 ----------
    def start(self, text: str) -> dict:
        text = " ".join(text.split())
        if not text:
            raise AgentError("생각을 한 단어라도 입력해 주세요.", "empty_input")
        sid = self.store.create_session(text)
        session = self.store.load_session(sid)
        result = self._turn(session, prompts.new_thought_message(text, self.recent_concepts()), "present_connections")
        return {"session_id": sid, "input": text, **result}

    def more(self, sid: str) -> dict:
        session = self._session(sid)
        result = self._turn(session, prompts.more_message(), "present_connections")
        return {"session_id": sid, "input": session["input"], **result}

    def choose(self, sid: str, index: int) -> dict:
        session = self._session(sid)
        conns = session["state"].get("connections") or []
        if not 0 <= index < len(conns):
            raise AgentError("고를 수 있는 연결이 아니에요.", "bad_index")
        session["state"]["chosen"] = index
        result = self._turn(session, prompts.choose_message(index, conns[index]["concept"]), "present_exploration")
        return {"session_id": sid, "chosen": conns[index], **result}

    def save(self, sid: str, answer: str = "", free_text: str = "") -> dict:
        """Thought Trail 저장. Claude를 부르지 않는다."""
        session = self._session(sid)
        st = session["state"]
        if st.get("chosen") is None or not st.get("exploration"):
            raise AgentError("아직 탐색한 연결이 없어요.", "not_ready")
        x = st["exploration"]
        answer = (answer or "").strip()
        free_text = " ".join((free_text or "").split())
        if answer and answer not in x["options"]:
            raise AgentError("선택지에 없는 응답이에요.", "bad_answer")
        if not answer and not free_text:
            raise AgentError("선택지 하나를 고르거나 생각을 한 줄 남겨 주세요.", "empty_answer")
        k = st["connections"][st["chosen"]]
        trail = {
            "id": "t_" + uuid.uuid4().hex[:12],
            "session_id": sid,
            "created_at": now_ms(),
            "input": session["input"],
            "input_type": st.get("input_type", ""),
            "anchor": st["anchor"],
            "connections": st["connections"],
            "chosen": {k2: k[k2] for k2 in ("type", "concept", "relation", "hook", "reason")},
            "explanation": x["explanation"],
            "fact_note": x["fact_note"],
            "question": x["question"],
            "options": x["options"],
            "answer": answer,
            "free": free_text,
            "related": x["related"],
        }
        return self.store.save_trail(trail)

    def recent_concepts(self, trails: int = 20, limit: int = 30) -> list[str]:
        """최근 Thought Trail에서 제안된 연결 개념. 같은 개념이 여러 입력에서 되풀이되지 않게 프롬프트에 넣는다."""
        seen: list[str] = []
        for t in self.store.list_trails(trails):
            for c in t.get("connections", []):
                if c["concept"] not in seen:
                    seen.append(c["concept"])
        return seen[:limit]

    # ---------- 내부 ----------
    def _session(self, sid: str) -> dict:
        s = self.store.load_session(sid)
        if not s:
            raise AgentError("탐색 세션을 찾을 수 없어요.", "not_found")
        return s

    def _call(self, messages: list) -> anthropic.types.beta.BetaMessage:
        try:
            return self.client.beta.messages.create(
                model=MODEL,
                max_tokens=16000,
                system=SYSTEM,
                tools=TOOLS,
                tool_choice={"type": "auto"},
                messages=messages,
                thinking={"type": "adaptive"},
                output_config={"effort": EFFORT},
                cache_control={"type": "ephemeral"},
                # 안전 분류기가 요청을 거절하면 서버가 거절 범주에 맞는 모델로 같은 요청을 다시 돌린다.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.RateLimitError as e:
            raise AgentError("잠깐 요청이 많았어요. 조금 뒤에 다시 시도해 주세요.", "rate_limited") from e
        except anthropic.AuthenticationError as e:
            raise AgentError("Claude API 인증 정보가 없어요. 서버 설정을 확인해 주세요.", "auth") from e
        except anthropic.APIStatusError as e:
            raise AgentError("연결을 만드는 중에 문제가 생겼어요. 다시 시도해 주세요.", "api_error") from e
        except anthropic.APIConnectionError as e:
            raise AgentError("Claude에 연결하지 못했어요. 네트워크를 확인해 주세요.", "connection") from e

    def _run_tool(self, name: str, data: dict, exit_tool: str, state: dict):
        """(결과 문자열, 출구 페이로드 또는 None)을 돌려준다. 고칠 수 있는 문제는 ToolInputError."""
        if name == "lookup_thought_map":
            return json.dumps(self.store.lookup(str(data.get("concept", ""))), ensure_ascii=False), None
        if name != exit_tool:
            raise ToolInputError(f"지금 단계에서는 {exit_tool} 도구로 끝내 주세요.")
        if name == "present_connections":
            payload = validate_connections(data, set(state.get("shown", [])))
            return "사용자에게 연결 4개를 보여줬어요. 사용자의 선택을 기다립니다.", payload
        payload = validate_exploration(data)
        return "사용자에게 설명과 질문을 보여줬어요. 사용자의 응답은 앱이 저장합니다.", payload

    def _turn(self, session: dict, user_text: str, exit_tool: str) -> dict:
        messages, state = session["messages"], session["state"]
        content = list(state.pop("pending_results", [])) + [{"type": "text", "text": user_text}]
        messages.append({"role": "user", "content": content})

        for _ in range(MAX_STEPS):
            resp = self._call(messages)
            if resp.stop_reason == "refusal":  # fallback 모델까지 거절했다. 이 단계는 저장하지 않는다.
                raise AgentError("이 생각으로는 연결을 만들 수 없었어요. 다른 표현으로 입력해 보세요.", "refusal")
            messages.append({"role": "assistant", "content": _echo_blocks(resp.content)})
            if resp.stop_reason == "max_tokens":
                break

            uses = [b for b in resp.content if b.type == "tool_use"]
            if not uses:
                messages.append({"role": "user", "content": [
                    {"type": "text", "text": f"이 단계는 {exit_tool} 도구 호출로 끝내 주세요."}]})
                continue

            results, payload = [], None
            for u in uses:
                try:
                    text, out = self._run_tool(u.name, u.input or {}, exit_tool, state)
                    results.append({"type": "tool_result", "tool_use_id": u.id, "content": text})
                    payload = out or payload
                except ToolInputError as e:
                    results.append({"type": "tool_result", "tool_use_id": u.id, "content": str(e), "is_error": True})

            if payload and not any(r.get("is_error") for r in results):
                state["pending_results"] = results  # 다음 단계 메시지 앞에 붙는다
                if exit_tool == "present_connections":
                    state.update(input_type=payload["input_type"], anchor=payload["anchor"],
                                 connections=payload["connections"], chosen=None, exploration=None)
                    state["shown"] = state.get("shown", []) + [c["concept"] for c in payload["connections"]]
                else:
                    state["exploration"] = payload
                self.store.save_session(session["id"], messages, state)
                return payload
            messages.append({"role": "user", "content": results})

        # 실패한 단계는 저장하지 않는다: 세션은 이전 단계 상태로 남고, 같은 요청으로 다시 시도할 수 있다.
        raise AgentError("연결을 정리하지 못했어요. 다시 시도해 주세요.", "no_result")
