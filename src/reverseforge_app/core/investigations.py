"""Local investigation sessions. Imports are untrusted data, never executed."""
from pathlib import Path
from datetime import datetime, timezone
import collections,hashlib,json,os,re,tempfile,uuid,zipfile
from reverseforge_app.core import engine as E
from reverseforge_app.engines import native_intelligence as NI
from reverseforge_app.core import relationship_intelligence as RI

MAX_BYTES=64*1024*1024
MAX_NODES=30000
MAX_EDGES=100000
MAX_RUNS=100
MAX_PROJECT_BYTES=512*1024*1024
HEX=re.compile(r"^[0-9a-f]{32}$")
def now():return datetime.now(timezone.utc).isoformat(timespec="microseconds")
def label(x,limit=160):
    return "".join(c for c in str(x)[:limit] if c.isprintable())
def obj(x):return x if isinstance(x,dict) else {}
def seq(x):return x if isinstance(x,list) else []
def ident(x):
    if type(x) in (str,int):return label(x,100)
    return ""
def atomic(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=path.parent,prefix=".write-")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)
def raw_file(path,limit=None):
    if limit is None:limit=MAX_BYTES
    with Path(path).open("rb") as f:b=f.read(limit+1)
    if len(b)>limit:raise ValueError("Evidence exceeds the bounded import size")
    return b
def read_json(path,limit=MAX_BYTES):return json.loads(raw_file(path,limit))
def evidence_input(path):
    p=Path(path)
    if p.is_dir():p=p/"evidence.json"
    if p.suffix.lower()==".zip":
        with zipfile.ZipFile(p) as z:
            entries=[i for i in z.infolist() if i.filename=="evidence.json"]
            if len(entries)!=1 or entries[0].file_size>MAX_BYTES:raise ValueError("Expected exactly one bounded evidence.json entry")
            with z.open(entries[0]) as f:raw=f.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:raise ValueError("Evidence exceeds import limit")
        return "web",raw
    if p.suffix.lower()==".jsonl":return "native",raw_file(p)
    if p.suffix.lower()==".json":return "web",raw_file(p)
    raise ValueError("Choose a ReverseForge evidence.json, web handoff ZIP, or native inventory JSONL")

class Graph:
    def __init__(self,kind):
        self.kind=kind;self.nodes={};self.edges=set();self.incoming=collections.defaultdict(set);self.outgoing=collections.defaultdict(set)
        self.relationships=None;self.capped=False;self.partial=False;self.features=[];self.coverage=[];self.scripts=[];self.behaviors=[]
    def node(self,key,name,group,detail="",source=""):
        if key in self.nodes:return
        if len(self.nodes)>=MAX_NODES:self.capped=True;return
        self.nodes[key]={"id":key,"name":label(name),"group":label(group),"detail":label(detail,600),"source":label(source,160)}
    def edge(self,a,b):
        if a not in self.nodes or b not in self.nodes:return
        if (a,b) in self.edges:return
        if len(self.edges)>=MAX_EDGES:self.capped=True;return
        self.edges.add((a,b));self.outgoing[a].add(b);self.incoming[b].add(a)
    def summary(self):
        return {"kind":self.kind,"nodes":len(self.nodes),"edges":len(self.edges),"features":len(self.features),
                "supported":sum(x.get("confidence")=="behavior-supported candidate" for x in self.features),
                "scripts":len(self.scripts),"partial":self.partial or self.capped,
                "groups":dict(collections.Counter(n["group"] for n in self.nodes.values()))}
    def intelligence(self):
        if self.relationships is None:self.relationships=RI.analyze(self)
        return self.relationships
    def search(self,query="",group="All groups",limit=1000):
        q=query.casefold().split()
        out=[];relationships=self.intelligence()["functions"]
        for k,n in self.nodes.items():
            r=relationships.get(k,{})
            if group!="All groups" and n["group"]!=group and r.get("category")!=group:continue
            hay=(" ".join(n.values())+" "+r.get("category","")+" "+r.get("basis","")).casefold()
            if all(x in hay for x in q):
                out.append(n)
                if len(out)>=limit:break
        return out
    def neighbors(self,key,limit=12):
        return sorted(self.incoming[key])[:limit],sorted(self.outgoing[key])[:limit]

def parse_web(raw):
    d=json.loads(raw)
    if not isinstance(d,dict) or not isinstance(d.get("scripts"),list) or not isinstance(d.get("snapshots"),list) or not isinstance(d.get("ledger"),list):
        raise ValueError("Not a ReverseForge structured web evidence record")
    g=Graph("web")
    if len(d["scripts"])>100:g.capped=True
    for i,s in enumerate(d["scripts"][:100],1):
        s=obj(s);a=obj(s.get("ast"));prefix=f"S{i}"
        digest=label(s.get("sha256",""),64)
        g.scripts.append({"id":prefix,"sha256":digest,"route":label(s.get("route",""),160),"status":label(a.get("status","unknown"))})
        g.node(prefix,prefix+" script scope","Script scope",f"SHA-256: {digest}; {a.get('status','unknown')}",prefix)
        if a.get("status")!="observed" or a.get("truncated") or len(seq(a.get("anonymous_functions")))>MAX_NODES or len(seq(a.get("name_match_edges")))>MAX_EDGES:g.partial=True
        for f in seq(a.get("anonymous_functions"))[:MAX_NODES]:
            f=obj(f);k=ident(f.get("id"))
            if not k:continue
            apis=", ".join(label(v,40) for v in seq(f.get("api_indicators"))[:30])
            g.node(prefix+":"+k,"Function "+k,f.get("semantic_label") or "unclassified",(apis or "No classified API indicator")+" | Provenance: "+label(f.get("provenance","unresolved")),prefix)
        for e in seq(a.get("name_match_edges"))[:MAX_EDGES]:
            e=obj(e);x=ident(e.get("from"));y=ident(e.get("to"))
            if x and y:g.edge(prefix if x=="0" else prefix+":"+x,prefix+":"+y)
    for x in d["ledger"][:100]:
        x=obj(x);g.coverage.append({"stage":label(x.get("stage","")),"status":label(x.get("status","")),"detail":label(x.get("detail",""),500)})
        if x.get("status") in ("INCOMPLETE","FAILED","CANCELLED"):g.partial=True
    for i,x in enumerate(seq(d.get("behavior"))[:150],1):
        x=obj(x);g.behaviors.append({"id":i,"outcome":label(x.get("outcome","")),"route":label(x.get("route","")),"tool":label(x.get("active_tool_candidate",""))})
    digests={x["sha256"]:x["id"] for x in g.scripts}
    for i,x in enumerate(seq(d.get("behavior"))[:150]):
        links=[];observations=[]
        for r in seq(obj(x).get("runtime_function_candidates"))[:100]:
            r=obj(r);prefix=digests.get(r.get("script_sha256"));fid=ident(r.get("function_id"))
            key=(prefix+":"+fid) if prefix and fid else ""
            if key in g.nodes:
                links.append(key)
                observations.append({"id":key,"calls_in_sample":r.get("calls_in_sample") if type(r.get("calls_in_sample"))==int else None,"also_seen_idle":r.get("also_seen_idle") is True})
                if "observed in action window" not in g.nodes[key]["detail"]:g.nodes[key]["detail"]=label(g.nodes[key]["detail"]+" | observed in action window",600)
        g.behaviors[i]["functions"]=links;g.behaviors[i]["function_observations"]=observations
    # Older reports retain only the top 100 matches. Re-rank only those available.
    rel=g.intelligence()["functions"]
    semantic={k:r["category"] for k,r in rel.items() if r["basis"]!="unresolved"}
    hubs={k for k,r in rel.items() if r["hub"]}
    groups=[{o["id"] for o in b["function_observations"]} for b in g.behaviors if b["function_observations"]]
    idle={o["id"] for b in g.behaviors for o in b["function_observations"] if o["also_seen_idle"]}
    for b in g.behaviors:
        obs={o["id"]:o for o in b["function_observations"]}
        refs={k:max(0,min(1000000,o["calls_in_sample"] or 0)) for k,o in obs.items()}
        ranks=RI.rank_action(refs,groups,idle,semantic,hubs,RI.preferred_roles({"outcome":b["outcome"],"active_tool_candidate":b["tool"]}))
        b["ranked_functions"]=[dict(obs[k],rank_score=score,listed_group_frequency=freq) for k,_,score,freq in ranks[:20]]
    for x in seq(d.get("features"))[:1000]:
        x=obj(x);refs=[v for v in seq(x.get("behavior_groups")) if type(v)==int and 1<=v<=len(g.behaviors)]
        g.features.append({"name":label(x.get("candidate","")),"route":label(x.get("route","")),"confidence":label(x.get("confidence","candidate")),"evidence":label(x.get("evidence",""),600),"validation":label(x.get("validation",""),600),"groups":refs})
    return g

def parse_native(raw):
    g=Graph("native");calls=[];end=None;meta=False
    for line in raw.splitlines():
        if not line.strip():continue
        if len(line)>1024*1024:raise ValueError("Oversized inventory record")
        x=obj(json.loads(line));kind=x.get("kind")
        if kind=="meta":meta=True
        elif kind=="function":
            k=ident(x.get("id"))
            if k:g.node(k,x.get("name") or k,"Thunk" if x.get("thunk") else "Native procedure","Static Ghidra inventory", "native inventory")
        elif kind=="call":
            if len(calls)>=MAX_EDGES:g.capped=True;continue
            a,b=ident(x.get("from")),ident(x.get("to"))
            if a and b:calls.append((a,b,label(x.get("name","")),x.get("external") is True))
        elif kind=="end":end=x
    if not meta or end is None:raise ValueError("Native inventory requires metadata and a completion marker")
    for a,b,name,ext in calls:
        if ext and b not in g.nodes:g.node(b,name or b,"External interface","Direct external reference","native inventory")
        g.edge(a,b)
    classified=NI.classify_inventory(raw)
    for row in classified["functions"]:
        n=g.nodes.get(row["id"])
        if not n:continue
        roles=row["roles"]
        if roles:
            n["group"]=label(roles[0]["category"])
            n["detail"]=label("Static categories: "+", ".join(x["category"] for x in roles)+" | "+row["origin"],600)
    g.partial=classified["partial"]
    g.coverage=[{"stage":"Native procedure inventory","status":"INCOMPLETE" if g.partial or g.capped else "OBSERVED","detail":"Static direct references only; no execution or recovered algorithms"}]
    return g
def graph_for(kind,raw):
    if kind=="web":return parse_web(raw)
    if kind=="native":return parse_native(raw)
    raise ValueError("Unknown investigation type")

class Store:
    def __init__(self,root=None):
        self.root=Path(root or E.WORK/"investigations");self.root.mkdir(parents=True,exist_ok=True)
    def project(self,pid):
        if not isinstance(pid,str) or not HEX.fullmatch(pid):raise ValueError("Invalid project ID")
        p=self.root/pid
        if p.is_symlink() or not (p/"project.json").is_file():raise ValueError("Project unavailable")
        return p
    def list(self):
        out=[]
        for p in self.root.iterdir():
            if p.is_symlink() or not HEX.fullmatch(p.name):continue
            try:
                x=read_json(p/"project.json",128*1024)
                if x.get("id")==p.name and x.get("schema")==1:out.append(x)
            except (OSError,ValueError,AttributeError):continue
        return sorted(out,key=lambda x:x.get("created",""),reverse=True)
    def create(self,name):
        name=label(name).strip()
        if not name:raise ValueError("Enter a project name")
        pid=uuid.uuid4().hex;p=self.root/pid;p.mkdir()
        (p/"runs").mkdir();atomic(p/"project.json",{"schema":1,"id":pid,"name":name,"created":now(),"notes":""})
        return pid
    def metadata(self,pid):return read_json(self.project(pid)/"project.json",128*1024)
    def notes(self,pid,text):
        if len(text)>20000:raise ValueError("Notes are limited to 20,000 characters")
        p=self.project(pid)/"project.json";d=read_json(p,128*1024);d["notes"]=text;atomic(p,d)
    def runs(self,pid):
        p=self.project(pid)/"runs";out=[]
        for x in p.iterdir():
            if x.is_symlink() or not HEX.fullmatch(x.name):continue
            try:
                d=read_json(x/"run.json",128*1024)
                if d.get("id")==x.name:out.append(d)
            except (OSError,ValueError,AttributeError):continue
        return sorted(out,key=lambda x:(x["created"],x["id"]),reverse=True)
    def attach(self,pid,path,title=""):
        root=self.project(pid)/"runs";runs=self.runs(pid);kind,raw=evidence_input(path)
        sha=hashlib.sha256(raw).hexdigest()
        for r in runs:
            if r["sha256"]==sha:return r["id"],False
        if len(runs)>=MAX_RUNS or sum(r["bytes"] for r in runs)+len(raw)>MAX_PROJECT_BYTES:raise ValueError("Project run or storage limit reached")
        graph=graph_for(kind,raw);rid=uuid.uuid4().hex
        record={"id":rid,"created":now(),"title":label(title).strip() or kind.title()+" analysis","kind":kind,"sha256":sha,"bytes":len(raw),"summary":graph.summary()}
        # Commit a complete immutable run directory; no extraction of archive entries.
        with tempfile.TemporaryDirectory(dir=root,prefix=".pending-") as td:
            p=Path(td);(p/"evidence.data").write_bytes(raw);atomic(p/"run.json",record)
            os.rename(p,root/rid)
        return rid,True
    def load(self,pid,rid):
        if not isinstance(rid,str) or not HEX.fullmatch(rid):raise ValueError("Invalid run ID")
        p=self.project(pid)/"runs"/rid
        if p.is_symlink():raise ValueError("Unexpected run path")
        r=read_json(p/"run.json",128*1024);raw=raw_file(p/"evidence.data")
        if hashlib.sha256(raw).hexdigest()!=r["sha256"]:raise ValueError("Evidence integrity mismatch")
        return r,graph_for(r["kind"],raw)
    def compare(self,pid,older,newer):
        a,ga=self.load(pid,older);b,gb=self.load(pid,newer)
        if a["kind"]!=b["kind"]:raise ValueError("Compare sessions of the same evidence type")
        x,y=ga.summary(),gb.summary()
        return {"before":a["title"],"after":b["title"],"counts":{k:{"before":x[k],"after":y[k],"delta":y[k]-x[k]} for k in ("nodes","edges","features","supported","scripts")},"before_partial":x["partial"],"after_partial":y["partial"],"matching_script_digests":len({s["sha256"] for s in ga.scripts if re.fullmatch("[0-9a-f]{64}",s["sha256"])}&{s["sha256"] for s in gb.scripts}),"limits":"Counts only. Different scopes/budgets change counts; no cross-run function identity or causal equivalence inferred."}
