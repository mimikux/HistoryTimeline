#!/usr/bin/env python3
"""History Atlas read-only validation: exact advanced Worker, public HTML and headers."""
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

ROOT=pathlib.Path(__file__).resolve().parents[1]
SRC=ROOT/"index.html"
WORKER=ROOT/"deployment/_worker.js"
EXPECTED_ASSETS={"index.html","_worker.js"}

def require(ok,msg):
    if not ok: raise RuntimeError(msg)

class InlineScripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inside=False
        self.scripts=[]
    def handle_starttag(self,tag,attrs):
        attributes=dict(attrs)
        if tag=="script" and not attributes.get("src"):
            require(not self.inside,"Nested inline scripts")
            self.inside=True
            self.scripts.append("")
    def handle_data(self,content):
        if self.inside:self.scripts[-1]+=content
    def handle_endtag(self,tag):
        if tag=="script":self.inside=False

def check_local():
    html=SRC.read_bytes()
    worker=WORKER.read_text(encoding="utf-8")
    text=html.decode("utf-8")
    match=re.search(r'<meta name="history-build" content="([^"]+)">',text)
    require(bool(match),"Missing history-build version marker")
    version=match.group(1)
    require(re.fullmatch(r"v9\.2-cloud-[0-9]+(?:\.[0-9]+)*",version) is not None,"Unexpected app version")
    require(worker.startswith("const HISTORY_DOCUMENT="),"Worker lost original HTML wrapper")
    decoder=json.JSONDecoder()
    embedded,end=decoder.raw_decode(worker[len("const HISTORY_DOCUMENT="):])
    require(embedded.encode("utf-8")==html,"Worker-embedded HTML differs from index.html")
    require(worker[len("const HISTORY_DOCUMENT=")+end:][:2]==";\n","Invalid Worker wrapper")
    require("x-history-build" in worker and version in worker,"Missing Worker version header")
    require("export default {async fetch(request)" in worker,"Missing advanced-mode fetch handler")
    require("request.method==='HEAD'" in worker and "request.method!=='GET'" in worker,"GET/HEAD handling missing")
    require("https://" in text and ".supabase.co" in text,"Cloud-backed Supabase client missing")
    require("historyLoadSnapshot" in text and "historyAuthApi" in text,"Cloud synchronization/auth code missing")
    require("historySearchDialog" in text and "SCALE_STEPS" in text,"Key UI modules missing")
    parser=InlineScripts()
    parser.feed(text)
    require(len(parser.scripts)==1,"Expected exactly one inline client script")
    subprocess.run(["node","--check"],input=parser.scripts[0],text=True,check=True)
    subprocess.run(["node","--input-type=module","--check"],input=worker,text=True,check=True)
    if (ROOT/"dist").exists():
        staged={p.relative_to(ROOT/"dist").as_posix() for p in (ROOT/"dist").rglob("*") if p.is_file()}
        require(staged==EXPECTED_ASSETS,f"Deploy asset set mismatch: {staged}")
        require((ROOT/"dist"/"index.html").read_bytes()==html,"Staged HTML differs")
        require((ROOT/"dist"/"_worker.js").read_text()==worker,"Staged Worker differs")
    print(f"Local source OK: {version}; HTML {len(html)} bytes; Worker {len(worker.encode())} bytes")
    return html,version

def check_remote(source,version,base):
    base=base.rstrip("/")+"/"
    require(base.startswith("https://"),"Only HTTPS verification allowed")
    for path in ["","index.html"]:
        url=urllib.parse.urljoin(base,path)
        good=False
        for attempt in range(7):
            try:
                req=urllib.request.Request(url+"?release-verify="+hashlib.sha256(source).hexdigest()[:16],
                      headers={"User-Agent":"HistoryAtlas-GitHub-Actions-Verification","Cache-Control":"no-cache"})
                with urllib.request.urlopen(req,timeout=25) as response:
                    body=response.read()
                    got_version=response.headers.get("x-history-build")
                    typ=response.headers.get("content-type","")
                    status=response.status
                require(status==200,f"GET {path} status {status}")
                require(body==source,f"GET {path} body differs from canonical frontend")
                require(got_version==version,f"GET {path} version {got_version!r} != {version!r}")
                require("text/html" in typ,f"GET {path} wrong content-type: {typ}")
                good=True
                break
            except Exception as exc:
                if attempt==6: raise RuntimeError(f"Live verification failed for {url}: {exc}") from exc
                time.sleep(4)
        require(good,"Unverified URL: "+url)
        print(f"Verified identical HTML and build header: {url}")
    req=urllib.request.Request(base,method="HEAD",headers={"User-Agent":"HistoryAtlas-GitHub-Actions-Verification"})
    with urllib.request.urlopen(req,timeout=25) as response:
        require(response.status==200,"HEAD status not 200")
        require(response.headers.get("x-history-build")==version,"HEAD build header mismatch")
    print("Verified HEAD and advanced Worker response headers")

def main():
    if len(sys.argv)>=2 and sys.argv[1]=="--remote-source":
        require(len(sys.argv)==4,"Usage: --remote-source SOURCE_HTML URL")
        source=pathlib.Path(sys.argv[2]).read_bytes()
        m=re.search(rb'<meta name="history-build" content="([^"]+)">',source)
        require(bool(m),"Baseline HTML missing build marker")
        check_remote(source,m.group(1).decode(),sys.argv[3])
    else:
        data,version=check_local()
        if len(sys.argv)>1:
            require(len(sys.argv)==3 and sys.argv[1]=="--verify-url","Usage: [--verify-url URL]")
            check_remote(data,version,sys.argv[2])

if __name__=="__main__":
    main()
