"""Opt-in WhatsApp personal Agent Platform transport, with a local-only dry run."""
from collections import deque
import base64
import hashlib
import hmac
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from engine import settings
import research

API="https://api.whatsapp.com/agent/v1"
USER=re.compile(r"user:[0-9]{1,30}\Z")
COMMANDS=("ai","think","summary","translate","search","research","pdf","voice","reset","off","on","help")
DEFAULT=dict(allowed=[],blocked=[],mode="commands",media=False,search=False,cooldown=10,commands=list(COMMANDS))
HELP="Use /ai, /think, /summary or /translate followed by text. /search and /research share the supplied query with public providers when enabled. Send a PDF or voice note when media is enabled. /reset clears this conversation. /off pauses it."


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


class Transport:
    def __init__(self,key):
        self.key=key
        self.opener=urllib.request.build_opener(NoRedirect)

    def read(self,url,data=None,cap=1_000_000,timeout=22):
        req=urllib.request.Request(url,data=None if data is None else json.dumps(data).encode(),
            headers={"Authorization":"Bearer "+self.key,"Content-Type":"application/json","Accept-Encoding":"identity"})
        with self.opener.open(req,timeout=timeout) as r:
            body=r.read(cap+1)
        if len(body)>cap: raise ValueError("WhatsApp response exceeded its limit.")
        return body

    def call(self,path,data=None):
        raw=self.read(API+path,data)
        return json.loads(raw) if raw else {}

    def updates(self,offset,timeout):
        params={"limit":10,"timeout":timeout}
        if offset is not None: params["offset"]=offset
        page=self.call("/updates?"+urllib.parse.urlencode(params))
        if page and (page.get("object")!="whatsapp_agent_platform" or type(page.get("next_offset"))!=int):
            raise ValueError("Unexpected Agent Platform response.")
        return page

    def send(self,peer,mid,body):
        reply=self.call("/messages",dict(messaging_product="whatsapp",to=peer,type="text",
            context={"message_id":mid},text={"body":body}))
        if not (reply.get("messages") or [{}])[0].get("id"):
            raise ValueError("WhatsApp did not confirm delivery acceptance.")

    def media(self,mid):
        if not isinstance(mid,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,125}",mid):
            raise ValueError("Invalid media ID.")
        meta=self.call("/media/"+mid)
        u=urllib.parse.urlsplit(meta.get("url",""))
        if (u.scheme,u.hostname)!=("https","lookaside.fbsbx.com") or u.port not in (443,None) or u.username or u.password:
            raise ValueError("Unexpected media host.")
        size=meta.get("file_size")
        if type(size)!=int or not 0<size<=research.MAX_BYTES: raise ValueError("Attachment exceeds 25 MB.")
        raw=self.read(u.geturl(),cap=size)
        if len(raw)!=size or not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),str(meta.get("sha256","")).lower()):
            raise ValueError("Attachment integrity check failed.")
        return raw,meta.get("mime_type","").split(";")[0].lower()


def messages(page):
    for entry in page.get("entry",[]):
        for change in entry.get("changes",[]):
            if change.get("field")=="messages":
                yield from change.get("value",{}).get("messages",[])


class Manager:
    def __init__(self,store,engine,transcribe):
        self.store,self.engine,self.transcribe=store,engine,transcribe
        self.lock=threading.RLock()
        self.epoch=0
        self.client=None
        self.account=""
        self.state="Disconnected"
        self.enabled=False
        self.pending={}
        self.known=set()
        self.logs=deque(maxlen=40)
        self.last={}
        self.sent=0
        self.replies=deque(maxlen=12)
        self.stop_event=threading.Event()
        self.configured_at=time.time()

    def cfg(self):
        return {**DEFAULT,**self.store.get("wa:"+self.account,{})}

    def configure(self,cfg):
        for name in ("allowed","blocked"):
            if not isinstance(cfg.get(name),list) or len(cfg[name])>100 or any(not isinstance(s,str) or not USER.fullmatch(s) for s in cfg[name]):
                raise ValueError("Enter exact user:123 style sender IDs, one per line.")
        if cfg.get("mode") not in ("disabled","commands","selected","approval","automatic"):
            raise ValueError("Choose a reply mode.")
        if type(cfg.get("cooldown"))!=int or not 5<=cfg["cooldown"]<=600:
            raise ValueError("Cooldown must be 5–600 seconds.")
        if any(type(cfg.get(k))!=bool for k in ("media","search")) or not isinstance(cfg.get("commands"),list) or set(cfg["commands"])-set(COMMANDS):
            raise ValueError("Invalid permission or command.")
        with self.lock:
            if not self.account: raise ValueError("Connect or start a local practice session first.")
            self.pause()
            self.store.set("wa:"+self.account,{k:cfg[k] for k in DEFAULT})
            self.logs.appendleft("Permissions saved. Enable replies when ready.")

    def pause(self):
        with self.lock:
            self.enabled=False
            self.epoch+=1
            self.pending.clear()
            with self.engine.lock:
                scopes={j.scope for j in self.engine.jobs.values() if j.scope.startswith("wa:") and not j.done.is_set()}
            for scope in scopes: self.engine.cancel(scope=scope)

    def disconnect(self,forget=False):
        with self.lock:
            self.pause()
            self.stop_event.set()
            if forget and self.account:
                self.store.set("cursor:"+self.account,None)
                self.store.set("wa:"+self.account,{})
            self.client=None
            self.account=""
            self.known.clear()
            self.logs.clear()
            self.last.clear()
            self.replies.clear()
            self.sent=0
            self.state="Disconnected"

    def connect(self,key="",practice=False):
        if not practice and (not settings(self.store)["online"] or not isinstance(key,str) or not 8<=len(key)<=2048 or not key.isascii() or any(c.isspace() for c in key)):
            raise ValueError("Enable online tools and enter the personal agent key from WhatsApp.")
        self.disconnect()
        client=None if practice else Transport(key)
        account="practice" if practice else hashlib.sha256(key.encode()).hexdigest()[:32]
        with self.lock:
            self.client,self.account=client,account
            self.configured_at=time.time()
            self.stop_event=threading.Event()
            self.state="Local practice" if practice else "Connecting"
            if client:
                threading.Thread(target=self.poll,args=(client,account,self.stop_event),daemon=True).start()

    def poll(self,client,account,stop):
        offset=self.store.get("cursor:"+account)
        delay=5
        while not stop.is_set():
            try:
                page=client.updates(offset,0 if self.state=="Connecting" else 12)
                with self.lock:
                    if stop.is_set():return
                    self.state="Connected"
                for m in messages(page):
                    if stop.is_set():return
                    self.receive(m,client)
                if page and not stop.is_set():
                    offset=page["next_offset"]
                    self.store.set("cursor:"+account,offset)
                delay=5
            except urllib.error.HTTPError as e:
                with self.lock:
                    if stop.is_set():return
                    self.state=f"WhatsApp returned HTTP {e.code}"
                    self.logs.appendleft(self.state)
                    if e.code in (400,401,403,409):
                        self.pause()
                        return
                delay=min(120,max(10,delay*2))
            except Exception:
                with self.lock:
                    if stop.is_set():return
                    self.state="Connection interrupted · retrying"
                delay=min(120,delay*2)
            stop.wait(delay)

    def snapshot(self):
        with self.lock:
            return dict(state=self.state,enabled=self.enabled,config=self.cfg(),known=sorted(self.known),
                        pending=[dict(id=i,peer=r[0],text=r[2]) for i,r in self.pending.items()],
                        logs=list(self.logs),sent=self.sent,account=self.account[:8],practice=self.account=="practice")

    def enable(self):
        with self.lock:
            cfg=self.cfg()
            if self.state not in ("Connected","Local practice") or cfg["mode"]=="disabled" or not set(cfg["allowed"])-set(cfg["blocked"]):
                raise ValueError("Connect and approve a sender before enabling replies.")
            self.configured_at=time.time()
            self.enabled=True

    def permitted(self,peer):
        cfg=self.cfg()
        return self.enabled and cfg["mode"]!="disabled" and peer in cfg["allowed"] and peer not in cfg["blocked"]

    def receive(self,message,client):
        peer=message.get("from","")
        mid=message.get("id")
        kind=message.get("type")
        if not isinstance(peer,str) or not USER.fullmatch(peer) or not isinstance(mid,str) or not 0<len(mid)<=256 or message.get("fromMe") or kind not in ("text","audio","document"):
            return
        with self.lock:
            if not self.account or self.client is not client: return
            if len(self.known)<100: self.known.add(peer)
            if not self.store.claim(self.account,mid) or not self.permitted(peer): return
            try: timestamp=float(message.get("timestamp",0))
            except (TypeError,ValueError):return
            if timestamp<int(self.configured_at) or time.time()-timestamp>3600: return
            cfg=self.cfg()
            content=message.get(kind,{})
            question=content.get("body","") if kind=="text" else content.get("caption","")
            if not isinstance(question,str) or len(question)>4000 or question.startswith("Rill AI · "):return
            command,sep,tail=question.strip().partition(" ")
            if command.startswith("/"):
                cmd,question=command[1:].lower(),tail.strip()
            elif kind!="text": cmd="voice" if kind=="audio" else "pdf"
            elif cfg["mode"]=="commands":return
            else: cmd="ai"
            if cmd not in cfg["commands"] or cmd not in COMMANDS:return
            if kind!="text" and (not cfg["media"] or not client or cmd not in ("pdf","voice")):return
            if cmd in ("search","research") and not (cfg["search"] and settings(self.store)["online"]):return
            scope="wa:"+self.account+":"+peer
            if cmd=="off":
                self.store.set("paused:"+scope,True)
                self.epoch+=1
                self.pending.clear()
                self.engine.cancel(scope=scope)
                return
            if cmd=="on": self.store.set("paused:"+scope,False)
            if self.store.get("paused:"+scope,False):return
            if time.monotonic()-self.last.get(peer,-1e8)<cfg["cooldown"]:return
            self.last[peer]=time.monotonic()
            epoch=self.epoch
            if cmd=="reset":
                self.epoch+=1
                self.pending.clear()
                self.engine.cancel(scope=scope)
                for c in self.store.chats(scope):self.store.delete(c["id"])
                self.logs.appendleft("Contact history reset.")
                return
            if cmd in ("on","help"):
                self.ready(peer,mid,HELP,epoch)
                return
        try:
            evidence=[]
            if kind!="text":
                raw,mime=client.media(content.get("id"))
                if cmd=="pdf" and mime in ("application/pdf","text/plain"):
                    name="Attachment.pdf" if mime=="application/pdf" else "Attachment.txt"
                    pages=research.extract(name,raw)
                    query=question or "Summarise this document."
                    terms=set(research.words(query))
                    chunks=[dict(kind="document",title=name,page=p,text=t[i:i+800]) for p,t in pages for i in range(0,len(t),800)]
                    evidence=sorted(chunks,key=lambda c:-len(terms.intersection(research.words(c["text"]))))[:5]
                    question=query
                elif cmd=="voice" and mime.startswith("audio/"):
                    question=(question+" "+self.transcribe(raw)).strip()
                else:return
            if not question:return
            mode={"think":"think","search":"web","research":"research"}.get(cmd,"chat")
            if cmd in ("translate","summary"):question=({"translate":"Translate: ","summary":"Summarise: "}[cmd])+question
            with self.lock:
                if epoch!=self.epoch or not self.permitted(peer):return
                chats=self.store.chats(scope)
                chat=chats[0]["id"] if chats else self.store.chat(scope,peer)
                job=self.engine.submit(scope,chat,question,mode,ephemeral=evidence,queries=[question] if mode in ("web","research") else [])
            threading.Thread(target=self.finish,args=(job,peer,mid,epoch),daemon=True).start()
        except Exception:
            with self.lock:self.logs.appendleft("Attachment or request could not be processed.")

    def finish(self,job,peer,mid,epoch):
        job.done.wait()
        with self.lock:
            if epoch!=self.epoch or not self.permitted(peer):return
            if job.status!="complete":
                self.logs.appendleft("Model request "+job.status+".")
                return
            answer=re.sub(r"<think>[\s\S]*?(?:</think>|$)","",job.answer).strip()
            refs="\n".join("["+s["id"]+"] "+s["title"]+(" "+s["url"] if s.get("url") else "") for s in job.sources)
            if answer:self.ready(peer,mid,answer+("\n"+refs if refs else ""),epoch)

    def ready(self,peer,mid,answer,epoch):
        if epoch!=self.epoch or not self.permitted(peer):return
        text=("Rill AI · AI-generated\n"+answer).encode("utf-16-le")[:8000].decode("utf-16-le","ignore")
        if self.cfg()["mode"]=="approval":
            if len(self.pending)<16:self.pending[uuid.uuid4().hex]=(peer,mid,text,epoch)
        else:self.deliver(peer,mid,text,epoch)

    def deliver(self,peer,mid,text,epoch):
        if epoch!=self.epoch or not self.permitted(peer):return
        now=time.monotonic()
        if len(self.replies)==12 and now-self.replies[0]<60:
            self.logs.appendleft("Reply held by rate limit. Send a new request later.")
            return
        self.replies.append(now)
        try:
            if self.client:self.client.send(peer,mid,text)
            elif self.account!="practice":return
            self.sent+=1
            self.logs.appendleft("Practice reply · "+text[:200] if self.account=="practice" else "Reply accepted by WhatsApp.")
        except Exception:self.logs.appendleft("Reply unconfirmed. Automatic retry suppressed.")

    def review(self,ident,approve):
        with self.lock:
            row=self.pending.pop(ident,None)
            if row and approve:self.deliver(*row)
