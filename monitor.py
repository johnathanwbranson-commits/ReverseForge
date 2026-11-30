"""Live external-engine monitoring. Process termination is limited to this job's observed tree."""
import os, sys, time, threading, subprocess, collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/"vendor"))
import psutil

LOCAL=threading.local()
def current():
    return getattr(LOCAL,"job",None)
def check_cancel():
    j=current()
    if j and j.cancel.is_set():raise InterruptedError("Analysis cancelled")
def duration(seconds):
    n=max(0,int(seconds)); return f"{n//3600:02d}:{n//60%60:02d}:{n%60:02d}"

class Job:
    def __init__(self,title):
        self.title=title;self.started=time.monotonic();self.timeout=None
        self.stage="Preparing analysis";self.pid=None;self.folder=None
        self.cancel=threading.Event();self.lock=threading.Lock()
        self.lines=collections.deque(maxlen=350);self.last_output=None
        self.last_activity=self.started;self.cpu=None;self.ram=None;self.workers=0
        self.status="Running";self.last_size=0;self.external=False
        self.cancelable=True;self.observed={};self.stop_result="";self.batch=False;self.batch_step=0;self.batch_total=0;self.batch_label="";self.children={};self.finished_children=collections.deque(maxlen=30)
    def update(self,**kw):
        with self.lock:self.__dict__.update(kw)
    def append(self,line):
        line=line.strip()
        if not line:return
        with self.lock:
            self.lines.append(line[:1500]);self.last_output=time.monotonic();self.last_activity=self.last_output
            # Only show actual output, not invented engine phases.
            if not line.startswith(("{","[",'"')) and len(line)<250:
                self.stage=line[:180]
    def attach_child(self,label,child):
        with self.lock:self.children[label]=child;self.external=True
    def detach_child(self,label,child):
        snapshot=child.snapshot()
        with self.lock:
            self.children.pop(label,None);self.finished_children.append((label,snapshot["status"]))
            self.lines.append(label+" | "+snapshot["status"])
    def snapshot(self):
        with self.lock:
            children=list(self.children.items())
            result={k:getattr(self,k) for k in ("title","started","timeout","stage","pid","folder","last_output","last_activity","cpu","ram","workers","status","external","cancelable","last_size","stop_result","batch","batch_step","batch_total","batch_label")} | {"lines":list(self.lines)}
        if children:
            snapshots=[(label,child.snapshot()) for label,child in children]
            result["cpu"]=sum(x["cpu"] or 0 for _,x in snapshots)
            result["ram"]=sum(x["ram"] or 0 for _,x in snapshots)
            result["workers"]=sum(x["workers"] for _,x in snapshots)
            result["last_activity"]=max([result["last_activity"]]+[x["last_activity"] for _,x in snapshots])
            result["stage"]=" | ".join(label for label,_ in snapshots)
            result["external"]=True
            result["cancelable"]=not self.cancel.is_set()
            result["folder"]=next((x["folder"] for _,x in snapshots if x["folder"]),result["folder"])
            result["lines"]+=["["+label+"] "+line for label,x in snapshots for line in x["lines"][-8:]]
            result["active_tasks"]=len(snapshots)
        else:result["active_tasks"]=0
        return result
    def sample(self,root):
        try:procs=[root]+root.children(recursive=True)
        except (psutil.NoSuchProcess,psutil.AccessDenied):procs=[]
        new={}
        for p in procs:
            try:new[(p.pid,p.create_time())]=p
            except (psutil.NoSuchProcess,psutil.AccessDenied):pass
        for ident,p in new.items():self.observed.setdefault(ident,p)
        totalcpu=0.; ram=0; count=0; measured=0
        for ident,p in list(self.observed.items()):
            try:
                if not p.is_running() or p.create_time()!=ident[1]:
                    self.observed.pop(ident,None);continue
                totalcpu+=p.cpu_percent(interval=None);ram+=p.memory_info().rss;count+=1;measured+=1
            except (psutil.NoSuchProcess,psutil.AccessDenied):
                self.observed.pop(ident,None)
        with self.lock:
            self.cpu=totalcpu if measured else None;self.ram=ram if measured else None;self.workers=count
            if totalcpu>1:self.last_activity=time.monotonic()
    def terminate_tree(self,root):
        self.sample(root)
        targets=list(self.observed.values())
        # Stop root and its observed descendants, never processes selected by name.
        for p in targets:
            try:p.terminate()
            except (psutil.NoSuchProcess,psutil.AccessDenied):pass
        _,alive=psutil.wait_procs(targets,timeout=3)
        for p in alive:
            try:p.kill()
            except (psutil.NoSuchProcess,psutil.AccessDenied):pass
        _,alive=psutil.wait_procs(alive,timeout=3)
        return f"{len(alive)} observed Windows process(es) still present." if alive else "Observed Windows process tree stopped; detached/WSL workers may remain."

def run(args,folder,timeout,env,flags,max_preview):
    folder=Path(folder);log=folder/"output.txt";j=current() or Job("External analysis")
    j.update(folder=str(folder),timeout=timeout,external=True,stage="Starting analysis engine",cancelable=not j.cancel.is_set())
    j.append("Launching "+Path(str(args[0])).name)
    status="";proc=None;root=None;pending="";pos=0;last_sample=0
    begun=time.monotonic()
    def read_log(flush=False):
        nonlocal pos,pending
        try:
            with log.open("rb") as f:
                f.seek(pos);data=f.read(65536);pos=f.tell()
            if data:
                j.update(last_size=pos,last_activity=time.monotonic(),last_output=time.monotonic())
                pending+=data.decode("utf-8",errors="replace")
                chunks=pending.splitlines(keepends=True);pending=""
                for line in chunks:
                    if line.endswith(("\r","\n")):j.append(line)
                    else:pending=line
                if len(pending)>3000:j.append(pending[:1500]+" [long output]");pending=""
            if flush and pending:j.append(pending);pending=""
        except OSError:pass
    try:
        if j.cancel.is_set():return "Cancelled before launch"
        with log.open("wb") as f:
            proc=subprocess.Popen([str(a) for a in args],cwd=str(folder),env=env,stdout=f,
                                  stderr=subprocess.STDOUT,creationflags=flags,shell=False)
            try:root=psutil.Process(proc.pid)
            except psutil.NoSuchProcess:root=None
            j.update(pid=proc.pid,stage="Engine running — waiting for output")
            while True:
                read_log()
                now=time.monotonic()
                if now-last_sample>=1:
                    if root:j.sample(root)
                    last_sample=now
                if j.cancel.is_set() or now-begun>=timeout:
                    cancelled=j.cancel.is_set()
                    j.update(stage="Stopping this analysis process tree",cancelable=False)
                    msg=j.terminate_tree(root) if root else 'Engine already exited.';j.update(stop_result=msg)
                    status=("Cancelled by user" if cancelled else f"Timed out after {timeout} seconds")+"; "+msg
                    break
                rc=proc.poll()
                if rc is not None:
                    status=f"Exit code: {rc}";break
                time.sleep(.25)
    except (OSError,psutil.Error) as ex:
        status=f"Launch or monitoring error: {ex}"
        if proc and proc.poll() is None and root:
            status+="; "+j.terminate_tree(root)
    read_log(True)
    j.update(stage=status,status=status,cancelable=False)
    try:
        with log.open("rb") as f:preview=f.read(max_preview).decode("utf-8",errors="replace")
        return status+"\nFull log: "+str(log)+"\n\n"+preview+("\n[Preview truncated]" if log.stat().st_size>max_preview else "")
    except OSError:return status
