"""SQLite + sqlite-vec setup and connection helpers.

A single SQLite file (``data/rag.db``) backs the whole project. The
``embeddings`` virtual table requires the sqlite-vec extension, which is
loaded per-connection. Phase 1 (upload/extract/chunk) works even if the
embedding dependencies are not installed yet, so sqlite-vec loading is
best-effort and the embeddings table is created only when available.
"""

import sqlite3
from pathlib import Path

# data/rag.db at the project root (backend/ -> project root is parent.parent).
DB_PATH = Path(__file__).resolve().parents[2] / "data" / "rag.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    filename    TEXT NOT NULL,
    uploaded_at TEXT DEFAULT (datetime('now')),
    page_count  INTEGER,
    strategy    TEXT,
    chunk_size  INTEGER,
    overlap     INTEGER
);

CREATE TABLE IF NOT EXISTS chunks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id      INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    text        TEXT NOT NULL,
    metadata    TEXT
);

CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON chunks(doc_id);
"""

EMBEDDINGS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS embeddings USING vec0(
    chunk_id INTEGER PRIMARY KEY,
    embedding FLOAT[768]
);
"""


def _load_sqlite_vec(conn: sqlite3.Connection) -> bool:
    """Load the sqlite-vec extension into a connection.

    Returns True if loaded, False if the package is unavailable. Kept
    best-effort so Phase 1 does not hard-depend on the embedding stack.
    """
    try:
        import sqlite_vec
    except ImportError:
        return False
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    return True


def get_connection() -> sqlite3.Connection:
    """Open a connection with foreign keys on and sqlite-vec loaded."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    _load_sqlite_vec(conn)
    return conn


def init_db() -> None:
    """Create tables if they do not exist. Called once at app startup."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(SCHEMA)
        if _load_sqlite_vec(conn):
            conn.executescript(EMBEDDINGS_SCHEMA)
        conn.commit()
    finally:
        conn.close()
