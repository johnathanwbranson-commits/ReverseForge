"""Controlled local behavior test: browser actions use synthetic test data only."""
import tempfile, threading, json, zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from reverseforge_app.web import web_evidence as W
PRIVATE="RF_TEST_PRIVATE_763211"
JS="""let items=[];let mode='all';let editing=-1;const list=document.querySelector('ul'),entry=document.querySelector('#new');
function draw(){list.replaceChildren();items.forEach((item,i)=>{if(mode==='completed'&&!item.done)return;let li=document.createElement('li');let cb=document.createElement('input');cb.type='checkbox';cb.checked=item.done;cb.className='toggle';cb.onchange=()=>{item.done=cb.checked;save();draw()};let label=document.createElement('label');label.textContent=item.text;label.ondblclick=()=>{editing=i;draw()};li.append(cb,label);if(editing===i){let e=document.createElement('input');e.type='text';e.className='edit';e.value=item.text;e.onkeydown=ev=>{if(ev.key==='Enter'){item.text=e.value;editing=-1;save();draw()}};li.append(e)}let del=document.createElement('button');del.textContent='Delete';del.onclick=()=>{items.splice(i,1);save();draw()};li.append(del);list.append(li)});}
function save(){localStorage.setItem('fixture',JSON.stringify(items))}
entry.onkeydown=e=>{if(e.key==='Enter'){items.push({text:entry.value,done:false});entry.value='';save();draw()}};
document.querySelector('#completed').onclick=()=>{mode='completed';draw()};
document.querySelector('#all').onclick=()=>{mode='all';draw()};
try{items=JSON.parse(localStorage.getItem('fixture')||'[]')}catch(e){}draw();"""
HTML="""<!doctype html><html><body><main><input type="text" id="new" placeholder="Add task"><button id="all">All</button><button id="completed">Completed</button><ul></ul></main><script src="/app.js"></script></body></html>"""
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  b=(JS if self.path=="/app.js" else HTML).encode()
  self.send_response(200);self.send_header("Content-Type","application/javascript" if self.path=="/app.js" else "text/html");self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
server=ThreadingHTTPServer(("127.0.0.1",0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
def driver(p,step):
 if step==0:p.locator("#new").fill(PRIVATE);p.locator("#new").press("Enter")
 if step==4:p.locator("#new").fill("Second");p.locator("#new").press("Enter")
 if step==8:p.locator("li label").first.dblclick()
 if step==12:p.locator(".edit").fill("Edited");p.locator(".edit").press("Enter")
 if step==16:p.locator("li input[type=checkbox]").first.check()
 if step==20:p.locator("#completed").click()
 if step==24:p.locator("#all").click()
 if step==28:p.locator("li button").last.click()
 if step==32:p.reload(wait_until="domcontentloaded")
 if step==38:p.close()
try:
 with tempfile.TemporaryDirectory() as td:
  root=Path(td)
  r=W.run(f"http://127.0.0.1:{server.server_port}/",root,interactive=True,duration=30,runtime=True,_fixture_driver=driver,progress=lambda s:print(s,flush=True))
  d=json.loads((root/"evidence.json").read_text(encoding="utf-8"))
  print("RESULT",r,flush=True)
  print("OUTCOMES",[(x["outcome"],x["delta"]) for x in d["behavior"]],flush=True)
  print("STORAGE",d["storage_operations"],"DUPLICATES",d["duplicate_scripts"],flush=True)
  assert r["status"].startswith("browser closed"),r
  assert any(e.get("key")=="Enter" for e in d["events"])
  assert any(e["kind"]=="dblclick" for e in d["events"])
  outcomes={x["outcome"] for x in d["behavior"]}
  assert "list grew" in outcomes and "list shrank" in outcomes and "checked state changed" in outcomes and "editor visibility changed" in outcomes,outcomes
  assert sum(d["storage_operations"].values())>0
  assert d["runtime"],"runtime sample missing"
  assert d["function_intelligence"]["groups"],d["function_intelligence"]
  assert "filter-associated list change" in outcomes,outcomes
  assert len(d["scripts"])==1 and d["duplicate_scripts"]>=1
  assert next(x for x in d["ledger"] if x["stage"]=="Interactive transitions")["status"]=="PASS"
  with zipfile.ZipFile(r["zip"]) as z:
   assert len(z.namelist())==12 and "function-intelligence.json" in z.namelist(),z.namelist()
   for n in z.namelist():assert PRIVATE not in z.read(n).decode(),n
  print("PASS complete workflow recording, close finalization, deduplication and split package privacy",flush=True)
finally:server.shutdown();server.server_close()
