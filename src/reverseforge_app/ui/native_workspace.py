"""Native recording workspace. Explicit attachment; no keyboard hooks or automatic launch."""
from pathlib import Path
import json,os,queue,threading,time,tkinter as tk,zipfile
from tkinter import ttk,filedialog,messagebox
from reverseforge_app.core import engine as E, native_runtime as R, native_specification as S, investigations as J
from reverseforge_app.engines import deep_evidence as DE
from reverseforge_app.core import native_coverage as C
BG="#0b1220";PANEL="#121e2f";INK="#e3edf8";MUTED="#90a6bc";ACC="#4cc9d8"

def combined(folder,spec,runtime):
    if spec["target_sha256"]!=runtime["target_sha256"]:raise ValueError("Target fingerprint mismatch")
    linked={}
    for a in runtime["actions"]:
        if a["feature_id"]!="manual":linked.setdefault(a["feature_id"],[]).append(a)
    records=[]
    for r in spec["records"]:
        rows=linked.get(r["id"],[])
        records.append({**r,"behavior":("user-marked observation" if runtime.get("target_file_unchanged") else "integrity uncertain") if rows else "not observed","action_count":len(rows),"outcomes":[a["user_outcome"] for a in rows]})
    data={**spec,"records":records,"readiness":{"behavior":"user-marked intervals recorded" if runtime.get("target_file_unchanged") else "target integrity uncertain","implementation":"not evaluated","candidate_count":len(records),"linked_candidates":sum(r["action_count"]>0 for r in records),"verified_requirements":0}}
    J.atomic(folder/"runtime-requirements.json",data)
    coverage=C.build(spec,runtime)
    J.atomic(folder/"behavioral-coverage.json",coverage)
    (folder/"next-checks.md").write_text(C.markdown(coverage),encoding="utf-8")
    data["readiness"]["coverage_counts"]=coverage["counts"]
    J.atomic(folder/"runtime-requirements.json",data)
    # Local reviewable structured files only; no executable, raw resource bytes or fixture contents.
    members=["feature-inventory.json","functional-requirements.md","native-runtime.json","runtime-requirements.json","behavioral-coverage.json","next-checks.md"]
    temp=folder/"native-development-handoff.tmp"
    with zipfile.ZipFile(temp,"w",zipfile.ZIP_DEFLATED) as z:
        for n in members:z.write(folder/n,n)
    os.replace(temp,folder/"native-development-handoff.zip")
    return data["readiness"]

class NativeWorkspace(tk.Toplevel):
    def __init__(self,app):
        super().__init__(app);self.app=app;self.title("ReverseForge | Native Dynamic Intelligence preview");self.geometry("1060x760");self.minsize(880,620);self.configure(bg=BG)
        self.running=False;self.pending=False;self.open_action=False;self.folder=None;self.spec=None;self.rec=None;self.requests=queue.Queue();self.events=queue.Queue()
        self.target=tk.StringVar(value=str(app.path or ""));self.pid=tk.StringVar();self.ui=tk.BooleanVar(value=True);self.outcome=tk.StringVar(value="observed success")
        self.protocol("WM_DELETE_WINDOW",self.close)
        head=tk.Frame(self,bg=PANEL,padx=14,pady=12);head.pack(fill="x")
        app.label(head,"NATIVE DYNAMIC INTELLIGENCE",20,ACC,bold=True).pack(anchor="w")
        app.label(head,"Authorized running app | manual action checkpoints | local-only evidence",10,MUTED).pack(anchor="w")
        form=tk.Frame(self,bg=PANEL,padx=12,pady=10);form.pack(fill="x",padx=12,pady=8)
        row=tk.Frame(form,bg=PANEL);row.pack(fill="x")
        self.target_entry=ttk.Entry(row,textvariable=self.target);self.target_entry.pack(side="left",fill="x",expand=True)
        self.browse_button=ttk.Button(row,text="Choose EXE",command=self.choose);self.browse_button.pack(side="left",padx=4)
        self.scan_button=ttk.Button(row,text="Find running instances",command=self.find);self.scan_button.pack(side="left")
        row=tk.Frame(form,bg=PANEL);row.pack(fill="x",pady=8)
        app.label(row,"Target PID",10,MUTED).pack(side="left")
        self.pids=ttk.Combobox(row,textvariable=self.pid,state="readonly",width=14);self.pids.pack(side="left",padx=8)
        self.uicheck=ttk.Checkbutton(row,text="Sample accessible UI structure",variable=self.ui);self.uicheck.pack(side="left")
        self.start_button=ttk.Button(row,text="Start recording",command=self.start);self.start_button.pack(side="right")
        self.stop_button=ttk.Button(row,text="Finish & export",command=lambda:self.send("finish"),state="disabled");self.stop_button.pack(side="right",padx=5)
        self.status=app.label(form,"Open the trusted target yourself, then select its PID. No target is executed here.",10,MUTED);self.status.pack(anchor="w")
        body=ttk.Panedwindow(self,orient="vertical");body.pack(fill="both",expand=True,padx=12,pady=(0,8))
        upper=tk.Frame(body,bg=PANEL,padx=8,pady=8);body.add(upper,weight=3)
        bar=tk.Frame(upper,bg=PANEL);bar.pack(fill="x")
        app.label(bar,"CANDIDATE FEATURE INVENTORY",11,ACC,bold=True).pack(side="left")
        self.filter=tk.StringVar();ttk.Entry(bar,textvariable=self.filter,width=26).pack(side="right");app.label(bar,"Filter",9,MUTED).pack(side="right",padx=4)
        self.filter.trace_add("write",lambda *_:self.populate())
        table=tk.Frame(upper,bg=PANEL);table.pack(fill="both",expand=True,pady=6)
        self.tree=ttk.Treeview(table,columns=("kind","label","context"),show="headings",selectmode="browse")
        for k,t,w in [("kind","Evidence type",125),("label","Candidate",330),("context","Context",260)]:
            self.tree.heading(k,text=t);self.tree.column(k,width=w)
        sc=ttk.Scrollbar(table,command=self.tree.yview);sc.pack(side="right",fill="y");self.tree.config(yscrollcommand=sc.set);self.tree.pack(fill="both",expand=True)
        row=tk.Frame(upper,bg=PANEL);row.pack(fill="x")
        self.begin_button=ttk.Button(row,text="Begin selected action",command=self.begin,state="disabled");self.begin_button.pack(side="left")
        self.manual_button=ttk.Button(row,text="Begin unlisted action",command=lambda:self.send("begin","manual","Unlisted action"),state="disabled");self.manual_button.pack(side="left",padx=4)
        self.end_button=ttk.Button(row,text="End action",command=lambda:self.send("end",self.outcome.get()),state="disabled");self.end_button.pack(side="right")
        self.outcomes=ttk.Combobox(row,textvariable=self.outcome,values=("observed success","observed failure","uncertain","cancelled"),state="readonly",width=20);self.outcomes.pack(side="right",padx=4)
        lower=tk.Frame(body,bg=PANEL,padx=8,pady=8);body.add(lower,weight=2)
        row=tk.Frame(lower,bg=PANEL);row.pack(fill="x")
        app.label(row,"RECORDING LOG",11,ACC,bold=True).pack(side="left")
        ttk.Button(row,text="Open fixture folder",command=self.open_fixture).pack(side="right")
        ttk.Button(row,text="Open results folder",command=self.open_results).pack(side="right",padx=4)
        self.log=tk.Text(lower,bg=BG,fg=INK,wrap="word",font=("Consolas",10),height=9,state="disabled");self.log.pack(fill="both",expand=True,pady=6)
        self.after(120,self.poll)
    def logline(self,s):
        self.log.config(state="normal");self.log.insert("end",s+"\n");self.log.see("end");self.log.config(state="disabled")
    def choose(self):
        p=filedialog.askopenfilename(parent=self,filetypes=[("Windows executable","*.exe")])
        if p:self.target.set(p);self.find()
    def find(self):
        try:
            p=Path(self.target.get()).resolve()
            if p.suffix.lower()!=".exe" or not p.is_file():raise ValueError("Select an existing EXE")
            ids=R.matching(p);self.pids.config(values=ids);self.pid.set(str(ids[0]) if ids else "")
            self.status.config(text=f"{len(ids)} matching running instances. Open the target manually if none.")
        except Exception as e:messagebox.showerror("Target",str(e),parent=self)
    def controls(self):
        for w in (self.start_button,self.browse_button,self.scan_button,self.uicheck,self.target_entry):w.config(state="disabled" if self.running else "normal")
        self.pids.config(state="disabled" if self.running else "readonly")
        self.stop_button.config(state="normal" if self.running and not self.pending else "disabled")
        for w in (self.begin_button,self.manual_button):w.config(state="normal" if self.running and not self.pending and not self.open_action else "disabled")
        self.end_button.config(state="normal" if self.running and not self.pending and self.open_action else "disabled")
    def start(self):
        if self.running:return
        try:
            target=Path(self.target.get()).resolve();pid=int(self.pid.get())
            if pid not in R.matching(target):raise ValueError("Choose a matching running process")
        except Exception as e:messagebox.showerror("Target",str(e),parent=self);return
        if not messagebox.askyesno("Authorized recording","Record this running application and its process tree? Use only trusted, authorized applications and synthetic test inputs. No keyboard logging, screenshots, UI names/values or file contents. Metadata stays local. This is not a sandbox; the target may modify files independently. Continue?",parent=self):return
        self.folder=E.job_dir("native-recording");(self.folder/"fixtures").mkdir();self.running=True;self.pending=True;self.spec=None;self.open_action=False;self.controls()
        self.status.config(text="Preparing bounded local recording...");self.requests=queue.Queue();self.events=queue.Queue()
        threading.Thread(target=self.worker,args=(target,pid,self.folder,self.ui.get()),daemon=True).start()
    def worker(self,target,pid,folder,ui):
        rec=None;spec=None
        try:
            rec=R.Recorder(target,pid,folder,ui)
            spec=S.write(folder,DE.resource_inventory(target),rec.sha)
            if rec.sample(True) is None:raise ValueError("Target unavailable")
            self.events.put(("ready",spec));deadline=time.monotonic()+300;next_sample=time.monotonic()+1
            while time.monotonic()<deadline and len(rec.samples)<R.MAX_SAMPLES:
                try:cmd,args=self.requests.get(timeout=max(.05,min(.5,next_sample-time.monotonic())))
                except queue.Empty:cmd=None;args=()
                if cmd=="finish":break
                if cmd:
                    try:
                        if cmd=="begin":rec.begin(*args);self.events.put(("begun",args[1]))
                        elif cmd=="end":a=rec.end(*args);self.events.put(("ended",a))
                    except Exception as e:self.events.put(("command_error",str(e)))
                if time.monotonic()>=next_sample:
                    if rec.sample() is None:break
                    next_sample=time.monotonic()+1
            data=rec.finish();ready=combined(folder,spec,data)
            self.events.put(("done",{"samples":len(data["samples"]),"actions":len(data["actions"]),"modules":len(data["loaded_image_names"]),"readiness":ready,"errors":data["errors"]}))
        except Exception as e:
            if rec:
                try:rec.finish()
                except Exception:pass
            self.events.put(("fatal",type(e).__name__+": "+str(e)))
    def send(self,cmd,*args):
        if not self.running or self.pending:return
        self.pending=True;self.controls();self.requests.put((cmd,args));self.status.config(text="Capturing checkpoint / saving evidence...")
    def begin(self):
        sel=self.tree.selection()
        if not sel:messagebox.showinfo("Select candidate","Select a candidate or use Begin unlisted action.",parent=self);return
        row=next((x for x in self.spec["records"] if x["id"]==sel[0]),None)
        if row:self.send("begin",row["id"],row["label"])
    def populate(self):
        self.tree.delete(*self.tree.get_children())
        if not self.spec:return
        query=self.filter.get().casefold()
        for r in self.spec["records"]:
            vals=(r["kind"],r["label"]," / ".join(r["context"]))
            if query in " ".join(vals).casefold():self.tree.insert("","end",iid=r["id"],values=vals)
    def poll(self):
        try:
            while True:
                kind,data=self.events.get_nowait();self.pending=False
                if kind=="ready":
                    self.spec=data;self.populate();self.status.config(text="Recording: choose a candidate, begin, perform action in target, end.");self.logline(f"{len(data['records'])} static candidates. Start a marked action. Session cap: 5 minutes / 300 samples.")
                elif kind=="begun":self.open_action=True;self.status.config(text="Checkpoint started: perform the action in the target, then End action.");self.logline("BEGIN "+data)
                elif kind=="ended":self.open_action=False;self.status.config(text="Action recorded; select next candidate or finish.");self.logline("END "+data["label"]+" | "+data["user_outcome"]+" | fixture delta "+json.dumps(data["fixture_delta"]))
                elif kind=="done":
                    self.running=False;self.open_action=False;self.status.config(text="Saved local native-development-handoff.zip");self.logline("COMPLETE "+json.dumps(data));self.logline(str(self.folder))
                elif kind=="fatal":
                    self.running=False;self.open_action=False;self.status.config(text="Recording incomplete; inspect local log");self.logline(data)
                elif kind=="command_error":self.logline("Checkpoint unavailable: "+data)
                self.controls()
        except queue.Empty:pass
        self.after(120,self.poll)
    def open_fixture(self):
        if self.folder:os.startfile(self.folder/"fixtures")
    def open_results(self):
        if self.folder:os.startfile(self.folder)
    def close(self):
        if self.running:messagebox.showinfo("Recording active","Finish and export the session before closing.",parent=self);return
        self.app.native_workspace=None;self.destroy()
