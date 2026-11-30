"""Scope and coverage test on two self-authored local origins."""
import tempfile,threading,json,gzip,zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from reverseforge_app.web import web_evidence as W
from reverseforge_app.web import web_intelligence as I
secret="PRIVATE_FIXTURE_887766"
class API(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  data=gzip.compress(json.dumps({"items":[{"name":secret,"password":secret}],"count":1}).encode())
  self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Encoding","gzip");self.send_header("Content-Length",str(len(data)));self.send_header("Access-Control-Allow-Origin","*");self.end_headers();self.wfile.write(data)
api=ThreadingHTTPServer(("127.0.0.1",0),API);threading.Thread(target=api.serve_forever,daemon=True).start()
class UI(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  if self.path=="/app.js":
   data=gzip.compress(f"function add(){{localStorage.setItem('test','{secret}')}} function load(){{add();fetch('http://127.0.0.1:{api.server_port}/api/items')}} load();".encode());mime="application/javascript";enc=True
  else:
   data=f'<html><head><style>body{{font-family:"Helvetica Neue",Arial,sans-serif}}main{{display:grid}}@media(max-width:600px){{main{{display:block}}}}</style></head><body><main><input placeholder="What needs to be done?"><button>Add task</button><a href="/products">Products</a><a href="/users/{secret}?token={secret}">Profile</a><ul><li><input type="checkbox" class="toggle"></li></ul></main><script src="/app.js"></script></body></html>'.encode();mime="text/html";enc=False
  self.send_response(200);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(data)))
  if enc:self.send_header("Content-Encoding","gzip")
  self.end_headers();self.wfile.write(data)
ui=ThreadingHTTPServer(("127.0.0.1",0),UI);threading.Thread(target=ui.serve_forever,daemon=True).start()
try:
 with tempfile.TemporaryDirectory() as td:
  root=Path(td);mp=root/"fixture.map";mp.write_text(json.dumps({"version":3,"sources":["private.tsx"],"names":[secret],"mappings":"AAAA;AACA","sourcesContent":[secret]}))
  url=f"http://127.0.0.1:{ui.server_port}/examples/react/dist/"
  r=W.run(url,root,observe_schema=True,extra_origins=[f"http://127.0.0.1:{api.server_port}"],public_paths=["/examples/react/dist/","/products"],crawl_limit=2,source_maps=[mp])
  data=json.loads((root/"evidence.json").read_text(encoding="utf-8"))
  assert r["snapshots"]==4,r
  assert data["snapshots"][0]["route"]=="/examples/react/dist/"
  assert any(s["route"]=="/products" for s in data["snapshots"])
  assert data["snapshots"][0]["detail"]["breakpoints"]
  assert data["snapshots"][0]["fonts"],data["snapshots"][0]["detail"]
  assert any(x["candidate"]=="add item" for x in data["features"])
  assert any(x["ast"]["name_match_edges"] for x in data["scripts"])
  assert any(x["route"].startswith("approved-origin-1") and "schema" in x for x in data["network"]),data["network"]
  assert data["source_maps"][0]["sources"]==1
  assert len(data["ledger"])>=12
  for f in ("evidence.json","web-development-handoff.md"):assert secret not in (root/f).read_text(encoding="utf-8")
  with zipfile.ZipFile(r["zip"]) as z:assert {"web-development-handoff.md","evidence.json","workflows.json","coverage.json"}<=set(z.namelist())
  print("PASS scope, compressed scripts and schemas, approved cross-origin API, exact public routes, 4 snapshots, source maps, hierarchy, CSS, storage and privacy",flush=True)
  print("Features",[(x["candidate"],x["route"]) for x in data["features"]],flush=True)
  print("Coverage",[(x["stage"],x["status"]) for x in data["ledger"]],flush=True)
finally:
 ui.shutdown();api.shutdown();ui.server_close();api.server_close()
