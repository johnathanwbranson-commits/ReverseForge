"""Static module follow-up candidates and privacy-bounded native evidence bundles."""
import json,re,hashlib,zipfile,os,tempfile
from pathlib import Path
from reverseforge_app.core import investigations as J
from reverseforge_app.engines import deep_evidence as DE
HEX=re.compile("[0-9a-f]{64}")
def safe_name(s):
    return s if isinstance(s,str) and re.fullmatch(r"[A-Za-z0-9_.+-]{1,120}\.(?:dll|exe|pyd)",s,re.I) else "unidentified module"
def prioritize(related,root_machine=None):
    rows=[]
    for x in related.get("inspected",[])[:8]:
        name=safe_name(x.get("name"))
        if name=="unidentified module" or not HEX.fullmatch(str(x.get("sha256",""))):continue
        relation=x.get("relationship","")
        base=10 if relation=="static import" else 6 if "literal" in relation else 1
        compatible=not root_machine or not x.get("machine") or x["machine"].lower()==root_machine.lower()
        # Export clues relevant to an archive engine are stronger than generic COM registration.
        examples=[n for n in x.get("export_examples",[])[:100] if isinstance(n,str) and DE.safe(n)]
        engine_exports=[n for n in examples if re.search(r"Create(?:Encoder|Decoder|Object)|Get(?:Handler|Method|NumberOfFormats|NumberOfMethods|Hashers)",n,re.I)]
        score=base+min(5,len(engine_exports))+min(2,max(0,int(x.get("exports_count",0)))/10)
        if not compatible:score-=10
        rows.append({"name":name,"sha256":x["sha256"],"relationship":relation,"machine":x.get("machine"),"architecture_match":compatible,"priority_score":round(score,2),"engine_export_clues":len(engine_exports),"export_count":x.get("exports_count",0),"feature_matches":x.get("feature_matches",{}),"reason":"Static import / literal / sibling evidence, engine export clues, architecture compatibility. Not actual runtime loading."})
    return sorted(rows,key=lambda x:(-x["priority_score"],x["name"]))
def module_graph(path):
    raw=J.raw_file(path);g=J.parse_native(raw)
    return {"inventory_sha256":hashlib.sha256(raw).hexdigest(),"summary":g.summary(),"relationship_intelligence":g.intelligence(),"edges":[list(e) for e in sorted(g.edges)],"limits":"Local module-scoped procedure IDs and static references; no string values or source code exported."}
def package(folder,info,root_inventory,related,modules):
    folder=Path(folder)
    plan=prioritize(related,info.get("machine"))
    by_sha={x["sha256"]:x for x in plan}
    root={"id":"root","name":safe_name(info["name"]),"sha256":info["sha256"],"status":"inventory available" if root_inventory else "not inspected"}
    docs={};entries=[root]
    if root_inventory:
        data=module_graph(root_inventory);docs["modules/root.json"]=data;root["inventory"]="modules/root.json"
    for i,x in enumerate(plan,1):
        row={"id":"module-"+str(i),**x,"status":"static metadata only"}
        inv=modules.get(x["sha256"])
        if inv:
            data=module_graph(inv);member="modules/"+row["id"]+".json";docs[member]=data;row["inventory"]=member;row["status"]="bounded inventory" if data["summary"]["partial"] else "inventory available"
        entries.append(row)
    manifest={"schema":1,"root_sha256":info["sha256"],"modules":entries,"module_relationships":[{"from":"root","to":m["id"],"basis":m["relationship"]} for m in entries[1:]],"limits":"Module links describe static import, DLL literal or sibling candidates only. No cross-module function edges inferred. No executable bytes, raw strings or paths included. Related deep analysis remains opt-in."}
    docs["module-architecture.json"]=manifest
    J.atomic(folder/"module-architecture.json",manifest)
    fd,tmp=tempfile.mkstemp(dir=folder,suffix=".tmp");os.close(fd)
    try:
        with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
            for name,data in docs.items():z.writestr(name,json.dumps(data,ensure_ascii=False,indent=2))
        os.replace(tmp,folder/"native-relationship-handoff.zip")
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return manifest
