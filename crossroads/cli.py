"""터미널에서 Core Loop 한 바퀴를 돌려보는 도구.

실행:  python -m crossroads.cli            (생각을 물어본다)
       python -m crossroads.cli 욕망        (바로 시작)
"""

from __future__ import annotations

import os
import sys

from .agent import AgentError, CrossroadsAgent
from .db import Store

TYPE_NAMES = {"direct": "직접 연결", "cross_domain": "다른 분야", "contrast": "대비·긴장", "unexpected": "예상 밖"}


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except EOFError:
        sys.exit(0)


def main() -> None:
    store = Store(os.environ.get("CROSSROADS_DB", "crossroads.db"))
    agent = CrossroadsAgent(store)
    text = " ".join(sys.argv[1:]) or ask("지금 떠오르는 생각을 입력해보세요 > ")
    try:
        print("\n네 갈래 길을 찾는 중…")
        res = agent.start(text)
        while True:
            print(f"\n[{res['anchor']}]에서 갈 수 있는 길\n")
            for i, c in enumerate(res["connections"], 1):
                print(f"  {i}. {res['anchor']} × {c['concept']}  ({TYPE_NAMES.get(c['type'], c['type'])} · {c['relation']})")
                print(f"     {c['hook']}")
                print(f"     {c['line']}\n")
            pick = ask("탐색할 연결 번호 (r: 다른 연결) > ")
            if pick.lower() == "r":
                res = agent.more(res["session_id"])
                continue
            if pick.isdigit() and 1 <= int(pick) <= 4:
                break
        sid = res["session_id"]
        print("\n이 길을 따라가 보는 중…")
        x = agent.choose(sid, int(pick) - 1)
        print(f"\n{x['explanation']}")
        if x["fact_note"]:
            print(f"({x['fact_note']})")
        print(f"\n생각해볼 질문: {x['question']}\n")
        for i, o in enumerate(x["options"], 1):
            print(f"  {i}. {o}")
        n = ask("\n나의 선택 번호 (건너뛰려면 Enter) > ")
        answer = x["options"][int(n) - 1] if n.isdigit() and 1 <= int(n) <= len(x["options"]) else ""
        free = ask("내 생각 더하기 (건너뛰려면 Enter) > ")
        t = agent.save(sid, answer, free)
        print(f"\n저장했어요: {t['anchor']} × {t['chosen']['concept']}  ({store.path})")
    except AgentError as e:
        print(f"\n{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
