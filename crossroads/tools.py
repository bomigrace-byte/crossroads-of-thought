"""에이전트 도구 정의와 입력 검증.

present_* 도구는 에이전트가 화면에 보낼 결과를 구조화해 넘기는 출구다.
strict 모드로 스키마를 지키게 하고, 개수·길이처럼 스키마로 표현하지 않은 규칙은 여기서 검증한다.
검증에 실패하면 에이전트에게 is_error 결과로 돌려줘 스스로 고치게 한다.
"""

from __future__ import annotations

import re

CONNECTION_TYPES = ["direct", "cross_domain", "contrast", "unexpected"]
RELATIONS = [
    "공통점", "대비", "원인과 결과", "구조적 유사성",
    "가치 충돌", "다른 분야의 같은 문제", "재해석", "일상 적용",
]
INPUT_TYPES = ["개념", "인물", "책", "문장", "질문", "고민", "사건"]
ANSWER_TAIL = ["어느 쪽도 아닌 것 같다.", "아직 잘 모르겠다."]


def _obj(properties: dict, required: list[str] | None = None) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": required or list(properties),
        "additionalProperties": False,
    }


LOOKUP_THOUGHT_MAP = {
    "name": "lookup_thought_map",
    "description": (
        "사용자의 사고지도에서 개념 하나를 찾아, 그 개념과 이미 연결된 개념들과 "
        "사용자가 그 연결에서 남긴 선택·생각을 돌려준다. 새 연결을 제안하기 전에 "
        "이미 탐색한 길과 겹치지 않게 하거나 예전 생각을 참고할 때 쓴다. "
        "기록이 없으면 빈 목록을 돌려준다."
    ),
    "strict": True,
    "input_schema": _obj({"concept": {"type": "string", "description": "찾을 개념명 (anchor와 같은 표기)"}}),
}

PRESENT_CONNECTIONS = {
    "name": "present_connections",
    "description": (
        "사용자에게 연결 카드 4개를 보여준다. [새 생각] 또는 [다른 연결] 단계는 이 도구 호출로 끝난다. "
        "connections는 정확히 4개이며 type 순서는 direct, cross_domain, contrast, unexpected."
    ),
    "strict": True,
    "input_schema": _obj({
        "input_type": {"type": "string", "enum": INPUT_TYPES},
        "anchor": {"type": "string", "description": "사고지도 노드로 쓸 입력의 핵심 개념, 2~8자 명사"},
        "connections": {
            "type": "array",
            "items": _obj({
                "type": {"type": "string", "enum": CONNECTION_TYPES},
                "concept": {"type": "string", "description": "연결 개념, 2~8자"},
                "relation": {"type": "string", "enum": RELATIONS},
                "hook": {"type": "string", "description": "두 개념을 잇는 핵심 문장 한 줄"},
                "line": {"type": "string", "description": "훅을 받쳐주는 한두 문장"},
                "reason": {"type": "string", "description": "이 연결의 논리적 근거 한 문장"},
            }),
        },
    }),
}

PRESENT_EXPLORATION = {
    "name": "present_exploration",
    "description": (
        "사용자가 고른 연결의 설명과 생각해볼 질문 하나를 보여준다. [연결 선택] 단계는 이 도구 호출로 끝난다."
    ),
    "strict": True,
    "input_schema": _obj({
        "explanation": {"type": "string", "description": "3~6문장"},
        "fact_note": {"type": "string", "description": "사실과 해석의 경계 한 문장, 해당 없으면 빈 문자열"},
        "question": {"type": "string"},
        "options": {"type": "array", "items": {"type": "string"}, "description": "서로 다른 입장 2개"},
        "related": {"type": "array", "items": {"type": "string"}, "description": "관련 개념 2~3개"},
    }),
}

TOOLS = [LOOKUP_THOUGHT_MAP, PRESENT_CONNECTIONS, PRESENT_EXPLORATION]


class ToolInputError(ValueError):
    """에이전트에게 고쳐 달라고 돌려줄 검증 오류."""


def _text(v, field: str, max_len: int) -> str:
    if not isinstance(v, str) or not v.strip():
        raise ToolInputError(f"{field}가 비어 있어요.")
    v = " ".join(v.split())
    if len(v) > max_len:
        raise ToolInputError(f"{field}가 너무 길어요({len(v)}자, 최대 {max_len}자).")
    return v


def validate_connections(data: dict, already_shown: set[str]) -> dict:
    conns = data.get("connections")
    if not isinstance(conns, list) or len(conns) != 4:
        raise ToolInputError("connections는 정확히 4개여야 해요.")
    types = [c.get("type") for c in conns]
    if types != CONNECTION_TYPES:
        raise ToolInputError(f"type 순서는 {', '.join(CONNECTION_TYPES)}여야 해요. 받은 순서: {types}")
    anchor = _text(data.get("anchor"), "anchor", 20)
    out, seen = [], set()
    for c in conns:
        concept = _text(c.get("concept"), "concept", 20)
        if concept == anchor:
            raise ToolInputError(f"'{concept}'는 출발 개념과 같아요. 다른 개념으로 이어 주세요.")
        if concept in seen:
            raise ToolInputError(f"'{concept}'가 두 번 나왔어요.")
        if concept in already_shown:
            raise ToolInputError(f"'{concept}'는 이번 대화에서 이미 제시했어요. 새 연결을 골라 주세요.")
        if c.get("relation") not in RELATIONS:
            raise ToolInputError(f"'{concept}'의 relation '{c.get('relation')}'은 쓸 수 없어요. {', '.join(RELATIONS)} 중 하나로 적어 주세요.")
        seen.add(concept)
        out.append({
            "type": c["type"],
            "concept": concept,
            "relation": c.get("relation", ""),
            "hook": _text(c.get("hook"), "hook", 120),
            "line": _text(c.get("line"), "line", 300),
            "reason": _text(c.get("reason"), "reason", 300),
        })
    return {"input_type": data.get("input_type", ""), "anchor": anchor, "connections": out}


def _sentences(text: str) -> int:
    return len([x for x in re.split(r"(?<=[.?!])\s+", text.strip()) if x])


def validate_exploration(data: dict) -> dict:
    options = [o for o in (data.get("options") or []) if isinstance(o, str) and o.strip()]
    if len(options) != 2:
        raise ToolInputError("options는 서로 다른 입장 2개여야 해요.")
    explanation = _text(data.get("explanation"), "explanation", 900)
    if _sentences(explanation) > 6:
        raise ToolInputError(f"explanation이 {_sentences(explanation)}문장이에요. 6문장 이하로 줄여 주세요.")
    last = re.split(r"(?<=[.?!])\s+", explanation)[-1]
    if re.match(r"(결국|결론적으로|요컨대|즉,|따라서)", last):
        raise ToolInputError("explanation의 마지막 문장이 결론을 내리고 있어요. 답을 정하지 말고, 두 개념이 갈리는 지점이나 함께 생각해볼 이유로 끝내 주세요.")
    return {
        "explanation": explanation,
        "fact_note": " ".join((data.get("fact_note") or "").split()),
        "question": _text(data.get("question"), "question", 80),
        "options": [_text(o, "option", 60) for o in options] + ANSWER_TAIL,
        "related": [r.strip() for r in (data.get("related") or []) if isinstance(r, str) and r.strip()][:3],
    }
