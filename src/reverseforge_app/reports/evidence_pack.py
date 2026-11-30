"""Collect portable, source-grounded engineering evidence from saved analysis."""
import json, re, hashlib
from pathlib import Path
from reverseforge_app.core import engine as E
from reverseforge_app.engines import feature_evidence as FE

LIMIT=64*1024*1024
SAFE_OPS={"inspect-artifact","inspect-android-package","inspect-firmware-regions","inspect-pe-imports","inspect-pe-resources","inspect-native-exports","inspect-byte-entropy","inspect-binary-hardening","analyze"}
def read_json(p):
    if not p.is_file() or p.stat().st_size>LIMIT:return None
    try:return json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError,ValueError,UnicodeError):return None

def metadata(doc):
    if not isinstance(doc,dict):return {}
    sub=doc.get("subject") or {}
    if not isinstance(sub,dict):return {}
    ident=sub.get("identity") or {}
    return {"name":sub.get("name"),"sha256":ident.get("sha256"),"format":ident.get("format"),"architecture":ident.get("architecture"),"operation":doc.get("operation"),"evidence_id":doc.get("evidence_id")}

def documents(doc):
    if isinstance(doc,dict):
        if "normalized_result" in doc or "error" in doc:yield doc
        for k in ("summary","evidence","records","result","bundle"):
            if k in doc:yield from documents(doc[k])
    elif isinstance(doc,list):
        for x in doc[:500]:yield from documents(x)

def compact(value,depth=0):
    if depth>=7:return "[nested data omitted]"
    if isinstance(value,dict):
        result={}
        for k,v in list(value.items())[:80]:
            # Prefer structured facts over bulk code, memory, or literal resource payloads.
            if str(k).lower() in {"pseudocode","decompiled_code","source_code","raw_bytes","bytes_base64","content_base64","private_key","password","access_token","secret","raw_result"}:continue
            result[str(k)]=compact(v,depth+1)
        if len(value)>80:result["_omitted_keys"]=len(value)-80
        return result
    if isinstance(value,list):
        out=[compact(x,depth+1) for x in value[:60]]
        if len(value)>60:out.append({"_omitted_rows":len(value)-60})
        return out
    if isinstance(value,str):
        return value[:600]+(" [truncated]" if len(value)>600 else "")
    return value

def summarize(doc):
    if doc.get("error"):
        return "INCOMPLETE / ERROR — not successful evidence: "+str(doc.get("code"))+" | "+str(doc.get("message"))[:1800]
    meta=metadata(doc); n=doc.get("normalized_result",{})
    op=str(meta.get("operation") or "")
    header="Observed operation: "+op+" | Evidence ID: "+str(meta.get("evidence_id"))+" | Provider: "+str((doc.get("provider") or {}).get("id"))+"\n"
    if not isinstance(n,dict):return header+"No structured result."
    if op=="inspect_pe_imports":
        rows=[]
        for row in n.get("imports",[])+n.get("delay_imports",[]):
            name=str(row.get("name",""))
            if FE.PRIVATE.search(name):continue
            f=[x.get("name") or "ordinal" for x in row.get("functions",[]) if isinstance(x,dict) and not FE.PRIVATE.search(str(x.get("name","")))]
            # Preserve every library; prioritize function names from relevant groups.
            group=FE.category(name)
            rows.append((group,name,f))
        lines=[]
        for group,name,funcs in sorted(rows):
            cap=20 if group not in ("Runtime / platform","Other / unclassified") else 5
            lines.append(f"{group} | {name} | {len(funcs)} non-sensitive named/ordinal entries: "+", ".join(funcs[:cap])+(" …" if len(funcs)>cap else ""))
        return header+"Imported library inventory (static; not runtime calls):\n"+"\n".join(lines)
    if op=="inspect_native_exports":
        groups={}
        for x in n.get("exports",[]):
            name=str(x.get("name") or "")
            if name and not FE.PRIVATE.search(name):groups.setdefault(FE.category(name),[]).append(name)
        return header+"Exported names (not proof of use):\n"+"\n".join(k+": "+", ".join(v[:60])+(" …" if len(v)>60 else "") for k,v in sorted(groups.items()))
    if op=="inspect_pe_resources":
        counts={}
        for r in n.get("resources",[]):
            t=r.get("type") or {}; name=str(t.get("name",t.get("id","unknown")))
            counts[name]=counts.get(name,0)+1
        return header+"Resource type IDs / counts: "+json.dumps(counts)+"\nResource inventory only; payloads not recovered or included."
    if op=="inspect_binary_hardening":
        rows=[str(x.get("property"))+": "+str(x.get("state")) for im in n.get("images",[]) for x in im.get("rows",[])]
        return header+"Binary protection metadata (low priority for feature development): "+", ".join(rows)
    # Compact structured observations; strip addresses/offsets, bulk recovered code, secrets.
    def prune(v,depth=0):
        if depth>=8:return "[nested detail omitted]"
        if isinstance(v,dict):
            return {k:prune(x,depth+1) for k,x in list(v.items())[:100] if k not in ("raw_result","pseudocode","decompiled_code","source_code","code","instructions","raw_bytes","bytes_base64","content_base64","location","locations","address","offset","rva","thunk_hex","local_path","path","entry_locations") and not FE.PRIVATE.search(str(k))}
        if isinstance(v,list):return [prune(x,depth+1) for x in v[:35]]+([{"omitted_rows":len(v)-35}] if len(v)>35 else [])
        if isinstance(v,str):return "[sensitive literal omitted]" if FE.PRIVATE.search(v) else v[:400]
        return v
    return header+json.dumps(prune(n),ensure_ascii=False,indent=2)

def write_manifest(folder,info,operation):
    (folder/"artifact.json").write_text(json.dumps({"sha256":info.get("sha256"),"name":info.get("name"),"operation":operation},indent=2),encoding="utf-8")

def find_saved(info):
    sha=info.get("sha256")
    if not sha:return []
    entries=FE.saved_findings(info); seen=set(); seen_operations=set(); seen_static_jobs=set()
    for folder in sorted(E.WORK.iterdir(),reverse=True):
        if not folder.is_dir():continue
        man=read_json(folder/"artifact.json") or {}; matched=man.get("sha256")==sha
        job_op=man.get("operation")
        if matched and job_op in seen_static_jobs:continue
        for filename in ("evidence.json","output.txt"):
            p=folder/filename; doc=read_json(p)
            if doc is None:continue
            blocks=[]; success=True
            for x in documents(doc):
                m=metadata(x); op=m.get("operation") or man.get("operation") or "analysis"
                if m.get("sha256")!=sha and not (matched and not m.get("sha256")):continue
                if x.get("error") and not matched:continue
                # Identical evidence and repeat standard inspections collapse.
                eid=m.get("evidence_id")
                static=op in ("inspect_pe_imports","inspect_native_exports","inspect_pe_resources","inspect_binary_hardening","inspect_artifact","inspect_analysis_view")
                key=(op, str(x.get("code"))) if x.get("error") else (op,eid or hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest())
                if key in seen or (static and not x.get("error") and op in seen_operations):continue
                seen.add(key)
                if static and not x.get("error"):seen_operations.add(op)
                blocks.append(summarize(x));success=success and not bool(x.get("error"))
                if len(blocks)>=12:break
            if blocks:
                op=man.get("operation") or metadata(doc).get("operation") or "analysis"
                entries.append({"title":f"{op} | {folder.name}","summary":"\n\n".join(blocks),"file":str(p),"complete":success})
                if success and job_op in {"inspect-artifact","inspect-pe-imports","inspect-native-exports","inspect-pe-resources","inspect-binary-hardening"}:seen_static_jobs.add(job_op)
                break
        if len(entries)>=40:break
    return entries

def collect(path,info,include_deep=False):
    p=Path(path)
    ops=["inspect-artifact"]
    kind=info.get("kind","")
    if "Windows PE" in kind:
        ops+=["inspect-pe-imports","inspect-pe-resources","inspect-native-exports","inspect-binary-hardening"]
    elif "Android APK" in kind:ops+=["inspect-android-package"]
    elif "ELF" in kind:ops+=["inspect-native-exports","inspect-binary-hardening"]
    elif "firmware" in kind.lower() or "ESP" in kind:ops+=["inspect-firmware-regions"]
    if include_deep:ops.append("analyze")
    results=[]
    if "Windows PE" in kind:
        try:
            data=FE.dependency_scan(p)
            FE.save_finding(info,"Dependency scanner / subsystem inventory",FE.dependency_text(data),"dependencies")
            results.append("Dependency inventory: "+str(len(data["components"]))+" parsed binaries")
        except Exception as ex:results.append("Dependency inventory incomplete: "+str(ex))
    for op in ops:
        E.M.check_cancel()
        folder=E.job_dir("handoff-"+op)
        write_manifest(folder,info,op)
        args=[]
        if op in ("inspect-artifact","inspect-android-package"):
            args=["--detail","summary","--evidence_output",str(folder/"evidence.json")]
        if op=="analyze":args=["--provider","ghidra"]
        result=E.run_tool(E.rea_cmd(op,p,args),folder,900 if op=="analyze" else 180)
        results.append(op+": "+result.splitlines()[0]+"\n"+str(folder))
    return "\n\n".join(results)+"\n\nOpen Development Handoff to include matching saved evidence."
