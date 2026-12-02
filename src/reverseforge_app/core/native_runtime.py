"""Opt-in native recording: read-only scoped process snapshots and synthetic fixture metadata."""
from pathlib import Path
import base64,collections,hashlib,json,os,re,secrets,stat,subprocess,time
import psutil
from reverseforge_app.core import investigations as J

MAX_SAMPLES=300;MAX_ACTIONS=50;MAX_PROCS=16;MAX_MODULES=240;MAX_FILES=500
LIMITS="Manual before/after checkpoints, not captured clicks or causal traces. Process-tree CPU, RSS, cumulative I/O and loaded-image snapshots; sampling can miss short-lived processes/modules. UI Automation exposes control types and states only, no names, values, typed keys, screenshots or text. File deltas are limited to the new synthetic fixture directory, not a filesystem event trace. Registry/API/function tracing unavailable. Not a sandbox. No automatic target termination."
def digest(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def matching(path):
    p=Path(path).resolve();out=[]
    for proc in psutil.process_iter(["pid","exe"]):
        try:
            if proc.info["exe"] and Path(proc.info["exe"]).resolve()==p:out.append(proc.pid)
        except (OSError,psutil.Error):pass
    return sorted(out)
def module_name(p):
    n=Path(p).name
    return n if re.fullmatch(r"[A-Za-z0-9_.+ -]{1,120}\.(exe|dll|pyd|ocx)",n,re.I) else None
def is_reparse(p):
    s=p.lstat();return stat.S_ISLNK(s.st_mode) or bool(getattr(s,"st_file_attributes",0)&0x400)

# Bounded UIA traversal. No property reads for names, values or automation IDs.
UIA=r"""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$wanted=@(PIDS)
$walker=[Windows.Automation.TreeWalker]::ControlViewWalker
$root=[Windows.Automation.AutomationElement]::RootElement
$result=@();$count=0;$top=0;$truncated=$false
$node=$walker.GetFirstChild($root)
while($null -ne $node -and $top -lt 400 -and $count -lt 180){
 $top++
 try{
 if($node.Current.ProcessId -in $wanted){
  $stack=New-Object 'System.Collections.Generic.Stack[object]'
  $stack.Push(@{element=$node;depth=0})
  while($stack.Count -gt 0 -and $count -lt 180){
   $item=$stack.Pop();$e=$item.element
   try{
    if($e.Current.ProcessId -notin $wanted){continue}
    $result+=@{type=$e.Current.ControlType.ProgrammaticName;depth=$item.depth;enabled=$e.Current.IsEnabled;offscreen=$e.Current.IsOffscreen}
    $count++
    if($item.depth -lt 8){
     $c=$walker.GetFirstChild($e);$siblings=0
     while($null -ne $c -and $siblings -lt 40){$stack.Push(@{element=$c;depth=($item.depth+1)});$siblings++;$c=$walker.GetNextSibling($c)}
     if($null -ne $c){$truncated=$true}
    }else{$truncated=$true}
   }catch{}
  }
  if($stack.Count -gt 0){$truncated=$true}
 }
 }catch{}
 $node=$walker.GetNextSibling($node)
}
if($top -ge 400 -or $count -ge 180){$truncated=$true}
@{controls=@($result);bounded=$truncated}|ConvertTo-Json -Depth 5 -Compress
"""
def ui_snapshot(pids):
    if not pids:return {"status":"unavailable","controls":[]}
    cmd=UIA.replace("PIDS",",".join(str(int(p)) for p in pids))
    enc=base64.b64encode(cmd.encode("utf-16le")).decode("ascii")
    exe=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        r=subprocess.run([str(exe),"-NoProfile","-NonInteractive","-EncodedCommand",enc],capture_output=True,timeout=7,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if r.returncode or len(r.stdout)>128*1024:raise ValueError("UIA unavailable")
        data=json.loads(r.stdout.decode("utf-8-sig"))
        rows=[]
        for x in data.get("controls",[])[:180]:
            typ=x.get("type","")
            if re.fullmatch(r"ControlType\.[A-Za-z]{1,40}",typ):rows.append({"type":typ,"depth":int(x["depth"]),"enabled":bool(x["enabled"]),"offscreen":bool(x["offscreen"])})
        return {"status":"observed" if rows else "no accessible controls","controls":rows,"bounded":bool(data.get("bounded"))}
    except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired):return {"status":"unavailable or timed out","controls":[]}
class Recorder:
    def __init__(self,target,pid,folder,ui=True):
        self.target=Path(target).resolve();self.root=psutil.Process(int(pid))
        if Path(self.root.exe()).resolve()!=self.target:raise ValueError("Selected process does not match target executable")
        self.started=self.root.create_time();self.sha=digest(self.target)
        self.folder=Path(folder);self.fixture=self.folder/"fixtures"
        self.fixture.mkdir(exist_ok=True);self.salt=secrets.token_bytes(16)
        self.t=time.monotonic();self.ui=ui;self.samples=[];self.actions=[];self.procs={};self.modules=set();self.errors=collections.Counter();self.before=None;self.capped=False
        self.initial=self.files()
    def elapsed(self):return round(time.monotonic()-self.t,3)
    def files(self):
        rows={};todo=[self.fixture];seen=0
        while todo:
            d=todo.pop()
            try:
                if is_reparse(d):self.errors["fixture link skipped"]+=1;continue
                for p in d.iterdir():
                    seen+=1
                    if seen>MAX_FILES:self.capped=True;return rows,False
                    if is_reparse(p):self.errors["fixture link skipped"]+=1;continue
                    if p.is_dir():todo.append(p);continue
                    if not p.is_file():continue
                    s=p.stat();key=hashlib.sha256(self.salt+str(p.relative_to(self.fixture)).encode("utf-8")).hexdigest()[:16]
                    rows[key]=(s.st_size,s.st_mtime_ns)
            except OSError:self.errors["fixture unavailable"]+=1;return rows,False
        return rows,True
    def delta(self,old,new):
        a,ok=old;b,ok2=new
        if not ok or not ok2:return {"status":"incomplete"}
        return {"status":"observed","added":len(b.keys()-a.keys()),"removed":len(a.keys()-b.keys()),"changed":sum(a[k]!=b[k] for k in a.keys()&b.keys()),"bytes_before":sum(x[0] for x in a.values()),"bytes_after":sum(x[0] for x in b.values())}
    def sample(self,with_ui=False):
        if len(self.samples)>=MAX_SAMPLES:self.capped=True;return None
        try:
            if self.root.create_time()!=self.started or not self.root.is_running():raise psutil.NoSuchProcess(self.root.pid)
            processes=[self.root]+self.root.children(recursive=True)
        except psutil.Error:
            self.errors["target exited or unavailable"]+=1;return None
        if len(processes)>MAX_PROCS:self.capped=True
        rows=[];pids=[]
        for p in processes[:MAX_PROCS]:
            try:
                key=(p.pid,p.create_time())
                if key not in self.procs:self.procs[key]="P"+str(len(self.procs)+1)
                if len(self.procs)>100:self.capped=True;break
                name=module_name(p.exe()) or "unidentified process"
                cpu=p.cpu_times();rss=p.memory_info().rss
                io=p.io_counters()
                row={"process":self.procs[key],"image":name,"cpu_seconds":round(cpu.user+cpu.system,4),"rss_bytes":rss,"read_bytes":io.read_bytes,"write_bytes":io.write_bytes}
                mods=set()
                if with_ui or not self.samples or len(self.samples)%5==0:
                    try:
                        for m in p.memory_maps(grouped=True):
                            n=module_name(m.path)
                            if n:mods.add(n)
                        if len(mods)>MAX_MODULES:self.capped=True
                        row["modules"]=sorted(mods)[:MAX_MODULES]
                        self.modules.update(row["modules"])
                    except psutil.Error:self.errors["module snapshot unavailable"]+=1
                rows.append(row);pids.append(p.pid)
            except (psutil.Error,OSError,AttributeError):self.errors["process counters unavailable"]+=1
        state={"time_s":self.elapsed(),"processes":rows}
        if with_ui and self.ui:state["ui"]=ui_snapshot(pids)
        self.samples.append(state);return len(self.samples)-1
    def begin(self,feature_id,label):
        if self.before is not None:raise ValueError("Finish the current checkpoint first")
        if len(self.actions)>=MAX_ACTIONS:raise ValueError("Action limit reached")
        if not re.fullmatch(r"RF-[a-f0-9]{12}|manual",feature_id):raise ValueError("Invalid feature ID")
        start=self.sample(True)
        if start is None:raise ValueError("Target unavailable or sample limit reached")
        self.before=(feature_id,str(label)[:180],start,self.files())
    def interval(self,start,end):
        if end is None:return {"status":"incomplete"}
        windows=self.samples[start:end+1]
        first={r["process"]:r for r in windows[0]["processes"]}
        last={r["process"]:r for r in windows[-1]["processes"]}
        keys=first.keys()&last.keys()
        initial_modules={m for r in windows[0]["processes"] for m in r.get("modules",[])}
        observed_modules={m for x in windows for r in x["processes"] for m in r.get("modules",[])}
        a=windows[0].get("ui",{});b=windows[-1].get("ui",{})
        return {"status":"sampled endpoints","elapsed_s":round(windows[-1]["time_s"]-windows[0]["time_s"],3),
                "cpu_seconds_delta":round(sum(max(0,last[k]["cpu_seconds"]-first[k]["cpu_seconds"]) for k in keys),4),
                "read_bytes_delta":sum(max(0,last[k]["read_bytes"]-first[k]["read_bytes"]) for k in keys),
                "write_bytes_delta":sum(max(0,last[k]["write_bytes"]-first[k]["write_bytes"]) for k in keys),
                "peak_sampled_tree_rss_bytes":max((sum(r["rss_bytes"] for r in x["processes"]) for x in windows),default=0),
                "newly_sampled_images":sorted(observed_modules-initial_modules)[:100],
                "ui_before":dict(collections.Counter(r["type"] for r in a.get("controls",[]))),
                "ui_after":dict(collections.Counter(r["type"] for r in b.get("controls",[]))),
                "limits":"Shared process endpoints only; exited/transient process CPU and I/O can be missed. Summed RSS can double-count shared pages. Newly sampled images are not proven newly loaded or causal. UI counts are structural observations."}
    def end(self,outcome):
        if self.before is None:raise ValueError("Start an action checkpoint first")
        if outcome not in ("observed success","observed failure","uncertain","cancelled"):raise ValueError("Invalid outcome")
        fid,label,start,files=self.before
        end=self.sample(True)
        a={"feature_id":fid,"label":label,"start_sample":start,"end_sample":end,"user_outcome":outcome if end is not None else "uncertain",
           "fixture_delta":self.delta(files,self.files()),"interval_metrics":self.interval(start,end),"limits":"User-marked interval; effects may include unrelated work. Outcome is user-reported."}
        self.actions.append(a);self.before=None;return a
    def finish(self):
        if self.before:
            fid,label,start,files=self.before
            self.actions.append({"feature_id":fid,"label":label,"start_sample":start,"end_sample":None,"user_outcome":"uncertain","fixture_delta":{"status":"incomplete"}});self.before=None
        self.sample(True)
        try:unchanged=digest(self.target)==self.sha
        except OSError:unchanged=False
        data={"schema":1,"target_sha256":self.sha,"target_image":self.target.name,"target_file_unchanged":unchanged,"duration_s":self.elapsed(),"samples":self.samples,"actions":self.actions,
              "loaded_image_names":sorted(self.modules)[:500],"fixture_delta":self.delta(self.initial,self.files()),"errors":dict(self.errors),"bounded":self.capped or len(self.modules)>500,"limits":LIMITS}
        J.atomic(self.folder/"native-runtime.json",data);return data
