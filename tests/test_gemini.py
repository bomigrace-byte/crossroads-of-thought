"""Gemini 백엔드 테스트. Gemini API는 각본대로 답하는 가짜 클라이언트로 대신한다."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from google.genai import types

from crossroads.agent import AgentError, CrossroadsAgent
from crossroads.db import Store
from crossroads.llm import GeminiBackend
from test_agent import CONNS, EXPLORE


def gresp(*calls, text=None, finish="STOP", sig=b"sig-1", block=None):
    parts = []
    if text:
        parts.append({"text": text})
    for i, (name, args, cid) in enumerate(calls):
        p = {"function_call": {"name": name, "args": args, "id": cid}}
        if i == 0 and sig:
            p["thought_signature"] = sig  # 첫 함수 호출 파트에 서명이 붙는다
        parts.append(p)
    data = {"candidates": [{"content": {"role": "model", "parts": parts}, "finish_reason": finish}]}
    if block:
        data = {"prompt_feedback": {"block_reason": block}, "candidates": []}
    return types.GenerateContentResponse.model_validate(data)


class FakeGenai:
    def __init__(self, script):
        self.script, self.calls = list(script), []
        self.models = SimpleNamespace(generate_content=self._gen)

    def _gen(self, model, contents, config):
        self.calls.append([c.model_dump(mode="json", exclude_none=True) for c in contents])
        self.config = config
        return self.script.pop(0)


def present(conns=CONNS, cid="c2"):
    return ("present_connections", {"input_type": "개념", "anchor": "욕망", "connections": conns}, cid)


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "g.db")


def agent_with(store, script):
    fake = FakeGenai(script)
    return CrossroadsAgent(store, backend=GeminiBackend(fake)), fake


def test_gemini_core_loop(store):
    agent, fake = agent_with(store, [
        gresp(("lookup_thought_map", {"concept": "욕망"}, "c1")),
        gresp(present()),
        gresp(("present_exploration", EXPLORE, "c3")),
    ])
    r = agent.start("욕망")
    assert [c["concept"] for c in r["connections"]] == ["소비", "도파민", "미니멀리즘", "장바구니"]
    # 도구 설정: 자동 함수 호출은 끄고, 도구 3개를 함수로 선언
    assert fake.config.automatic_function_calling.disable is True
    assert [f.name for f in fake.config.tools[0].function_declarations] == [
        "lookup_thought_map", "present_connections", "present_exploration"]
    # lookup 결과는 function_response로, 같은 id·이름으로 돌아간다
    fr = fake.calls[1][-1]["parts"][0]["function_response"]
    assert fr["id"] == "c1" and fr["name"] == "lookup_thought_map"
    assert json.loads(fr["response"]["result"])["explored_count"] == 0
    # 모델 메시지의 thought_signature는 그대로 되돌아간다
    assert types.Content.model_validate(fake.calls[1][-2]).parts[0].thought_signature == b"sig-1"

    x = agent.choose(r["session_id"], 2)
    assert x["options"][-1] == "아직 잘 모르겠다."
    last_user = fake.calls[2][-1]["parts"]
    assert last_user[0]["function_response"]["id"] == "c2"  # 앞 단계 출구 도구의 결과가 먼저
    assert last_user[1]["text"].startswith("[연결 선택]")

    t = agent.save(r["session_id"], EXPLORE["options"][1])
    assert t["chosen"]["concept"] == "미니멀리즘" and store.thought_map()["edges"][0]["type"] == "contrast"


def test_gemini_bad_input_goes_back_as_error(store):
    agent, fake = agent_with(store, [gresp(present(CONNS[:3], "bad")), gresp(present())])
    agent.start("욕망")
    fr = fake.calls[1][-1]["parts"][0]["function_response"]
    assert "정확히 4개" in fr["response"]["error"]


def test_gemini_text_only_is_nudged(store):
    agent, fake = agent_with(store, [gresp(text="음...", sig=None), gresp(present())])
    agent.start("욕망")
    assert "present_connections" in fake.calls[1][-1]["parts"][0]["text"]


@pytest.mark.parametrize("resp", [gresp(finish="SAFETY", sig=None), gresp(block="SAFETY")])
def test_gemini_refusal(store, resp):
    agent, _ = agent_with(store, [resp])
    with pytest.raises(AgentError) as e:
        agent.start("욕망")
    assert e.value.code == "refusal"


def test_session_stays_with_its_provider(store):
    agent, _ = agent_with(store, [gresp(present())])
    sid = agent.start("욕망")["session_id"]
    claude = CrossroadsAgent(store, client=object())
    with pytest.raises(AgentError) as e:
        claude.choose(sid, 0)
    assert e.value.code == "provider_mismatch"


def test_gemini_retries_when_busy(store):
    from google.genai import errors

    busy = errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})

    class Flaky(FakeGenai):
        def _gen(self, model, contents, config):
            if not getattr(self, "failed", False):
                self.failed = True
                raise busy
            return super()._gen(model, contents, config)

    fake = Flaky([gresp(present())])
    backend = GeminiBackend(fake)
    backend.backoff = 0
    r = CrossroadsAgent(store, backend=backend).start("욕망")
    assert len(r["connections"]) == 4 and fake.failed


def test_gemini_invalid_relation_goes_back(store):
    bad = [dict(c) for c in CONNS]
    bad[3]["relation"] = "unexpected"  # Gemini가 실제로 낸 실수: 유형 이름을 관계 칸에 씀
    agent, fake = agent_with(store, [gresp(present(bad, "x")), gresp(present())])
    agent.start("욕망")
    assert "relation" in fake.calls[1][-1]["parts"][0]["function_response"]["response"]["error"]


def test_gemini_daily_quota_message(store):
    from google.genai import errors

    class Out(FakeGenai):
        def _gen(self, model, contents, config):
            raise errors.ClientError(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED",
                "message": "Generate content requests per day limit exceeded on Free Tier."}})

    with pytest.raises(AgentError) as e:
        CrossroadsAgent(store, backend=GeminiBackend(Out([]))).start("욕망")
    assert e.value.code == "quota_daily" and "내일" in str(e.value)


def test_gemini_falls_back_to_next_model_when_daily_quota_is_used_up(store):
    from google.genai import errors

    class QuotaOnFirst(FakeGenai):
        def _gen(self, model, contents, config):
            self.models_tried = getattr(self, "models_tried", []) + [model]
            if model == "gemini-3.8-flash":
                raise errors.ClientError(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED",
                    "message": "Generate content requests per day limit exceeded on Free Tier."}})
            return super()._gen(model, contents, config)

    fake = QuotaOnFirst([gresp(present()), gresp(("present_exploration", EXPLORE, "c3"))])
    agent = CrossroadsAgent(store, backend=GeminiBackend(fake))
    r = agent.start("욕망")
    agent.choose(r["session_id"], 0)
    # 첫 모델이 한도에 걸리자 다음 모델로 탐색을 시작하고, 그 탐색은 끝까지 같은 모델로 간다
    assert fake.models_tried == ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash"]
    assert store.load_session(r["session_id"])["state"]["model"] == "gemini-3.5-flash"
    # 다음 새 탐색은 한도에 걸린 모델을 건너뛴다
    fake.script.append(gresp(present()))
    agent.start("분노")
    assert fake.models_tried[-1] == "gemini-3.5-flash"


def test_gemini_busy_model_falls_through_for_this_exploration(store):
    from google.genai import errors

    class BusyFirst(FakeGenai):
        def _gen(self, model, contents, config):
            self.models_tried = getattr(self, "models_tried", []) + [model]
            if model == "gemini-3.8-flash":
                raise errors.ServerError(503, {"error": {"code": 503, "status": "UNAVAILABLE", "message": "high demand"}})
            return super()._gen(model, contents, config)

    fake = BusyFirst([gresp(present()), gresp(present()), gresp(present())])
    backend = GeminiBackend(fake)
    backend.backoff = 0
    agent = CrossroadsAgent(store, backend=backend)
    agent.start("욕망")
    assert fake.models_tried[-1] == "gemini-3.5-flash"
    agent.start("분노")  # 붐볐던 모델은 잠시 건너뛴다
    assert fake.models_tried[-1] == "gemini-3.5-flash" and fake.models_tried.count("gemini-3.8-flash") == 2
    backend._cooldown.clear()  # 쉬는 시간이 끝나면 다시 3.8부터 시도한다
    fake.script.append(gresp(present()))
    agent.start("슬픔")
    assert fake.models_tried[-3:] == ["gemini-3.8-flash", "gemini-3.8-flash", "gemini-3.5-flash"]


def test_gemini_timeout_falls_through_to_next_model(store):
    import httpx2

    class SlowFirst(FakeGenai):
        def _gen(self, model, contents, config):
            self.models_tried = getattr(self, "models_tried", []) + [model]
            if model != "gemini-3.5-flash-lite":
                raise httpx2.ReadTimeout("timed out")
            return super()._gen(model, contents, config)

    fake = SlowFirst([gresp(present())])
    backend = GeminiBackend(fake)
    assert backend.config.http_options.timeout == 40000
    r = CrossroadsAgent(store, backend=backend).start("욕망")
    assert len(r["connections"]) == 4 and fake.models_tried[-1] == "gemini-3.5-flash-lite"
