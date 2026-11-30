"""End-to-end graphics fixture, only synthetic data on loopback."""
import json,threading,tempfile,zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from reverseforge_app.web import web_evidence as W
PRIVATE="RF_GRAPHICS_PRIVATE_936211"
HTML="""<!doctype html><html><head><style>body{font-family:Arial}canvas{border:1px solid black;max-width:95vw}@media(max-width:600px){nav{display:flex}}</style></head><body><nav><button aria-label="Rectangle tool">Rectangle</button><button aria-label="Freehand tool">Freehand</button><button aria-label="Undo">Undo</button></nav><canvas width="320" height="240"></canvas><script src="/app.js"></script></body></html>"""
JS="""const c=document.querySelector('canvas'),ctx=c.getContext('2d');let start=null;
ctx.fillStyle='white';ctx.fillRect(0,0,c.width,c.height);
c.onpointerdown=e=>{start=[e.offsetX,e.offsetY]};
c.onpointerup=e=>{if(start){ctx.fillStyle='blue';ctx.fillRect(start[0],start[1],e.offsetX-start[0],e.offsetY-start[1]);start=null;localStorage.setItem('fixture',JSON.stringify({items:[{text:'RF_GRAPHICS_PRIVATE_936211',x:10}]}))}};
document.addEventListener('keydown',e=>{if(e.ctrlKey&&e.key==='z'){ctx.clearRect(0,0,c.width,c.height)}});
c.onwheel=e=>{ctx.fillStyle='red';ctx.fillRect(10,10,40,40)};
fetch('/module.wasm').then(r=>r.arrayBuffer()).then(b=>WebAssembly.instantiate(b));
"""
WASM=bytes.fromhex("0061736d01000000010401600000030201000a040102000b")
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  if self.path=="/app.js":b=JS.encode();m="application/javascript"
  elif self.path=="/module.wasm":b=WASM;m="application/wasm"
  else:b=HTML.encode();m="text/html"
  self.send_response(200);self.send_header("Content-Type",m);self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
server=ThreadingHTTPServer(("127.0.0.1",0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
def driver(p,step):
 if step==0:
  p.get_by_role("button",name="Rectangle tool").click();box=p.locator("canvas").bounding_box()
  p.mouse.move(box["x"]+20,box["y"]+20);p.mouse.down();p.mouse.move(box["x"]+180,box["y"]+130,steps=6);p.mouse.up()
 if step==6:p.keyboard.press("Control+z")
 if step==12:
  box=p.locator("canvas").bounding_box();p.mouse.move(box["x"]+60,box["y"]+60);p.mouse.wheel(0,100)
 if step==20:p.close()
try:
 with tempfile.TemporaryDirectory() as td:
  root=Path(td)
  r=W.run(f"http://127.0.0.1:{server.server_port}/",root,interactive=True,combined=True,graphics=True,visual=True,wasm_rea=True,analysis_depth="extended",adaptive=True,runtime=True,duration=30,_fixture_driver=driver,progress=lambda x:print(x,flush=True))
  data=json.loads((root/"evidence.json").read_text(encoding="utf-8"))
  print("RESULT",r,flush=True);print("GRAPHICS",data["graphics"],flush=True);print("FEATURES",[x["candidate"] for x in data["features"]],flush=True)
  print("BEHAVIOR",[(x["outcome"],x.get("render_operations"),x.get("visual_changed_percent")) for x in data["behavior"]],flush=True)
  print("WASM",data["wasm"],flush=True);print("LEDGER",[(x["stage"],x["status"]) for x in data["ledger"]],flush=True)
  assert data["storage_shapes"] and data["feature_correlation"]["behavior_supported"]>=1
  assert any(x.get("active_tool_candidate")=="rectangle tool" for x in data["behavior"])
  assert data["wasm"][0]["rea_status"]=="completed",data["wasm"]
  assert data["mode"]=="combined" and data["application_class"]=="graphical editor candidate"
  assert data["graphics"]["contexts"]["2d"]>=1
  assert data["graphics"]["operations"]["2d.fillRect"]>=3
  assert any(x["kind"]=="drag" for x in data["events"])
  assert any(x.get("key")=="Undo" for x in data["events"])
  assert any(x["kind"]=="wheel" for x in data["events"])
  assert any(x.get("visual_changed_percent",0) and x["visual_changed_percent"]>0 for x in data["behavior"])
  assert data["wasm"][0]["valid_header"] and data["wasm"][0]["structural_status"]=="observed"
  assert next(x for x in data["ledger"] if x["stage"]=="Responsive comparison")["status"]=="PASS"
  assert any(x["candidate"]=="rectangle tool" for x in data["features"])
  assert not any(x["candidate"]=="complete item" for x in data["features"])
  with zipfile.ZipFile(r["zip"]) as z:
   assert {"graphics.json","adaptive.json"}<=set(z.namelist())
   for n in z.namelist():assert PRIVATE not in z.read(n).decode()
  print("PASS graphics rendering, drag/wheel/undo, visual change, WASM, combined mode, editor classification and privacy",flush=True)
finally:server.shutdown();server.server_close()
