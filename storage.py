"""SQLite storage. Every connection has a short lifetime and enforces foreign keys."""
from contextlib import contextmanager
from pathlib import Path
import json
import os
import sqlite3
import time
import uuid


def home():
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    return Path(os.environ.get("RILL_DATA_DIR", base / "RillAI" / "Data"))


class Store:
    def __init__(self, root=None):
        self.root = Path(root or home())
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = self.root / "workspace.sqlite3"
        with self.db() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY,scope TEXT NOT NULL,title TEXT NOT NULL,pin INTEGER DEFAULT 0,updated REAL);
                CREATE INDEX IF NOT EXISTS chats_scope ON chats(scope);
                CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,chat TEXT REFERENCES chats(id) ON DELETE CASCADE,role TEXT,content TEXT,thinking TEXT,sources TEXT,state TEXT);
                CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY,name TEXT,collection TEXT, pages INTEGER, size INTEGER);
                CREATE TABLE IF NOT EXISTS chunks(doc TEXT REFERENCES docs(id) ON DELETE CASCADE,page INTEGER,position INTEGER,text TEXT);
                CREATE INDEX IF NOT EXISTS chunks_doc ON chunks(doc);
                CREATE TABLE IF NOT EXISTS seen(account TEXT,id TEXT,created REAL,PRIMARY KEY(account,id));
            """)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=8)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    def get(self, key, default=None):
        with self.db() as db:
            row = db.execute("SELECT v FROM settings WHERE k=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.db() as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, json.dumps(value)))

    def chat(self, scope, title="New conversation"):
        ident = uuid.uuid4().hex
        with self.db() as db:
            db.execute("INSERT INTO chats VALUES(?,?,?,0,?)", (ident, scope, title[:100], time.time()))
        return ident

    def chats(self, scope="desktop", search=""):
        with self.db() as db:
            return [dict(r) for r in db.execute("""
                SELECT id,title,pin,updated FROM chats c WHERE scope=? AND
                (instr(lower(title),lower(?)) OR EXISTS(SELECT 1 FROM messages WHERE chat=c.id AND instr(lower(content),lower(?))))
                ORDER BY pin DESC,updated DESC""", (scope, search, search))]

    def owns(self, ident, scope):
        with self.db() as db:
            return bool(db.execute("SELECT 1 FROM chats WHERE id=? AND scope=?", (ident, scope)).fetchone())

    def messages(self, ident, tail=None):
        with self.db() as db:
            sql = "SELECT * FROM messages WHERE chat=? ORDER BY id"
            if tail:
                rows = list(reversed(db.execute(sql+" DESC LIMIT ?", (ident, tail)).fetchall()))
            else:
                rows = db.execute(sql, (ident,)).fetchall()
        return [dict(dict(r), sources=json.loads(r["sources"])) for r in rows]

    def add(self, ident, role, content, thinking="", sources=(), state="complete"):
        with self.db() as db:
            db.execute("INSERT INTO messages(chat,role,content,thinking,sources,state) VALUES(?,?,?,?,?,?)",
                       (ident, role, content, thinking, json.dumps(sources), state))
            db.execute("UPDATE chats SET updated=? WHERE id=?", (time.time(), ident))
            if role == "user":
                db.execute("UPDATE chats SET title=? WHERE id=? AND title='New conversation'", (content[:66], ident))

    def edit(self, ident, **fields):
        with self.db() as db:
            for k, value in fields.items():
                if k not in {"pin","title"}:
                    raise ValueError("Invalid conversation field")
                db.execute(f"UPDATE chats SET {k}=? WHERE id=? AND scope='desktop'", (value, ident))

    def delete(self, ident):
        with self.db() as db:
            db.execute("DELETE FROM chats WHERE id=?", (ident,))

    def index(self, name, collection, pages, size):
        ident = uuid.uuid4().hex
        rows = [(ident, n, i, s[max(0,i-100):i+800]) for n,t in pages
                for s in [" ".join(t.split())] for i in range(0,len(s),800)]
        with self.db() as db:
            db.execute("INSERT INTO docs VALUES(?,?,?,?,?)", (ident,name,collection,len(pages),size))
            db.executemany("INSERT INTO chunks VALUES(?,?,?,?)", rows)
        return ident

    def documents(self):
        with self.db() as db:
            return [dict(r) for r in db.execute("SELECT * FROM docs ORDER BY rowid DESC")]

    def claim(self, account, message_id):
        with self.db() as db:
            db.execute("DELETE FROM seen WHERE created < ?", (time.time()-30*86400,))
            return db.execute("INSERT OR IGNORE INTO seen VALUES(?,?,?)", (account,message_id,time.time())).rowcount == 1
