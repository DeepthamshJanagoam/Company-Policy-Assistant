"""SQLite storage for document records and conversation history."""
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    file_size INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    error TEXT,
    page_count INTEGER NOT NULL DEFAULT 0,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    owner_id TEXT NOT NULL DEFAULT 'legacy',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    category TEXT,
    sources_json TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)
            cols = [r["name"] for r in c.execute("PRAGMA table_info(conversations)")]
            if "owner_id" not in cols:  # migrate databases created before conversations had owners
                c.execute("ALTER TABLE conversations ADD COLUMN owner_id TEXT NOT NULL DEFAULT 'legacy'")
            c.execute("CREATE INDEX IF NOT EXISTS idx_conv_owner ON conversations(owner_id, updated_at)")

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

    # ---- documents -------------------------------------------------
    def create_document(self, filename, stored_name, file_hash, file_size) -> dict:
        doc_id = uuid.uuid4().hex
        ts = now()
        with self._conn() as c:
            c.execute(
                "INSERT INTO documents (id, filename, stored_name, file_hash, file_size, status, created_at, updated_at)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (doc_id, filename, stored_name, file_hash, file_size, "processing", ts, ts),
            )
        return self.get_document(doc_id)

    def update_document(self, doc_id: str, **fields) -> None:
        if not fields:
            return
        fields["updated_at"] = now()
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self._conn() as c:
            c.execute(f"UPDATE documents SET {cols} WHERE id = ?", (*fields.values(), doc_id))

    def get_document(self, doc_id: str) -> dict | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return dict(row) if row else None

    def list_documents(self) -> list[dict]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM documents ORDER BY filename COLLATE NOCASE").fetchall()
        return [dict(r) for r in rows]

    def find_active_by_hash(self, file_hash: str) -> dict | None:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM documents WHERE file_hash = ? AND status IN ('indexed','processing')", (file_hash,)
            ).fetchone()
        return dict(row) if row else None

    def find_by_filename(self, filename: str) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM documents WHERE lower(filename) = lower(?)", (filename,)
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_document(self, doc_id: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM documents WHERE id = ?", (doc_id,))

    # ---- conversations (every query is scoped to an owner) ----------
    def create_conversation(self, title: str, owner_id: str) -> dict:
        cid = uuid.uuid4().hex
        ts = now()
        with self._conn() as c:
            c.execute(
                "INSERT INTO conversations (id, title, owner_id, created_at, updated_at) VALUES (?,?,?,?,?)",
                (cid, title[:80] or "New chat", owner_id, ts, ts),
            )
        return self.get_conversation(cid, owner_id)

    def get_conversation(self, cid: str, owner_id: str) -> dict | None:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM conversations WHERE id = ? AND owner_id = ?", (cid, owner_id)
            ).fetchone()
        return dict(row) if row else None

    def list_conversations(self, owner_id: str) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM conversations WHERE owner_id = ? ORDER BY updated_at DESC, rowid DESC", (owner_id,)
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_conversation(self, cid: str, owner_id: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM conversations WHERE id = ? AND owner_id = ?", (cid, owner_id))

    def delete_all_conversations(self, owner_id: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM conversations WHERE owner_id = ?", (owner_id,))

    def clear_messages(self, cid: str, owner_id: str) -> None:
        with self._conn() as c:
            c.execute(
                "DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE id = ? AND owner_id = ?)",
                (cid, owner_id),
            )
            c.execute("UPDATE conversations SET updated_at = ? WHERE id = ? AND owner_id = ?", (now(), cid, owner_id))

    def add_message(self, cid: str, role: str, content: str, category: str | None = None, sources=None) -> int:
        ts = now()
        with self._conn() as c:
            cur = c.execute(
                "INSERT INTO messages (conversation_id, role, content, category, sources_json, created_at)"
                " VALUES (?,?,?,?,?,?)",
                (cid, role, content, category, json.dumps(sources or []), ts),
            )
            c.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (ts, cid))
            return cur.lastrowid

    def get_messages(self, cid: str, limit: int | None = None) -> list[dict]:
        with self._conn() as c:
            if limit:
                rows = c.execute(
                    "SELECT * FROM (SELECT * FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT ?)"
                    " ORDER BY id ASC",
                    (cid, limit),
                ).fetchall()
            else:
                rows = c.execute(
                    "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id ASC", (cid,)
                ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["sources"] = json.loads(d.pop("sources_json") or "[]")
            out.append(d)
        return out
