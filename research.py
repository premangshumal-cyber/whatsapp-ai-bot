"""Local passage retrieval and explicitly requested public searches."""
import io, re, json, urllib.request, urllib.parse, urllib.error, html, zipfile, posixpath
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

MAX_BYTES = 25 * 1024 * 1024
def plain(value):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', str(value or ''))).split())


def words(text):
    stop = {'the','and','for','with','this','that','from','what','how','are','was','about','please','explain','give','can','you','pdf','document','research','paper','study','summarize','summary','compare','analysis','analyse','analyze','all','of','in','to','is','a','an'}
    return [w for w in re.findall(r'[^\W_]+', text.casefold()) if len(w)>1 and w not in stop]


def valid_url(value):
    try:
        u=urllib.parse.urlsplit(str(value))
        return str(value) if u.scheme in ('http','https') and u.hostname and not u.username and not u.password else ''
    except ValueError: return ''


def web_search(query, limit=5):
    from ddgs import DDGS
    results=DDGS(timeout=10).text(query,max_results=limit)
    out=[]
    for r in results:
        url=valid_url(r.get('href') or r.get('url'))
        if url: out.append({'kind':'web','title':plain(r.get('title'))[:250],'url':url,'text':plain(r.get('body') or r.get('snippet'))[:650]})
    return out


def literature(query, limit=5):
    params=urllib.parse.urlencode({'query.bibliographic':query,'rows':limit,'select':'DOI,title,author,published,container-title,abstract,type'})
    req=urllib.request.Request('https://api.crossref.org/works?'+params,headers={'User-Agent':'RillAI/0.2 (local research assistant)'})
    with urllib.request.urlopen(req,timeout=15) as r: data=json.load(r)
    out=[]
    for item in data['message']['items']:
        doi=item.get('DOI',''); title=plain((item.get('title') or ['Untitled'])[0]); authors=', '.join(plain(a.get('family') or a.get('name')) for a in item.get('author',[])[:6]); date=(item.get('published') or {}).get('date-parts',[[None]])[0]; year=date[0] if date else None
        journal=plain((item.get('container-title') or [''])[0]); abstract=plain(item.get('abstract'))
        out.append({'kind':'paper','title':title[:250],'url':'https://doi.org/'+urllib.parse.quote(doi,safe='/') if doi else '', 'doi':doi,'authors':authors,'year':year,'journal':journal,'text':(f'{authors} ({year or "n.d."}). {journal}. '+(abstract or 'Metadata only; abstract not available.'))[:850]})
    return out




def office_pages(data, ext):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries = z.infolist()
        if len(entries) > 3500 or sum(e.file_size for e in entries) > 36_000_000:
            raise ValueError("Office document expands beyond the local memory budget.")
        def xml(name):
            raw = z.read(name)
            if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
                raise ValueError("Unsupported XML declarations.")
            return ET.fromstring(raw)
        def text(n):
            return "".join(t.text or "" for t in n.iterfind(".//{*}t"))
        if ext == ".docx":
            body = xml("word/document.xml")
            return [(1, "\n".join(text(p) for p in body.iterfind(".//{*}p")))]
        shared = [text(x) for x in xml("xl/sharedStrings.xml")] if "xl/sharedStrings.xml" in z.namelist() else []
        links = {e.get("Id"): e.get("Target") for e in xml("xl/_rels/workbook.xml.rels")}
        result = []
        for number, sheet in enumerate(xml("xl/workbook.xml").iterfind(".//{*}sheet"), 1):
            rid = next((v for k,v in sheet.attrib.items() if k.endswith("}id")), "")
            target = links.get(rid, "")
            target = posixpath.normpath(posixpath.join("xl",target)).lstrip("/")
            if not target.startswith("xl/worksheets/"):
                continue
            rows = [sheet.get("name","")]
            for row in xml(target).iterfind(".//{*}row"):
                vals = []
                for c in row.iterfind("{*}c"):
                    v = c.findtext("{*}v", default="")
                    if c.get("t") == "s" and v.isdigit() and int(v) < len(shared):
                        v = shared[int(v)]
                    vals.append((c.get("r","")+" "+(v or text(c))).strip())
                rows.append(" | ".join(vals))
            result.append((number, "\n".join(rows)))
        return result


def extract(name, raw, ocr=False):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("Select a nonempty file of at most 25 MB.")
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        if not raw.lstrip()[:8].startswith(b"%PDF-"):
            raise ValueError("This file has no PDF signature.")
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted or len(reader.pages)>300:
            raise ValueError("Use an unlocked PDF with at most 300 pages.")
        pages = []
        total = 0
        for n, page in enumerate(reader.pages,1):
            value = (page.extract_text() or "").strip()
            if not value and ocr:
                if len(reader.pages)>20:raise ValueError("Split scanned PDFs into at most 20 pages for OCR.")
                from optional_tools import ocr_page
                value=ocr_page(raw,n)
            if value:
                total += len(value)
                if total > 2_000_000:
                    raise ValueError("Split documents larger than two million extracted characters.")
                pages.append((n,value))
    elif ext in {".docx",".xlsx"}:
        pages = office_pages(raw,ext)
    elif ext in {".txt",".md",".csv",".json",".log",".py",".js",".html",".xml"}:
        if b"\0" in raw[:1000]:
            raise ValueError("Save text files as UTF-8.")
        pages = [(1,raw.decode("utf-8-sig"))]
    else:
        raise ValueError("Unsupported document type.")
    if not any(t.strip() for _,t in pages):
        raise ValueError("No readable text. Apply OCR to scanned pages and import again.")
    if sum(len(t) for _,t in pages)>2_000_000:
        raise ValueError("Split documents larger than two million extracted characters.")
    return pages


def retrieve(store, ids, query, page=None, limit=6):
    if not isinstance(ids,list) or len(ids)>4 or any(not isinstance(i,str) for i in ids):
        raise ValueError("Select up to four documents.")
    if page is not None and (type(page)!=int or not 1<=page<=300):
        raise ValueError("Use a page from 1 to 300.")
    q = Counter(words(query))
    groups = []
    with store.db() as db:
        for ident in dict.fromkeys(ids):
            row = db.execute("SELECT name FROM docs WHERE id=?", (ident,)).fetchone()
            if not row:
                raise ValueError("A selected document was removed.")
            rows = list(db.execute("SELECT page,text FROM chunks WHERE doc=? AND (? IS NULL OR page=?) ORDER BY position", (ident,page,page)))
            ranked = [(sum(min(terms[w],3)*min(n,2) for w,n in q.items()),r)
                      for r in rows for terms in [Counter(words(r["text"]))]]
            ranked.sort(key=lambda x:-x[0])
            best = [r for _,r in ranked[:limit]]
            if len(rows)>limit and (not ranked or ranked[0][0]==0):
                best = [rows[round(i*(len(rows)-1)/(limit-1))] for i in range(limit)]
            groups.append([dict(kind="document", title=row[0], page=r["page"], text=r["text"]) for r in best])
    return [g[i] for i in range(limit) for g in groups if i<len(g)][:limit]


def remote_json(url):
    req = urllib.request.Request(url, headers={"User-Agent":"RillAI/0.3 (desktop literature search)"})
    with urllib.request.urlopen(req,timeout=12) as r:
        raw = r.read(3_000_001)
    if len(raw)>3_000_000:
        raise ValueError("Response exceeds size limit")
    return json.loads(raw)


def wiki(query, limit=4):
    params = urllib.parse.urlencode(dict(action="query",list="search",srsearch=query,srlimit=limit,format="json"))
    rows = remote_json("https://en.wikipedia.org/w/api.php?"+params)["query"]["search"]
    return [dict(kind="web snippet",title=r["title"],url="https://en.wikipedia.org/?curid="+str(int(r["pageid"])),text=plain(r["snippet"])) for r in rows]


def europe(query,limit=4):
    params = urllib.parse.urlencode(dict(query=query,format="json",pageSize=limit,resultType="core"))
    rows = remote_json("https://www.ebi.ac.uk/europepmc/webservices/rest/search?"+params)["resultList"]["result"]
    return [dict(kind="abstract" if r.get("abstractText") else "metadata",title=plain(r.get("title")),authors=r.get("authorString",""),year=r.get("pubYear"),
                 doi=r.get("doi",""),journal=r.get("journalTitle",""),url="https://europepmc.org/article/"+urllib.parse.quote(r["source"])+"/"+urllib.parse.quote(r["id"]),
                 text=plain(r.get("abstractText") or "Metadata only.")[:1100]) for r in rows if r.get("source") and r.get("id")]


def arxiv(query,limit=4):
    url="https://export.arxiv.org/api/query?"+urllib.parse.urlencode({"search_query":"all:"+query,"max_results":limit})
    with urllib.request.urlopen(url,timeout=12) as r:
        root=ET.fromstring(r.read(1_000_000))
    out=[]
    for e in root.findall("{*}entry"):
        out.append(dict(kind="preprint abstract",title=plain(e.findtext("{*}title")),url=valid_url(e.findtext("{*}id")),
                        text=plain(e.findtext("{*}summary"))[:1100],year=(e.findtext("{*}published") or "")[:4],
                        authors=", ".join(a.findtext("{*}name") or "" for a in e.findall("{*}author"))))
    return out


def searx_search(base, query, limit):
    base=base.rstrip("/")
    url=base+"/search?"+urllib.parse.urlencode({"q":query,"format":"json"})
    rows=remote_json(url).get("results",[])[:limit]
    return [dict(kind="web snippet", title=plain(r.get("title")),url=valid_url(r.get("url")),
                 text=plain(r.get("content"))[:850],date=r.get("publishedDate")) for r in rows if valid_url(r.get("url"))]


def discover(queries, mode, year=None, domain="", searx=""):
    result, warnings = [], []
    jobs=[]
    for q in queries[:3]:
        if mode in ("web","research"):
            jobs.append(("Web search",(lambda q,n:searx_search(searx,q,n)) if searx else web_search,q))
        if mode in ("papers","research"):
            jobs.extend((name,fn,q) for name,fn in [("Crossref",literature),("Europe PMC",europe),("arXiv",arxiv)])
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks=[(label,q,pool.submit(fn,q[:350],4)) for label,fn,q in jobs]
        for label,q,future in tasks:
            try:
                rows=future.result()
                if not rows: warnings.append(label+" returned no matches.")
            except Exception:
                rows=[]
                warnings.append(label+" unavailable.")
            if not rows and label=="Web search":
                try:
                    rows=wiki(q)
                    warnings.append("Web fallback used Wikipedia search.")
                except Exception:
                    warnings.append("Wikipedia fallback unavailable.")
            result.extend(rows)
    seen=set()
    unique=[]
    for row in result:
        url=valid_url(row.get("url"))
        host=(urllib.parse.urlsplit(url).hostname or "").lower() if url else ""
        if not url or domain and host!=domain.lower() and not host.endswith("."+domain.lower()): continue
        if year and str(row.get("year",""))!=str(year): continue
        key=(row.get("doi") or url).casefold()
        if key not in seen:
            seen.add(key)
            unique.append(row)
    return unique,list(dict.fromkeys(warnings))

