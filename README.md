<a name="top"></a>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png">
  <img alt="생각의 교차로 — 하나의 생각에서 네 갈래 길로. '욕망'에서 결핍, 도파민 보상, 필요와 욕구, 알고리즘 추천으로 이어지는 교차로" src="docs/assets/hero-light.png">
</picture>

<p align="center">
  <a href="https://crossroads-of-thought.onrender.com"><img alt="직접 걸어보기" src="https://img.shields.io/badge/%EC%A7%81%EC%A0%91%20%EA%B1%B8%EC%96%B4%EB%B3%B4%EA%B8%B0-%EB%A1%9C%EA%B7%B8%EC%9D%B8%20%EC%97%86%EC%9D%B4-14877f?style=for-the-badge"></a>
  <a href="https://bomigrace-byte.github.io/crossroads-of-thought/"><img alt="프로젝트 소개 페이지" src="https://img.shields.io/badge/%ED%94%84%EB%A1%9C%EC%A0%9D%ED%8A%B8%20%EC%86%8C%EA%B0%9C-GitHub%20Pages-7559c2?style=for-the-badge"></a>
  <img alt="Claude · Gemini" src="https://img.shields.io/badge/LLM-Claude%20%C2%B7%20Gemini-e2635b?style=for-the-badge">
  <img alt="Python" src="https://img.shields.io/badge/Python-FastAPI%20%C2%B7%20SQLite-d29b1c?style=for-the-badge">
</p>

<p align="center"><sub>무료 서버라 처음 열 때 1~2분 걸릴 수 있어요 · claude.ai 계정이 있다면 <a href="https://claude.ai/artifact/3cP3xYkW55cvs7mvP2gdyQ">claude.ai 버전</a>도 있어요</sub></p>

<p align="center">
  <a href="#story">이야기</a> &nbsp;·&nbsp;
  <a href="#beliefs">생각의 확장</a> &nbsp;·&nbsp;
  <a href="#experience">경험</a> &nbsp;·&nbsp;
  <a href="#process">다듬은 과정</a> &nbsp;·&nbsp;
  <a href="#build">구조</a> &nbsp;·&nbsp;
  <a href="#start">시작하기</a> &nbsp;·&nbsp;
  <a href="#next">다음 길</a>
</p>

<br>

<a name="story"></a>

## 이야기 — 정보는 넘치는데, 생각은 자라지 않는다

검색엔진, SNS, AI 덕분에 우리는 어느 때보다 빠르게 답을 얻습니다. 질문하면 정답이, 궁금하면 요약이, 머뭇거리면 추천이 돌아옵니다.

그런데 그 속도만큼 생각이 깊어지고 있을까요. 대부분의 서비스는 정답, 검색, 추천, 요약, 생산성에 맞춰져 있습니다. 그 사이에서 이런 일들은 자리를 잃었습니다.
- 하나의 생각을 다른 분야로 넓혀 보는 일
- 관련 없어 보이던 두 개념 사이의 관계를 발견하는 일
- 익숙한 생각을 낯선 각도에서 다시 보는 일

그래서 많이 읽고 많이 보지만, 그것이 자기 생각으로 자라지 못하고 소비에서 끝납니다. **생각의 교차로**는 이 지점에서 출발했습니다. 답을 주는 대신 지금 떠오른 생각 하나를 서로 다른 분야의 개념과 이어 보고, 그 교차점에서 스스로 생각해볼 질문 하나를 건넵니다.

<p align="center">
  <b>“그 둘을 이렇게 연결할 수도 있구나.”</b><br>
  <b>“이 질문은 한 번 생각해볼 만한데?”</b><br>
  <sub>이 서비스가 만들고 싶은 경험은 이 두 문장이 전부입니다.</sub>
</p>

<br>

<a name="beliefs"></a>

## 생각의 확장에 대하여 — 생각은 교차로에서 자란다

<table>
<tr>
<td width="50%" valign="top">

**🟢 새로운 생각은 대개 새로운 정보가 아니라 새로운 연결이다**

욕망을 더 많이 안다고 욕망이 다르게 보이지는 않습니다. 욕망 옆에 '알고리즘 추천'을 세워 두는 순간, 이미 알던 것이 낯설어집니다. 생각이 넓어지는 순간은 두 길이 만나는 자리에 있습니다.

</td>
<td width="50%" valign="top">

**🟣 AI는 결론을 내리는 대신 길을 내야 한다**

AI가 정답을 말하면 생각은 거기서 멈춥니다. 이 서비스의 AI는 답변을 만들지 않고 사고 경로를 만듭니다. 설명보다 연결을, 결론보다 질문을 먼저 내놓고, 사용자의 생각을 무조건 긍정하지도 않습니다.

</td>
</tr>
<tr>
<td width="50%" valign="top">

**🔴 좋은 질문은 정답보다 오래 남는다**

"삶의 의미는 무엇일까?"는 너무 커서 아무 데도 닿지 않습니다. "욕망을 줄이는 것과 목표를 포기하는 것은 어떻게 다를까?"는 오늘의 내 선택으로 돌아옵니다. 좋은 질문은 긴장을 드러내고, 내 경험에 닿고, 정답이 하나가 아닙니다.

</td>
<td width="50%" valign="top">

**🟡 깊게 생각할 수 있지만, 길게 써야 하는 것은 아니다**

생각을 기록하는 도구는 흔히 긴 글쓰기를 요구합니다. 여기서는 선택지 하나를 고르는 것으로 충분하고, 더 하고 싶을 때만 한 줄을 남깁니다. 깊이는 허락하되, 글쓰기를 입장료로 받지 않습니다.

</td>
</tr>
<tr>
<td colspan="2" align="center">

**⚫ 최종 결과물은 AI의 답이 아니라 사용자의 새 생각이다**<br>
탐색은 Thought Trail로 남고, 쌓인 길은 사고지도가 됩니다. 시간이 지나면 예전의 생각과 오늘의 생각이 다시 만나는 개인의 사고 지형이 됩니다.

</td>
</tr>
</table>

<br>

<a name="experience"></a>

## 경험 — 한 번의 탐색은 다섯 걸음이다

<table>
<tr>
<td width="50%" valign="top"><img src="docs/assets/screen-home.png" alt="홈: 생각 입력"><br><b>① 생각 입력</b><br><sub>개념, 인물, 책, 문장, 고민 무엇이든 입력창 하나에. 유형은 고르지 않습니다.</sub></td>
<td width="50%" valign="top"><img src="docs/assets/screen-crossroads.png" alt="교차로: 연결 4개"><br><b>② 네 갈래 길</b><br><sub>직접 · 다른 분야 · 대비 · 예상 밖, 성격이 다른 연결 4개.</sub></td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/assets/screen-explore.png" alt="탐색: 설명과 질문"><br><b>③ 한 길 걷기 · ④ 질문 하나</b><br><sub>3~6문장의 설명과 사실·해석의 경계, 그리고 선택형으로 답하는 질문 하나.</sub></td>
<td width="50%" valign="top"><img src="docs/assets/screen-map.png" alt="사고지도"><br><b>⑤ 지도에 남기기</b><br><sub>Thought Trail로 저장하고, 사고지도의 점에서 다시 출발합니다.</sub></td>
</tr>
</table>

<sub>화면의 연결과 질문은 실제 탐색 기록에서 가져왔습니다.</sub>

| 왜 이렇게 만들었나 | |
|---|---|
| **연결은 네 개** | 선택지가 너무 많으면 고르지 않게 됩니다. 네 개는 서로 다른 성격을 하나씩 담기에 충분하고, 한눈에 비교하기에 적당합니다. |
| **질문은 하나** | 질문이 여러 개면 퀴즈가 됩니다. 하나여야 그 질문 앞에 머물게 됩니다. |
| **단순 연상은 연결이 아니다** | 행복 → 웃음, 책 → 독서는 아무것도 새로 보여주지 않습니다. 모든 연결에는 공통점, 대비, 구조적 유사성, 가치 충돌 같은 설명 가능한 근거가 있어야 합니다. |

<br>

<a name="process"></a>

## 다듬은 과정 — '안정적인 연결'은 뻔했다

연결의 품질은 이 서비스의 전부입니다. 그래서 감으로 다듬지 않았습니다.
- 직접 써보며 카드마다 **생각 못 한 연결 / 뻔하다 / 억지스럽다**를 남겼습니다.
- 그 기록을 읽고 프롬프트를 고쳤습니다.
- 모든 평가에는 어떤 프롬프트로 나온 결과인지 버전이 붙어 있어, 수정 전후를 비교할 수 있습니다.

처음 설계는 PRD대로 **안정적인 연결 60 : 예상 밖 연결 40**이었습니다. 직접 써보니 결과는 반대였습니다.

| 연결 유형 | '생각 못 한 연결' 비율 | |
|---|---|---:|
| 🟢 직접 연결 | `██████████░░░░░░░░░░` | 3/6 |
| 🟣 다른 분야 | `██████████░░░░░░░░░░` | 3/6 |
| 🔴 대비·긴장 | `███████░░░░░░░░░░░░░` | 2/6 |
| 🟡 예상 밖 | `█████████████████░░░` | **5/6** |

<sub>사용자 평가 연결 24건 기준 (3회, 2026년 12월). '억지스럽다'는 0건.</sub>

뻔하다는 평가를 받은 연결은 거의 모두 그 주제를 들으면 누구나 먼저 떠올리는 개념이었습니다. 쾌락 적응, 한계효용, 확증 편향, 반향실. 틀린 연결이 아니라 너무 맞는 연결이었습니다. 반면 '내비 맹신', '새 앱 설정', '경보 시스템'처럼 일상의 장면에서 같은 구조를 찾은 연결은 꾸준히 생각 못 한 연결로 남았습니다.

<p align="center"><b>사람을 멈춰 세우는 것은 정확한 연결이 아니라,<br>정확하면서도 예상하지 못한 연결이었다.</b></p>

| 프롬프트 버전 | 바꾼 것 |
|---|---|
| `863fe37b` | **교과서적인 반대편을 피하다.** 대비 연결이 늘 스토아와 무욕으로 흘렀다. 질문은 선택지를 그대로 묻는 양자택일이 되기도 했다. |
| `bcbda17c` | **예시를 베끼지 않게 하다.** 프롬프트 속 좋은 예시가 결과에 거의 그대로 두 번 나왔다. 예시는 형식만 보여주도록 바꾸고, 최근에 쓴 개념은 반복하지 않게 했다. |
| `16cce929` | **비율을 2 : 2로 바꾸다.** 평가를 근거로 PRD의 60 : 40을 고쳤다. 다른 분야 연결은 입력과 거리가 먼 분야의 같은 구조로 옮겼다. |
| `1be12d1e` | **누구나 떠올릴 개념을 먼저 지우다.** 연결을 고르기 전에 대표 개념을 떠올리고 빼는 단계를 넣었다. 문장 입력은 전제와 반례로 넓히고, 이름만 다른 같은 비유도 반복하지 않게 했다. |
| `5bfafeec` | **결론으로 끝내지 않게 하다.** 설명이 "결국 만족은 …에서 생겨납니다"처럼 답을 정해 주고 있었다. 마지막 문장은 두 개념이 갈리는 지점으로 끝내게 하고, 서버도 결론으로 시작하는 마지막 문장을 되돌린다. 배포 서버의 실제 설명은 "…사이에는 미묘한 경계가 있습니다"로 끝났다. |

<sub>`1be12d1e` 이후 버전은 Claude의 자체 평가([기록](docs/eval/2026-12-06-self-eval.md))와 실제 실행 결과까지만 거쳤습니다. 생성과 채점을 같은 모델이 해 점수가 후하게 나올 수 있어, 지인 테스트의 평가로 확인할 예정입니다. 전체 결정과 근거는 [task.md](task.md)에 있습니다.</sub>

### 운영하며 배운 것 — 무료로 띄운다는 것

지인에게 링크 하나로 보내려고 서버를 Gemini 무료 등급으로 배포했습니다. 처음 연결이 나오기까지 **190초**가 걸렸습니다. 직접 재 보니 모델마다 사정이 달랐습니다.

| 관찰 | 대응 |
|---|---|
| 가장 좋은 모델이 하루 20번 요청에서 막힌다 | 하루 한도를 다 쓴 모델은 그날 건너뛰고 다음 모델로 (3.8-flash → 3.5-flash → 3.5-flash-lite) |
| 응답 없이 5분 동안 멈추는 모델이 있다 | 한 요청은 40초에서 끊고 다음 모델로 |
| 붐비는 모델에 재시도를 거듭하면 모두가 기다린다 | 한 번 붐빈 모델은 10분간 건너뛰어, 다음 사람은 바로 되는 모델로 시작 |
| 한 탐색 도중 모델을 바꾸면 Gemini의 생각 서명이 맞지 않을 수 있다 | 모델은 새 탐색을 시작할 때만 바꾼다 |

같은 입력이 **190초 → 85초 → 3초**가 되었습니다. 대신 빠른 모델은 '에코체임버'처럼 예전에 뻔하다고 평가받은 개념을 다시 꺼내기도 해서, 속도와 연결 품질 사이의 선택이 다음 숙제로 남았습니다.

<br>

<a name="build"></a>

## 구조 — 검증은 가볍게, 운영은 단단하게

같은 연결 원칙을 두 그릇에 담았습니다. 원칙 텍스트는 한 곳(`crossroads/prompts.py`의 `PRINCIPLES`)에만 있고, 스크립트 하나로 두 버전에 똑같이 반영됩니다.

<table>
<tr>
<td width="50%" valign="top">

**🟣 검증용 · claude.ai 아티팩트**

API 비용 없이 연결·질문 품질을 검증합니다. 보는 사람의 claude.ai 계정으로 돌아가서, 만든 사람이 직접 평가하며 프롬프트를 다듬는 데 씁니다.

- 단일 HTML 페이지 (`artifact.html`)
- 보는 사람의 claude.ai 계정으로 Claude 호출
- 카드·질문 평가 버튼과 프롬프트 버전 기록
- 각자의 기록은 본인 계정에만 저장

</td>
<td width="50%" valign="top">

**🟢 운영용 · Python 에이전트**

도구를 쓰는 에이전트가 Core Loop를 돌리는 서버입니다. [Render에 배포](https://crossroads-of-thought.onrender.com)해 누구나 로그인 없이 씁니다.

- FastAPI + SQLite + 웹 UI (`crossroads/`, `static/`)
- 모델은 Claude 또는 Gemini, 환경 변수 하나로 전환 (지금 배포는 Gemini 무료 등급)
- 브라우저마다 익명 ID로 기록·사고지도·평가를 분리
- 카드·질문 평가를 프롬프트 버전과 모델 이름과 함께 기록
- Concept과 Connection을 나눠 저장해 사고지도와 개인화에 대비
- 저장은 AI를 거치지 않는 코드 경로라 응답을 잃지 않음
- 테스트는 가짜 클라이언트로, API 키 없이 실행

</td>
</tr>
</table>

| 에이전트 도구 | 하는 일 |
|---|---|
| `lookup_thought_map` | 사용자가 그 개념에서 예전에 걸었던 길과 남긴 생각을 조회합니다. 에이전트가 필요할 때 스스로 불러 이미 간 길을 피합니다. |
| `present_connections` | 연결 4개를 화면에 냅니다. |
| `present_exploration` | 설명, 사실/해석 구분, 질문 1개, 입장 2개를 화면에 냅니다. |

- `present_*` 도구는 strict 스키마를 씁니다. 개수·순서·중복·길이·문장 수는 코드가 한 번 더 확인하고, 틀리면 에이전트에게 돌려보내 스스로 고치게 합니다. 사용자는 깨진 응답을 보지 않습니다.
- 탐색 세션 하나가 Claude와의 대화 하나입니다. 대화 기록은 append-only로 저장하고, 실패한 단계는 저장하지 않아 같은 요청으로 다시 시도할 수 있습니다.
- **모델 공급자를 고를 수 있습니다.** Claude와 Gemini 중 하나를 쓰고, 공급자별 차이는 `crossroads/llm.py`가 맡습니다. 에이전트 루프, 도구, 검증, 저장은 그대로입니다.
  - Claude: `claude-opus-5-5`, adaptive thinking, effort `medium` (`CROSSROADS_MODEL`, `CROSSROADS_EFFORT`), 서버 측 refusal fallback
  - Gemini: `GEMINI_MODEL`(기본 `gemini-3.8-flash`), 함수 호출, thought_signature를 그대로 되돌려 보냄 (`GEMINI_THINKING_LEVEL`로 생각 수준 지정 가능)
  - `CROSSROADS_PROVIDER=anthropic|gemini`. 비워 두면 `GEMINI_API_KEY`가 있을 때 Gemini, 아니면 Claude
  - 탐색 세션은 시작한 공급자로만 이어갑니다.

<br>

<a name="start"></a>

## 시작하기

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
```

모델 공급자의 키를 하나 준비합니다.

```bash
export GEMINI_API_KEY=...   # Gemini: https://aistudio.google.com/apikey 에서 무료 발급
```

```bash
ant auth login   # Claude: 또는 export ANTHROPIC_API_KEY=...
```

웹 UI는 아래 명령으로 띄우고 http://127.0.0.1:8000 에서 엽니다. 기록은 `crossroads.db`에 저장되며, `CROSSROADS_DB`로 경로를 바꿀 수 있습니다.

```bash
uvicorn crossroads.api:app --reload
```

### AI 모델 고르기 — Gemini 또는 Claude

같은 에이전트가 두 모델로 돌아갑니다. 환경 변수 두 개로 바꿉니다.

| | Gemini | Claude |
|---|---|---|
| 설정 | `CROSSROADS_PROVIDER=gemini`<br>`GEMINI_API_KEY=...` | `CROSSROADS_PROVIDER=anthropic`<br>`ANTHROPIC_API_KEY=...` |
| 비용 | 무료 등급으로 시작 가능 | 유료 (Claude Console, $5부터) |
| 기본 모델 | `gemini-3.8-flash` → 막히면 `3.5-flash` → `3.5-flash-lite` | `claude-opus-5-5`, effort `medium` |
| 장점 | 비용 없이 바로 배포 | 무료 등급의 하루 20번 같은 한도에 묶이지 않음. 프롬프트를 다듬은 claude.ai 버전과 같은 모델 계열 |
| 주의 | 무료 등급은 자주 붐비고, 입력이 Google 서비스 개선에 쓰일 수 있음 | 쓴 만큼 과금 |

- Claude를 더 빠르고 저렴하게 쓰려면 `CROSSROADS_MODEL=claude-sonnet-5-5` 또는 `CROSSROADS_EFFORT=low`를 더합니다.
- Render에서는 서비스의 **Environment** 탭에서 위 값을 바꾸고 저장하면 다시 배포됩니다. 탐색 기록은 그대로이고, 진행 중이던 탐색만 새로 시작하면 됩니다.
- 첫 화면의 안내 문구도 고른 모델에 맞게 바뀝니다.

<details>
<summary><b>터미널 실행 · 테스트 · 프롬프트 반영</b></summary>

<br>

터미널에서 바로 돌려볼 수 있습니다.

```bash
python -m crossroads.cli 욕망
```

테스트는 API 키 없이 돌아갑니다.

```bash
pytest -q
```

연결 원칙(`PRINCIPLES`)을 고친 뒤에는 아티팩트에 반영하고 다시 게시합니다.

```bash
python scripts/sync_artifact_prompt.py
```

</details>

<details>
<summary><b>배포</b></summary>

<br>

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/bomigrace-byte/crossroads-of-thought)

- 위 버튼을 누르고 GitHub로 로그인한 뒤 `GEMINI_API_KEY`만 넣으면 배포됩니다. Claude로 쓰려면 배포 뒤 위의 'AI 모델 고르기'대로 환경 변수를 바꿉니다.
- `Dockerfile`과 `render.yaml`(Render 블루프린트)이 들어 있습니다.
- 환경 변수: `GEMINI_API_KEY`(필수), `CROSSROADS_ADMIN_TOKEN`(평가 모아보기용), `CROSSROADS_DB`(기본 `/data/crossroads.db`)
- 로그인 없이 브라우저마다 익명 ID 쿠키로 사용자를 나눕니다. 각자의 기록·사고지도·평가는 서로 보이지 않습니다.
- Gemini 무료 등급의 하루 한도를 다 쓰면 `GEMINI_MODELS`의 다음 모델로 넘어갑니다 (기본 `gemini-3.8-flash,gemini-3.5-flash,gemini-3.5-flash-lite`).

</details>

<details>
<summary><b>API</b></summary>

<br>

| 메서드 | 경로 | |
|---|---|---|
| POST | `/api/sessions` `{text}` | 새 생각 → 연결 4개 |
| POST | `/api/sessions/{id}/more` | 이번 세션에서 나온 것과 겹치지 않는 연결 4개 |
| POST | `/api/sessions/{id}/choose` `{index}` | 고른 연결의 설명과 질문 |
| POST | `/api/sessions/{id}/save` `{answer, free}` | Thought Trail 저장 |
| GET / DELETE | `/api/trails`, `/api/trails/{id}` | 저장된 기록 |
| GET | `/api/map` | 사고지도 (노드, 엣지) |
| PUT | `/api/sessions/{id}/feedback` `{kind, index, verdict}` | 카드·질문 평가 (verdict가 null이면 취소) |
| GET | `/api/feedback`, `/api/feedback/summary` | 평가 기록, 프롬프트 버전·모델·유형별 집계 (헤더 `X-Admin-Token` 필요) |

</details>

<details>
<summary><b>파일 구조</b></summary>

<br>

```text
crossroads/
  prompts.py   연결·질문 원칙(PRINCIPLES)과 에이전트 시스템 프롬프트
  tools.py     에이전트 도구 정의와 입력 검증
  agent.py     에이전트 루프 (공급자와 무관)
  llm.py       모델 공급자 층: Claude, Gemini
  db.py        SQLite: 세션, Concept, Connection, Thought Trail
  api.py       FastAPI 서버
  cli.py       터미널에서 한 바퀴 돌려보기
static/index.html   서버용 웹 UI
artifact.html       claude.ai 아티팩트 버전 (품질 검증용)
scripts/sync_artifact_prompt.py   PRINCIPLES를 아티팩트에 반영
docs/index.html     이 README의 웹 페이지 버전
docs/assets/        README 이미지
docs/eval/          평가 기록
task.md             할 일, 결정, 프롬프트 수정 기록
tests/              테스트 (Claude API 대신 각본대로 답하는 가짜 클라이언트 사용)
```

</details>

<br>

<a name="next"></a>

## 다음 길 — 생각이 쌓이면, 생각끼리 만난다

| 단계 | | |
|---|---|---|
| **Phase  2** | 개인 사고 네트워크 | "예전에 '욕망'과 '미니멀리즘'을 탐색했어요. 이번 '성공'과 이어볼까요?" |
| **Phase  3** | 생각 다시 만나기 | 오래전에 남긴 생각을 다시 꺼내 보여줍니다. |
| **Phase  4** | 생각 사이의 교차로 | 석 달 전의 '욕망'과 한 달 전의 '완벽주의' 사이에서 '충족되지 않는 기준'이라는 공통점을 찾아줍니다. |
| **Phase  5** | 지식 기반 확장 | 필요가 확인되면 신뢰할 수 있는 외부 자료를 연결합니다. |

<br>

---

<p align="center">
  <b>좋은 답보다 좋은 연결을.<br>좋은 연결보다, 당신이 새로 갖게 될 생각 하나를.</b>
  <br><br>
  <a href="https://crossroads-of-thought.onrender.com">직접 걸어보기</a> · <a href="https://bomigrace-byte.github.io/crossroads-of-thought/">프로젝트 소개 페이지</a> · <a href="#top">맨 위로</a>
  <br><br>
  <sub>생각의 교차로 · Crossroads of Thought · Claude와 함께 설계하고 만들었습니다.</sub>
</p>
