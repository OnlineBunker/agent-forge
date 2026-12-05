from __future__ import annotations
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3

DB_PATH = Path(os.getenv("DB_PATH", str(Path(__file__).resolve().parent / "agent_forge.db")))

_SCHEMA = """CREATE TABLE IF NOT EXISTS specs (
    id TEXT PRIMARY KEY,
    prompt TEXT NOT NULL,
    spec_json TEXT NOT NULL,
    created_at TEXT NOT NULL
)"""


def _connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path is not None else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(_SCHEMA)
    return conn


def init_db(db_path: Path | str | None = None) -> None:
    with closing(_connect(db_path)) as conn, conn:
        pass


def save_spec(sid: str, spec: dict, db_path: Path | str | None = None) -> None:
    created_at = datetime.now(timezone.utc).isoformat()
    with closing(_connect(db_path)) as conn, conn:
        conn.execute(
            "INSERT OR REPLACE INTO specs (id, prompt, spec_json, created_at) VALUES (?, ?, ?, ?)",
            (sid, spec.get("prompt", ""), json.dumps(spec), created_at),
        )


def get_spec(sid: str, db_path: Path | str | None = None) -> dict | None:
    with closing(_connect(db_path)) as conn:
        row = conn.execute("SELECT spec_json FROM specs WHERE id = ?", (sid,)).fetchone()
    return json.loads(row[0]) if row else None


def list_specs(limit: int = 20, db_path: Path | str | None = None) -> list[dict]:
    with closing(_connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT id, prompt, created_at FROM specs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [{"id": r[0], "prompt": r[1], "created_at": r[2]} for r in rows]
