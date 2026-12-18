import sqlite3
from pathlib import Path
from contextlib import contextmanager
from .settings import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 company_name TEXT NOT NULL,
 contact_person TEXT,
 email TEXT,
 industry TEXT,
 company_size TEXT,
 deal_value REAL DEFAULT 0,
 deal_stage TEXT,
 priority TEXT,
 rep TEXT,
 last_interaction TEXT,
 next_followup TEXT,
 preferences TEXT,
 known_objections TEXT,
 competitors TEXT,
 notes TEXT,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS interactions (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 customer_id INTEGER NOT NULL,
 summary TEXT NOT NULL,
 interaction_type TEXT,
 sentiment TEXT,
 occurred_at TEXT DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(customer_id) REFERENCES customers(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS memories (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 customer_id INTEGER,
 text TEXT NOT NULL,
 category TEXT,
 source TEXT,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS retrieval_history (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 customer_id INTEGER,
 query TEXT,
 result_count INTEGER,
 source TEXT,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS followups (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 customer_id INTEGER,
 message TEXT,
 message_type TEXT,
 completed INTEGER DEFAULT 0,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS app_meta (
 key TEXT PRIMARY KEY,
 value TEXT NOT NULL
);
"""

def init_db(path=None):
    db_path = Path(path or settings.database_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as con:
        con.executescript(SCHEMA)
        con.execute("PRAGMA foreign_keys=ON")
    return str(db_path)

@contextmanager
def get_db(path=None):
    db_path = Path(path or settings.database_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
    finally:
        con.close()
