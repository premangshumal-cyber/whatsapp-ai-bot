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
    if os.environ.get("RILL_DATA_DIR"):
        return Path(os.environ["RILL_DATA_DIR"])
    pointer = location_file()
    if pointer.is_file():
        folder = Path(json.loads(pointer.read_text(encoding="utf-8")))
        if not folder.is_absolute() or not (folder / "workspace.sqlite3").is_file():
            raise ValueError("The selected Rill data drive is unavailable. Reconnect it and reopen Rill.")
        return folder
    return base / "RillAI" / "Data"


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
            columns={r["name"] for r in db.execute("PRAGMA table_info(messages)")}
            if "warnings" not in columns:
                db.execute("ALTER TABLE messages ADD COLUMN warnings TEXT NOT NULL DEFAULT '[]'")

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
        return [dict(dict(r), sources=json.loads(r["sources"]),warnings=json.loads(r["warnings"])) for r in rows]

    def add(self, ident, role, content, thinking="", sources=(), state="complete", warnings=()):
        with self.db() as db:
            db.execute("INSERT INTO messages(chat,role,content,thinking,sources,state,warnings) VALUES(?,?,?,?,?,?,?)",
                       (ident, role, content, thinking, json.dumps(sources), state,json.dumps(warnings)))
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


def location_file():
    base=Path(os.environ.get("LOCALAPPDATA",Path.home()/".local"/"share"))
    return base/"RillAI"/"location.json"


def select_location(store,raw):
    if os.environ.get("RILL_DATA_DIR"):
        raise ValueError("The RILL_DATA_DIR environment setting controls this workspace location.")
    folder=Path(raw).expanduser()
    if not folder.is_absolute() or str(folder).startswith("\\\\"):
        raise ValueError("Choose an absolute local folder, such as D:\\RillData.")
    if folder.resolve()==store.root.resolve():
        store.set("next_location",None)
        return
    if (folder/"workspace.sqlite3").exists():
        raise ValueError("That folder already contains a Rill workspace. Pick a new folder.")
    folder.mkdir(parents=True,exist_ok=True)
    import tempfile
    with tempfile.TemporaryFile(dir=folder):pass
    store.set("next_location",str(folder.resolve()))


def migrate_on_close(store):
    target=store.get("next_location")
    if not target:return
    folder=Path(target)
    dest=folder/"workspace.sqlite3"
    # Exclusive creation avoids replacing a workspace created since selection.
    with dest.open("xb"):pass
    try:
        with store.db() as source:
            out=sqlite3.connect(dest)
            try:
                source.backup(out)
                if out.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                    raise ValueError("Workspace copy failed its integrity check.")
                out.execute("DELETE FROM settings WHERE k='next_location'")
                out.commit()
            finally:out.close()
        pointer=location_file()
        pointer.parent.mkdir(parents=True,exist_ok=True)
        tmp=pointer.with_suffix(".tmp")
        tmp.write_text(json.dumps(str(folder)),encoding="utf-8")
        tmp.replace(pointer)
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    store.set("next_location",None)



def restore_export(store,raw):
    if len(raw)>25*1024*1024:raise ValueError("Backup exceeds 25 MB.")
    data=json.loads(raw)
    if not isinstance(data,dict) or not all(isinstance(data.get(k),list) for k in ("chats","documents")):
        raise ValueError("Select a Rill desktop data export.")
    def string(value,limit):
        if not isinstance(value,str) or len(value)>limit:raise ValueError("Invalid or oversized backup record.")
        return value
    with store.db() as db:
        for chat in data["chats"]:
            ident=uuid.uuid4().hex
            db.execute("INSERT INTO chats VALUES(?,?,?,?,?)",(ident,"desktop",string(chat["title"],100),int(bool(chat.get("pin"))),time.time()))
            if not isinstance(chat["messages"],list):raise ValueError("Invalid messages.")
            for m in chat["messages"]:
                if m["role"] not in ("user","assistant"):raise ValueError("Invalid message role.")
                sources=m.get("sources",[])
                if not isinstance(sources,list) or any(not isinstance(r,dict) or any(not isinstance(r.get(k),str) for k in ("title","text","id")) for r in sources):
                    raise ValueError("Invalid evidence records.")
                warnings=m.get("warnings",[])
                if not isinstance(warnings,list) or any(not isinstance(x,str) for x in warnings):raise ValueError("Invalid message warnings.")
                db.execute("INSERT INTO messages(chat,role,content,thinking,sources,state,warnings) VALUES(?,?,?,?,?,?,?)",
                           (ident,m["role"],string(m["content"],200000),string(m.get("thinking",""),200000),json.dumps(sources),
                            "partial" if m.get("state")=="partial" else "complete",json.dumps(warnings)))
        for doc in data["documents"]:
            ident=uuid.uuid4().hex
            pages,size=int(doc["pages"]),int(doc["size"])
            if not (0<pages<=10000 and 0<=size<=25*1024*1024):raise ValueError("Invalid document dimensions.")
            db.execute("INSERT INTO docs VALUES(?,?,?,?,?)",(ident,string(doc["name"],180),string(doc["collection"],80),pages,size))
            for i,chunk in enumerate(doc["chunks"]):
                n=int(chunk["page"])
                if not 1<=n<=10000:raise ValueError("Invalid document page.")
                db.execute("INSERT INTO chunks VALUES(?,?,?,?)",(ident,n,i,string(chunk["text"],1200)))
    return {"chats":len(data["chats"]),"documents":len(data["documents"])}

