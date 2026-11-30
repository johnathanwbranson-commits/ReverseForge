"""End-to-end browser test against a self-authored loopback fixture."""
import json,threading,tempfile,zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from reverseforge_app.web import web_evidence as W
secret="DEMO_PRIVATE_VALUE_87283"
HTML=f"""<!doctype html><html><head><style>body{{font-family:Arial;background:#102030;color:white}}main{{display:grid;gap:16px}}@media(max-width:600px){{main{{display:block}}}}</style></head><body><header>Local demo</header><nav><a href='/products'>Products</a><a href='/users/{secret}?token={secret}'>Profile</a></nav><main><form action='/login'><input type='password' value='{secret}'><button type='button'>Save</button></form><section id='result'>Private fixture {secret}</section></main><script src='/app.js'></script></body></html>"""
JS="""function load(){fetch('/api/products?token=DEMO_PRIVATE_VALUE_87283').then(r=>r.json()).then(x=>document.querySelector('#result').textContent=x.items[0].name)}load();setTimeout(()=>{document.querySelector('button').click();document.querySelector('#result').textContent='Updated'},2000);"""
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path.startswith("/api/"):
            b=json.dumps({"items":[{"id":13,"name":secret,"password":secret}],"count":1}).encode();mime="application/json"
        elif self.path=="/app.js":b=JS.encode();mime="application/javascript"
        else:b=HTML.encode();mime="text/html"
        self.send_response(200);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/?token={secret}"
try:
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        for mode in ("automatic","interactive"):
            folder=root/mode;folder.mkdir()
            result=W.run(url,folder,interactive=mode=="interactive",observe_schema=True,duration=7,rea=mode=='automatic',screenshots=mode=='automatic',progress=lambda x:print(x,flush=True))
            print(mode,result,flush=True)
            d=json.loads((folder/"evidence.json").read_text(encoding="utf-8"))
            assert result["snapshots"]>=1,d
            assert any(x["route"]=="/api/products" and "schema" in x for x in d["network"]),d["network"]
            assert not any('password' in json.dumps(x.get('schema')) for x in d['network']); assert d["scripts"] and d["scripts"][0]["function_keywords"]>=1,d["scripts"]
            if mode=="automatic":
                assert result["snapshots"]==3; print('REA SUMMARY',d.get('rea'),flush=True); assert d['rea']['status']=='observed'; assert len(list((folder/'local-screenshots').glob('*.png')))==3
                assert d["snapshots"][0]["layouts"]!=d["snapshots"][-1]["layouts"]
            else:assert any(x["kind"]=="click" for x in d["events"]),d["events"]
            with zipfile.ZipFile(result["zip"]) as z:
                assert {"web-development-handoff.md","evidence.json","workflows.json","coverage.json"}<=set(z.namelist())
                for n in z.namelist():
                    text=z.read(n).decode()
                    assert secret not in text and "?token" not in text
        print("PASS automatic and interactive browser observations, schema, JS indicators, responsive layout and privacy regression",flush=True)
finally:server.shutdown();server.server_close()
