"""crossroads/prompts.py의 PRINCIPLES를 artifact.html에 그대로 넣는다.

아티팩트에서 품질을 검증한 프롬프트가 Python 에이전트와 같은 원칙이도록 하기 위한 것.
실행:  python scripts/sync_artifact_prompt.py
PROMPT_VERSION은 원칙 텍스트의 해시라서, 평가 기록이 어느 프롬프트로 나온 결과인지 구분할 수 있다.
"""

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from crossroads.prompts import PRINCIPLES  # noqa: E402

page = ROOT / "artifact.html"
version = hashlib.sha1(PRINCIPLES.encode()).hexdigest()[:8]
js = json.dumps(PRINCIPLES, ensure_ascii=False).replace("<", "\\u003c")
block = f'/*PRINCIPLES:BEGIN*/const PRINCIPLES={js};const PROMPT_VERSION="{version}";/*PRINCIPLES:END*/'
text = page.read_text()
new, n = re.subn(r"/\*PRINCIPLES:BEGIN\*/.*?/\*PRINCIPLES:END\*/", lambda _: block, text, flags=re.S)
if n != 1:
    sys.exit("artifact.html에서 PRINCIPLES 표시를 찾지 못했어요.")
page.write_text(new)
print(f"artifact.html 갱신: PROMPT_VERSION={version}" + ("" if new != text else " (변경 없음)"))
