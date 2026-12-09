"""에이전트 루프·저장소·API 테스트. Claude API는 각본대로 답하는 가짜 클라이언트로 대신한다."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from anthropic.types.beta import BetaMessage
from fastapi.testclient import TestClient

from crossroads import api as api_mod
from crossroads.agent import AgentError, CrossroadsAgent
from crossroads.db import Store

CONNS = [
    {"type": "direct", "concept": "소비", "relation": "원인과 결과", "hook": "사는 순간 욕망은 끝날까?", "line": "구매 뒤 다음 물건이 자리를 차지한다.", "reason": "소비는 욕망이 행동이 되는 지점."},
    {"type": "cross_domain", "concept": "도파민", "relation": "다른 분야의 같은 문제", "hook": "욕망은 기대할 때 더 강해진다.", "line": "보상 예측 연구.", "reason": "신경과학의 보상 예측."},
    {"type": "contrast", "concept": "미니멀리즘", "relation": "대비", "hook": "소유를 줄이면 욕망도 줄까?", "line": "물건을 줄여도 원하는 것은 늘 수 있다.", "reason": "층위가 다르다."},
    {"type": "unexpected", "concept": "장바구니", "relation": "일상 적용", "hook": "담아만 둔 물건은 무엇을 채울까?", "line": "가질 수 있다는 감각.", "reason": "소유 없이 욕망이 머무는 곳."},
]
EXPLORE = {"explanation": "두 개념은 층위가 다르다. 물건을 줄여도 원하는 마음은 남는다. 그래서 무엇을 줄일지 묻게 된다.",
           "fact_note": "", "question": "욕망을 줄이는 것과 목표를 포기하는 것은 어떻게 다를까?",
           "options": ["욕망 자체를 줄이는 것이 중요하다.", "욕망보다 다루는 방식이 중요하다."], "related": ["절제", "만족"]}


def msg(*blocks, stop="tool_use"):
    content = [{"type": "thinking", "thinking": "", "signature": "sig"}] + list(blocks)
    return BetaMessage.model_validate({
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
        "content": content, "stop_reason": stop, "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 10},
    })


def tool(name, data, tid):
    return {"type": "tool_use", "id": tid, "name": name, "input": data}


class FakeClient:
    def __init__(self, script):
        self.script, self.calls = list(script), []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls.append(json.loads(json.dumps(kw["messages"])))  # 호출 시점의 스냅샷
        self.kw = kw
        return self.script.pop(0)


def present(conns=CONNS, tid="t2"):
    return tool("present_connections", {"input_type": "개념", "anchor": "욕망", "connections": conns}, tid)


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "t.db")


def test_full_core_loop(store):
    fake = FakeClient([
        msg(tool("lookup_thought_map", {"concept": "욕망"}, "t1")),
        msg(present()),
        msg(tool("present_exploration", EXPLORE, "t3")),
    ])
    agent = CrossroadsAgent(store, fake)

    r = agent.start("  욕망 ")
    assert r["anchor"] == "욕망" and [c["concept"] for c in r["connections"]] == ["소비", "도파민", "미니멀리즘", "장바구니"]
    # lookup 결과가 에이전트에게 돌아갔다
    lookup_result = fake.calls[1][-1]["content"][0]
    assert lookup_result["type"] == "tool_result" and json.loads(lookup_result["content"])["explored_count"] == 0
    # 요청 설정
    assert fake.kw["model"] == "claude-opus-5-5" and fake.kw["thinking"] == {"type": "adaptive"}
    assert fake.kw["fallbacks"] == "default" and fake.kw["tool_choice"] == {"type": "auto"}

    x = agent.choose(r["session_id"], 2)
    assert x["options"][-2:] == ["어느 쪽도 아닌 것 같다.", "아직 잘 모르겠다."]
    # 이전 단계의 출구 도구 결과가 새 사용자 메시지 맨 앞에 붙고, thinking 블록은 그대로 되돌아간다
    last_user = fake.calls[2][-1]["content"]
    assert last_user[0] == {"type": "tool_result", "tool_use_id": "t2", "content": last_user[0]["content"]}
    assert last_user[1]["text"].startswith("[연결 선택]")
    assert fake.calls[2][-2]["content"][0] == {"type": "thinking", "thinking": "", "signature": "sig"}

    t = agent.save(r["session_id"], "욕망보다 다루는 방식이 중요하다.", "욕망에 끌려다니는 것이 문제 같다.")
    assert t["chosen"]["concept"] == "미니멀리즘" and store.get_trail(t["id"])["free"]

    m = store.thought_map()
    assert {n["id"] for n in m["nodes"]} == {"욕망", "미니멀리즘"}
    assert m["edges"] == [{"a": "욕망", "b": "미니멀리즘", "type": "contrast", "relation": "대비", "n": 1}]
    past = store.lookup("미니멀리즘")["past"]
    assert past[0]["connected_to"] == "욕망" and past[0]["my_thought"] == "욕망에 끌려다니는 것이 문제 같다."


def test_invalid_tool_input_is_returned_to_agent(store):
    fake = FakeClient([msg(present(CONNS[:3], "bad")), msg(present())])
    r = CrossroadsAgent(store, fake).start("욕망")
    err = fake.calls[1][-1]["content"][0]
    assert err["is_error"] and "정확히 4개" in err["content"] and len(r["connections"]) == 4


def test_more_rejects_repeated_concepts(store):
    fresh = [dict(c, concept=c["concept"] + "2") for c in CONNS]
    fake = FakeClient([msg(present()), msg(present(CONNS, "t3")), msg(present(fresh, "t4"))])
    agent = CrossroadsAgent(store, fake)
    sid = agent.start("욕망")["session_id"]
    r = agent.more(sid)
    assert "이미 제시" in fake.calls[2][-1]["content"][0]["content"]
    assert r["connections"][0]["concept"] == "소비2"


def test_text_only_reply_gets_nudged(store):
    fake = FakeClient([msg({"type": "text", "text": "음..."}, stop="end_turn"), msg(present())])
    CrossroadsAgent(store, fake).start("욕망")
    assert "present_connections" in fake.calls[1][-1]["content"][0]["text"]


def test_refusal_leaves_session_unchanged(store):
    fake = FakeClient([msg(present()), msg({"type": "text", "text": ""}, stop="refusal")])
    agent = CrossroadsAgent(store, fake)
    sid = agent.start("욕망")["session_id"]
    before = store.load_session(sid)
    with pytest.raises(AgentError) as e:
        agent.choose(sid, 0)
    assert e.value.code == "refusal" and store.load_session(sid) == before


def test_save_validates_answer(store):
    fake = FakeClient([msg(present()), msg(tool("present_exploration", EXPLORE, "t3"))])
    agent = CrossroadsAgent(store, fake)
    sid = agent.start("욕망")["session_id"]
    with pytest.raises(AgentError):
        agent.save(sid, "아무거나")
    agent.choose(sid, 0)
    with pytest.raises(AgentError):
        agent.save(sid, "선택지에 없음")
    assert agent.save(sid, "", "한 줄 생각")["answer"] == ""


def test_api_round_trip(store, monkeypatch):
    fake = FakeClient([msg(present()), msg(tool("present_exploration", EXPLORE, "t3"))])
    monkeypatch.setattr(api_mod, "store", store)
    monkeypatch.setattr(api_mod, "_agent", CrossroadsAgent(store, fake))
    c = TestClient(api_mod.app)
    assert c.get("/").status_code == 200
    sid = c.post("/api/sessions", json={"text": "욕망"}).json()["session_id"]
    assert c.post(f"/api/sessions/{sid}/choose", json={"index": 9}).json() == {"error": "bad_index", "message": "고를 수 있는 연결이 아니에요."}
    assert c.post(f"/api/sessions/{sid}/choose", json={"index": 1}).status_code == 200
    t = c.post(f"/api/sessions/{sid}/save", json={"answer": EXPLORE["options"][0]}).json()
    assert [x["id"] for x in c.get("/api/trails").json()] == [t["id"]]
    assert len(c.get("/api/map").json()["edges"]) == 1
    assert c.delete(f"/api/trails/{t['id']}").json() == {"ok": True}
    assert c.get("/api/map").json() == {"nodes": [], "edges": []}
    assert c.get("/api/trails/nope").status_code == 404


def test_long_explanation_is_returned_to_agent(store):
    long = dict(EXPLORE, explanation=" ".join(f"문장 {i}입니다." for i in range(7)))
    fake = FakeClient([msg(present()), msg(tool("present_exploration", long, "t3")),
                       msg(tool("present_exploration", EXPLORE, "t4"))])
    agent = CrossroadsAgent(store, fake)
    sid = agent.start("욕망")["session_id"]
    agent.choose(sid, 0)
    err = fake.calls[2][-1]["content"][0]
    assert err["is_error"] and "7문장" in err["content"]


def test_recent_concepts_are_sent_with_new_thought(store):
    fake = FakeClient([msg(present()), msg(tool("present_exploration", EXPLORE, "t3")), msg(present(
        [dict(c, concept=c["concept"] + "2") for c in CONNS], "t4"))])
    agent = CrossroadsAgent(store, fake)
    sid = agent.start("욕망")["session_id"]
    agent.choose(sid, 0)  # 저장하지 않아도 제안된 개념은 기억한다
    agent.start("분노")
    first = fake.calls[2][-1]["content"][-1]["text"]
    assert first.startswith("[새 생각]\n분노")
    assert set(first.split("제안한 연결 개념: ")[1].split(", ")) == {"소비", "도파민", "미니멀리즘", "장바구니"}


def test_feedback_round_trip(store, monkeypatch):
    fake = FakeClient([msg(present()), msg(tool("present_exploration", EXPLORE, "t3"))])
    monkeypatch.setattr(api_mod, "store", store)
    monkeypatch.setattr(api_mod, "_agent", CrossroadsAgent(store, fake))
    c = TestClient(api_mod.app)
    sid = c.post("/api/sessions", json={"text": "욕망"}).json()["session_id"]
    assert c.put(f"/api/sessions/{sid}/feedback", json={"kind": "connection", "index": 3, "verdict": "new"}).status_code == 200
    assert c.put(f"/api/sessions/{sid}/feedback", json={"kind": "connection", "index": 0, "verdict": "flat"}).status_code == 200
    assert c.put(f"/api/sessions/{sid}/feedback", json={"kind": "connection", "index": 0, "verdict": "nope"}).status_code == 400
    assert c.put(f"/api/sessions/{sid}/feedback", json={"kind": "question", "verdict": "think"}).status_code == 409  # 아직 질문 없음
    c.post(f"/api/sessions/{sid}/choose", json={"index": 2})
    assert c.put(f"/api/sessions/{sid}/feedback", json={"kind": "question", "verdict": "think"}).json()["verdict"] == "think"
    c.put(f"/api/sessions/{sid}/feedback", json={"kind": "connection", "index": 0, "verdict": None})  # 취소
    assert c.get("/api/feedback").status_code == 403  # 관리자 토큰 없이는 닫혀 있다
    monkeypatch.setenv("CROSSROADS_ADMIN_TOKEN", "secret-token")
    assert c.get("/api/feedback", headers={"X-Admin-Token": "wrong"}).status_code == 403
    adm = {"X-Admin-Token": "secret-token"}
    rows = c.get("/api/feedback", headers=adm).json()
    assert sorted((r["kind"], r["concept"], r["verdict"]) for r in rows) == [
        ("connection", "장바구니", "new"), ("question", "미니멀리즘", "think")]
    from crossroads.prompts import PROMPT_VERSION
    assert all(r["prompt_version"] == PROMPT_VERSION and r["provider"] == "anthropic" for r in rows)
    assert rows[1]["question"] == EXPLORE["question"]
    summary = c.get("/api/feedback/summary", headers=adm).json()
    assert {(s["kind"], s["type"]): s["counts"] for s in summary} == {
        ("connection", "unexpected"): {"new": 1}, ("question", "contrast"): {"think": 1}}


def test_concluding_explanation_is_returned_to_agent(store):
    concl = dict(EXPLORE, explanation="두 개념은 층위가 다르다. 물건을 줄여도 마음은 남는다. 결국 만족은 태도에서 생겨난다.")
    fake = FakeClient([msg(present()), msg(tool("present_exploration", concl, "t3")),
                       msg(tool("present_exploration", EXPLORE, "t4"))])
    agent = CrossroadsAgent(store, fake)
    sid = agent.start("욕망")["session_id"]
    agent.choose(sid, 0)
    err = fake.calls[2][-1]["content"][0]
    assert err["is_error"] and "결론" in err["content"]


def test_users_are_separated(store, monkeypatch):
    """브라우저(쿠키)가 다르면 서로의 세션·기록·사고지도를 볼 수 없다."""
    fake = FakeClient([msg(present()), msg(tool("present_exploration", EXPLORE, "t3")), msg(present(
        [dict(c, concept=c["concept"] + "2") for c in CONNS], "t4"))])
    monkeypatch.setattr(api_mod, "store", store)
    monkeypatch.setattr(api_mod, "_agent", CrossroadsAgent(store, fake))
    alice, bob = TestClient(api_mod.app), TestClient(api_mod.app)
    sid = alice.post("/api/sessions", json={"text": "욕망"}).json()["session_id"]
    assert alice.cookies.get("cx_uid") and not bob.cookies.get("cx_uid")
    alice.post(f"/api/sessions/{sid}/choose", json={"index": 1})
    t = alice.post(f"/api/sessions/{sid}/save", json={"answer": EXPLORE["options"][0], "free": "나만의 생각"}).json()

    bob.get("/")  # 첫 화면에서 쿠키를 받는다
    assert bob.cookies.get("cx_uid") and bob.cookies.get("cx_uid") != alice.cookies.get("cx_uid")
    assert bob.get("/api/trails").json() == []
    assert bob.get("/api/map").json() == {"nodes": [], "edges": []}
    assert bob.get(f"/api/trails/{t['id']}").status_code == 404
    assert bob.delete(f"/api/trails/{t['id']}").status_code == 404
    assert bob.post(f"/api/sessions/{sid}/choose", json={"index": 0}).status_code == 404
    assert bob.put(f"/api/sessions/{sid}/feedback", json={"kind": "connection", "index": 0, "verdict": "new"}).status_code == 404
    # 밥의 새 탐색에는 앨리스의 '최근 개념'이 넘어가지 않는다
    bob.post("/api/sessions", json={"text": "분노"})
    assert "제안한 연결 개념" not in fake.calls[-1][-1]["content"][-1]["text"]
    assert [x["id"] for x in alice.get("/api/trails").json()] == [t["id"]]


def test_info_notice(monkeypatch):
    c = TestClient(api_mod.app)
    monkeypatch.setenv("CROSSROADS_PROVIDER", "gemini")
    assert "Google" in c.get("/api/info").json()["notice"]
    monkeypatch.setenv("CROSSROADS_PROVIDER", "anthropic")
    assert "Claude" in c.get("/api/info").json()["notice"]
