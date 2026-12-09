"""SQLite 저장소.

PRD 24장 구조를 따르되, 화면에 필요한 Thought Trail 전체는 trails.data(JSON)에 함께 둔다.
Concept과 Connection은 따로 저장해 사고지도와 이후 개인화(PRD 27장 확장성)에 쓴다.
세션 테이블은 에이전트 대화 기록(messages)을 append-only로 보관한다.

사용자 구분: 로그인 없이 브라우저마다 익명 ID(user_id)를 쓴다. 세션, Thought Trail, 평가, 사고지도,
'최근 개념' 목록은 모두 user_id로 나뉜다. Concept·Connection 표는 개념 이름과 AI가 쓴 연결 문장만 담아 공용이다.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY,
  input TEXT NOT NULL,
  messages TEXT NOT NULL DEFAULT '[]',
  state TEXT NOT NULL DEFAULT '{}',
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS concepts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS connections (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_concept_id INTEGER NOT NULL REFERENCES concepts(id),
  target_concept_id INTEGER NOT NULL REFERENCES concepts(id),
  connection_type TEXT NOT NULL,
  relation TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  UNIQUE(source_concept_id, target_concept_id)
);
CREATE TABLE IF NOT EXISTS trails (
  id TEXT PRIMARY KEY,
  session_id TEXT,
  original_input TEXT NOT NULL,
  anchor TEXT NOT NULL,
  concept TEXT NOT NULL,
  connection_id INTEGER REFERENCES connections(id),
  question TEXT NOT NULL,
  selected_answer TEXT NOT NULL DEFAULT '',
  free_text TEXT NOT NULL DEFAULT '',
  data TEXT NOT NULL,
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback (
  id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  verdict TEXT NOT NULL,
  prompt_version TEXT NOT NULL,
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  data TEXT NOT NULL,
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS trails_anchor ON trails(anchor);
CREATE INDEX IF NOT EXISTS trails_concept ON trails(concept);
"""


def now_ms() -> int:
    return int(time.time() * 1000)


class Store:
    def __init__(self, path: str | Path = "crossroads.db"):
        self.path = str(path)
        with self._conn() as c:
            c.executescript(SCHEMA)
            # 사용자 구분 이전에 만든 DB에 user_id 열을 더한다
            for table in ("sessions", "trails", "feedback"):
                cols = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
                if "user_id" not in cols:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN user_id TEXT NOT NULL DEFAULT ''")
            c.execute("CREATE INDEX IF NOT EXISTS trails_user ON trails(user_id, created_at)")
            c.execute("CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id, updated_at)")

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # ---------- sessions ----------
    def create_session(self, text: str, user_id: str = "") -> str:
        sid = "s_" + uuid.uuid4().hex[:12]
        t = now_ms()
        with self._conn() as c:
            c.execute("INSERT INTO sessions(id,input,created_at,updated_at,user_id) VALUES(?,?,?,?,?)",
                      (sid, text, t, t, user_id))
        return sid

    def load_session(self, sid: str) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not r:
            return None
        return {"id": r["id"], "input": r["input"], "user_id": r["user_id"],
                "messages": json.loads(r["messages"]), "state": json.loads(r["state"])}

    def save_session(self, sid: str, messages: list, state: dict) -> None:
        with self._conn() as c:
            c.execute(
                "UPDATE sessions SET messages=?, state=?, updated_at=? WHERE id=?",
                (json.dumps(messages, ensure_ascii=False), json.dumps(state, ensure_ascii=False), now_ms(), sid),
            )

    def recent_shown(self, user_id: str = "", sessions: int = 20) -> list[str]:
        """이 사용자의 최근 세션들에서 제안한 연결 개념 (저장하지 않은 탐색 포함), 최근 것부터."""
        with self._conn() as c:
            rows = c.execute("SELECT state FROM sessions WHERE user_id=? ORDER BY updated_at DESC LIMIT ?",
                             (user_id, sessions)).fetchall()
        out: list[str] = []
        for r in rows:
            for name in reversed(json.loads(r["state"]).get("shown", [])):
                if name not in out:
                    out.append(name)
        return out

    # ---------- trails ----------
    def _concept_id(self, c: sqlite3.Connection, name: str) -> int:
        c.execute("INSERT OR IGNORE INTO concepts(name) VALUES(?)", (name,))
        return c.execute("SELECT id FROM concepts WHERE name=?", (name,)).fetchone()["id"]

    def save_trail(self, trail: dict) -> dict:
        with self._conn() as c:
            a = self._concept_id(c, trail["anchor"])
            b = self._concept_id(c, trail["chosen"]["concept"])
            c.execute(
                """INSERT INTO connections(source_concept_id,target_concept_id,connection_type,relation,summary)
                   VALUES(?,?,?,?,?)
                   ON CONFLICT(source_concept_id,target_concept_id)
                   DO UPDATE SET connection_type=excluded.connection_type, relation=excluded.relation, summary=excluded.summary""",
                (a, b, trail["chosen"]["type"], trail["chosen"].get("relation", ""), trail["chosen"]["hook"]),
            )
            conn_id = c.execute(
                "SELECT id FROM connections WHERE source_concept_id=? AND target_concept_id=?", (a, b)
            ).fetchone()["id"]
            c.execute(
                """INSERT INTO trails(id,session_id,original_input,anchor,concept,connection_id,question,
                   selected_answer,free_text,data,created_at,user_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (trail["id"], trail.get("session_id"), trail["input"], trail["anchor"], trail["chosen"]["concept"],
                 conn_id, trail["question"], trail["answer"], trail["free"],
                 json.dumps(trail, ensure_ascii=False), trail["created_at"], trail.get("user_id", "")),
            )
        return trail

    def list_trails(self, user_id: str = "", limit: int = 500) -> list[dict]:
        with self._conn() as c:
            rows = c.execute("SELECT data FROM trails WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
                             (user_id, limit)).fetchall()
        return [json.loads(r["data"]) for r in rows]

    def get_trail(self, tid: str, user_id: str = "") -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT data FROM trails WHERE id=? AND user_id=?", (tid, user_id)).fetchone()
        return json.loads(r["data"]) if r else None

    def delete_trail(self, tid: str, user_id: str = "") -> bool:
        with self._conn() as c:
            n = c.execute("DELETE FROM trails WHERE id=? AND user_id=?", (tid, user_id)).rowcount
            # 어떤 Trail도 쓰지 않는 연결은 지도에서 지운다
            c.execute("DELETE FROM connections WHERE id NOT IN (SELECT connection_id FROM trails WHERE connection_id IS NOT NULL)")
        return n > 0

    def lookup(self, concept: str, user_id: str = "", limit: int = 12) -> dict:
        """이 사용자가 개념 하나와 이어 걸었던 지난 탐색 기록 (에이전트의 lookup_thought_map 도구용)."""
        concept = " ".join(concept.split())
        with self._conn() as c:
            rows = c.execute(
                """SELECT anchor, concept, question, selected_answer, free_text, data, created_at FROM trails
                   WHERE user_id=? AND (anchor=? OR concept=?) ORDER BY created_at DESC LIMIT ?""",
                (user_id, concept, concept, limit),
            ).fetchall()
        past = []
        for r in rows:
            d = json.loads(r["data"])
            past.append({
                "connected_to": r["concept"] if r["anchor"] == concept else r["anchor"],
                "type": d["chosen"]["type"],
                "question": r["question"],
                "my_choice": r["selected_answer"],
                "my_thought": r["free_text"],
            })
        return {"concept": concept, "explored_count": len(past), "past": past}

    # ---------- feedback (품질 평가) ----------
    def set_feedback(self, row: dict | None, fid: str) -> None:
        """평가 하나를 쓰거나(row) 지운다(None). 같은 카드를 다시 누르면 덮어쓴다."""
        with self._conn() as c:
            if row is None:
                c.execute("DELETE FROM feedback WHERE id=?", (fid,))
                return
            c.execute(
                """INSERT INTO feedback(id,session_id,kind,verdict,prompt_version,provider,model,data,created_at,user_id)
                   VALUES(?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET verdict=excluded.verdict, data=excluded.data, created_at=excluded.created_at""",
                (fid, row["session_id"], row["kind"], row["verdict"], row["prompt_version"], row["provider"],
                 row["model"], json.dumps(row, ensure_ascii=False), row["at"], row.get("user_id", "")),
            )

    def list_feedback(self, prompt_version: str | None = None) -> list[dict]:
        q, args = "SELECT data FROM feedback", ()
        if prompt_version:
            q, args = q + " WHERE prompt_version=?", (prompt_version,)
        with self._conn() as c:
            rows = c.execute(q + " ORDER BY created_at", args).fetchall()
        return [json.loads(r["data"]) for r in rows]

    def feedback_summary(self) -> list[dict]:
        """프롬프트 버전 × 모델 × 유형별 평가 수."""
        out: dict[tuple, dict] = {}
        for f in self.list_feedback():
            key = (f["prompt_version"], f["provider"], f["model"], f["kind"], f.get("type", ""))
            row = out.setdefault(key, {"prompt_version": key[0], "provider": key[1], "model": key[2],
                                       "kind": key[3], "type": key[4], "counts": {}})
            row["counts"][f["verdict"]] = row["counts"].get(f["verdict"], 0) + 1
        return list(out.values())

    def thought_map(self, user_id: str = "") -> dict:
        """이 사용자의 사고지도: 개념 노드와 연결 엣지. 노드 크기는 그 개념이 나온 Trail 수."""
        nodes: dict[str, int] = {}
        edges: dict[tuple, dict] = {}
        for t in sorted(self.list_trails(user_id), key=lambda t: t["created_at"]):
            a, b, ch = t["anchor"], t["chosen"]["concept"], t["chosen"]
            nodes[a] = nodes.get(a, 0) + 1
            nodes[b] = nodes.get(b, 0) + 1
            e = edges.setdefault((a, b), {"a": a, "b": b, "n": 0})
            e.update(type=ch["type"], relation=ch.get("relation", ""))  # 가장 최근 연결의 유형
            e["n"] += 1
        return {"nodes": [{"id": k, "trail_count": v} for k, v in nodes.items()], "edges": list(edges.values())}
