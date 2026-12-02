"""Local-first web observation. No credentials, raw bodies, storage or typed input recorded."""
import collections, datetime, json, re, time, zipfile, tempfile, subprocess
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlsplit
from reverseforge_app.core import engine as E
from reverseforge_app.web import web_intelligence as I
from reverseforge_app.web import web_behavior as B
from reverseforge_app.web import web_function_intelligence as FI
import hashlib
from reverseforge_app.web import web_package as WP
from reverseforge_app.web import web_graphics as G
from reverseforge_app.web import web_adaptive as A

MAX_PAGES=12
MAX_NETWORK=500
MAX_EVENTS=300
VIEWPORTS=[("desktop",1440,900),("tablet",768,1024),("mobile",390,844)]
SENSITIVE=re.compile(r"(?i)password|passwd|secret|token|auth|session|credential|api.?key|cookie|email|phone|address|payment|credit|ssn|user.?id")
SAFE_SEGMENTS=set("api rest graphql v1 v2 v3 v4 app dashboard home index about contact pricing settings help docs login logout signin signup register account profile users user products product items item inventory orders order search reports report list detail details edit create new update delete static assets js css fonts images img scripts styles public src components pages routes manifest service-worker sw health status data json web socket ws admin auth oauth callback checkout cart billing invoices invoice clients client projects project tasks task categories category tags tag files file download upload export import metrics stats analytics catalog products settings preferences notifications messages message events event history activity configuration config main runtime vendor bundle chunk".split())
def origin(url):
    u=urlsplit(url)
    if u.scheme not in ("http","https") or not u.hostname or u.username is not None or u.password is not None:
        raise ValueError("Use an HTTP(S) URL without embedded credentials.")
    port=u.port or (443 if u.scheme=="https" else 80)
    return (u.scheme,u.hostname.lower(),port)

def route_name(url,base):
    try:
        if origin(url)!=base:return "[external origin]"
        p=urlsplit(url)
        # Avoid leaking query strings, fragments, arbitrary identifiers or user names.
        result=[]
        for seg in p.path.split("/")[:16]:
            if not seg:continue
            lower=seg.lower()
            if lower in SAFE_SEGMENTS:result.append(lower)
            elif re.fullmatch(r"(?:index|main|app|runtime|vendor|manifest|service-worker)\.(?:html|js|css|json)",lower):result.append(lower)
            elif re.search(r"\.(?:m?js|css|wasm|woff2?|png|jpg|svg|webp|ico|map)$",lower):result.append("[asset]"+Path(lower).suffix)
            else:result.append("[segment]")
        return "/"+"/".join(result)
    except (ValueError,TypeError):return "[unavailable]"

def safe_key(x):
    # Only conventional schema-like field names; arbitrary object keys may be private values.
    return isinstance(x,str) and len(x)<=40 and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",x) and not SENSITIVE.search(x) and not re.search(r"\d{4,}",x)

def schema(v,depth=0):
    if depth>=4:return "nested"
    if isinstance(v,dict):
        # Explicit allowlist avoids storing user-controlled dictionary keys as data.
        allowed={"id","name","title","description","type","status","success","error","message","data","results","items","count","total","page","limit","offset","size","price","quantity","created_at","updated_at","category","categories","value","label","enabled","active","version","metadata","attributes","records","product","products","order","orders","next","previous"}
        result={k:schema(x,depth+1) for k,x in list(v.items())[:40] if safe_key(k) and k.lower() in allowed}
        return {"object":result,"other_fields":len(v)-len(result)}
    if isinstance(v,list):return {"array":schema(v[0],depth+1) if v else "empty"}
    if v is None:return "null"
    return "boolean" if isinstance(v,bool) else "number" if isinstance(v,(int,float)) else "string"

# Browser-side output contains structure, not visible text, input values, attributes or HTML.
SNAPSHOT=r"""() => {
const nodes=Array.from(document.querySelectorAll('body *')).slice(0,6000);
const count={};const roles={};const inputTypes={};const colors={};const fonts={};const sizes={};const spacing={};const layouts={};
function add(o,k){if(k&&typeof k==='string'&&k.length<120)o[k]=(o[k]||0)+1;}
for(const e of nodes){
const tag=e.tagName.toLowerCase();add(count,tag.match(/^[a-z]{1,16}$/)?tag:'custom-element');
const role=e.getAttribute('role');if(['button','dialog','navigation','main','table','tab','tabpanel','menu','menuitem','listbox','combobox','checkbox','switch','alert','grid','region','form'].includes(role))add(roles,role);
if(tag==='input')add(inputTypes,(['text','email','password','number','checkbox','radio','date','search','tel','url','file','range','hidden','submit','color','time'].includes(e.type)?e.type:'other'));
if(e.getClientRects().length&&Object.values(colors).reduce((a,b)=>a+b,0)<1200){
const s=getComputedStyle(e);add(colors,s.color);add(colors,s.backgroundColor);add(fonts,s.fontFamily);add(sizes,s.fontSize);add(spacing,s.paddingTop);add(spacing,s.gap);add(layouts,s.display);
}}
const stack=[];if(document.querySelector('#__next')||window.__NEXT_DATA__)stack.push('Next.js candidate');if(document.querySelector('[data-reactroot]')||nodes.slice(0,500).some(e=>Object.keys(e).some(k=>k.startsWith('__reactFiber'))))stack.push('React candidate');
if(document.querySelector('[data-v-app]')||window.__VUE__)stack.push('Vue candidate');if(document.querySelector('[ng-version]'))stack.push('Angular candidate');if(document.querySelector('[data-sveltekit-preload-data]'))stack.push('SvelteKit candidate');
const links=Array.from(document.querySelectorAll('a[href]')).slice(0,150).map(e=>e.href);
const elements=Array.from(document.querySelectorAll('header,nav,main,aside,footer,section,form,table,dialog,[role="dialog"],[role="tablist"]')).slice(0,40).map(e=>({tag:e.tagName.toLowerCase(),children:e.children.length,controls:e.querySelectorAll('button,input,select,textarea,a').length}));
return {counts:count,roles,input_types:inputTypes,colors,fonts,sizes,spacing,layouts,frameworks:stack,links,landmarks:elements,viewport:{width:innerWidth,height:innerHeight,scroll_width:document.documentElement.scrollWidth},nodes_sampled:nodes.length,forms:Array.from(document.forms).slice(0,30).map(f=>({method:f.method.toUpperCase(),action:f.action,fields:f.elements.length})),assets:{scripts:document.scripts.length,styles:document.styleSheets.length,images:document.images.length,iframes:document.querySelectorAll('iframe').length}};
}"""
EVENT_JS=r"""() => {
if(window.__rfObserver)return;window.__rfObserver=true;
window.__rfEvents=[];
const add=(kind,e)=>{if(window.__rfEvents.length>=300)return;
const t=e.target;if(!t||!t.tagName)return;
let tag=t.tagName.toLowerCase();if(!/^[a-z]{1,16}$/.test(tag))tag='custom-element';
window.__rfEvents.push({kind,tag,at:Math.round(performance.now()),trusted:!!e.isTrusted,signal:[t.getAttribute('aria-label'),t.getAttribute('placeholder'),t.getAttribute('title'),t.getAttribute('class'),['button','a','label'].includes(tag)?t.innerText:null].filter(Boolean).join(' ').slice(0,250)});};
document.addEventListener('click',e=>add('click',e),true);
document.addEventListener('change',e=>add('change',e),true);
document.addEventListener('submit',e=>add('submit',e),true);
}"""
# Never inject input values or capture typed text. Bindings are not exposed to pages.
def script_summary(raw):
    # Heuristic indicators only; never persist source text or identifiers.
    text=raw.decode("utf-8",errors="replace")
    return {"bytes":len(raw),"imports":len(re.findall(r"\bimport\s*(?:\(|[\w{*])",text)),
            "exports":len(re.findall(r"\bexport\s",text)),
            "function_keywords":len(re.findall(r"\bfunction\b",text)),
            "arrow_functions":text.count("=>"),"fetch_calls":len(re.findall(r"\bfetch\s*\(",text)),
            "source_map_directive":bool(re.search(r"sourceMappingURL\s*=",text)),
            "framework_markers":[n for n,pattern in [("React",r"react-dom|__REACT_DEVTOOLS_GLOBAL_HOOK__"),("Vue",r"__VUE__|createApp"),("Angular",r"@angular/core|ngDevMode"),("Next.js",r"__NEXT_DATA__|__next_f")] if re.search(pattern,text)]}
def top(d,n=10):
    return dict(sorted(d.items(),key=lambda x:-x[1])[:n])

def snapshot(page,base,label,route_fn=None):
    route_fn=route_fn or (lambda u:route_name(u,base))
    data=page.evaluate(SNAPSHOT)
    links=sorted(set(route_fn(x) for x in data.pop("links",[]) if x.startswith(("http://","https://"))))
    data["routes"]=links[:100]
    data["route"]=route_fn(page.url)
    data["label"]=label
    for form in data["forms"]:form["action"]=route_fn(form["action"])
    # CSS values only, font names can be user supplied; retain conventional fonts only.
    fonts={"arial","helvetica","segoe ui","roboto","inter","system-ui","sans-serif","serif","monospace","verdana","tahoma","georgia","times new roman","consolas","courier new","-apple-system","blinkmacsystemfont"}
    data["fonts"]=dict(collections.Counter(f for k,v in data["fonts"].items() for f in I.font_families(k) for _ in range(min(v,1200))))
    data["colors"]={k:v for k,v in data["colors"].items() if re.fullmatch(r"(?:rgba?\([0-9.,% ]+\)|transparent)",k)}
    for k in ("sizes","spacing"):
        data[k]={x:v for x,v in data[k].items() if re.fullmatch(r"[0-9.]+px|normal",x)}
    data["layouts"]={k:v for k,v in data["layouts"].items() if k in {"block","inline","inline-block","flex","inline-flex","grid","inline-grid","none","contents","table","table-row","table-cell","list-item"}}
    data["counts"]={k:v for k,v in data["counts"].items() if k in {"div","span","a","p","h1","h2","h3","h4","h5","h6","header","footer","nav","main","aside","section","article","form","button","input","select","option","textarea","label","table","thead","tbody","tr","th","td","ul","ol","li","img","svg","path","canvas","video","audio","iframe","dialog","details","summary","script","style","custom-element","br","hr","strong","em","small","pre","code"}}
    for form in data["forms"]:
        if form["method"] not in ("GET","POST","DIALOG"):form["method"]="OTHER"
    for k in ("colors","fonts","sizes","spacing","layouts","counts","roles","input_types"):
        data[k]=top(data[k],30)
    data["detail"]=I.details(page,route_fn)
    return data

def rea_overview(ctx,page,profile):
    if not E.NODE.is_file() or not E.REA_SCRIPT.is_file():
        return {"status":"REA unavailable"}
    port_file=Path(profile)/"DevToolsActivePort"
    try:
        port=port_file.read_text(encoding="utf-8").splitlines()[0]
        if not port.isdigit() or not 1<=int(port)<=65535:raise ValueError("Invalid local debug port")
        cdp=ctx.new_cdp_session(page)
        try:target=cdp.send("Target.getTargetInfo")["targetInfo"]["targetId"]
        finally:cdp.detach()
        cmd=[str(E.NODE),str(E.REA_SCRIPT),"inspect-web-page","http://127.0.0.1:"+port,target,"--json","--observation-ms","500"]
        r=subprocess.run(cmd,env=E.environment(),capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=45,creationflags=E.CREATE_NO_WINDOW)
        if r.returncode or len(r.stdout)>16*1024*1024:return {"status":"REA inspection incomplete"}
        e=json.loads(r.stdout)
        if e.get("operation") not in ("inspect-web-page","inspect_web_page"):return {"status":"Unexpected REA evidence operation"}
        n=e["normalized_result"]
        # Only known fixed keys and counts. Never export endpoint, target URL, title,
        # node text, request details, script source, storage or raw engine JSON.
        def count(v):return v if isinstance(v,int) and 0<=v<=10000000 else 0
        def size(v):return len(v) if isinstance(v,list) else 0
        status=n.get("completeness",{}).get("status")
        return {"status":"observed","provider":"REA inspect-web-page",
          "coverage_status":status if status in ("complete","partial","incomplete","degraded","bounded") else "see limits",
          "dom_nodes":count(n.get("dom",{}).get("total_nodes")),
          "accessibility_nodes":count(n.get("accessibility",{}).get("total_nodes")),
          "scripts":count(n.get("scripts",{}).get("total")),
          "frames":size(n.get("frames")),"resources":size(n.get("resources")),
          "observed_requests":size(n.get("network",{}).get("requests")),
          "workers":size(n.get("workers")),
          "limitations_count":size(n.get("limitations"))}
    except Exception as ex:return {"status":"REA incomplete: "+type(ex).__name__}

def browser_available():
    try:
        import playwright.sync_api
        return True
    except ImportError:return False

def write_report(folder,data):
    path=folder/"web-development-handoff.md"
    lines=["# ReverseForge — Web development handoff","",
    "Scope: authorized browser-side observation. No server source, database contents, authentication material, raw HTML, script source, request bodies or response values retained.",
    "Unapproved routes are generalized; exact public paths are retained only if explicitly approved. Requests are filtered to authorized origins; automatic mode permits GET/HEAD only. Redirect chains and browser behavior can limit this protection; use only trusted authorized targets. No automated clicks or form submission. Optional navigation is limited to explicitly approved public paths.","",
    "## Coverage",f"Mode: {data['mode']}; page snapshots: {len(data['snapshots'])}; observed requests: {len(data['network'])}; interactions: {len(data['events'])}.",
    "Status: "+data["status"],"Intercepted requests blocked: "+str(data.get("blocked_requests",0)),"","## Frontend and interface evidence"]
    lines += ["","## Analysis coverage ledger"]+["- "+x["status"]+" | "+x["stage"]+" | "+x["detail"] for x in data["ledger"]]
    lines += ["","## Candidate features and functional requirements"]+["- "+x["candidate"]+" — "+x["route"]+"; "+x["evidence"]+". Validation: "+x["validation"] for x in data["features"]]
    lines += ["","## Responsive and state differences","Full per-viewport component inventories are in evidence.json; the text report avoids repeating identical trees."]
    for a,b in zip(data["snapshots"],data["snapshots"][1:]):
        lines.append("- "+a["label"]+" → "+b["label"]+": "+json.dumps(I.diff(a,b)))
    lines += ["","## Observed component hierarchy, control semantics and CSS"]
    for snap in data["snapshots"]:
        lines.append("### "+snap["label"]+" | "+snap["route"])
        detail=snap.get("detail",{})
        lines.append("Storage: "+json.dumps(detail.get("storage",{}))+"; CSS width breakpoints: "+json.dumps(detail.get("breakpoints",[])))
        lines.append("Inaccessible stylesheets: "+str(detail.get("inaccessible_stylesheets",0))+"; bounded hierarchy: "+str(detail.get("layout_limit",False)))
        for r in detail.get("tree",[])[:55] if snap is data["snapshots"][0] or snap["label"].startswith("approved page") else []:
            if r.get("intent") or r["tag"] in ("header","nav","main","aside","section","form","table","dialog","footer","ul","ol","button","input","select","textarea"):
                lines.append("- "+json.dumps(r,ensure_ascii=False))
    lines += ["","## Structural inventory"]
    for snap in data["snapshots"][:1]:
        lines += ["",f"### {snap['label']} — {snap['route']}",
          "Framework clues: "+(", ".join(snap["frameworks"]) or "none detected"),
          "Viewport: "+json.dumps(snap["viewport"]),
          "HTML element counts: "+json.dumps(snap["counts"]),
          "ARIA roles: "+json.dumps(snap["roles"]),
          "Form controls: "+json.dumps(snap["input_types"]),
          "Landmark structure: "+json.dumps(snap["landmarks"]),
          "Forms (method, generalized action, field count): "+json.dumps(snap["forms"]),
          "Design tokens (observed frequency): "+json.dumps({k:snap[k] for k in ("colors","fonts","sizes","spacing","layouts")}),
          "Asset counts: "+json.dumps(snap["assets"]),
          "Candidate routes: "+", ".join(snap["routes"])]
    if "rea" in data:lines += ["","## Optional REA browser inspection",json.dumps(data["rea"]),"REA attaches after page load; early network events may be absent. Counts are not full source recovery."]
    lines += ["","## Observed network contracts","Method / generalized path / status / type. Not an exhaustive endpoint inventory."]
    unique={}
    for row in data["network"]:
        key=(row["method"],row["route"],row["status"],row["type"])
        unique[key]=row
    for row in list(unique.values())[:200]:
        lines.append("- "+f'{row["method"]} {row["route"]} | {row["status"]} | {row["type"]}'+(" | schema: "+json.dumps(row["schema"]) if "schema" in row else ""))
    lines+=["","## Browser-delivered script indicators"]
    for script in data["scripts"]:lines.append("- "+json.dumps(script))
    lines += ["Skipped scripts: "+json.dumps(data["script_skips"]),"Source maps: "+json.dumps(data["source_maps"])]
    lines+=["Source-map metadata only; original names and source content not exported. External maps are never fetched automatically.","","## Observed WebSocket connections"]
    for ws in data["websockets"]:lines.append("- "+json.dumps(ws))
    lines+=["","## User-driven interaction observations"]
    for ev in data["events"][:MAX_EVENTS]:lines.append("- "+json.dumps(ev))
    lines += ["","## Interaction-associated state changes"]+["- "+json.dumps(x) for x in data["transitions"]]
    lines+=["","## Candidate implementation plan",
      "- Build an original responsive interface using observed landmarks and design-token evidence; do not copy site assets.",
      "- Define page and component requirements from observed structure, then confirm workflows with authorized user examples.",
      "- Implement documented or independently designed backend APIs; route generalizations and observed schema shapes are clues only.",
      "- Define data models as hypotheses, not recovered database schemas. Include input validation, authorization and error handling.",
      "- Test desktop/tablet/mobile layouts, navigation, forms, error states and observed workflows with synthetic test data.",
      "","## Coding-agent prompt",
      "Use this report and evidence.json to plan an independent web application. Separate observed facts from hypotheses, identify missing requirements, propose an original architecture and implementation, and define acceptance tests. Do not infer unavailable backend source, credentials or private data. Ask for documented contracts where needed.",
      "","## Limits",
      "No hidden endpoint enumeration, vulnerability probing, request replay, login automation, WebSocket payload capture, full code recovery, automatic source-map fetching or server-side inspection. Optional local screenshots are excluded from the export and may contain sensitive information; review before sharing. Unapproved dynamic URL segments, unauthorized resources, private values and arbitrary JSON field names are suppressed. DOM observations may miss shadow DOM, iframes and custom-rendered elements. Requests and snapshots are capped."]
    path.write_text("\n".join(lines),encoding="utf-8")
    (folder/"evidence.json").write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf-8")
    zip_path=folder/"web-handoff.zip"
    with zipfile.ZipFile(zip_path,"w",zipfile.ZIP_DEFLATED) as z:
        z.write(path,path.name);z.write(folder/"evidence.json","evidence.json")
    return {"report":str(path),"zip":str(zip_path),"status":data["status"],"snapshots":len(data["snapshots"]),"requests":len(data["network"]),"events":len(data["events"])}

def run(url,folder,interactive=False,stop=None,progress=lambda s:None,responsive=True,observe_schema=False,duration=180,rea=False,screenshots=False,extra_origins=(),public_paths=(),crawl_limit=1,source_maps=(),analysis_depth="balanced",runtime=False,_fixture_driver=None,graphics=False,visual=False,combined=False,snapshot_limit=24,wasm_rea=False,adaptive=False,storage_shapes=False):
    from playwright.sync_api import sync_playwright
    # Adaptive is constrained by the selected preset ceiling; never widens the authorized scope.
    if adaptive:
        graphics=True
        observe_schema=True
        storage_shapes=True
        if interactive:combined=True;responsive=True
    runtime_requested=runtime;visual_requested=visual
    if adaptive:runtime=False;visual=False

    base=origin(url)
    approved=I.validate_scope(url,extra_origins,public_paths,origin)
    rn=lambda u:I.route(u,base,approved,origin,route_name)
    crawl_limit=max(1,min(5,int(crawl_limit)))
    data={"version":1,"mode":"interactive" if interactive else "automatic","snapshots":[],"network":[],"events":[],"status":"complete","blocked_requests":0,"scripts":[],"websockets":[],"ledger":[],"source_maps":[],"transitions":[],"script_skips":[],"duplicate_scripts":0,"behavior":[],"runtime":[],"storage_operations":{},"graphics":{},"wasm":[],"graphics_enabled":graphics,"visual_enabled":visual,"adaptive":adaptive,"adaptive_decisions":[],"storage_shapes":[],"analysis_ceiling":analysis_depth}
    snapshot_limit=max(12,min(60,int(snapshot_limit)))
    pending_scripts={};pending_bytes=0;pending_wasm={};delivered={};profiler=None
    budget={"balanced":(30,24*1024*1024),"deep":(50,48*1024*1024),"extended":(70,96*1024*1024)}.get(analysis_depth,(30,24*1024*1024))
    if combined and interactive:data["mode"]="combined"
    start=time.monotonic()
    stop=stop or (lambda:False)
    with ExitStack() as stack:
        pw=stack.enter_context(sync_playwright())
        profile=None
        # REA CDP is opt-in, automatic/headless only, with a disposable profile.
        if rea and not interactive:
            profile=stack.enter_context(tempfile.TemporaryDirectory(prefix="rf-web-"))
            ctx=pw.chromium.launch_persistent_context(profile,channel="msedge",headless=True,args=["--remote-debugging-port=0","--remote-debugging-address=127.0.0.1"],viewport={"width":1440,"height":900},accept_downloads=False,service_workers="block")
            stack.callback(B.close_quiet,ctx)
        else:
            browser=pw.chromium.launch(channel="msedge",headless=not interactive)
            stack.callback(B.close_quiet,browser)
            ctx=browser.new_context(viewport={"width":1440,"height":900},accept_downloads=False,service_workers="block")
            stack.callback(B.close_quiet,ctx)
        if interactive:ctx.add_init_script(B.INIT)
        if graphics:ctx.add_init_script(G.INIT)
        def routing(r):
            try:allowed=origin(r.request.url) in approved and (not r.request.is_navigation_request() or origin(r.request.url)==base)
            except (ValueError,TypeError):allowed=False
            if not interactive and r.request.method not in ("GET","HEAD"):allowed=False
            if allowed:r.continue_()
            else:
                data["blocked_requests"]+=1
                r.abort()
        ctx.route("**/*",routing)
        def websocket_route(ws):
            try:allowed=interactive and origin(ws.url.replace("wss://","https://",1).replace("ws://","http://",1))==base
            except ValueError:allowed=False
            if allowed:
                if len(data["websockets"])<50:data["websockets"].append({"route":route_name(ws.url.replace("wss://","https://",1).replace("ws://","http://",1),base),"mode":"observed connection; no messages"})
                ws.connect_to_server()
            else:ws.close()
        ctx.route_web_socket("**/*",websocket_route)
        def response(r):
            if len(data["network"])>=MAX_NETWORK:return
            try:
                if origin(r.url) not in approved:return
                typ=r.request.resource_type
                row={"method":r.request.method,"route":rn(r.url),"status":r.status,"type":typ}
                # Optional small JSON schema sample, no response values persisted.
                row["mime"]=r.headers.get("content-type","").split(";")[0] if r.headers.get("content-type","").split(";")[0] in ("application/json","text/html","application/javascript","text/javascript","text/css","application/wasm","image/png","image/svg+xml") else "other"
                data["network"].append(row)
            except Exception:pass
        ctx.on("response",response)
        # Process completed requests rather than blocking inside the response event.
        # Compressed responses use bounded declared transfer size and decoded-size checks.
        def finished(req):
            nonlocal pending_bytes
            try:
                r=req.response()
                if not r or origin(r.url) not in approved:return
                typ=req.resource_type
                want_script=typ=="script"
                want_json=observe_schema and typ in ("xhr","fetch") and "application/json" in r.headers.get("content-type","")
                want_wasm="application/wasm" in r.headers.get("content-type","") or urlsplit(r.url).path.lower().endswith(".wasm")
                if not(want_script or want_json or want_wasm):return
                h=r.headers;length=h.get("content-length","")
                cap=(8 if analysis_depth=="extended" else 4 if analysis_depth=="deep" else 2)*1024*1024 if want_script else 4*1024*1024 if want_wasm else 65536
                if not length.isdigit():
                    try:length=str(req.sizes().get("responseBodySize",0))
                    except Exception:length=""
                if not length.isdigit() or not 0<int(length)<=cap:
                    if want_script and len(data["script_skips"])<30:data["script_skips"].append({"route":rn(r.url),"reason":"unknown or excessive declared transfer size"})
                    return
                raw=r.body()
                if len(raw)>cap:
                    if want_script and len(data["script_skips"])<30:data["script_skips"].append({"route":rn(r.url),"reason":"decoded body exceeds limit"})
                    return
                if want_wasm:
                    digest=hashlib.sha256(raw).hexdigest()
                    if len(pending_wasm)<8:pending_wasm[digest]=(rn(r.url),raw)
                    return
                if want_script:
                    digest=hashlib.sha256(raw).hexdigest()
                    if digest in pending_scripts:
                        if len(delivered)<300 or r.url in delivered:delivered.setdefault(r.url,set()).add(digest)
                        data["duplicate_scripts"]+=1;return
                    if len(pending_scripts)>=budget[0] or pending_bytes+len(raw)>budget[1]:
                        if len(data["script_skips"])<30:data["script_skips"].append({"route":rn(r.url),"reason":"session script budget"})
                        return
                    pending_scripts[digest]=(rn(r.url),raw)
                    if len(delivered)<300:delivered.setdefault(r.url,set()).add(digest)
                    pending_bytes+=len(raw)
                elif want_json:
                    for row in reversed(data["network"]):
                        if row["route"]==rn(r.url) and row["method"]==req.method and row["status"]==r.status:
                            row["schema"]=schema(json.loads(raw));break
            except Exception:
                if len(data["script_skips"])<30 and req.resource_type=="script":data["script_skips"].append({"route":rn(req.url),"reason":"body or parser unavailable"})
        ctx.on("requestfinished",finished)
        page=ctx.pages[0] if profile and ctx.pages else ctx.new_page()
        try:
            progress("Opening isolated Edge browser")
            page.goto(url,wait_until="domcontentloaded",timeout=25000)
            page.wait_for_timeout(900)
            if origin(page.url)!=base:raise ValueError("Navigation left the authorized origin")
            if graphics:data["graphics"]=G.sample(page)
            if adaptive:
                detected=bool(data["graphics"].get("contexts") or data["graphics"].get("canvases"))
                runtime=interactive and runtime_requested
                visual=interactive and visual_requested and detected
                data["visual_enabled"]=visual
                data["adaptive_decisions"].append({"stage":"module selection","canvas_detected":detected,"runtime":runtime,"visual":visual,"schema_sampling":observe_schema,"preset_ceiling":analysis_depth})
                progress("Adaptive: "+("canvas application" if detected else "DOM application")+"; "+analysis_depth+" budget ceiling")

            if interactive:
                if combined:
                    for name,w,h in VIEWPORTS if responsive else VIEWPORTS[:1]:
                        if stop():break
                        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(350)
                        data["snapshots"].append(snapshot(page,base,name,rn))
                    page.set_viewport_size({"width":1440,"height":900});page.wait_for_timeout(300)
                start=time.monotonic();last=page.url;last_snapshot=0
                storage=collections.Counter();cdp=B.storage_attach(ctx,page,storage,data["storage_shapes"] if storage_shapes else None)
                if runtime and cdp:
                    profiler=FI.Runtime(cdp,delivered);profiler.start()
                previous=snapshot(page,base,"interactive state 1",rn)
                data["snapshots"].append(previous)
                before=page.evaluate(B.STATE);page.evaluate(B.READ)
                gprev=G.sample(page) if graphics else {};pixels=None;visual_at=0
                if visual:pixels,_=G.visual(page,None)
                pending_events=[];pending_mutations=collections.Counter();last_change=time.monotonic()
                progress("Recording ready: actions, functional keys, structural changes and storage operations")
                if _fixture_driver:_fixture_driver(page,0)
                step=0
                while not stop() and time.monotonic()-start<duration and not page.is_closed():
                    try:
                        page.wait_for_timeout(250)
                        if origin(page.url)!=base:continue
                        sample=page.evaluate(B.READ)
                        new=B.clean_events(sample.get("events",[]),rn(page.url),time.monotonic()-start)
                        remaining=MAX_EVENTS-len(data["events"]);new=new[:max(0,remaining)]
                        data["events"].extend(new);pending_events.extend(new)
                        pending_mutations.update({k:max(0,min(100000,v)) for k,v in sample.get("mutations",{}).items() if k in ("added","removed","text_changes","attribute_changes") and isinstance(v,int) and v>0})
                        after=page.evaluate(B.STATE);delta=B.changes(before,after);nav=page.url!=last
                        gnow=G.sample(page) if graphics else {};gdelta=G.delta(gprev,gnow);vchange=None
                        if graphics and gnow:data["graphics"]=gnow
                        if adaptive and visual_requested and not visual and gnow.get("canvases"):
                            visual=True;data["visual_enabled"]=True
                            data["adaptive_decisions"].append({"stage":"late canvas detection","visual":True})
                            pixels,_=G.visual(page,None)
                        if visual and gnow.get("canvases") and (new or gdelta) and time.monotonic()-visual_at>=0.75:
                            pixels,vchange=G.visual(page,pixels);visual_at=time.monotonic()
                        # Only treat action-associated rendering as behavior, not idle animation frames.
                        active_graphics=bool(pending_events and (gdelta or (vchange is not None and vchange>0.2)))
                        if not pending_events and set(delta)<= {"visible_buttons"}:delta={}
                        gprev=gnow
                        if new or delta or nav or pending_mutations: last_change=time.monotonic() if new else last_change
                        if profiler and profiler.active:
                            trusted=any(e.get("trusted_user_event") for e in pending_events)
                            profiler.sample([len(data["behavior"])+1] if trusted and len(data["behavior"])<150 else [],idle=not trusted)
                        if (pending_events or delta or nav or storage or pending_mutations or active_graphics) and (delta or nav or storage or active_graphics or time.monotonic()-last_change>=0.35):
                            outcome=B.classify(pending_events,delta,pending_mutations,storage,nav)
                            if active_graphics:
                                kinds={e["kind"] for e in pending_events};keys={e.get("key") for e in pending_events}
                                if keys&{"Undo","Redo"}:outcome="undo/redo-associated rendering change"
                                elif "drag" in kinds:outcome="drag-associated rendering activity"
                                elif "wheel" in kinds:outcome="wheel-associated rendering activity"
                                else:outcome="interaction-associated rendering activity"
                            elif delta.get("visible_dialogs"):outcome="dialog visibility changed"
                            if len(data["behavior"])<150:
                                row={"elapsed_s":round(time.monotonic()-start,1),"events":pending_events[-10:],"delta":delta,"mutations":dict(pending_mutations),"storage_operations":dict(storage),"route":rn(page.url),"outcome":outcome,"render_operations":gdelta if active_graphics else {},"visual_changed_percent":vchange,"association":"temporal; not proven handler causality"}
                                data["behavior"].append(row)
                                if B.meaningful(row) and (not adaptive or pending_events or nav or delta.get("visible_dialogs")):
                                    progress("Observed: "+outcome)
                                    if len(data["snapshots"])<snapshot_limit:
                                        current=snapshot(page,base,"interactive state "+str(len(data["snapshots"])+1),rn)
                                        data["transitions"].append({"from":previous["label"],"to":current["label"],"difference":I.diff(previous,current),"outcome":outcome})
                                        data["snapshots"].append(current);previous=current
                            for k,v in storage.items():data["storage_operations"][k]=data["storage_operations"].get(k,0)+v
                            before=after;last=page.url;pending_events=[];pending_mutations.clear();storage.clear();last_change=time.monotonic()
                        step+=1
                        if _fixture_driver:_fixture_driver(page,step)
                    except Exception as ex:
                        if page.is_closed() or type(ex).__name__=="TargetClosedError":break
                        data["observation_errors"]=data.get("observation_errors",0)+1
                if page.is_closed():data["status"]="browser closed; captured evidence preserved"
                elif stop():data["status"]="recording finished by user"
                elif time.monotonic()-start>=duration:data["status"]="session time limit reached"
                if pending_events and len(data["behavior"])<150:
                    data["behavior"].append({"events":pending_events[-10:],"outcome":"no meaningful change observed","delta":{},"mutations":dict(pending_mutations),"storage_operations":{},"association":"session ended before further evidence"})
                if profiler:
                    if not page.is_closed():profiler.stop()
                    data["runtime"]=profiler.latest
                if cdp:B.close_quiet(cdp,"detach")
            else:
                for name,w,h in VIEWPORTS if responsive else VIEWPORTS[:1]:
                    if stop():data["status"]="stopped";break
                    page.set_viewport_size({"width":w,"height":h})
                    page.wait_for_timeout(400)
                    progress("Inspecting "+name+" layout")
                    data["snapshots"].append(snapshot(page,base,name,rn))
                    if screenshots:
                        try:
                            vis=folder/"local-screenshots";vis.mkdir(exist_ok=True)
                            page.screenshot(path=str(vis/(name+".png")),animations="disabled",mask=[page.locator("input,textarea,select,[contenteditable],iframe")],timeout=10000)
                        except Exception:pass
                # Visit only explicitly approved same-origin public paths, no guessed routes.
                if crawl_limit>1:
                    current=urlsplit(url)
                    visited={urlsplit(page.url).path}
                    for path in sorted(approved[base]):
                        if stop() or len(visited)>=crawl_limit:break
                        if path in visited:continue
                        dest=current.scheme+"://"+current.netloc+path
                        try:
                            page.goto(dest,wait_until="domcontentloaded",timeout=20000)
                            if origin(page.url)!=base:raise ValueError("origin changed")
                            page.wait_for_timeout(500)
                            data["snapshots"].append(snapshot(page,base,"approved page "+str(len(visited)+1),rn));visited.add(path)
                        except Exception:data["ledger"].append({"stage":"approved page "+path,"status":"INCOMPLETE","detail":"navigation or snapshot failed"})
                if profile and not stop():
                    progress("Collecting optional passive REA browser evidence")
                    data["rea"]=rea_overview(ctx,page,profile)
            if graphics and not page.is_closed():
                final_graphics=G.sample(page)
                if final_graphics:data["graphics"]=final_graphics
        except Exception as ex:
            # Do not export exception text (it may contain a full private URL).
            data["status"]="browser closed; captured evidence preserved" if interactive and type(ex).__name__=="TargetClosedError" else "partial: "+type(ex).__name__
            progress("Observation incomplete; review local coverage")
    for digest,(route,raw) in pending_wasm.items():
        progress("Inspecting observed WebAssembly module")
        data["wasm"].append(G.wasm_summary(raw,route,wasm_rea))
    pending_wasm.clear()
    # Defer CPU-heavy syntax parsing until browser interaction has ended.
    deadline=time.monotonic()+180
    for digest,(route,raw) in pending_scripts.items():
        progress("Analyzing unique JavaScript bundle "+str(len(data["scripts"])+1))
        item={"route":route,"sha256":digest,**script_summary(raw),"ast":A.parse(raw,analysis_depth,adaptive,I.ast_summary,progress,lambda:time.monotonic()<deadline)}
        inline=I.inline_map(raw)
        if inline:item["inline_source_map"]=inline
        item["attribution"]=I.attribution(item,inline)
        item["function_provenance"]=FI.classify_sources(raw,item["ast"].get("anonymous_functions",[]))
        if adaptive:data["adaptive_decisions"].append({"stage":"script budget","script_sha256":digest,"attempts":item["ast"].get("attempts",[])})
        data["scripts"].append(item)
    if profiler:
        data["function_intelligence"]=profiler.resolve(data["scripts"],data["behavior"])
        data["runtime"]=profiler.latest
    # Numeric source positions are transient mapping inputs, not exported.
    for item in data["scripts"]:
        for f in item["ast"].get("anonymous_functions",[]):
            for key in ("start","end","loc_start","loc_end"):f.pop(key,None)
    pending_scripts.clear();delivered.clear()
    for n,mp in enumerate(source_maps[:8]):
        try:
            p=Path(mp)
            row=I.source_map(p.read_bytes()) if p.stat().st_size<=2*1024*1024 else {"status":"size limit"}
        except Exception:row={"status":"file unavailable"}
        data["source_maps"].append({"approved_local_map":n+1,**row})
    data["application_class"]=G.classify_app(data)
    graphic_features=G.feature_rows(data)
    data["features"]=I.features(data) if graphic_features is None else graphic_features
    A.correlate(data)
    data["implementation_proposal"]=A.architecture(data)
    data["ledger"] += [
      {"stage":"Browser page structure","status":"PASS" if data["snapshots"] else "INCOMPLETE","detail":str(len(data["snapshots"]))+" snapshots"},
      {"stage":"Semantic hierarchy and CSS","status":"PASS" if any(x.get("detail",{}).get("tree") for x in data["snapshots"]) else "INCOMPLETE","detail":"bounded component inventory"},
      {"stage":"Network observation","status":"PASS" if data["network"] else "INCOMPLETE","detail":str(len(data["network"]))+" requests; "+str(data["blocked_requests"])+" blocked"},
      {"stage":"JavaScript syntax trees","status":"PASS" if data["scripts"] and all(x["ast"].get("status")=="observed" and not x["ast"].get("truncated") for x in data["scripts"]) and not data["script_skips"] else "INCOMPLETE" if data["scripts"] or data["script_skips"] else "SKIPPED","detail":str(len(data["scripts"]))+" scripts; "+str(len(data["script_skips"]))+" skipped"},
      {"stage":"JSON schemas","status":"PASS" if any("schema" in x for x in data["network"]) else "INCOMPLETE" if observe_schema and any(x.get("mime")=="application/json" for x in data["network"]) else "SKIPPED","detail":"allowlisted shape samples only; no eligible response may be present"},
      {"stage":"Source maps","status":"PASS" if any(x.get("status")=="observed" for x in data["source_maps"]) or any(x.get("inline_source_map",{}).get("status")=="observed" for x in data["scripts"]) else "INCOMPLETE" if source_maps else "SKIPPED","detail":"inline or explicitly selected local maps only"},
      {"stage":"Storage metadata","status":"PASS" if data["snapshots"] else "SKIPPED","detail":"counts and code clues, no keys/values"},
      {"stage":"Responsive comparison","status":"PASS" if (not interactive or combined) and responsive and sum(s["label"] in ("desktop","tablet","mobile") for s in data["snapshots"])>=3 else "INCOMPLETE" if (not interactive or combined) and responsive else "SKIPPED","detail":"viewport snapshots"},
      {"stage":"Additional pages","status":"PASS" if not interactive and crawl_limit>1 and any(x["label"].startswith("approved page") for x in data["snapshots"]) else "INCOMPLETE" if not interactive and crawl_limit>1 else "SKIPPED","detail":"explicit public paths only"},
      {"stage":"REA passive inspection","status":"PASS" if data.get("rea",{}).get("status")=="observed" else "INCOMPLETE" if rea and not interactive else "SKIPPED","detail":"structural counts only"},
      {"stage":"Interactive transitions","status":"PASS" if any(B.meaningful(x) and any(e["trusted_user_event"] for e in x["events"]) for x in data["behavior"]) else "INCOMPLETE" if interactive else "SKIPPED","detail":str(len(data["events"]))+" events; "+str(sum(B.meaningful(x) for x in data["behavior"]))+" change groups"},
      {"stage":"Runtime coverage","status":"PASS" if data["runtime"] else "INCOMPLETE" if runtime and interactive else "SKIPPED","detail":"optional executed-range counts; no script source or function names"},
      {"stage":"Function attribution","status":"PASS" if any(sum(v for k,v in x.get("function_provenance",{}).get("counts",{}).items() if k!="unresolved") for x in data["scripts"]) else "SKIPPED","detail":"inline source-map path candidates; unresolved functions retained"},
      {"stage":"Event-linked function observations","status":"PASS" if data.get("function_intelligence",{}).get("groups") else "INCOMPLETE" if runtime and interactive else "SKIPPED","detail":"exact delivered-script identity and extent; temporal windows only"},
      {"stage":"Graphics rendering","status":"PASS" if data["graphics"].get("contexts") else "INCOMPLETE" if graphics and data["graphics"].get("canvases") else "SKIPPED","detail":"observed context and aggregate calls only"},
      {"stage":"Visual change samples","status":"PASS" if any(x.get("visual_changed_percent") is not None for x in data["behavior"]) else "INCOMPLETE" if visual and interactive else "SKIPPED","detail":"downsampled canvas screenshot comparison, no pixels exported"},
      {"stage":"WebAssembly artifacts","status":"PASS" if data["wasm"] and all(x.get("structural_status")=="observed" for x in data["wasm"]) else "INCOMPLETE" if data["wasm"] else "SKIPPED","detail":"observed delivered modules only"},
      {"stage":"REA WebAssembly provider","status":"PASS" if data["wasm"] and all(x.get("rea_status")=="completed" for x in data["wasm"]) else "INCOMPLETE" if wasm_rea and data["wasm"] else "SKIPPED","detail":"WABT required; see graphics.json"},
      {"stage":"Adaptive policy","status":"PASS" if adaptive and data["adaptive_decisions"] else "INCOMPLETE" if adaptive else "SKIPPED","detail":"bounded module selection and script budget retries"},
      {"stage":"Storage shape sampling","status":"PASS" if data["storage_shapes"] else "SKIPPED","detail":"bounded anonymous JSON type counts; no keys or values"},
      {"stage":"Local screenshots","status":"PASS" if list((folder/"local-screenshots").glob("*.png")) else "INCOMPLETE" if screenshots and not interactive else "SKIPPED","detail":"excluded from base ZIP"},
    ]
    data["limits"]={"max_snapshots":snapshot_limit,"max_requests":MAX_NETWORK,"max_events":MAX_EVENTS,"blocked_requests":data["blocked_requests"]}
    return WP.write_package(folder,data)
