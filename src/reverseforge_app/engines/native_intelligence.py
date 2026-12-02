"""Native static subsystem candidates from saved Ghidra inventory, never executes target."""
import collections,json,hashlib
from reverseforge_app.engines import deep_evidence as DE
MAX=30000
def classify_inventory(raw):
    funcs={};signals=collections.defaultdict(lambda:collections.defaultdict(collections.Counter));end=None;meta=False
    capped=False
    def add(fid,kind,value):
        value=DE.safe(value)
        if not value:return
        for group in DE.classify(value):
            signals[fid][group][kind]+=1
    for line in raw.splitlines():
        if not line.strip():continue
        if len(line)>1024*1024:raise ValueError("Inventory record exceeds limit")
        r=json.loads(line)
        if not isinstance(r,dict):continue
        k=r.get("kind")
        if k=="meta":meta=True
        elif k=="end":end=r
        elif k=="function":
            fid=r.get("id")
            if not isinstance(fid,str):continue
            if len(funcs)>=MAX:capped=True;continue
            funcs[fid]=bool(r.get("thunk"))
            add(fid,"symbol clue",r.get("name",""))
        elif k=="call":
            fid=r.get("from")
            if fid in funcs:add(fid,"external call clue" if r.get("external") is True else "direct call clue",r.get("name",""))
        elif k=="string":
            refs=r.get("refs",[])
            if isinstance(refs,list):
                for fid in refs[:100]:
                    if isinstance(fid,str) and fid in funcs:add(fid,"literal category clue",r.get("value",""))
    if not meta or end is None:raise ValueError("Inventory lacks completion marker")
    rows=[];groups=collections.Counter();classified=0
    for fid,thunk in funcs.items():
        roles=signals.get(fid,{})
        ranked=sorted(roles,key=lambda g:(-sum(roles[g].values()),g))
        groups.update(ranked)
        if ranked:classified+=1
        rows.append({"id":fid,"origin":"thunk candidate" if thunk else "internal procedure; origin unresolved",
                     "roles":[{"category":g,"signal_counts":dict(roles[g])} for g in ranked]})
    return {"inventory_sha256":hashlib.sha256(raw).hexdigest(),"procedures":len(rows),"classified":classified,
            "unclassified":len(rows)-classified,"category_counts":dict(groups),"partial":capped or any(end.get(k) for k in ("function_cap","string_cap","edge_cap")),
            "functions":rows,"limits":"Overlapping subsystem candidates from symbol, direct-call and filtered literal categories; no literal values exported. Internal does not imply application-owned; bundled code remains unresolved. Static only; no UI-event-to-function mapping or proof of runtime execution."}
