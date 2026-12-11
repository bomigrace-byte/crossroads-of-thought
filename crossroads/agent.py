"""생각의 교차로 에이전트.

한 탐색 세션 = 모델(Claude 또는 Gemini)과의 대화 하나. 단계마다 사용자 메시지를 하나 보내고, 에이전트가
도구를 쓰다가 그 단계의 출구 도구(present_connections / present_exploration)를 부르면 멈춘다.
출구 도구의 결과는 다음 단계의 사용자 메시지 앞에 붙여 보낸다(호출 한 번을 아낀다).

대화 기록은 append-only로 저장한다. 앞선 메시지를 고치면 Claude의 thinking, Gemini의 thought_signature가 무효가 된다.
Thought Trail 저장은 모델을 거치지 않는 코드 경로라서, 모델이 실패해도 사용자의 응답은 잃지 않는다.
공급자별 차이는 llm.py가 맡는다.
"""

from __future__ import annotations

import json
import uuid

from . import prompts
from .db import Store, now_ms
from .llm import AnthropicBackend, LLMError, make_backend
from .tools import ToolInputError, validate_connections, validate_exploration

MAX_STEPS = 6  # 한 단계 안에서 모델 호출 최대 횟수 (조회 → 제시 → 검증 실패 시 재시도 여유)


class AgentError(Exception):
    """사용자에게 보여줄 수 있는 짧은 메시지를 가진 오류."""

    def __init__(self, message: str, code: str = "agent_error"):
        super().__init__(message)
        self.code = code


def _llm_error(e: LLMError, label: str) -> AgentError:
    msg = {
        "rate_limited": "잠깐 요청이 많았어요. 조금 뒤에 다시 시도해 주세요.",
        "busy": f"지금 {label} 쪽이 붐벼요. 조금 뒤에 다시 시도해 주세요.",
        "quota_daily": f"오늘 쓸 수 있는 {label} 무료 사용량을 다 썼어요. 내일 다시 시도해 주세요.",
        "auth": f"{label} API 인증 정보가 없어요. 서버 설정을 확인해 주세요.",
        "connection": f"{label}에 연결하지 못했어요. 네트워크를 확인해 주세요.",
    }.get(e.code, "연결을 만드는 중에 문제가 생겼어요. 다시 시도해 주세요.")
    return AgentError(msg, e.code)


class CrossroadsAgent:
    def __init__(self, store: Store, client=None, backend=None):
        """backend를 주지 않으면 환경 변수로 공급자를 고른다(llm.make_backend). client만 주면 Claude(테스트용)."""
        self.store = store
        self.llm = backend or (AnthropicBackend(client) if client is not None else make_backend())

    # ---------- 공개 단계 ----------
    # user_id: 브라우저마다 주는 익명 ID. 모든 단계는 그 사용자의 세션·기록만 다룬다.
    def start(self, text: str, user_id: str = "") -> dict:
        text = " ".join(text.split())
        if not text:
            raise AgentError("생각을 한 단어라도 입력해 주세요.", "empty_input")
        sid = self.store.create_session(text, user_id)
        session = self.store.load_session(sid)
        session["state"]["provider"] = self.llm.name
        session["state"]["model"] = self.llm.pick_model()
        result = self._turn(session, prompts.new_thought_message(text, self.recent_concepts(user_id)), "present_connections")
        return {"session_id": sid, "input": text, **result}

    def more(self, sid: str, user_id: str = "") -> dict:
        session = self._session(sid, user_id)
        result = self._turn(session, prompts.more_message(), "present_connections")
        return {"session_id": sid, "input": session["input"], **result}

    def choose(self, sid: str, index: int, user_id: str = "") -> dict:
        session = self._session(sid, user_id)
        conns = session["state"].get("connections") or []
        if not 0 <= index < len(conns):
            raise AgentError("고를 수 있는 연결이 아니에요.", "bad_index")
        session["state"]["chosen"] = index
        result = self._turn(session, prompts.choose_message(index, conns[index]["concept"]), "present_exploration")
        return {"session_id": sid, "chosen": conns[index], **result}

    def save(self, sid: str, answer: str = "", free_text: str = "", user_id: str = "") -> dict:
        """Thought Trail 저장. 모델을 부르지 않는다."""
        session = self._session(sid, user_id)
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
            "user_id": user_id,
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

    VERDICTS = {"connection": ("new", "flat", "forced"), "question": ("think", "vague", "meh")}

    def rate(self, sid: str, kind: str, index: int, verdict: str | None, user_id: str = "") -> dict:
        """카드(connection) 또는 질문(question)에 평가를 남긴다. verdict=None이면 지운다. 모델을 부르지 않는다."""
        s = self.store.load_session(sid)
        if not s or s["user_id"] != user_id:
            raise AgentError("탐색 세션을 찾을 수 없어요.", "not_found")
        st = s["state"]
        if kind not in self.VERDICTS or (verdict is not None and verdict not in self.VERDICTS[kind]):
            raise AgentError("알 수 없는 평가예요.", "bad_feedback")
        conns = st.get("connections") or []
        if kind == "question":
            if st.get("chosen") is None or not st.get("exploration"):
                raise AgentError("아직 질문이 없어요.", "not_ready")
            index = st["chosen"]
        if not 0 <= index < len(conns):
            raise AgentError("평가할 수 있는 연결이 아니에요.", "bad_index")
        k = conns[index]
        fid = f"{sid}-{'q' if kind == 'question' else 'c'}-{k['concept']}"
        if verdict is None:
            self.store.set_feedback(None, fid)
            return {"id": fid, "verdict": None}
        row = {"session_id": sid, "user_id": user_id, "kind": kind, "verdict": verdict, "at": now_ms(),
               "prompt_version": prompts.PROMPT_VERSION, "provider": st.get("provider", self.llm.name),
               "model": st.get("model", getattr(self.llm, "model", "")),
               "input": s["input"], "anchor": st.get("anchor", ""),
               **{f: k.get(f, "") for f in ("type", "concept", "relation", "hook", "line", "reason")}}
        if kind == "question":
            x = st["exploration"]
            row.update(question=x["question"], explanation=x["explanation"], fact_note=x["fact_note"])
        self.store.set_feedback(row, fid)
        return {"id": fid, "verdict": verdict}

    def recent_concepts(self, user_id: str = "", limit: int = 30) -> list[str]:
        """최근 탐색에서 제안한 연결 개념(저장 여부와 상관없이). 같은 개념이 여러 입력에서 되풀이되지 않게 프롬프트에 넣는다."""
        return self.store.recent_shown(user_id)[:limit]

    # ---------- 내부 ----------
    def _session(self, sid: str, user_id: str = "") -> dict:
        s = self.store.load_session(sid)
        if not s or s["user_id"] != user_id:  # 다른 사람의 세션은 없는 것과 같다
            raise AgentError("탐색 세션을 찾을 수 없어요.", "not_found")
        provider = s["state"].get("provider", "anthropic")
        if s["messages"] and provider != self.llm.name:
            raise AgentError("다른 모델로 시작한 탐색이에요. 새 생각으로 다시 시작해 주세요.", "provider_mismatch")
        return s

    def _run_tool(self, name: str, data: dict, exit_tool: str, state: dict, user_id: str = ""):
        """(결과 문자열, 출구 페이로드 또는 None)을 돌려준다. 고칠 수 있는 문제는 ToolInputError."""
        if name == "lookup_thought_map":
            return json.dumps(self.store.lookup(str(data.get("concept", "")), user_id), ensure_ascii=False), None
        if name != exit_tool:
            raise ToolInputError(f"지금 단계에서는 {exit_tool} 도구로 끝내 주세요.")
        if name == "present_connections":
            payload = validate_connections(data, set(state.get("shown", [])))
            return "사용자에게 연결 4개를 보여줬어요. 사용자의 선택을 기다립니다.", payload
        payload = validate_exploration(data)
        return "사용자에게 설명과 질문을 보여줬어요. 사용자의 응답은 앱이 저장합니다.", payload

    def _turn(self, session: dict, user_text: str, exit_tool: str) -> dict:
        history, state = session["messages"], session["state"]
        history.append(self.llm.user_message(state.pop("pending_results", []), user_text))

        for _ in range(MAX_STEPS):
            try:
                reply = self.llm.call(history, state.get("model"))
            except LLMError as e:
                # 새 탐색의 첫 요청에서 하루 한도에 걸리면, 아직 쓸 수 있는 다음 모델로 바꿔 다시 시도한다.
                # (탐색 도중에는 바꾸지 않는다: 앞선 응답의 생각 서명이 다른 모델에서는 맞지 않을 수 있다)
                # 붐빔(busy)은 잠깐이라 그 모델을 오늘 제외하지는 않고, 이번 탐색만 다음 모델로 간다.
                if e.code in ("quota_daily", "busy") and len(history) == 1:
                    current = state.get("model", "")
                    if e.code == "quota_daily":
                        self.llm.mark_exhausted(current)
                    else:
                        self.llm.cool_down(current)
                    nxt = self.llm.next_model(current)
                    if nxt:
                        state["model"] = nxt
                        continue
                raise _llm_error(e, self.llm.label) from e
            if reply.stop == "refusal":  # 이 단계는 저장하지 않는다
                raise AgentError("이 생각으로는 연결을 만들 수 없었어요. 다른 표현으로 입력해 보세요.", "refusal")
            if reply.message:
                history.append(reply.message)
            if reply.stop == "max_tokens":
                break
            if not reply.calls:
                history.append(self.llm.user_message([], f"이 단계는 {exit_tool} 도구 호출로 끝내 주세요."))
                continue

            results, payload = [], None
            for c in reply.calls:
                try:
                    text, out = self._run_tool(c.name, c.args, exit_tool, state, session.get("user_id", ""))
                    results.append({"id": c.id, "name": c.name, "text": text, "is_error": False})
                    payload = out or payload
                except ToolInputError as e:
                    results.append({"id": c.id, "name": c.name, "text": str(e), "is_error": True})

            if payload and not any(r["is_error"] for r in results):
                state["pending_results"] = results  # 다음 단계 메시지 앞에 붙는다
                if exit_tool == "present_connections":
                    state.update(input_type=payload["input_type"], anchor=payload["anchor"],
                                 connections=payload["connections"], chosen=None, exploration=None)
                    state["shown"] = state.get("shown", []) + [c["concept"] for c in payload["connections"]]
                else:
                    state["exploration"] = payload
                self.store.save_session(session["id"], history, state)
                return payload
            history.append(self.llm.results_message(results))

        # 실패한 단계는 저장하지 않는다: 세션은 이전 단계 상태로 남고, 같은 요청으로 다시 시도할 수 있다.
        raise AgentError("연결을 정리하지 못했어요. 다시 시도해 주세요.", "no_result")
