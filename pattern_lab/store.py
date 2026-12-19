import os, sqlite3
from pathlib import Path
DB_PATH=os.getenv('PATTERN_LAB_DB','data/patterns.sqlite3')
def connect():
    path=Path(DB_PATH); path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,check_same_thread=False); db.row_factory=sqlite3.Row
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('CREATE TABLE IF NOT EXISTS inputs (id INTEGER PRIMARY KEY, received_at TEXT DEFAULT CURRENT_TIMESTAMP, source TEXT NOT NULL, text TEXT NOT NULL, result TEXT NOT NULL)')
    db.commit(); return db
