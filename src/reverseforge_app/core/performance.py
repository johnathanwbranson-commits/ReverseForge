"""Resource budgets, bounded concurrent jobs and content-addressed native cache."""
import os, json, hashlib, time, threading, concurrent.futures as cf
from pathlib import Path
import psutil
from reverseforge_app.core import engine as E
from reverseforge_app.core import monitor as M

def hardware():
    logical=psutil.cpu_count() or 1
    try:logical=min(logical,len(psutil.Process().cpu_affinity()))
    except (AttributeError,psutil.Error):pass
    m=psutil.virtual_memory()
    return {"logical":logical,"physical":psutil.cpu_count(logical=False) or logical,"total_mb":m.total//1048576,"available_mb":m.available//1048576}

def defaults():
    return {"mode":"balanced","cpu":4,"heap_mb":4096,"workers":2,"timeout":1800,"parallel":True,"cache":True,"related_deep":False,"related_limit":2}

def load():
    s=defaults()
    try:
        v=json.loads((E.WORK/"performance.json").read_text(encoding="utf-8"))
        if isinstance(v,dict):s.update({k:v[k] for k in s if k in v})
    except (OSError,ValueError):pass
    return s

def budget(settings=None, hw=None):
    s=defaults();s.update(settings or {});h=hw or hardware()
    def number(key,lo,hi,default):
        try:return max(lo,min(hi,int(s[key])))
        except (ValueError,TypeError):return max(lo,min(hi,default))
    n=max(1,h["logical"]);mode=s["mode"]
    # Reserve 2 GiB for Windows/other apps plus headroom for native workers.
    available=max(512,h["available_mb"]-2048)
    if mode=="eco":cpu=1;heap=1536;workers=1
    elif mode=="performance":cpu=n;heap=min(8192,h["total_mb"]//3);workers=min(4,n)
    elif mode=="custom":cpu=number("cpu",1,n,n);heap=number("heap_mb",512,max(512,h["total_mb"]//2),2048);workers=number("workers",1,min(8,n),2)
    else:cpu=max(1,n-1);heap=min(4096,h["total_mb"]//4);workers=min(2,cpu)
    heap=max(512,min(heap,available))
    workers=min(workers,cpu,max(1,available//768)) if s["parallel"] else 1
    # Each Ghidra session gets its own heap and CPU allocation. Never assume heap is total RSS.
    native_workers=max(1,min(workers,cpu//2 or 1,available//(heap+1024)))
    return {"mode":mode,"cpu":cpu,"heap_mb":heap,"workers":workers,"native_workers":native_workers,"native_cpu":max(1,cpu//native_workers),"timeout":number("timeout",120,14400,1800),"cache":bool(s["cache"]),"related_deep":bool(s["related_deep"]),"related_limit":number("related_limit",1,8,2),"hardware":h}

def save(s):
    f=E.WORK/"performance.json";tmp=f.with_suffix(".tmp");tmp.write_text(json.dumps(s,indent=2),encoding="utf-8");tmp.replace(f)

def describe(b):
    h=b["hardware"]
    return f'{b["mode"]}: {h["physical"]} physical / {h["logical"]} logical CPUs; budget {b["cpu"]} logical CPUs, {b["heap_mb"]} MiB Java heap/session, {b["workers"]} static workers, up to {b["native_workers"]} native sessions; timeout {b["timeout"]}s/session; cache {"on" if b["cache"] else "off"}. CPU and heap are engine settings, not hard system-wide limits.'

def parallel(tasks,workers,parent=None,on_done=None):
    """Run independent callables in child monitor jobs. Only coordinator mutates ledger."""
    parent=parent or M.current()
    def invoke(label,fn):
        child=M.Job(label)
        if parent:child.cancel=parent.cancel;parent.attach_child(label,child)
        old=M.current();M.LOCAL.job=child
        try:
            M.check_cancel()
            return ("PASS",fn())
        except InterruptedError as ex:return ("CANCELLED",str(ex))
        except Exception as ex:return ("INCOMPLETE",str(ex))
        finally:
            M.LOCAL.job=old
            if parent:parent.detach_child(label,child)
    results={}
    with cf.ThreadPoolExecutor(max_workers=max(1,workers)) as pool:
        futures={pool.submit(invoke,label,fn):label for label,fn in tasks}
        for future in cf.as_completed(futures):
            label=futures[future];results[label]=future.result()
            if on_done:on_done(label,results[label])
    return results

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        while chunk:=f.read(1024*1024):
            M.check_cancel();h.update(chunk)
    return h.hexdigest()

def native_key(p,b):
    # Exact binary bytes + analysis script and engine build identifiers.
    gh=E.GHIDRA/"Ghidra/application.properties"
    java=E.JAVA
    if not gh.is_file() or not java.is_file():raise RuntimeError("Ghidra or Java missing")
    parts={"schema":1,"version":E.VERSION,"target_sha256":sha(p),"script_sha256":sha(E.RESOURCES/"ReverseForgeInventory.java"),"ghidra_properties":sha(gh),"ghidra_path":str(E.GHIDRA.resolve()),"java_path":str(java.resolve()),"java_mtime":java.stat().st_mtime_ns,"analyzer_profile":"default-headless"}
    return hashlib.sha256(json.dumps(parts,sort_keys=True).encode()).hexdigest(),parts

def cached_native(p,folder,b,analyze,summarize):
    import shutil,uuid
    if not b["cache"]:return analyze(p,folder,b)
    key,identity=native_key(p,b)
    root=E.WORK/"native-cache";root.mkdir(exist_ok=True)
    entry=root/(key+".json");raw=root/(key+".jsonl")
    try:
        meta=json.loads(entry.read_text(encoding="utf-8"))
        if meta["identity"]==identity and raw.is_file() and raw.stat().st_size<=128*1024*1024 and sha(raw)==meta["raw_sha256"]:
            result=summarize(raw)
            if not result["partial"]:
                shutil.copy2(raw,folder/"native-inventory.jsonl")
                result["cached"]=True
                (folder/"output.txt").write_text("Reused verified native inventory "+key,encoding="utf-8")
                return result
    except (OSError,ValueError,KeyError,TypeError):pass
    result=analyze(p,folder,b)
    src=folder/"native-inventory.jsonl"
    if not result["partial"] and sha(p)==identity["target_sha256"] and src.stat().st_size<=128*1024*1024:
        # Publish metadata last. Interrupted/partial results are never cache hits.
        token=uuid.uuid4().hex
        tmp=root/(key+"."+token+".tmp");mt=root/(key+"."+token+".meta")
        try:
            shutil.copy2(src,tmp);digest=sha(tmp)
            mt.write_text(json.dumps({"identity":identity,"raw_sha256":digest},indent=2),encoding="utf-8")
            tmp.replace(raw);mt.replace(entry)
        finally:
            tmp.unlink(missing_ok=True);mt.unlink(missing_ok=True)
    result["cached"]=False
    return result

def cached_inspection(p,op,expected_sha,enabled,fn):
    if not enabled:return fn(),False
    # Engine identity includes CLI script and package manifest. Cache is local and opt-out.
    manifest=E.REA_SCRIPT.parent.parent/"package.json"
    if not manifest.is_file() or not E.REA_SCRIPT.is_file():return fn(),False
    identity={"schema":1,"version":E.VERSION,"operation":op,"sha256":expected_sha,"rea_script":sha(E.REA_SCRIPT),"rea_package":sha(manifest),"rea_path":str(E.REA_SCRIPT.resolve())}
    key=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    root=E.WORK/"inspection-cache";root.mkdir(exist_ok=True)
    entry=root/(key+".json")
    try:
        data=json.loads(entry.read_text(encoding="utf-8"))
        summary=data["summary"]
        if data["identity"]==identity and isinstance(summary,str) and summary and hashlib.sha256(summary.encode()).hexdigest()==data["summary_sha256"]:
            return summary,True
    except (OSError,ValueError,KeyError,TypeError):pass
    summary=fn()
    M.check_cancel()
    if sha(p)==expected_sha:
        import uuid
        tmp=root/(key+"."+uuid.uuid4().hex+".tmp")
        try:
            tmp.write_text(json.dumps({"identity":identity,"summary":summary,"summary_sha256":hashlib.sha256(summary.encode()).hexdigest()}),encoding="utf-8")
            tmp.replace(entry)
        finally:tmp.unlink(missing_ok=True)
    return summary,False
