"""Windowed Rill AI entry point. Both the shell and service run on the user's PC."""
import argparse
import contextlib
import ctypes
import hmac
import importlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from desktop import Desktop, ROOT
from storage import home, migrate_on_close, restore_export
import research


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass

    def reply(self,code,data,mime="application/json"):
        body=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code)
        for name,value in {"Content-Length":str(len(body)),"Content-Type":mime,"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",
                           "Referrer-Policy":"no-referrer","X-Frame-Options":"DENY","Content-Security-Policy":
                           "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"}.items():self.send_header(name,value)
        self.end_headers()
        self.wfile.write(body)

    def trusted(self):
        return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.trusted():return self.reply(403,{})
        assets={"/temml.js":("temml.js","text/javascript"),"/":("index.html","text/html; charset=utf-8"),"/style.css":("style.css","text/css"),"/app.js":("app.js","text/javascript"),
                "/mark.png":("mark.png","image/png"),"/format.js":("format.js","text/javascript")}
        path=urllib.parse.urlsplit(self.path).path
        if path not in assets:return self.reply(404,{})
        name,mime=assets[path]
        return self.reply(200,(ROOT/"ui"/name).read_bytes(),mime)

    def do_POST(self):
        app=self.server.app
        origin=self.headers.get("Origin")
        if not self.trusted() or origin not in (None,"http://"+self.headers.get("Host","")) or not hmac.compare_digest(
                self.headers.get("X-Rill-Token","").encode(),app.token.encode()):
            return self.reply(403,{"error":"Open Rill from its desktop launcher."})
        try:
            url=urllib.parse.urlsplit(self.path)
            n=int(self.headers.get("Content-Length","0"))
            if url.path in ("/upload","/speech","/restore"):
                if not 0<n<=research.MAX_BYTES:raise ValueError("File limit is 25 MB.")
                if url.path=="/restore":
                    return self.reply(200,restore_export(app.store,self.rfile.read(n)))
                if url.path=="/speech":
                    return self.reply(200,{"text":app.transcribe(self.rfile.read(n))})
                params=urllib.parse.parse_qs(url.query)
                name=params.get("name",[""])[0].replace("\\","/").split("/")[-1][:180]
                raw=self.rfile.read(n)
                pages=research.extract(name,raw,app.store.get("settings",{}).get("ocr",False))
                return self.reply(200,{"id":app.store.index(name,params.get("collection",["Inbox"])[0][:80],pages,len(raw))})
            if not url.path.startswith("/api/") or not 0<n<=100_000:raise ValueError("Invalid request size.")
            d=json.loads(self.rfile.read(n))
            if not isinstance(d,dict):raise ValueError("Invalid request.")
            return self.reply(200,app.dispatch(url.path[5:],d))
        except (BrokenPipeError,ConnectionResetError):return
        except ImportError:return self.reply(503,{"error":"A required component is missing. Reinstall the packaged application."})
        except (ValueError,KeyError,TypeError,UnicodeError) as exc:return self.reply(400,{"error":str(exc)[:280]})
        except Exception:return self.reply(422,{"error":"The operation failed. Check the file format, local engine or optional component and retry."})


def server(app,port=8765):
    try:s=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    except OSError:s=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    s.app=app
    return s


def window(url,data):
    if os.name=="nt":
        paths=[Path(os.environ.get(k,"."))/"Microsoft/Edge/Application/msedge.exe" for k in ("ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA")]
    else:paths=[Path(shutil.which(n) or "/missing") for n in ("microsoft-edge","chromium","google-chrome")]
    exe=next((p for p in paths if p.is_file()),None)
    if not exe:raise RuntimeError("Microsoft Edge was not found. Install the current Edge desktop runtime and reopen Rill AI.")
    proc=subprocess.Popen([str(exe),"--app="+url,"--user-data-dir="+str(data/"window"),"--disable-background-mode","--no-first-run",
                           "--disable-sync","--window-size=1210,830"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    proc.wait()


@contextlib.contextmanager
def single_instance(path):
    file=path.open("a+b")
    try:
        if os.name=="nt":
            import msvcrt
            file.seek(0)
            if not file.read(1):
                file.write(b"0");file.flush()
            file.seek(0)
            try:msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
            except OSError as exc:raise RuntimeError("Rill AI is already open in this workspace.") from exc
        else:
            import fcntl
            fcntl.flock(file,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:file.close()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--headless",action="store_true",help="Developer mode. Print the private local window URL.")
    parser.add_argument("--self-test",action="store_true")
    opts=parser.parse_args()
    if opts.self_test:
        import tempfile, urllib.request, pypdf
        with tempfile.TemporaryDirectory() as root:
            app=Desktop(root)
            s=server(app,0)
            t=threading.Thread(target=s.serve_forever,daemon=True)
            t.start()
            try:
                req=urllib.request.Request(f"http://127.0.0.1:{s.server_port}/api/init",b"{}",{"X-Rill-Token":app.token})
                assert json.load(urllib.request.urlopen(req))["profiles"]["Ultra Lite"]==1024
                for f in ("index.html","app.js","style.css","mark.png","format.js"):assert (ROOT/"ui"/f).stat().st_size
            finally:s.shutdown();s.server_close();app.close()
        return
    root=home()
    root.mkdir(parents=True,exist_ok=True)
    with single_instance(root/"desktop.lock"):
        app=Desktop(root)
        s=server(app)
        url=f"http://127.0.0.1:{s.server_port}/#"+app.token
        t=threading.Thread(target=s.serve_forever,daemon=True)
        t.start()
        threading.Thread(target=app.ensure_model,daemon=True).start()
        try:
            if opts.headless:
                print(url,flush=True)
                t.join()
            else:window(url,root)
        finally:
            s.shutdown()
            s.server_close()
            app.close()
            migrate_on_close(app.store)


if __name__=="__main__":
    try:main()
    except KeyboardInterrupt:pass
    except Exception as exc:
        if os.name=="nt" and "--self-test" not in sys.argv:
            ctypes.windll.user32.MessageBoxW(0,str(exc),"Rill AI",16)
        else:raise
