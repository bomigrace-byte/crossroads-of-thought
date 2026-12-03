# 생각의 교차로 — Claude 에이전트

하나의 생각에서 다른 분야의 개념 4개로 이어지는 길을 제안하고, 사용자가 고른 연결에서 질문 하나를 건네고, 그 흐름을 Thought Trail과 사고지도로 남기는 에이전트입니다. (PRD v1.0의 P0 범위)

## 구조

| 파일 | 역할 |
|---|---|
| `crossroads/prompts.py` | 시스템 프롬프트. PRD의 연결·질문·응답 원칙(8~12장, 18~20장) |
| `crossroads/tools.py` | 에이전트 도구 3개와 입력 검증 |
| `crossroads/agent.py` | 에이전트 루프 (Claude Messages API + 도구 사용) |
| `crossroads/db.py` | SQLite: 세션, Concept, Connection, Thought Trail |
| `crossroads/api.py` | FastAPI 서버 + 웹 UI 제공 |
| `crossroads/cli.py` | 터미널에서 한 바퀴 돌려보기 |
| `static/index.html` | 웹 UI (홈, 교차로, 탐색, 저장 결과, 사고지도) |

### 에이전트 도구

- `lookup_thought_map(concept)`: 그 개념에서 예전에 탐색한 연결과 남긴 생각을 조회합니다. 에이전트가 필요하다고 판단할 때 스스로 부르고, 이미 간 길과 겹치지 않는 연결을 고르는 데 씁니다.
- `present_connections(...)`: 연결 4개(direct, cross_domain, contrast, unexpected)를 화면에 냅니다.
- `present_exploration(...)`: 고른 연결의 설명(3~6문장), 사실/해석 구분, 질문 1개, 입장 2개를 화면에 냅니다.

`present_*` 도구는 strict 스키마를 쓰고, 개수·순서·중복·길이는 코드에서 한 번 더 검증합니다. 검증에 실패하면 오류를 에이전트에게 돌려줘서 에이전트가 스스로 고칩니다. 사용자는 깨진 JSON을 보지 않습니다.

### 단계 흐름

탐색 세션 하나가 Claude와의 대화 하나입니다.

1. `POST /api/sessions {text}`: [새 생각] → 필요하면 사고지도 조회 → 연결 4개
2. `POST /api/sessions/{id}/more`: [다른 연결] → 이번 세션에서 나온 것과 겹치지 않는 4개
3. `POST /api/sessions/{id}/choose {index}`: [연결 선택] → 설명 + 질문
4. `POST /api/sessions/{id}/save {answer, free}`: Thought Trail 저장 (Claude를 부르지 않는 코드 경로라 Claude가 실패해도 응답은 저장됩니다)

조회용 API: `GET /api/trails`, `GET /api/trails/{id}`, `DELETE /api/trails/{id}`, `GET /api/map`

대화 기록은 SQLite에 append-only로 저장합니다. 실패한 단계는 저장하지 않으므로, 같은 요청을 다시 보내면 그 단계부터 재시도됩니다.

### 모델 설정

- 모델: `claude-opus-5-5`, adaptive thinking, effort `medium` (`CROSSROADS_MODEL`, `CROSSROADS_EFFORT`로 변경 가능. 연결 품질을 더 올리려면 `high`, 대신 응답이 느려집니다)
- 서버 측 refusal fallback(`fallbacks: "default"`)을 켜 두었습니다. 안전 분류기가 요청을 거절하면 서버가 다른 모델로 같은 요청을 다시 돌립니다. 끄려면 `agent.py`의 `betas`와 `fallbacks` 두 줄을 지우면 됩니다.
- 시스템 프롬프트와 도구는 고정이라 프롬프트 캐시가 유지됩니다.

## 실행

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
ant auth login   # 또는 export ANTHROPIC_API_KEY=...
```

웹 UI:

```bash
uvicorn crossroads.api:app --reload
```

http://127.0.0.1:8000 에서 열립니다. 기록은 `crossroads.db`(`CROSSROADS_DB`로 경로 변경)에 저장됩니다.

터미널:

```bash
python -m crossroads.cli 욕망
```

테스트 (Claude API 대신 각본대로 답하는 가짜 클라이언트를 씁니다):

```bash
pytest -q
```

`artifact.html`은 claude.ai 아티팩트 버전입니다. 보는 사람의 claude.ai 계정으로 Claude를 불러 API 비용 없이 품질을 검증하는 데 씁니다. 연결·질문 원칙은 `crossroads/prompts.py`의 `PRINCIPLES` 하나를 Python 에이전트와 함께 씁니다. 원칙을 고친 뒤에는 아래 명령으로 아티팩트에 반영하고 다시 게시하세요.

```bash
python scripts/sync_artifact_prompt.py
```
