import io
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import urllib.request
import urllib.error
import zipfile

import app
import desktop
import engine
import research
import whatsapp
from storage import Store


class FakeModel(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        self.send_response(200);self.end_headers()
        self.wfile.write(json.dumps({"models":[{"name":engine.MODEL,"size":4000}]}).encode())

    def do_POST(self):
        p=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200);self.end_headers()
        if self.path!="/api/chat":
            self.wfile.write(b'{"template":"{{.Messages}}"}')
            return
        with self.server.guard:
            self.server.calls.append(p)
            self.server.active+=1
            self.server.peak=max(self.server.peak,self.server.active)
        try:
            self.wfile.write(b'{"message":{"thinking":"Considering"}}\n');self.wfile.flush()
            time.sleep(.03)
            self.wfile.write(b'{"message":{"content":"First "}}\n');self.wfile.flush()
            if "WAIT" in p["messages"][-1]["content"]:self.server.release_stream.wait(12)
            self.wfile.write(b'{"message":{"content":"answer"},"done":true,"eval_count":4,"eval_duration":2000000000}\n')
        except OSError:pass
        finally:
            with self.server.guard:self.server.active-=1


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mock=ThreadingHTTPServer(("127.0.0.1",0),FakeModel)
        cls.mock.calls=[];cls.mock.guard=threading.Lock();cls.mock.active=cls.mock.peak=0
        cls.mock.release_stream=threading.Event()
        threading.Thread(target=cls.mock.serve_forever,daemon=True).start()

    @classmethod
    def tearDownClass(cls):cls.mock.shutdown();cls.mock.server_close()

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.app=desktop.Desktop(self.temp.name,self.mock.server_port)
        self.store=self.app.store
        self.engine=self.app.engine

    def tearDown(self):
        self.app.close();self.temp.cleanup()

    def wait(self,fn):
        end=time.monotonic()+4
        while time.monotonic()<end:
            if fn():return
            time.sleep(.01)
        self.fail("Timed out waiting for local work")

    def test_stream_persistence_metrics(self):
        c=self.store.chat("desktop")
        j=self.engine.submit("desktop",c,"Hello")
        self.assertTrue(j.done.wait(4))
        self.assertEqual(j.answer,"First answer");self.assertEqual(j.status,"complete")
        self.assertEqual(self.engine.last["tps"],2)
        self.assertEqual(Store(self.temp.name).messages(c)[-1]["thinking"],"Considering")
        self.assertTrue(self.app.status(True)["ready"]);self.assertEqual(self.app.status(True)["ollama"],True)

    def test_live_cancel_and_queued_cancel(self):
        c=self.store.chat("desktop");j=self.engine.submit("desktop",c,"WAIT")
        self.wait(lambda:j.answer=="First ")
        other=self.engine.submit("desktop",c,"second")
        self.engine.cancel(ident=other.id);self.engine.cancel(ident=j.id)
        try:
            self.assertTrue(j.done.wait(3),"Stop must finish before the model releases its withheld response")
            self.assertTrue(other.done.wait(1))
        finally:self.mock.release_stream.set()
        self.assertEqual(j.status,"cancelled");self.assertEqual(other.status,"cancelled")
        self.assertEqual(self.store.messages(c)[-1]["state"],"partial")
        self.wait(lambda:self.mock.active==0)

    def test_docx_xlsx_and_pdf(self):
        def archive(files):
            b=io.BytesIO()
            with zipfile.ZipFile(b,"w") as z:
                for k,v in files.items():z.writestr(k,v)
            return b.getvalue()
        doc=archive({"word/document.xml":"<w><p><r><t>River discharge</t></r></p></w>"})
        self.assertIn("River discharge",research.extract("a.docx",doc)[0][1])
        sheet=archive({"xl/workbook.xml":'<w xmlns:r="urn:r"><sheets><sheet name="Rain" r:id="r1"/></sheets></w>',
                       "xl/_rels/workbook.xml.rels":'<r><a Id="r1" Target="worksheets/sheet1.xml"/></r>',
                       "xl/worksheets/sheet1.xml":'<w><sheetData><row><c r="A1" t="inlineStr"><is><t>rain</t></is></c><c r="B1"><v>30</v></c></row></sheetData></w>'})
        self.assertIn("A1 rain | B1 30",research.extract("file.xlsx",sheet)[0][1])
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject
        writer=PdfWriter()
        for text in ("Rainfall","Sedimentation"):
            page=writer.add_blank_page(200,200)
            font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
            page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):writer._add_object(font)})})
            stream=DecodedStreamObject();stream.set_data(("BT /F1 12 Tf 10 100 Td ("+text+") Tj ET").encode())
            page[NameObject("/Contents")]=writer._add_object(stream)
        b=io.BytesIO();writer.write(b)
        pages=research.extract("notes.pdf",b.getvalue());self.assertEqual(pages[1],(2,"Sedimentation"))
        doc=self.store.index("notes.pdf","Research",pages,len(b.getvalue()))
        self.assertEqual(research.retrieve(self.store,[doc],"sedimentation",2)[0]["page"],2)

    def test_budget_and_privacy(self):
        c=self.store.chat("desktop");j=engine.Job("desktop",c,"বাংলা "*1000,"chat",{})
        s=[dict(title="Evidence",page=2,text="document "*900)]
        p=engine.compose(j,dict(engine.DEFAULTS,profile="Deep Research"),[],s,50_000)
        self.assertEqual(p["options"]["num_ctx"],1024)
        self.assertLess(sum(len(m["content"].encode()) for m in p["messages"])+p["options"]["num_predict"],1024)
        with self.assertRaises(ValueError):self.engine.submit("desktop",c,"private","web",queries=["private"])
        with self.assertRaises(ValueError):self.engine.submit("wa:x",c,"private")
        with self.assertRaises(ValueError):self.engine.submit("wa:x",self.store.chat("wa:x"),"hi",docs=["private"])

    def test_selected_query_only_and_sources(self):
        self.app.dispatch("settings",dict(engine.DEFAULTS,online=True))
        doc=self.store.index("not-public.txt","Inbox",[(1,"SECRET rain note")],17)
        source=dict(kind="paper",title="Rain study",url="https://example.org/paper",text="Rain estimate")
        with patch.object(research,"discover",return_value=([source],[])) as lookup:
            j=self.engine.submit("desktop",self.store.chat("desktop"),"private question","papers",queries=["public rain"],docs=[doc])
            self.assertTrue(j.done.wait(3))
        lookup.assert_called_once_with(["public rain"],"papers",None,"","")
        self.assertEqual([s["id"] for s in j.sources],["S1","S2"]);self.assertEqual(j.sources[1]["url"],source["url"])

    def test_contact_guards_and_manual_approval(self):
        w=self.app.wa;w.connect(practice=True)
        def incoming(peer,mid,text):w.receive({"type":"text","timestamp":time.time(),"from":peer,"id":mid,"text":{"body":text}},None)
        incoming("user:4","0","/help");self.assertEqual(w.sent,0)
        w.configure(dict(whatsapp.DEFAULT,allowed=["user:4","user:6"],blocked=["user:6"],mode="approval"));w.enable()
        for peer in ("user:6","agent:4","123@g.us","status@broadcast","user:999"):incoming(peer,peer,"/help")
        self.assertFalse(w.pending)
        incoming("user:4","1","/help");incoming("user:4","1","/help")
        self.assertEqual(len(w.pending),1)
        k=next(iter(w.pending));w.review(k,True);w.review(k,True);self.assertEqual(w.sent,1)
        w.last.clear();incoming("user:4","2","/help");w.pause();self.assertFalse(w.pending)
        self.assertEqual(w.sent,1);w.disconnect(True);self.assertIsNone(w.client)

    def test_shared_worker_and_isolation(self):
        w=self.app.wa;w.connect(practice=True)
        w.configure(dict(whatsapp.DEFAULT,allowed=["user:1","user:2"]));w.enable()
        self.mock.peak=0
        base=len(self.mock.calls)
        desktop_job=self.engine.submit("desktop",self.store.chat("desktop"),"desk-private")
        for i in ("1","2"):
            w.receive({"id":"m"+i,"from":"user:"+i,"type":"text","timestamp":time.time(),"text":{"body":"/ai wa-private-"+i}},None)
        self.wait(lambda:w.sent==2);self.assertTrue(desktop_job.done.is_set());self.assertEqual(self.mock.peak,1)
        payloads=self.mock.calls[base:]
        for word in ("desk-private","wa-private-1","wa-private-2"):
            self.assertEqual(sum(word in json.dumps(x) for x in payloads),1)
        self.assertEqual(len(self.store.chats()),1)

    def test_authentication_and_safe_assets(self):
        s=app.server(self.app,0);threading.Thread(target=s.serve_forever,daemon=True).start()
        url="http://127.0.0.1:"+str(s.server_port)
        try:
            self.assertNotIn(self.app.token.encode(),urllib.request.urlopen(url).read())
            for h in ({},{"X-Rill-Token":self.app.token,"Origin":"https://example.org"}):
                with self.assertRaises(urllib.error.HTTPError) as err:urllib.request.urlopen(urllib.request.Request(url+"/api/init",b"{}",h))
                self.assertEqual(err.exception.code,403)
            req=urllib.request.Request(url+"/upload?name=..%2Ffield.txt",b"river",{"X-Rill-Token":self.app.token})
            uploaded=json.load(urllib.request.urlopen(req));self.assertEqual(self.store.documents()[0]["name"],"field.txt")
            self.assertTrue(uploaded["id"])
        finally:s.shutdown();s.server_close()

    def test_disconnected_model_is_recoverable(self):
        old=self.engine.port
        self.engine.port=1
        c=self.store.chat("desktop");j=self.engine.submit("desktop",c,"offline");self.assertTrue(j.done.wait(3));self.assertEqual(j.status,"failed")
        self.engine.port=old;j=self.engine.submit("desktop",c,"retry");self.assertTrue(j.done.wait(3));self.assertEqual(j.status,"complete")

    def test_transport_contract(self):
        t=whatsapp.Transport("test-fixture")
        with patch.object(t,"read",return_value=b'{"messages":[{"id":"sent"}]}') as read:
            t.send("user:1","incoming","Hi")
            path,body=read.call_args.args
            self.assertTrue(path.endswith("/messages"));self.assertEqual(body["context"]["message_id"],"incoming")
        with patch.object(t,"read",return_value=b""):
            self.assertEqual(t.updates(7,5),{})
        obj={"entry":[{"changes":[{"field":"messages","value":{"messages":[{"id":"1"}],"statuses":[{"id":"2"}]}}]}]}
        self.assertEqual(list(whatsapp.messages(obj)),[{"id":"1"}])
        with patch.object(t,"call",return_value={"url":"https://example.org/media","file_size":10}):
            with self.assertRaisesRegex(ValueError,"host"):t.media("m1")

    def test_workspace_restore_preserves_citations_and_rolls_back(self):
        from storage import restore_export
        chat=self.store.chat("desktop","Field notes")
        self.store.add(chat,"assistant","Rainfall [S1]",sources=[{"id":"S1","text":"evidence","title":"Report"}],warnings=["Check estimate"])
        self.store.index("rain.txt","Field",[(1,"Observed rainfall")],17)
        export=self.app.dispatch("privacy/export",{})
        result=restore_export(self.store,json.dumps(export).encode())
        self.assertEqual(result,{"chats":1,"documents":1})
        other=next(x["id"] for x in self.store.chats() if x["id"]!=chat)
        restored=self.store.messages(other)[0]
        self.assertEqual(restored["warnings"],["Check estimate"])
        self.assertEqual(restored["sources"][0]["id"],"S1")
        export["documents"][0]["chunks"][0]["page"]=-1
        with self.assertRaises(ValueError):restore_export(self.store,json.dumps(export).encode())
        self.assertEqual(len(self.store.chats()),2)
        self.assertEqual(len(self.store.documents()),2)

    def test_workspace_folder_copy_on_exit(self):
        import storage
        self.store.chat("desktop","Site survey")
        destination=Path(self.temp.name)/"new-data"
        pointer=Path(self.temp.name)/"location.json"
        with patch.dict(os.environ,{"RILL_DATA_DIR":""}),patch.object(storage,"location_file",return_value=pointer):
            self.app.dispatch("storage/location",{"path":str(destination)})
            self.assertFalse(pointer.exists())
            storage.migrate_on_close(self.store)
            self.assertTrue(storage.home().samefile(destination))
            self.assertEqual(Store(storage.home()).chats()[0]["title"],"Site survey")
            self.assertIsNone(self.store.get("next_location"))

    def test_speech_worker_transcript_and_temporary_cleanup(self):
        from types import SimpleNamespace
        root=Path(self.temp.name)
        (root/"model.bin").write_bytes(b"fixture")
        self.store.set("settings",dict(engine.DEFAULTS,speech_path=str(root),speech_python=__import__("sys").executable))
        observed=[]
        def fake_run(args,**kwargs):
            audio=Path(args[3]);observed.append(audio);self.assertEqual(audio.read_bytes(),b"sample")
            return SimpleNamespace(returncode=0,stdout="নদী".encode())
        with patch("desktop.subprocess.run",side_effect=fake_run):
            self.assertEqual(self.app.transcribe(b"sample"),"নদী")
        self.assertFalse(observed[0].exists())
