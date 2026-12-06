"""Native desktop lifecycle, local model discovery and optional, isolated speech."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser

from engine import Engine, configuration, settings, resources, ollama, PROFILES
from local_model import MODEL, import_model
import research
from storage import Store, select_location
from whatsapp import Manager
import optional_tools

ROOT=Path(__file__).resolve().parent
HIDDEN=getattr(subprocess,"CREATE_NO_WINDOW",0)


def executable(name):
    candidate=shutil.which(name)
    if candidate:return candidate
    if name=="ollama" and os.name=="nt":
        candidate=Path(os.environ.get("LOCALAPPDATA",""))/"Programs"/"Ollama"/"ollama.exe"
        if candidate.is_file():return str(candidate)
    return None


class Desktop:
    def __init__(self,root=None,port=11434):
        self.store=Store(root)
        self.engine=Engine(self.store,port)
        self.port=port
        self.token=secrets.token_urlsafe(32)
        self.wa=Manager(self.store,self.engine,self.transcribe)
        self.child=None
        self.life=threading.RLock()
        self.speech_lock=threading.Lock()
        self.speech_setup_lock=threading.Lock()
        self.closed=False
        if port==11434:self.engine.recover=self.ensure_model

    def ensure_model(self):
        with self.life:
            if self.closed:return
            try: ollama("/api/tags",timeout=2,port=self.port);return
            except (OSError,ValueError):pass
            tool=executable("ollama")
            if tool and (self.child is None or self.child.poll() is not None):
                env=dict(os.environ,OLLAMA_HOST="127.0.0.1:11434",OLLAMA_NUM_PARALLEL="1",OLLAMA_MAX_LOADED_MODELS="1")
                self.child=subprocess.Popen([tool,"serve"],env=env,creationflags=HIDDEN,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

    def status(self,details=False):
        out=dict(ollama=False,ready=False,wa=self.wa.state,online=settings(self.store)["online"],model=MODEL)
        try:
            models=ollama("/api/tags",timeout=2,port=self.port).get("models",[])
            out.update(ollama=True,ready=any(MODEL in (m.get("name"),m.get("model")) for m in models))
            if details and out["ready"]:
                info=ollama("/api/show",{"model":MODEL},port=self.port)
                template=info.get("template","")
                out["template"]="DeepSeek conversation markers detected" if all(x in template for x in (".Messages","<｜User｜>","<｜Assistant｜>")) else "Template differs from the reference R1 7B markers. Verify multi-turn output before relying on this import."
                out["quantization"]=info.get("details",{}).get("quantization_level")
                loaded=next((m for m in ollama("/api/ps",port=self.port).get("models",[]) if MODEL in (m.get("name"),m.get("model"))),{})
                out.update(model_bytes=loaded.get("size"),vram=loaded.get("size_vram"),loaded_context=loaded.get("context_length"))
        except (OSError,ValueError):pass
        if details:
            with self.engine.lock:
                out.update(resources(self.store.root),last=self.engine.last,queued=len(self.engine.queue),active=int(self.engine.active is not None),
                           profile=settings(self.store)["profile"],storage=str(self.store.root),database_bytes=self.store.path.stat().st_size)
        return out

    def transcribe(self,raw):
        prefs=settings(self.store)
        if not 0<len(raw)<=research.MAX_BYTES:raise ValueError("Audio limit is 25 MB.")
        model=Path(prefs["speech_path"])
        if not prefs["speech_path"] or not (model/"model.bin").is_file():
            raise ValueError("Choose an installed Faster Whisper model folder in Settings. Windows dictation is also available in Voice.")
        interpreter=prefs["speech_python"] or (sys.executable if not getattr(sys,"frozen",False) else executable("python"))
        if not interpreter or not Path(interpreter).is_file():raise ValueError("Select your existing Faster Whisper Python executable in Settings.")
        with self.speech_lock, self.engine.device, tempfile.TemporaryDirectory(prefix="rill-voice-") as tmp:
            try:
                loaded=ollama("/api/ps",port=self.port).get("models",[])
                if any(MODEL in (m.get("name"),m.get("model")) for m in loaded):
                    ollama("/api/generate",{"model":MODEL,"keep_alive":0,"stream":False},port=self.port,timeout=20)
            except (OSError,ValueError):pass
            path=Path(tmp)/"recording"
            path.write_bytes(raw)
            proc=subprocess.run([interpreter,"-I",str(ROOT/"speech_worker.py"),str(path),str(model),prefs["voice_language"]],
                                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=HIDDEN,timeout=180)
        if proc.returncode:raise ValueError("Transcription failed. Check the Python environment and local speech model.")
        return proc.stdout.decode("utf-8").strip()[:18000]

    def dispatch(self,op,d):
        s,e,w=self.store,self.engine,self.wa
        ident=d.get("id","")
        if op=="init":return dict(settings=settings(s),chats=s.chats(),docs=s.documents(),profiles=PROFILES)
        if op=="status":return self.status(d.get("details") is True)
        if op=="storage/location":
            select_location(s,d["path"])
            return {"path":s.get("next_location") or str(s.root)}
        if op=="settings":
            values=configuration(d)
            if not values["online"]:w.disconnect()
            s.set("settings",values)
            return values
        if op=="speech/setup":
            if not settings(s)["online"] or d.get("consent") is not True:
                raise ValueError("Enable internet access and approve the speech pack download.")
            if not self.speech_setup_lock.acquire(blocking=False):raise ValueError("Speech setup is already running.")
            try:
                py,folder=optional_tools.install_speech(s.root)
                values=settings(s)
                values.update(speech_python=py,speech_path=folder)
                s.set("settings",values)
                return values
            finally:self.speech_setup_lock.release()
        if op=="model/start":self.ensure_model();return self.status()
        if op=="model/import":
            if self.status()["ready"]:return {"message":"Model already registered. Existing model reused."}
            tool=executable("ollama")
            if not tool:raise ValueError("Ollama was not found. Select the existing installation or install it from ollama.com.")
            import_model(tool,d.get("path",""))
            return self.status(True)
        if op=="model/unload":
            with e.lock:
                if e.active or e.queue:raise ValueError("Wait for active requests or cancel them first.")
                ollama("/api/generate",{"model":MODEL,"keep_alive":0,"stream":False},port=self.port,timeout=30)
            return {}
        if op=="chat/new":return {"id":s.chat("desktop")}
        if op=="chat/list":return s.chats(search=str(d.get("search",""))[:200])
        if op in ("chat/get","chat/edit","chat/delete","chat/rewind"):
            if not s.owns(ident,"desktop"):raise ValueError("Unknown conversation.")
            if op=="chat/get":return s.messages(ident)
            with e.lock:
                if any(j.chat==ident and not j.done.is_set() for j in e.jobs.values()):
                    raise ValueError("Stop the current generation first.")
                if op=="chat/delete":s.delete(ident)
                elif op=="chat/edit":
                    if "title" in d:s.edit(ident,title=str(d["title"]).strip()[:100] or "New conversation")
                    if "pin" in d:s.edit(ident,pin=int(bool(d["pin"])))
                else:
                    with s.db() as db:
                        row=db.execute("SELECT id FROM messages WHERE id=? AND chat=? AND role='user'",(d["message"],ident)).fetchone()
                        if not row:raise ValueError("Unknown user message.")
                        db.execute("DELETE FROM messages WHERE chat=? AND id>=?",(ident,row[0]))
            return {}
        if op=="ask":
            q=d.get("queries",[])
            if not isinstance(q,list) or len(q)>3 or any(not isinstance(t,str) or not 0<len(t)<=350 for t in q):
                raise ValueError("Use up to three public queries of 350 characters each.")
            return {"id":e.submit("desktop",ident,d["text"],d.get("mode","chat"),docs=d.get("docs",[]),queries=q,
                                  page=d.get("page"),year=d.get("year"),domain=str(d.get("domain",""))[:120]).id}
        if op=="job":
            with e.lock:j=e.jobs.get(ident)
            if not j or j.scope!="desktop":raise ValueError("Unknown request.")
            return j.snapshot()
        if op=="stop":e.cancel(scope="desktop",ident=ident);return {}
        if op=="cancel-all":w.pause();e.cancel();return {}
        if op=="docs":return s.documents()
        if op=="doc/note":
            text=str(d["text"])
            if not text.strip() or len(text)>200000:raise ValueError("Enter a note of up to 200,000 characters.")
            return {"id":s.index(str(d["name"])[:100] or "Note",str(d.get("collection","Notes"))[:80],[(1,text)],len(text.encode()))}
        if op=="doc/delete":
            with s.db() as db:db.execute("DELETE FROM docs WHERE id=?",(ident,))
            return {}
        if op=="doc/list-chunks":
            with s.db() as db:return [dict(r) for r in db.execute("SELECT page,text FROM chunks WHERE doc=? ORDER BY rowid",(ident,))]
        if op=="wa/status":return w.snapshot()
        if op=="wa/connect":w.connect(d.get("key",""),d.get("practice") is True)
        elif op=="wa/config":w.configure(d)
        elif op=="wa/enable":w.enable()
        elif op=="wa/pause":w.pause()
        elif op=="wa/disconnect":w.disconnect()
        elif op=="wa/logout":w.disconnect(True)
        elif op=="wa/review":w.review(ident,d.get("approve") is True)
        elif op=="wa/practice":
            if w.account!="practice":raise ValueError("Select local practice first.")
            w.receive(dict(id=secrets.token_hex(12),type="text",timestamp=time.time(),text={"body":d["text"]},**{"from":d["peer"]}),None)
        elif op=="wa/history":
            if not w.account or not isinstance(d.get("peer"),str):raise ValueError("Select an active sender.")
            return [m for c in s.chats("wa:"+w.account+":"+d["peer"]) for m in s.messages(c["id"])]
        elif op=="privacy/export":
            return {"chats":[{**c,"messages":s.messages(c["id"])} for c in s.chats()],
                    "documents":[{**doc,"chunks":self.dispatch("doc/list-chunks",doc)} for doc in s.documents()]}
        elif op=="privacy/clear":
            with e.lock:
                if e.active or e.queue:raise ValueError("Stop running jobs before clearing history.")
                with s.db() as db:db.execute("DELETE FROM chats WHERE scope='desktop'")
            return {}
        elif op=="url":
            url=research.valid_url(d.get("url"))
            if not url:raise ValueError("Invalid source URL.")
            webbrowser.open(url)
            return {}
        else:raise ValueError("Unknown action.")
        return w.snapshot()

    def close(self):
        with self.life:
            self.closed=True
            self.wa.disconnect()
            self.engine.close()
            if self.child and self.child.poll() is None:
                self.child.terminate()
                try:self.child.wait(timeout=3)
                except subprocess.TimeoutExpired:self.child.kill()
