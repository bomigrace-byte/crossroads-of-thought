"""모델 공급자(Claude / Gemini)를 바꿔 끼우는 층.

에이전트 루프(agent.py)는 공급자를 모른다. 각 백엔드는 세 가지만 한다.
- user_message: 앞 단계 도구 결과 + 사용자 글을 공급자 형식의 메시지로 만든다.
- results_message: 도구 결과만 담은 메시지를 만든다.
- call: 대화 기록을 보내고 Reply(되돌려 저장할 메시지, 도구 호출들, 멈춘 이유)를 돌려준다.

대화 기록은 공급자 형식 그대로(JSON) 저장한다. 앞선 메시지를 고치지 않고 그대로 되돌려 보내야
Claude의 thinking 블록, Gemini의 thought_signature가 유효하게 남는다.

공급자 고르기: CROSSROADS_PROVIDER=anthropic|gemini.
비워 두면 GEMINI_API_KEY(또는 GOOGLE_API_KEY)가 있을 때 gemini, 아니면 anthropic.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field

from . import prompts
from .tools import TOOLS


log = logging.getLogger("crossroads.llm")


class LLMError(Exception):
    """agent.py가 사용자용 메시지로 바꾸는 공급자 오류. code: rate_limited|busy|auth|api_error|connection"""

    def __init__(self, code: str, provider: str):
        super().__init__(code)
        self.code, self.provider = code, provider


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class Reply:
    message: dict | None  # 기록에 덧붙일 모델 메시지 (없으면 None)
    calls: list[ToolCall] = field(default_factory=list)
    stop: str = "ok"  # ok | refusal | max_tokens


# 도구 결과의 공통 형식: {"id", "name", "text", "is_error"}


# ---------------------------------------------------------------- Claude
class AnthropicBackend:
    name = "anthropic"
    label = "Claude"

    def __init__(self, client=None):
        import anthropic

        self._anthropic = anthropic
        self.client = client or anthropic.Anthropic()
        self.model = os.environ.get("CROSSROADS_MODEL", "claude-opus-5-5")
        # Claude Opus 5.5의 기본 effort는 medium. 연결 품질을 더 올리고 싶으면 high로 (응답이 느려진다).
        self.effort = os.environ.get("CROSSROADS_EFFORT", "medium")

    @staticmethod
    def _results(results: list[dict]) -> list[dict]:
        out = []
        for r in results:
            b = {"type": "tool_result", "tool_use_id": r["id"], "content": r["text"]}
            if r["is_error"]:
                b["is_error"] = True
            out.append(b)
        return out

    def user_message(self, results: list[dict], text: str) -> dict:
        return {"role": "user", "content": self._results(results) + [{"type": "text", "text": text}]}

    def results_message(self, results: list[dict]) -> dict:
        return {"role": "user", "content": self._results(results)}

    @staticmethod
    def _echo(content) -> list[dict]:
        """서버 측 fallback이 출력 도중 일어났다면 마지막 fallback 블록 앞의
        thinking / redacted_thinking / tool_use 블록은 빼고, fallback 블록은 제자리에 둔다."""
        blocks = [b.model_dump(mode="json", exclude_none=True) for b in content]
        last_fb = max((i for i, b in enumerate(blocks) if b.get("type") == "fallback"), default=-1)
        if last_fb <= 0:
            return blocks
        drop = {"thinking", "redacted_thinking", "tool_use"}
        return [b for i, b in enumerate(blocks) if i >= last_fb or b.get("type") not in drop]

    def pick_model(self) -> str:
        return self.model

    def mark_exhausted(self, model: str) -> bool:
        return False  # 대체 모델 없음

    def cool_down(self, model: str) -> None:
        pass

    def next_model(self, model: str) -> str | None:
        return None

    def call(self, history: list[dict], model: str | None = None) -> Reply:
        a = self._anthropic
        try:
            resp = self.client.beta.messages.create(
                model=model or self.model,
                max_tokens=16000,
                system=[{"type": "text", "text": prompts.SYSTEM_PROMPT}],
                tools=TOOLS,
                tool_choice={"type": "auto"},
                messages=history,
                thinking={"type": "adaptive"},
                output_config={"effort": self.effort},
                cache_control={"type": "ephemeral"},
                # 안전 분류기가 요청을 거절하면 서버가 거절 범주에 맞는 모델로 같은 요청을 다시 돌린다.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except a.RateLimitError as e:
            raise LLMError("rate_limited", self.name) from e
        except a.AuthenticationError as e:
            raise LLMError("auth", self.name) from e
        except a.APIStatusError as e:
            raise LLMError("api_error", self.name) from e
        except a.APIConnectionError as e:
            raise LLMError("connection", self.name) from e
        if resp.stop_reason == "refusal":  # fallback 모델까지 거절했다
            return Reply(None, stop="refusal")
        calls = [ToolCall(b.id, b.name, b.input or {}) for b in resp.content if b.type == "tool_use"]
        stop = "max_tokens" if resp.stop_reason == "max_tokens" else "ok"
        return Reply({"role": "assistant", "content": self._echo(resp.content)}, calls, stop)


# ---------------------------------------------------------------- Gemini
class GeminiBackend:
    name = "gemini"
    label = "Gemini"
    _REFUSE = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "IMAGE_SAFETY", "MODEL_ARMOR"}

    def __init__(self, client=None):
        from google import genai
        from google.genai import errors, types

        self.types, self.errors = types, errors
        # 키는 GEMINI_API_KEY 또는 GOOGLE_API_KEY 환경 변수에서 읽는다
        self.client = client or genai.Client()
        # 하루 무료 한도를 다 쓰면 다음 모델로 넘어간다 (모델마다 한도가 따로 있다). 앞쪽일수록 품질 우선.
        chain = os.environ.get("GEMINI_MODELS") or os.environ.get("GEMINI_MODEL") or \
            "gemini-3.8-flash,gemini-3.5-flash,gemini-3.5-flash-lite"
        self.models = [m.strip() for m in chain.split(",") if m.strip()]
        self.model = self.models[0]
        self._exhausted: dict[str, str] = {}  # 모델 → 한도를 다 쓴 날 (태평양 시간 기준 날짜)
        self._cooldown: dict[str, float] = {}  # 모델 → 이 시각까지 건너뜀 (붐비거나 시간 초과였던 모델)
        self.cooldown_s = float(os.environ.get("GEMINI_COOLDOWN_S", "600"))
        # 한 요청이 너무 오래 걸리면 끊고 다음 모델로 넘어간다 (실측: 응답 없이 5분 멈춘 모델이 있었다)
        self.timeout_ms = int(os.environ.get("GEMINI_TIMEOUT_MS", "40000"))
        cfg = dict(
            http_options=types.HttpOptions(timeout=self.timeout_ms),
            system_instruction=prompts.SYSTEM_PROMPT,
            tools=[types.Tool(function_declarations=[
                types.FunctionDeclaration(name=t["name"], description=t["description"],
                                          parameters_json_schema=t["input_schema"])
                for t in TOOLS])],
            # 도구는 앱이 직접 실행한다 (SDK가 대신 부르지 않게)
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="AUTO")),
        )
        # 붐비는 모델은 오래 붙잡지 않는다: 1번만 다시 해 보고 체인의 다음 모델로 넘긴다
        self.retries, self.backoff = 1, 1.0
        level = os.environ.get("GEMINI_THINKING_LEVEL")  # 예: LOW, MEDIUM, HIGH (모델이 지원할 때만)
        if level:
            cfg["thinking_config"] = types.ThinkingConfig(thinking_level=level.upper())
        self.config = types.GenerateContentConfig(**cfg)

    def _parts(self, results: list[dict]) -> list[dict]:
        P = self.types.Part
        parts = [P.from_function_response(name=r["name"], id=r["id"],
                                          response={"error" if r["is_error"] else "result": r["text"]})
                 for r in results]
        return [p.model_dump(mode="json", exclude_none=True) for p in parts]

    def user_message(self, results: list[dict], text: str) -> dict:
        return {"role": "user", "parts": self._parts(results) + [{"text": text}]}

    def results_message(self, results: list[dict]) -> dict:
        return {"role": "user", "parts": self._parts(results)}

    @staticmethod
    def _quota_day() -> str:
        # 무료 등급 하루 한도는 태평양 시간 자정에 초기화된다 (UTC-8 근사)
        return time.strftime("%Y-%m-%d", time.gmtime(time.time() - 8 * 3600))

    def _usable(self, m: str) -> bool:
        return self._exhausted.get(m) != self._quota_day() and self._cooldown.get(m, 0) <= time.time()

    def pick_model(self) -> str:
        for m in self.models:
            if self._usable(m):
                return m
        # 모두 쉬는 중이면 한도가 남은 모델 중 첫 번째로 (붐빔은 금방 풀릴 수 있다)
        today = self._quota_day()
        return next((m for m in self.models if self._exhausted.get(m) != today), self.models[0])

    def cool_down(self, model: str) -> None:
        """붐비거나 시간 초과였던 모델을 잠시 건너뛰게 한다. 다음 사람이 같은 모델에서 기다리지 않게."""
        self._cooldown[model] = time.time() + self.cooldown_s

    def next_model(self, model: str) -> str | None:
        """체인에서 model 다음의, 오늘 한도가 남은 모델. 없으면 None."""
        rest = self.models[self.models.index(model) + 1:] if model in self.models else self.models
        return next((m for m in rest if self._usable(m)), None)

    def mark_exhausted(self, model: str) -> bool:
        """오늘 한도를 다 쓴 모델로 표시한다. 아직 쓸 수 있는 다른 모델이 있으면 True."""
        self._exhausted[model] = self._quota_day()
        return self.pick_model() != model and self._exhausted.get(self.pick_model()) != self._quota_day()

    def call(self, history: list[dict], model: str | None = None) -> Reply:
        T, E = self.types, self.errors
        model = model or self.pick_model()
        contents = [T.Content.model_validate(m) for m in history]
        for attempt in range(self.retries + 1):
            try:
                resp = self.client.models.generate_content(model=model, contents=contents, config=self.config)
                break
            except E.APIError as e:
                code = getattr(e, "code", 0)
                # 500·503(요청 폭주 등)은 대개 잠깐이면 풀린다: 조금 기다렸다가 다시 시도
                # 금방 돌아온 거절(500·502·503)만 한 번 더 해 본다. 504는 이미 오래 기다린 뒤라 바로 넘긴다
                if code in (500, 502, 503) and attempt < self.retries:
                    time.sleep(self.backoff * (2 ** attempt))
                    continue
                log.warning("Gemini API 오류 %s: %s", code, getattr(e, "message", e))
                kind = {429: "rate_limited", 500: "busy", 502: "busy", 503: "busy", 504: "busy",
                        401: "auth", 403: "auth"}.get(code, "api_error")
                if code == 429 and "per day" in str(getattr(e, "message", "") or e):
                    kind = "quota_daily"  # 무료 등급의 하루 요청 한도
                raise LLMError(kind, self.name) from e
            except Exception as e:  # 네트워크 계층 오류 (httpx 등)
                log.warning("Gemini 연결 오류: %r", e)
                # 시간 초과는 모델이 붐비는 것과 같게 본다 (다음 모델로 넘어갈 수 있게)
                kind = "busy" if "timeout" in type(e).__name__.lower() or "timed out" in str(e).lower() else "connection"
                raise LLMError(kind, self.name) from e

        if resp.prompt_feedback and resp.prompt_feedback.block_reason:
            return Reply(None, stop="refusal")
        if not resp.candidates:
            return Reply(None, stop="refusal")
        cand = resp.candidates[0]
        reason = getattr(cand.finish_reason, "name", str(cand.finish_reason or ""))
        if reason in self._REFUSE:
            return Reply(None, stop="refusal")
        message = None
        calls: list[ToolCall] = []
        if cand.content and cand.content.parts:
            message = cand.content.model_dump(mode="json", exclude_none=True)
            message["role"] = "model"
            for i, p in enumerate(cand.content.parts):
                fc = p.function_call
                if fc and fc.name:
                    calls.append(ToolCall(fc.id or f"call_{len(history)}_{i}", fc.name, dict(fc.args or {})))
        return Reply(message, calls, "max_tokens" if reason == "MAX_TOKENS" else "ok")


def make_backend(name: str | None = None):
    name = (name or os.environ.get("CROSSROADS_PROVIDER") or "").lower()
    if not name:
        name = "gemini" if (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")) else "anthropic"
    if name == "gemini":
        return GeminiBackend()
    if name in ("anthropic", "claude"):
        return AnthropicBackend()
    raise ValueError(f"알 수 없는 공급자: {name} (anthropic 또는 gemini)")
