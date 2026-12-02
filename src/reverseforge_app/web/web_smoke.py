"""Self-contained loopback-only packaged browser diagnostic."""
import json,threading,tempfile,zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from reverseforge_app.web import web_evidence as W
HTML=b'<html><body><button aria-label="Rectangle tool">Rectangle</button><button aria-label="Ellipse tool">Ellipse</button><canvas width="120" height="100"></canvas><script src="/app.js"></script></body></html>'
JS=b'function draw(){let c=document.querySelector("canvas");let x=c.getContext("2d");x.fillRect(2,3,40,40);} draw();'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        body,mime=(JS,"application/javascript") if self.path=="/app.js" else (HTML,"text/html")
        self.send_response(200);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
def run(log):
    log=Path(log);result={}
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            out=W.run(f"http://127.0.0.1:{server.server_port}/",p,adaptive=True,analysis_depth="extended")
            data=json.loads((p/"evidence.json").read_text(encoding="utf-8"))
            ledger={x["stage"]:x["status"] for x in data["ledger"]}
            for k in ("Browser page structure","JavaScript syntax trees","Graphics rendering","Responsive comparison","Adaptive policy"):
                assert ledger[k]=="PASS",(k,ledger[k])
            assert len(data["snapshots"])==3 and data["graphics"]["contexts"]["2d"]>=1
            assert data["application_class"]=="graphical editor candidate"
            with zipfile.ZipFile(out["zip"]) as z:assert z.testzip() is None and {"graphics.json","adaptive.json","javascript.json","relationship-intelligence.json"}<=set(z.namelist())
            result={"status":"PASS","ledger":ledger,"snapshots":len(data["snapshots"]),"scripts":len(data["scripts"])}
    except Exception as ex:
        result={"status":"FAIL","error":str(ex)}
    finally:
        server.shutdown();server.server_close();log.write_text(json.dumps(result,indent=2),encoding="utf-8")
    return 0 if result["status"]=="PASS" else 1
